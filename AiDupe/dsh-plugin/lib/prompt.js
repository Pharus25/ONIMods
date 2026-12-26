const list = items => items.map(item => `- ${item}`).join('\n')

/**
 * 小人不知道具体数值，只有感觉。每一档是 [从多少起, 感觉]，从高到低排；null 是没什么感觉，不用提。
 * 饱腹 82.5、25，压力 60，健康 85、66、33，尿意 40 是游戏自己的界线；
 * 饱腹 25、压力 60、呼吸 45 也和模组 VitalsWatcher 的提醒一致，要改就一起改。
 */
const FEELINGS = {
  calories: [[95, '吃得很饱'], [82.5, null], [50, '有点饿'], [25, '很饿'], [-Infinity, '饿得发慌']],
  stress: [[80, '快崩溃了'], [60, '压力很大'], [40, '有点烦躁'], [20, null], [-Infinity, '心情很放松']],
  stamina: [[70, null], [40, '有点累'], [15, '很困'], [-Infinity, '困得睁不开眼']],
  breath: [[75, null], [45, '有点憋气'], [-Infinity, '喘不过气']],
  health: [[100, null], [85, '有点小擦伤'], [66, '身上有些疼'], [33, '伤得不轻'], [-Infinity, '伤得很重']],
  bladder: [[80, '快憋不住了'], [40, '有点想上厕所'], [-Infinity, null]],
}
const WARMTH = [[72, '烫得危险'], [33, '很热'], [10, '不冷不热'], [-Infinity, '很冷']]
const ABSOLUTE_ZERO = -273 // 真空没有温度，游戏给的是绝对零度

const feel = (levels, value) => levels.find(([from]) => value >= from)[1]

function describeBody(self) {
  const felt = Object.entries(FEELINGS)
    .filter(([key]) => self[key] != null)
    .map(([key, levels]) => feel(levels, self[key]))
    .filter(Boolean)
  return felt.length ? felt.join('，') : '没什么不舒服'
}

/** 把模组给的“右3格上2格”换成大概的方向和远近；“就在身边”这类原样返回。 */
export function describeWhere(where) {
  const [, side, across = 0, level, along = 0] = /^(?:([左右])(\d+)格)?(?:([上下])(\d+)格)?$/.exec(where) ?? []
  const x = Number(across), y = Number(along), far = Math.max(x, y)
  if (!far) return where
  // 偏得不多的方向不提，例如右 9 格上 1 格就是右边。
  const direction = `${x * 3 >= y ? side ?? '' : ''}${y * 3 >= x ? level ?? '' : ''}`
  return `${direction}${direction.length > 1 ? '方' : '边'}${far <= 5 ? '不远处' : far <= 15 ? '，有点远' : '，很远'}`
}

const MOVED_CELLS = 3 // 走出这么多格，看到的东西和冷热就可能不一样了

/** 他是不是已经不在原来的地方。不知道原来在哪时算没有。 */
export function hasMoved(from, to) {
  if (!from || !to) return false
  return from.world !== to.world || Math.max(Math.abs(from.x - to.x), Math.abs(from.y - to.y)) >= MOVED_CELLS
}

/**
 * 把模组给的状态写成小人能直接感受到的处境。
 * 他只看得到身边一小片，走动后看到的自然不同。moved 用来告诉他这一点，免得他以为是殖民地变了。
 */
export function describeState(state, { canSwitch = false, moved = false } = {}) {
  const { self, time, place } = state
  const lines = [
    `【现在】第 ${time.cycle} 天，${time.night ? '夜里' : '白天'}${time.schedule ? `，日程是“${time.schedule}”` : ''}`,
    `【身体】${describeBody(self)}`,
    `【手上的事】${state.doing ?? '没有'}${state.intent ? `；你打算做：${state.intent}` : ''}`,
  ]
  if (state.stranded) lines.push(`【被困】回家的路断了，你走不回去，在${state.stranded}。路要靠照看殖民地的人打通，可以用 say（help 填 true）告诉对方你在哪、现在怎么样`)
  if (state.asking) lines.push(`【在等答复】你问过照看殖民地的人能不能${state.asking}，对方还没回答，现在还不能造`)
  if (moved) lines.push('【走动】你已经不在之前的地方了。看到的人和东西、冷热和空气跟之前不一样，是因为你换了地方')
  if (place) {
    const warmth = place.temperatureC > ABSOLUTE_ZERO ? `，${feel(WARMTH, place.temperatureC)}` : ''
    lines.push(`【所在】周围是${place.element}（${place.breathable ? '可以呼吸' : '不能呼吸'}）${warmth}`)
  }
  if (state.people.length) {
    lines.push(`【身边的人】\n${list(state.people.map(p => `${p.name}，${describeWhere(p.where)}${p.doing ? `，正在${p.doing}` : ''}`))}`)
  }
  if (state.buildings.length) lines.push(`【眼前看得见的东西】（只是附近的，别处还有）${state.buildings.join('、')}${state.moreBuildings ? '等等' : ''}`)
  lines.push(state.options.length
    ? `【可以做的事】${canSwitch && state.doing ? '选了会马上放下手上的事，没叫你换就不用换' : ''}\n${list(state.options.map(o => `编号 ${o.id}：${o.what}${o.own ? `（你自己的想法${o.ask ? '，要先问过才能造' : ''}）` : ''}${o.where ? `，${describeWhere(o.where)}` : ''}`))}`
    : '【可以做的事】暂时没有')
  return lines.join('\n')
}

/** 请模型写出下一个 AI 小人。 */
export function characterPrompt(names) {
  return [
    '写一个即将从打印舱里走出来的复制人。',
    '他到了殖民地会由照看的人另外起名，你写的名字只用来和来过的人区分，所以简介和性格里都不要提到名字。',
    names.length ? `这些人已经来过，名字和性格都不要和他们相似：${names.join('、')}。` : '',
  ].filter(Boolean).join('\n')
}

const MAX_PLACES = 12

/** 他去过的地方，最近看到的在前。写的是那天看到的样子，别处变了他不知道。 */
function describePlaces(places, today) {
  if (!places?.length) return ''
  const lines = places.slice(0, MAX_PLACES).map(p => `${p.day === today ? '今天' : `第 ${p.day} 天`}，${p.where}：${p.what}`)
  return `【你去过的地方】（是最后一次看到时的样子，现在可能变了，再去看到才知道）\n${list(lines)}`
}

/**
 * 每次唤醒时发给模型的完整内容。introduce 表示这是新会话的第一次，要说明他是谁、记得什么。
 * 记忆只在这时发：会话里新记的事已经留在对话中，每次都发只会让会话越来越长。
 * 去过的地方会变，所以玩家跟他说话（heardPlayer）时也发最新的，他才答得上来。
 */
export function wakePrompt({ state, events, memory, introduce, canSwitch, moved, heardPlayer }) {
  const { self } = state
  const parts = []
  if (introduce) {
    parts.push([
      `【你是谁】你叫${self.name}。${self.about ?? ''}`,
      self.traits.length ? `你的特质：\n${list(self.traits)}` : '',
      self.persona ? `你的性格：${self.persona}` : '',
      memory.persona,
    ].filter(Boolean).join('\n'))
    const memories = memory.recall()
    if (memories.length) parts.push(`【你记得】\n${list(memories.map(m => `第 ${m.cycle} 天：${m.text}`))}`)
  } else {
    parts.push(`【你是谁】${self.name}`)
  }
  const places = introduce || heardPlayer ? describePlaces(state.places, state.time.cycle) : ''
  if (places) parts.push(places)
  if (memory.goal) parts.push(`【你的目标】${memory.goal}`)
  parts.push(`【刚刚】\n${list(events.map(e => e.text))}`)
  parts.push(describeState(state, { canSwitch, moved }))
  return parts.join('\n\n')
}
