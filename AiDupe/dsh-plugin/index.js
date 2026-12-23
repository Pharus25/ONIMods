import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { Brain } from './lib/brain.js'
import { Bridge } from './lib/bridge.js'
import { shared } from './lib/shared.js'

export const name = 'oni-dupe'
export const inject = ['sessionController']

const HOME = path.join(os.homedir(), '.ai-dupe')
const log = message => console.log(`[oni-dupe] ${message}`)

function readConfig() {
  try {
    return JSON.parse(fs.readFileSync(path.join(HOME, 'config.json'), 'utf8'))
  } catch (error) {
    if (error.code !== 'ENOENT') log(`config.json 无法读取，使用默认设置：${error.message}`)
    return {}
  }
}

export function apply(ctx) {
  const brain = new Brain({
    bridge: new Bridge(HOME),
    sessions: ctx.sessionController,
    home: HOME,
    config: readConfig(),
    log,
  })
  ctx.on('agent/status', ({ agent, status }) => { brain.onStatus(agent.id, status) })
  ctx.effect(() => {
    const stop = new AbortController()
    shared.brain = brain
    void brain.run(stop.signal)
    return () => {
      stop.abort()
      if (shared.brain === brain) shared.brain = null
    }
  })
}
