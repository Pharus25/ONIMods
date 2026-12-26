import assert from 'node:assert/strict'
import fs from 'node:fs'
import http from 'node:http'
import os from 'node:os'
import path from 'node:path'
import { afterEach, beforeEach, test } from 'node:test'
import { setTimeout as sleep } from 'node:timers/promises'
import { Brain } from '../lib/brain.js'
import { Bridge } from '../lib/bridge.js'
import { Memory } from '../lib/memory.js'
import { describeState, describeWhere } from '../lib/prompt.js'
import { toolSpecs } from '../lib/tool-specs.js'

const STATE = {
  key: 'colony-1', intent: null, doing: '空闲',
  self: { name: 'Ada', about: '好奇的人。', persona: '说话爱打比方。', traits: ['怕黑：夜里压力更大'], stress: 35, calories: 60, stamina: 80, breath: 100, health: 100, bladder: null },
  time: { cycle: 12, dayPercent: 40, night: false, schedule: '工作' },
  at: { world: 0, x: 50, y: 50 },
  place: { element: '氧气', breathable: true, massKg: 1.8, temperatureC: 24.5 },
  people: [{ name: 'Max', where: '右3格', doing: '挖掘（砂岩）' }],
  buildings: ['餐桌'], moreBuildings: false,
  options: [{ id: 7, what: '挖掘（砂岩）', where: '右4格' }],
  places: [{ day: 12, where: '打印舱右边约 40 格', what: '有铜矿' }, { day: 9, where: '打印舱左边约 20 格', what: '没什么特别的' }],
}

/** 模拟游戏里的 AiDupe 模组。 */
class FakeGame {
  constructor(home) {
    Object.assign(this, { home, token: 'secret', epoch: 'first', seq: 0, log: [], calls: [], waiters: [], dupe: true, wantsCharacter: false, character: null, at: STATE.at })
  }

  async start() {
    this.server = http.createServer((req, res) => void this.#handle(req, res))
    await new Promise(resolve => this.server.listen(0, '127.0.0.1', resolve))
    const { port } = this.server.address()
    fs.writeFileSync(path.join(this.home, 'connection.json'), JSON.stringify({ port, token: this.token }))
  }

  stop() {
    this.server.closeAllConnections()
    return new Promise(resolve => this.server.close(resolve))
  }

  publish(type, text, urgent = false) {
    this.log.push({ seq: ++this.seq, type, text, urgent })
    this.waiters.splice(0).forEach(wake => wake())
  }

  async #handle(req, res) {
    const url = new URL(req.url, 'http://x')
    const send = (status, body) => {
      res.writeHead(status)
      res.end(JSON.stringify(body))
    }
    if (req.headers['x-aidupe-token'] !== this.token) return send(401, { ok: false, code: 'unauthorized', message: '令牌不正确。' })
    if (url.pathname === '/events') {
      const after = Number(url.searchParams.get('after'))
      if (this.seq <= after) await new Promise(resolve => this.waiters.push(resolve))
      return send(200, { ok: true, epoch: this.epoch, seq: this.seq, events: this.log.filter(e => e.seq > after), wantsCharacter: this.wantsCharacter, ...(this.settings && { settings: this.settings }) })
    }
    let raw = ''
    for await (const chunk of req) raw += chunk
    const body = raw && JSON.parse(raw)
    if (url.pathname === '/character') { // 还没有殖民地时也能用
      if (!this.wantsCharacter) return send(409, { ok: false, code: 'not_wanted', message: '已经有一个角色在等着了。' })
      Object.assign(this, { character: body, wantsCharacter: false })
      return send(200, { ok: true, name: body.name })
    }
    if (!this.dupe) return send(409, { ok: false, code: 'no_dupe', message: '殖民地里现在没有 AI 小人。' })
    if (url.pathname === '/state') this.lastState = url.search
    if (url.pathname === '/state') return send(200, { ok: true, ...STATE, at: this.at })
    this.calls.push([url.pathname, body])
    if (url.pathname === '/rest') return send(200, { ok: true, seconds: body.seconds })
    if (url.pathname === '/say') return send(200, { ok: true, said: body.text })
    if (body.id !== 7) return send(409, { ok: false, code: 'task_unavailable', message: '这件事现在做不了了。' })
    return send(200, { ok: true, chosen: '挖掘（砂岩）' })
  }
}

/** 模拟 dsh 的会话服务，收到消息后由 think 扮演模型。 */
class FakeSessions {
  constructor() { Object.assign(this, { created: [], prompts: [], broken: new Set(), think: async () => {} }) }
  async create(request) {
    this.created.push(request)
    return { sessionId: `s${this.created.length}` }
  }
  async rename() {}
  async prompt(request) {
    if (this.broken.has(request.sessionId)) throw Object.assign(new Error('gone'), { code: 'session/not-found' })
    this.prompts.push({ session: request.sessionId, text: request.content[0].text })
    this.brain.onStatus(request.sessionId, 'running')
    void this.think().then(() => this.brain.onStatus(request.sessionId, 'idle'))
    return { accepted: true }
  }
}

let home, game, sessions, stop, logs
beforeEach(async () => {
  home = fs.mkdtempSync(path.join(os.tmpdir(), 'oni-dupe-'))
  game = new FakeGame(home)
  await game.start()
  sessions = new FakeSessions()
  stop = new AbortController()
  logs = []
})
afterEach(async () => {
  stop.abort()
  await game.stop()
  fs.rmSync(home, { recursive: true, force: true })
})

function launch(config = {}) {
  const brain = new Brain({
    bridge: new Bridge(home), sessions, home, log: m => logs.push(m),
    config: { minIntervalSeconds: 0.05, urgentIntervalSeconds: 0.01, retrySeconds: 0.05, ...config },
  })
  sessions.brain = brain
  void brain.run(stop.signal)
  return brain
}

async function until(condition, what) {
  for (let i = 0; i < 100; i++) {
    if (condition()) return
    await sleep(10)
  }
  assert.fail(`等不到：${what}；日志：${logs.join(' | ')}`)
}

const runTool = (brain, name, args) => toolSpecs(() => brain).find(t => t.name === name).execute(args, {})

test('连上游戏后唤醒小人，说明他是谁和处境，动作传回游戏', async () => {
  let brain
  const results = []
  sessions.think = async () => {
    results.push(await runTool(brain, 'choose_task', { id: 7 }))
    results.push(await runTool(brain, 'say', { text: '我去挖矿啦' }))
  }
  brain = launch()
  await until(() => results.length === 2, '两个动作')

  assert.equal(sessions.created[0].agentPreset, 'oni-dupe')
  const { text } = sessions.prompts[0]
  for (const part of ['你叫Ada', '好奇的人', '说话爱打比方', '怕黑', '【身体】有点饿\n', '不冷不热', 'Max，右边不远处', '编号 7：挖掘（砂岩），右边不远处']) assert.ok(text.includes(part), part)
  assert.ok(!text.includes('尿意'), '没有的数值不显示')
  assert.deepEqual(game.calls, [['/choose', { id: 7, switch: false }], ['/say', { text: '我去挖矿啦' }]])
  assert.deepEqual(results, ['你决定去做：挖掘（砂岩）', '你说：“我去挖矿啦”'])
})

test('思考期间发生的事合并到下一次，并沿用同一个会话', async () => {
  let release
  sessions.think = () => new Promise(resolve => { release = resolve })
  launch()
  await until(() => sessions.prompts.length === 1, '第一次思考')
  game.publish('free', '甲')
  game.publish('free', '乙')
  await sleep(150)
  assert.equal(sessions.prompts.length, 1, '思考没结束时不应再次唤醒')
  sessions.think = async () => {}
  release()
  await until(() => sessions.prompts.length === 2, '第二次思考')
  assert.match(sessions.prompts[1].text, /- 甲\n- 乙/)
  assert.equal(sessions.created.length, 1)
})

test('去过的地方只在换新会话和玩家说话时告诉他，并写明是哪天看到的', async () => {
  launch()
  await until(() => sessions.prompts.length === 1, '第一次思考')
  assert.match(sessions.prompts[0].text, /【你去过的地方】（是最后一次看到时的样子，现在可能变了/)
  assert.match(sessions.prompts[0].text, /今天，打印舱右边约 40 格：有铜矿\n- 第 9 天，打印舱左边约 20 格：没什么特别的/)
  game.publish('free', '你做完了：挖掘')
  await until(() => sessions.prompts.length === 2, '普通的思考')
  assert.doesNotMatch(sessions.prompts[1].text, /去过的地方/)
  game.publish('player', '你对他说：“铜矿在哪”', true)
  await until(() => sessions.prompts.length === 3, '回答玩家')
  assert.match(sessions.prompts[2].text, /今天，打印舱右边约 40 格：有铜矿/)
})

test('普通事件遵守间隔，紧急事件提前', async () => {
  launch({ minIntervalSeconds: 60, urgentIntervalSeconds: 0.05 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  game.publish('free', '普通')
  await sleep(200)
  assert.equal(sessions.prompts.length, 1)
  game.publish('breath', '喘不过气', true)
  await until(() => sessions.prompts.length === 2, '紧急思考')
})

test('玩家说话时不等间隔，马上醒来，并带上能做的事', async () => {
  launch({ minIntervalSeconds: 60, urgentIntervalSeconds: 60 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  game.publish('player', '打印舱里传来一个声音，对你说：“去挖矿吧”', true)
  await until(() => sessions.prompts.length === 2, '听到玩家说话')
  assert.match(sessions.prompts[1].text, /去挖矿吧[\s\S]*编号 7：挖掘（砂岩）/)
})

test('只有玩家说话时才能中途换活', async () => {
  let brain
  sessions.think = async () => { await runTool(brain, 'choose_task', { id: 7 }) }
  brain = launch()
  await until(() => game.calls.length === 1 && !brain.waking, '自己醒来')
  assert.equal(game.lastState, '')
  assert.doesNotMatch(sessions.prompts[0].text, /放下手上的事/)
  game.publish('player', '去挖矿', true)
  await until(() => game.calls.length === 2 && !brain.waking, '玩家说话')
  assert.equal(game.lastState, '?switch=1')
  assert.match(sessions.prompts[1].text, /放下手上的事/)
  game.publish('free', '做完了')
  await until(() => game.calls.length === 3 && !brain.waking, '又自己醒来')
  assert.deepEqual(game.calls.map(([, body]) => body.switch), [false, true, false])
  brain.onStatus('s1', 'running') // 玩家直接在 dsh 里聊天
  assert.equal(brain.canSwitch, true)
  brain.onStatus('s1', 'idle')
  assert.equal(brain.canSwitch, false)
})

test('叫他休息时会让身体停下，不写时间就用默认值', async () => {
  const brain = launch()
  assert.match(await runTool(brain, 'rest', {}), /歇 120 秒/)
  assert.match(await runTool(brain, 'rest', { seconds: 0 }), /不歇了/)
  assert.deepEqual(game.calls, [['/rest', { seconds: 120 }], ['/rest', { seconds: 0 }]])
})

test('正在思考时玩家说话，想完马上回答', async () => {
  let release
  sessions.think = () => new Promise(resolve => { release = resolve })
  launch({ minIntervalSeconds: 60, urgentIntervalSeconds: 60 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  game.publish('player', '你好', true)
  await sleep(100)
  assert.equal(sessions.prompts.length, 1)
  release()
  await until(() => sessions.prompts.length === 2, '回答玩家')
})

test('唤醒失败时玩家的话不会丢，也不会不停重试', async () => {
  launch({ urgentIntervalSeconds: 0.2 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  const { create } = sessions
  let attempts = 0
  sessions.broken.add('s1')
  sessions.create = async () => { attempts++; throw new Error('服务没准备好') }
  game.publish('player', '你好', true)
  await sleep(500)
  assert.ok(attempts >= 2 && attempts <= 4, `重试了 ${attempts} 次`)
  sessions.create = create
  await until(() => sessions.prompts.length === 2, '恢复后回答')
  assert.match(sessions.prompts[1].text, /你好/)
})

test('达到每日上限后玩家说话，会告诉他原因', async () => {
  launch({ dailyLimit: 1 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  game.publish('player', '你好', true)
  await until(() => game.calls.length === 1, '说明原因')
  assert.match(game.calls[0][1].text, /明天再聊/)
  assert.equal(sessions.prompts.length, 1)
})

test('达到每日上限后不再调用模型', async () => {
  launch({ dailyLimit: 1 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  game.publish('free', '甲')
  await until(() => logs.some(l => l.includes('上限')), '上限日志')
  assert.equal(sessions.prompts.length, 1)
})

test('会话失效或思考次数用完时换新会话，记忆和目标保留', async () => {
  const brain = launch({ sessionTurns: 2 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  assert.equal(await runTool(brain, 'remember', { text: 'Max 救过我', importance: 5 }), '记住了。')
  await runTool(brain, 'set_goal', { goal: '造一间卧室' })
  sessions.broken.add('s1')
  game.publish('free', '甲')
  await until(() => sessions.prompts.length === 2, '新会话')
  assert.equal(sessions.prompts[1].session, 's2')
  assert.match(sessions.prompts[1].text, /你叫Ada[\s\S]*第 12 天：Max 救过我[\s\S]*造一间卧室/)
  game.publish('free', '乙')
  await until(() => sessions.prompts.length === 3, '同一会话第二次')
  assert.doesNotMatch(sessions.prompts[2].text, /你记得|Max 救过我/, '同一会话里不重复发记忆')
  assert.match(sessions.prompts[2].text, /造一间卧室/)
  game.publish('free', '丙')
  await until(() => sessions.prompts.length === 4, '轮换会话')
  assert.deepEqual(sessions.prompts.map(p => p.session), ['s1', 's2', 's2', 's3'])
  assert.match(sessions.prompts[3].text, /第 12 天：Max 救过我/)
  assert.equal(new Memory(home, 'colony-1').goal, '造一间卧室')
})

test('他走远了会说明看到的不同是因为换了地方，没走远就不说', async () => {
  const brain = launch()
  const wake = async at => {
    const count = sessions.prompts.length
    game.at = { ...STATE.at, ...at }
    game.publish('free', '甲')
    await until(() => sessions.prompts.length > count && !brain.waking, '醒来')
    return sessions.prompts.at(-1).text.includes('【走动】')
  }
  await until(() => sessions.prompts.length === 1 && !brain.waking, '第一次思考')
  assert.doesNotMatch(sessions.prompts[0].text, /【走动】/, '第一次没有之前可以比')
  assert.equal(await wake({ x: 52 }), false)
  assert.equal(await wake({ x: 54 }), true, '每次只挪一点，加起来走远了')
  assert.equal(await wake({ x: 54 }), false, '说过以后没再动')
  assert.equal(await wake({ x: 54, world: 1 }), true, '去了别的星球')

  game.at = { ...STATE.at, x: 54, y: 60, world: 1 }
  assert.match(await runTool(brain, 'look_around', {}), /【走动】/)
  assert.doesNotMatch(await runTool(brain, 'look_around', {}), /【走动】/)
  assert.equal(await wake({ x: 54, y: 60, world: 1 }), false, '自己看过四周以后也算说过')
  assert.equal(sessions.created.length, 1)
  assert.equal(await wake(null), true)
  game.at = undefined // 旧版模组不给位置
  assert.doesNotMatch(await runTool(brain, 'look_around', {}), /【走动】/)
})

test('自己找到的活标明是自己的想法，别人安排的不标', () => {
  const options = [...STATE.options, { id: 8, what: '挖铜矿', where: '左8格', own: true }, { id: 9, what: '造梯子', own: true, ask: true }]
  const text = describeState({ ...STATE, options })
  assert.match(text, /编号 7：挖掘（砂岩），右边不远处\n- 编号 8：挖铜矿（你自己的想法），左边，有点远\n- 编号 9：造梯子（你自己的想法，要先问过才能造）$/)
})

test('想造东西是先去问，等答复时知道还不能造', async () => {
  const brain = { canSwitch: false, bridge: { choose: async () => ({ asked: '造床铺' }) } }
  assert.match(await runTool(brain, 'choose_task', { id: 9 }), /^你去问能不能造床铺了，现在等对方答复，还没有开始造/)
  assert.match(describeState({ ...STATE, asking: '造床铺' }), /【在等答复】你问过照看殖民地的人能不能造床铺，对方还没回答/)
  assert.doesNotMatch(describeState(STATE), /等答复/)
})

test('被困时一直知道自己回不去、在哪', () => {
  assert.match(describeState({ ...STATE, stranded: '打印舱右边约 40 格' }), /【被困】回家的路断了，你走不回去，在打印舱右边约 40 格。/)
  assert.doesNotMatch(describeState({ ...STATE, stranded: null }), /被困/)
})

test('求救的话标明是求救，平时说话不标', async () => {
  const said = []
  const brain = { bridge: { say: async (text, _signal, help) => { said.push([text, help]); return { said: text } } } }
  assert.equal(await runTool(brain, 'say', { text: '救命，我在右边！', help: true }), '你说：“救命，我在右边！”')
  await runTool(brain, 'say', { text: '今天真热' })
  assert.deepEqual(said, [['救命，我在右边！', true], ['今天真热', false]])
})

test('看得见的东西写明只是附近的，列不完时说还有', () => {
  const seen = state => /【眼前看得见的东西】(.*)/.exec(describeState({ ...STATE, ...state }))[1]
  assert.equal(seen({}), '（只是附近的，别处还有）餐桌')
  assert.equal(seen({ buildings: ['餐桌', '砖'], moreBuildings: true }), '（只是附近的，别处还有）餐桌、砖等等')
})

test('读档后记忆回到存档那一刻，换新会话，之后的事不再出现', async () => {
  const brain = launch()
  await until(() => sessions.prompts.length === 1, '第一次思考')
  await runTool(brain, 'remember', { text: '存档前的事' })
  await runTool(brain, 'set_goal', { goal: '存档时的目标' })
  const { file } = new Memory(home, 'colony-1')
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'))
  await runTool(brain, 'remember', { text: '没存档的事' })
  await runTool(brain, 'set_goal', { goal: '没存档的目标' })
  fs.writeFileSync(file, JSON.stringify({ ...saved, session: null })) // 模组读档时会这样换
  game.publish('awake', '你回到了殖民地的生活里。')
  await until(() => sessions.prompts.length === 2, '读档后醒来')
  assert.equal(sessions.prompts[1].session, 's2')
  assert.match(sessions.prompts[1].text, /存档前的事[\s\S]*存档时的目标/)
  assert.doesNotMatch(sessions.prompts[1].text, /没存档/)
  await runTool(brain, 'remember', { text: '读档后的事' })
  assert.deepEqual(new Memory(home, 'colony-1').recall().map(m => m.text), ['存档前的事', '读档后的事'])
})

test('没有 AI 小人时不调用模型，他来了以后立刻醒来', async () => {
  game.dupe = false
  launch({ minIntervalSeconds: 60 })
  await sleep(150)
  assert.equal(sessions.prompts.length, 0)
  game.dupe = true
  game.publish('awake', '你睁开了眼睛')
  await until(() => sessions.prompts.length === 1, '醒来')
})

test('游戏重启后换了端口、令牌和序号，也能重新连上', async () => {
  game.publish('free', '旧')
  game.publish('free', '旧')
  launch()
  await until(() => sessions.prompts.length === 1, '第一次思考')
  assert.ok(!sessions.prompts[0].text.includes('旧'), '连接前的旧事件应忽略')
  await game.stop()
  game = new FakeGame(home)
  Object.assign(game, { token: 'changed', epoch: 'second' })
  await game.start()
  game.publish('free', '热身')
  await until(() => sessions.prompts.length === 2, '重新连接')
  game.publish('free', '新的事')
  await until(() => sessions.prompts.some(p => p.text.includes('新的事')), '新事件')
})

test('做不到的事告诉小人原因，而不是报错', async () => {
  const brain = launch()
  assert.equal(await runTool(brain, 'choose_task', { id: 99 }), '没有成功：这件事现在做不了了。')
  await game.stop()
  assert.match(await runTool(brain, 'look_around', {}), /感觉不到自己的身体/)
  assert.match(await runTool(null, 'say', { text: '喂' }), /什么也做不了/)
  await game.start()
})

const NEWCOMER = { name: '小石', about: '爱收集石头。', persona: '话少，但很可靠。' }

test('游戏需要新角色时提前写好，用掉后再写下一个，并避开来过的人', async () => {
  Object.assign(game, { dupe: false, wantsCharacter: true })
  fs.mkdirSync(path.join(home, 'dupes', 'a1'), { recursive: true })
  fs.writeFileSync(path.join(home, 'dupes', 'a1', 'character.json'), JSON.stringify({ name: '老周' }))
  fs.mkdirSync(path.join(home, 'dupes', 'old'))
  let brain
  const results = []
  sessions.think = async () => { results.push(await runTool(brain, 'create_character', NEWCOMER)) }
  brain = launch()
  await until(() => results.length === 1, '写好角色')
  assert.equal(sessions.created[0].agentPreset, 'oni-dupe-creator')
  assert.match(sessions.prompts[0].text, /老周/)
  assert.match(sessions.prompts[0].text, /不要提到名字/, '名字由玩家在模组配置里定')
  assert.deepEqual(game.character, NEWCOMER)
  assert.deepEqual(results, ['小石 准备好了。'])

  game.publish('free', '无关的事')
  await sleep(100)
  assert.equal(sessions.created.length, 1, '已经有角色时不应再写')
  game.wantsCharacter = true
  game.publish('awake', '他用掉了角色')
  await until(() => sessions.created.length === 2, '下一个角色')
})

test('没写成角色时不会反复调用模型', async () => {
  Object.assign(game, { dupe: false, wantsCharacter: true })
  launch()
  await until(() => sessions.prompts.length === 1, '第一次尝试')
  for (let i = 0; i < 5; i++) {
    game.publish('free', '甲')
    await sleep(20)
  }
  assert.equal(sessions.prompts.length, 1)
})

test('达到每日上限后也不写角色', async () => {
  Object.assign(game, { dupe: false, wantsCharacter: true })
  fs.writeFileSync(path.join(home, 'usage.json'), JSON.stringify({ date: new Date().toLocaleDateString('sv-SE'), count: 1 }))
  launch({ dailyLimit: 1 })
  await until(() => logs.some(l => l.includes('上限')), '上限日志')
  assert.equal(sessions.created.length, 0)
})

test('用游戏的模组配置里的设置，改了马上生效，没给的用原来的', async () => {
  game.settings = { dailyLimit: 1 }
  const brain = launch({ dailyLimit: 50, sessionTurns: 7 })
  await until(() => sessions.prompts.length === 1, '第一次思考')
  assert.equal(brain.config.sessionTurns, 7)
  game.publish('free', '甲')
  await until(() => logs.some(l => l.includes('上限')), '上限日志')
  assert.equal(sessions.prompts.length, 1)

  game.settings = { dailyLimit: 5 }
  game.publish('free', '乙')
  await until(() => sessions.prompts.length === 2, '调高上限后继续思考')
})

test('预设只开放该有的工具，且每个工具都存在', () => {
  const patch = fs.readFileSync(new URL('../cordis.patch.yml', import.meta.url), 'utf8')
  const allowed = [...patch.matchAll(/allow: \[(.+)\]/g)].map(m => m[1].split(', '))
  assert.deepEqual(allowed, [['look_around', 'choose_task', 'rest', 'say', 'remember', 'set_goal'], ['create_character']])
  assert.deepEqual(toolSpecs(() => null).map(t => t.name).sort(), allowed.flat().sort())
})

test('身体状况写成感觉，不出现数字；没感觉的不提', () => {
  const body = self => /【身体】(.*)/.exec(describeState({ ...STATE, self: { ...STATE.self, ...self } }))[1]
  const fine = { stress: 30, calories: 90, stamina: 80, breath: 100, health: 100, bladder: 20 }
  assert.equal(body(fine), '没什么不舒服')
  assert.equal(body({ ...fine, calories: 100, stress: 0 }), '吃得很饱，心情很放松')
  assert.equal(body({ stress: 100, calories: 0, stamina: 0, breath: 0, health: 0, bladder: 100 }),
    '饿得发慌，快崩溃了，困得睁不开眼，喘不过气，伤得很重，快憋不住了')
  // 正好在界线上，以及模组发出提醒的那一刻，说法要对得上。
  assert.equal(body({ ...fine, calories: 83 }), '没什么不舒服')
  assert.equal(body({ ...fine, calories: 82 }), '有点饿')
  assert.equal(body({ ...fine, calories: 24, breath: 44, stress: 61 }), '饿得发慌，压力很大，喘不过气')
  assert.equal(body({ stress: null, calories: null, stamina: null, breath: null, health: null, bladder: null }), '没什么不舒服')
})

test('温度和距离写成大概的感觉', () => {
  const place = temperatureC => /【所在】(.*)/.exec(describeState({ ...STATE, place: { ...STATE.place, temperatureC } }))[1]
  assert.match(place(9.9), /，很冷$/)
  assert.match(place(10), /，不冷不热$/)
  assert.match(place(33), /，很热$/)
  assert.match(place(80), /，烫得危险$/)
  assert.match(place(-273.1), /（可以呼吸）$/)

  assert.equal(describeWhere('就在身边'), '就在身边')
  assert.equal(describeWhere('左2格'), '左边不远处')
  assert.equal(describeWhere('下8格'), '下边，有点远')
  assert.equal(describeWhere('右6格上4格'), '右上方，有点远')
  assert.equal(describeWhere('右9格上1格'), '右边，有点远')
  assert.equal(describeWhere('左1格下30格'), '下边，很远')
})
