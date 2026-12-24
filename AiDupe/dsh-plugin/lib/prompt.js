const list = items => items.map(item => `- ${item}`).join('\n')

/** 把模组给的状态写成小人能直接感受到的处境。 */
export function describeState(state) {
  const { self, time, place } = state
  const body = [
    ['压力', self.stress], ['饱腹', self.calories], ['精力', self.stamina],
    ['呼吸', self.breath], ['健康', self.health], ['尿意', self.bladder],
  ].filter(([, value]) => value != null).map(([label, value]) => `${label} ${value}%`).join('，')

  const lines = [
    `【现在】第 ${time.cycle} 天，${time.night ? '夜里' : '白天'}${time.schedule ? `，日程是“${time.schedule}”` : ''}`,
    `【身体】${body}`,
    `【手上的事】${state.doing ?? '没有'}${state.intent ? `；你打算做：${state.intent}` : ''}`,
  ]
  if (place) lines.push(`【所在】周围是${place.element}（${place.breathable ? '可以呼吸' : '不能呼吸'}），${place.temperatureC}℃`)
  if (state.people.length) {
    lines.push(`【身边的人】\n${list(state.people.map(p => `${p.name}，${p.where}${p.doing ? `，正在${p.doing}` : ''}`))}`)
  }
  if (state.buildings.length) lines.push(`【看得见的东西】${state.buildings.join('、')}`)
  lines.push(state.options.length
    ? `【可以做的事】\n${list(state.options.map(o => `编号 ${o.id}：${o.what}${o.where ? `，${o.where}` : ''}`))}`
    : '【可以做的事】暂时没有')
  return lines.join('\n')
}

/** 请模型写出下一个 AI 小人。 */
export function characterPrompt(names) {
  return [
    '写一个即将从打印舱里走出来的复制人。',
    names.length ? `这些人已经来过，名字和性格都不要和他们相似：${names.join('、')}。` : '',
  ].filter(Boolean).join('\n')
}

/** 每次唤醒时发给模型的完整内容。 */
export function wakePrompt({ state, events, memory, introduce }) {
  const { self } = state
  const parts = []
  if (introduce) {
    parts.push([
      `【你是谁】你叫${self.name}。${self.about ?? ''}`,
      self.traits.length ? `你的特质：\n${list(self.traits)}` : '',
      self.persona ? `你的性格：${self.persona}` : '',
      memory.persona,
    ].filter(Boolean).join('\n'))
  } else {
    parts.push(`【你是谁】${self.name}`)
  }
  const memories = memory.recall()
  if (memories.length) parts.push(`【你记得】\n${list(memories.map(m => `第 ${m.cycle} 天：${m.text}`))}`)
  if (memory.goal) parts.push(`【你的目标】${memory.goal}`)
  parts.push(`【刚刚】\n${list(events.map(e => e.text))}`)
  parts.push(describeState(state))
  return parts.join('\n\n')
}
