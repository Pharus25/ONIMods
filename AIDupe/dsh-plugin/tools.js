import { defineTool } from '@deepseek-ai/dsh-tools'
import { shared } from './lib/shared.js'
import { toolSpecs } from './lib/tool-specs.js'

export const name = 'oni-dupe-tools'
export const inject = ['tools']

export function apply(ctx) {
  for (const spec of toolSpecs(() => shared.brain)) ctx.tools.register(defineTool(spec))
}
