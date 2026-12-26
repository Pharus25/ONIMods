import { randomUUID } from 'node:crypto'
import path from 'node:path'
import { setTimeout as sleep } from 'node:timers/promises'
import { BridgeError } from './bridge.js'
import { Memory, knownNames, readJson, writeJson } from './memory.js'
import { characterPrompt, describeState, hasMoved, wakePrompt } from './prompt.js'

const DEFAULTS = {
  minIntervalSeconds: 30, // 两次思考至少间隔多久
  urgentIntervalSeconds: 5, // 窒息、受伤、被困等紧急情况的间隔
  dailyLimit: 300, // 每天最多思考几次，控制费用。玩家在游戏的模组配置里定，随消息送来；这里的只在连着旧版模组时用
  sessionTurns: 40, // 一个会话思考多少次后换新会话，避免上下文越来越长
  thinkTimeoutSeconds: 180,
  retrySeconds: 5, // 游戏没开时多久重试一次
  characterRetrySeconds: 600, // 没写成下一个角色时多久再试
}
const MAX_PENDING = 20

/** 玩家在游戏里跟他说的话。 */
const isPlayer = event => event.type === 'player'

/** 本地日期，例如 2026-01-31。 */
const today = () => new Date().toLocaleDateString('sv-SE')

/** 只接受正数设置，写错时用默认值。 */
function withDefaults(config) {
  const result = { ...DEFAULTS }
  for (const key of Object.keys(DEFAULTS)) {
    if (typeof config?.[key] === 'number' && config[key] > 0) result[key] = config[key]
  }
  return result
}

/** 监听身体发生的事，在合适的时候唤醒小人的会话。 */
export class Brain {
  constructor({ bridge, sessions, home, config, log }) {
    this.bridge = bridge
    this.sessions = sessions
    this.home = home
    this.baseConfig = config
    this.config = withDefaults(config)
    this.log = log
    this.pending = []
    this.sessionId = null
    this.waking = false // 正在准备或等待这次思考
    this.running = false // dsh 报告会话正在运行，包括玩家直接跟他聊天
    this.heardPlayer = false // 这次思考里有玩家说的话
    this.lastWake = -Infinity
    this.retryAt = 0 // 唤醒失败后，到这个时间才重试
    this.timer = null
    this.thinkTimer = null
    this.memory = null
    this.limitLogged = ''
    this.nextCharacterAt = 0 // 到这个时间才可以再写角色
  }

  memoryOf(key) {
    if (this.memory?.key !== key) this.memory = new Memory(this.home, key)
    return this.memory
  }

  /** 玩家正在跟他说话，在游戏里或直接在 dsh 里。这时才可以中途换活，平时按玩家设的优先级来。 */
  get canSwitch() { return this.waking ? this.heardPlayer : this.running }

  /** 持续接收游戏事件，直到插件卸载。 */
  async run(signal) {
    this.signal = signal
    let after = 0
    let epoch = null
    let online = false
    while (!signal.aborted) {
      try {
        // 刚连上时用 -1，模组会立刻回答当前进度，不用等到下一件事发生。
        const reply = await this.bridge.events(online ? after : -1, signal)
        if (!online) this.log('已连接游戏')
        online = true
        if (reply.settings) this.config = withDefaults({ ...this.baseConfig, ...reply.settings })
        if (reply.wantsCharacter) void this.#writeCharacter()
        if (reply.epoch !== epoch) {
          // 刚连上，或游戏重启过：之前积压的事已经过时，从现在开始。
          epoch = reply.epoch
          after = reply.seq
          this.receive([{ type: 'connected', text: '你回过神来，看了看四周。' }])
          continue
        }
        const fresh = reply.events.filter(event => event.seq > after)
        after = reply.seq
        this.receive(fresh)
      } catch (error) {
        if (signal.aborted) break
        if (online || !(error instanceof BridgeError)) this.log(`与游戏的连接断开：${error.message}`)
        online = false
        await sleep(this.config.retrySeconds * 1000, undefined, { signal }).catch(() => {})
      }
    }
    clearTimeout(this.timer)
    clearTimeout(this.thinkTimer)
  }

  /** 提前写好下一个 AI 小人，这样开局或呼叫时不用等。结果由 create_character 工具交给游戏。 */
  async #writeCharacter() {
    if (Date.now() < this.nextCharacterAt || this.#limitReached()) return
    this.nextCharacterAt = Date.now() + this.config.characterRetrySeconds * 1000
    try {
      const { sessionId } = await this.sessions.create({ cwd: this.home, agentPreset: 'oni-dupe-creator' })
      await this.#send(sessionId, characterPrompt(knownNames(this.home)))
      this.#countThought()
      await this.sessions.rename({ sessionId, title: '缺氧小人 新角色' })
        .catch(error => this.log(`无法设置会话标题：${error.message}`))
    } catch (error) {
      if (!this.signal?.aborted) this.log(`暂时写不了新角色，到时会用内置角色：${error.message}`)
    }
  }

  async prepareCharacter(character, signal) {
    const { name } = await this.bridge.prepareCharacter(character, signal)
    this.nextCharacterAt = 0 // 这个角色用掉以后，可以马上写下一个
    this.log(`下一个 AI 小人准备好了：${name}`)
    return name
  }

  /** 他自己重新看看四周。 */
  async look(signal) {
    const { canSwitch } = this
    const state = await this.bridge.state(signal, canSwitch)
    const memory = this.memoryOf(state.key)
    const { session } = memory
    const moved = hasMoved(session?.at, state.at)
    if (moved) memory.setSession({ ...session, at: state.at })
    return describeState(state, { canSwitch, moved })
  }

  receive(events) {
    if (events.length === 0) return
    this.pending.push(...events)
    this.pending = this.pending.slice(-MAX_PENDING)
    this.#schedule()
  }

  /** dsh 会话开始或结束运行。 */
  onStatus(sessionId, status) {
    if (sessionId !== this.sessionId) return
    const wasRunning = this.running
    this.running = status === 'running'
    if (wasRunning && !this.running) this.#finishThinking()
  }

  #finishThinking() {
    clearTimeout(this.thinkTimer)
    this.waking = false
    this.#schedule()
  }

  #schedule() {
    clearTimeout(this.timer)
    if (this.signal?.aborted || this.waking || this.running || this.pending.length === 0) return
    const { minIntervalSeconds, urgentIntervalSeconds } = this.config
    const urgent = this.pending.some(event => event.urgent)
    const interval = this.pending.some(isPlayer) ? 0 // 玩家在等他回答
      : (urgent ? Math.min(urgentIntervalSeconds, minIntervalSeconds) : minIntervalSeconds) * 1000
    const at = Math.max(this.lastWake + interval, this.retryAt)
    this.timer = setTimeout(() => { void this.#wake() }, Math.max(0, at - Date.now()))
  }

  async #wake() {
    if (this.waking || this.running) return
    this.waking = true
    const previousWake = this.lastWake
    this.lastWake = Date.now()
    const events = this.pending
    this.pending = []
    this.heardPlayer = events.some(isPlayer)
    try {
      const state = await this.bridge.state(this.signal, this.canSwitch)
      if (this.#limitReached()) {
        if (this.heardPlayer) await this.bridge.say('（今天想得太多了，明天再聊吧。）', this.signal)
        this.waking = false
        return
      }
      await this.#think(state, events)
      this.#countThought()
      // 会话结束时 onStatus 会收尾；万一没有等到，超时后也能继续。
      if (this.waking) {
        this.thinkTimer = setTimeout(() => {
          this.log('这次思考太久没有结果，先按原版逻辑行动')
          this.running = false
          this.#finishThinking()
        }, this.config.thinkTimeoutSeconds * 1000)
      }
    } catch (error) {
      if (this.signal?.aborted) return
      this.waking = false
      // 没有 AI 小人或没载入存档是正常情况，等下一件事发生。
      if (error instanceof BridgeError) {
        this.lastWake = previousWake
        return
      }
      this.log(`唤醒失败，稍后重试：${error.message}`)
      this.pending = [...events, ...this.pending].slice(-MAX_PENDING)
      this.retryAt = Date.now() + this.config.urgentIntervalSeconds * 1000
      this.#schedule()
    }
  }

  async #think(state, events) {
    const memory = this.memoryOf(state.key)
    let session = memory.session
    if (session && session.turns < this.config.sessionTurns) {
      try {
        const moved = hasMoved(session.at, state.at)
        await this.#prompt(session.id, { state, events, memory, introduce: false, canSwitch: this.canSwitch, moved, heardPlayer: this.heardPlayer })
        // at 是上次说他换了地方时的位置。没走远就不更新，这样每次只挪一点，加起来走远了也能发现。
        memory.setSession({ ...session, turns: session.turns + 1, at: moved ? state.at : session.at ?? state.at })
        return
      } catch (error) {
        if (this.signal?.aborted) throw error
        this.log(`原来的会话无法继续，换一个新会话：${error.message}`)
      }
    }
    const { sessionId } = await this.sessions.create({ cwd: memory.dir, agentPreset: 'oni-dupe' })
    await this.#prompt(sessionId, { state, events, memory, introduce: true, canSwitch: this.canSwitch })
    memory.setSession({ id: sessionId, turns: 1, at: state.at })
    // 标题只是方便在 dsh 里找到他，失败不影响思考。
    await this.sessions.rename({ sessionId, title: `缺氧小人 ${state.self.name}` })
      .catch(error => this.log(`无法设置会话标题：${error.message}`))
  }

  async #prompt(sessionId, input) {
    if (this.sessionId !== sessionId) this.running = false
    this.sessionId = sessionId
    await this.#send(sessionId, wakePrompt(input))
  }

  #send(sessionId, text) {
    return this.sessions.prompt({
      requestId: randomUUID(),
      sessionId,
      mode: 'queue',
      content: [{ type: 'text', text }],
    }, this.signal)
  }

  get #usageFile() { return path.join(this.home, 'usage.json') }

  #thoughtsToday() {
    const usage = readJson(this.#usageFile, {})
    return usage.date === today() ? usage.count : 0
  }

  #countThought() {
    writeJson(this.#usageFile, { date: today(), count: this.#thoughtsToday() + 1 })
  }

  #limitReached() {
    const count = this.#thoughtsToday()
    if (count < this.config.dailyLimit) return false
    if (this.limitLogged !== today()) this.log(`今天已经思考 ${count} 次，达到上限，明天继续`)
    this.limitLogged = today()
    return true
  }
}
