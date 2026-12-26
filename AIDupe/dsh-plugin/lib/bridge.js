import fs from 'node:fs'
import path from 'node:path'

const POLL_SECONDS = 25

/** 游戏模组能说明原因的失败，message 可以直接给小人看。 */
export class BridgeError extends Error {
  constructor(code, message) {
    super(message)
    this.name = 'BridgeError'
    this.code = code
  }
}

/** 连接游戏里的 AIDupe 模组。 */
export class Bridge {
  constructor(home) {
    this.file = path.join(home, 'connection.json')
  }

  events(after, signal) {
    return this.#call('GET', `/events?after=${after}&wait=${POLL_SECONDS * 1000}`, undefined, signal, (POLL_SECONDS + 10) * 1000)
  }

  /** canSwitch：玩家在跟他说话，也列出要放下手上的事才能做的任务。choose 同理。 */
  state(signal, canSwitch = false) { return this.#call('GET', canSwitch ? '/state?switch=1' : '/state', undefined, signal) }
  choose(id, signal, canSwitch = false) { return this.#call('POST', '/choose', { id, switch: canSwitch }, signal) }
  rest(seconds, signal) { return this.#call('POST', '/rest', { seconds }, signal) }
  prepareCharacter(character, signal) { return this.#call('POST', '/character', character, signal) }
  /** help：被困时在求救，这句话也写进游戏的通知。 */
  say(text, signal, help = false) { return this.#call('POST', '/say', { text, ...(help && { help }) }, signal) }

  async #call(method, route, body, signal, timeoutMs = 10_000) {
    const limit = AbortSignal.timeout(timeoutMs)
    let reply
    try {
      // 每次都重新读取：游戏重启后端口和令牌会变。
      const { port, token } = JSON.parse(fs.readFileSync(this.file, 'utf8'))
      const response = await fetch(`http://127.0.0.1:${Number(port)}${route}`, {
        method,
        headers: { 'X-AIDupe-Token': token, ...(body && { 'Content-Type': 'application/json' }) },
        body: body && JSON.stringify(body),
        signal: signal ? AbortSignal.any([signal, limit]) : limit,
      })
      reply = await response.json()
    } catch (error) {
      if (signal?.aborted) throw error
      throw new BridgeError('offline', '感觉不到自己的身体，游戏可能没有运行。')
    }
    if (!reply.ok) throw new BridgeError(reply.code, reply.message)
    return reply
  }
}
