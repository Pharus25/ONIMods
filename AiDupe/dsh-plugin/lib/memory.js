import fs from 'node:fs'
import path from 'node:path'

const KEEP_RECENT = 200
const PRUNE_ABOVE = 400
const IMPORTANT = 4

function readJson(file, fallback) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'))
  } catch (error) {
    if (error.code === 'ENOENT') return fallback
    throw error
  }
}

/** 先写临时文件再替换，中途退出也不会损坏原来的内容。 */
export function writeJson(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(`${file}.tmp`, JSON.stringify(value, null, 2))
  fs.renameSync(`${file}.tmp`, file)
}

export { readJson }

/** 来过殖民地的 AI 小人的名字，最近的在最后。模组把角色写在每个人的文件夹里。 */
export function knownNames(home, limit = 30) {
  const root = path.join(home, 'dupes')
  let folders
  try {
    folders = fs.readdirSync(root)
  } catch {
    return []
  }
  const known = []
  for (const folder of folders) {
    const file = path.join(root, folder, 'character.json')
    try {
      known.push({ name: JSON.parse(fs.readFileSync(file, 'utf8')).name, time: fs.statSync(file).mtimeMs })
    } catch { /* 旧版本留下的文件夹没有角色 */ }
  }
  return known.filter(k => k.name).sort((a, b) => a.time - b.time).slice(-limit).map(k => k.name)
}

/**
 * 一个小人的记忆、目标和会话，每个小人一个文件夹。
 * 读档时模组会把文件换成存档那一刻的，所以每次都重新读，不留在内存里。
 */
export class Memory {
  constructor(home, key) {
    if (!/^[\w-]+$/.test(key)) throw new Error('小人标识无效')
    this.key = key
    this.dir = path.join(home, 'dupes', key)
    fs.mkdirSync(this.dir, { recursive: true })
    this.file = path.join(this.dir, 'memory.json')
  }

  get data() { return { goal: '', session: null, memories: [], ...readJson(this.file, {}) } }

  /** 玩家可以在 persona.md 里补充性格设定。 */
  get persona() {
    try {
      return fs.readFileSync(path.join(this.dir, 'persona.md'), 'utf8').trim()
    } catch {
      return ''
    }
  }

  get goal() { return this.data.goal }
  get session() { return this.data.session }

  setGoal(goal) {
    this.#save({ ...this.data, goal })
  }

  setSession(session) {
    this.#save({ ...this.data, session })
  }

  remember(text, importance, cycle) {
    const { data } = this
    data.memories.push({ cycle, importance, text })
    if (data.memories.length > PRUNE_ABOVE) {
      const recentFrom = data.memories.length - KEEP_RECENT
      data.memories = data.memories.filter((m, i) => i >= recentFrom || m.importance >= IMPORTANT)
    }
    this.#save(data)
  }

  /** 最近的事，加上更早但重要的事，按时间排列。 */
  recall(recent = 10, important = 8) {
    const { memories } = this.data
    const split = Math.max(0, memories.length - recent)
    const older = memories.slice(0, split).filter(m => m.importance >= IMPORTANT)
    return [...older.slice(-important), ...memories.slice(split)]
  }

  #save(data) { writeJson(this.file, data) }
}
