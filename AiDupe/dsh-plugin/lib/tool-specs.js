import { BridgeError } from './bridge.js'

const text = { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] }

/** 小人能做的 6 件事，以及写新角色用的 create_character。getBrain 在调用时才取，插件重载后仍然有效。 */
export function toolSpecs(getBrain) {
  const tool = (name, description, parameters, act) => ({
    name,
    description,
    parameters,
    output: text,
    async execute(args, exec) {
      const brain = getBrain()
      if (!brain) return '感觉不到自己的身体，暂时什么也做不了。'
      try {
        return await act(brain, args, exec?.signal)
      } catch (error) {
        // 游戏里的失败是小人会遇到的正常情况，告诉他原因就好。
        if (error instanceof BridgeError) return `没有成功：${error.message}`
        throw error
      }
    },
  })

  return [
    tool('look_around', '重新看看自己的状态、周围环境和现在可以做的事。', {},
      (brain, _args, signal) => brain.look(signal)),

    tool('choose_task', '决定去做一件事。只能选“可以做的事”里列出的编号。选了要先问过的，就是去问照看殖民地的人，同意后身体才会去造。', {
      id: { type: 'number', required: true, description: '要做的事的编号' },
    }, async (brain, { id }, signal) => {
      if (!Number.isInteger(id)) return '没有成功：编号必须是整数。'
      const { chosen, asked } = await brain.bridge.choose(id, signal, brain.canSwitch)
      if (asked) return `你去问能不能${asked}了，现在等对方答复，还没有开始造。先做别的吧。`
      return `你决定去做：${chosen}`
    }),

    tool('rest', '放下手里的活歇一会儿。只说要休息不会停下来，要用这个。歇着时也会吃饭、睡觉和躲避危险；想提前干活，就用 choose_task 选一件，或把时间填 0。', {
      seconds: { type: 'number', description: '歇多少秒，30 到 600，一天是 600 秒；0 表示不歇了。默认 120' },
    }, async (brain, args, signal) => {
      const { seconds } = await brain.bridge.rest(Math.round(args.seconds ?? 120), signal)
      return seconds ? `你放下手里的事，打算歇 ${seconds} 秒。` : '你不歇了，准备接着干活。'
    }),

    tool('say', '说一句话，会显示在你头顶。', {
      text: { type: 'string', required: true, description: '要说的话，不超过 40 个字' },
      help: { type: 'boolean', description: '被困时求救才填 true，这句话会显示在给照看殖民地的人的通知里。平时说话不用填' },
    }, async (brain, args, signal) => `你说：“${(await brain.bridge.say(args.text, signal, args.help === true)).said}”`),

    tool('remember', '记住一件以后还想记得的事。', {
      text: { type: 'string', required: true, description: '用自己的话写，一两句' },
      importance: { type: 'number', description: '重要程度，1 是小事，5 是永远不想忘。默认 3' },
    }, async (brain, args, signal) => {
      const content = args.text.trim().slice(0, 300)
      if (!content) return '没有成功：没有写要记住什么。'
      const importance = Math.min(5, Math.max(1, Math.round(args.importance ?? 3)))
      const state = await brain.bridge.state(signal)
      brain.memoryOf(state.key).remember(content, importance, state.time.cycle)
      return '记住了。'
    }),

    tool('set_goal', '定下或改变自己最近的目标。留空表示放下目标。', {
      goal: { type: 'string', required: true, description: '一句话说明想达成什么' },
    }, async (brain, args, signal) => {
      const state = await brain.bridge.state(signal)
      brain.memoryOf(state.key).setGoal(args.goal.trim().slice(0, 200))
      return args.goal.trim() ? '目标定好了。' : '你放下了之前的目标。'
    }),

    tool('create_character', '交出写好的复制人。只需要调用一次。', {
      name: { type: 'string', required: true, description: '名字，2 到 6 个字' },
      about: { type: 'string', required: true, description: '一句话简介，不超过 40 个字，会显示给玩家' },
      persona: { type: 'string', required: true, description: '性格、说话方式、喜好和小毛病，100 到 200 个字' },
    }, async (brain, { name, about, persona }, signal) =>
      `${await brain.prepareCharacter({ name, about, persona }, signal)} 准备好了。`),
  ]
}
