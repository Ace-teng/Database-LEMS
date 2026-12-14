import fixture from '../../../database/sample.json'

const key = 'lems.demo.v1'
export const initial = () => structuredClone(fixture)
export function readDemo() {
  return JSON.parse(localStorage.getItem(key) || 'null') || initial()
}
export function saveDemo(state) {
  localStorage.setItem(key, JSON.stringify(state))
}
export const latest = (s) => s.points.reduce((t, p) => Math.max(t, p.t), 0)
export function processSample(s, p) {
  const d = s.devices.find((d) => d.id === p.device)
  if (!d?.enabled) throw Error('测点未启用')
  const prev = s.points.findLast((v) => v.device === d.id)
  if (prev && prev.t >= p.t) {
    if (prev.t === p.t && prev.temp === p.temp && prev.hum === p.hum) return
    throw Error('请按时间顺序提交新采样')
  }
  const active = s.events.find((e) => e.device === d.id && !e.recovered)
  if (p.temp > d.limit && !active) {
    s.events.push({
      device: p.device,
      t: p.t,
      id: Math.max(0, ...s.events.map((e) => e.id)) + 1,
      value: p.temp,
      limit: d.limit,
      recovered: null,
      confirmed: null,
      closed: null,
      note: '',
    })
  } else if (p.temp <= d.limit && active) active.recovered = p.t
  s.points.push(p)
}
export function demoChange(s, path, method, body) {
  const [, group, id, action] = path.split('/')
  if (group === 'samples') processSample(s, body)
  if (group === 'devices') {
    const d = s.devices.find((x) => x.id === (id || body.id))
    if (method === 'POST') {
      if (d) throw Error('设备编号已存在')
      s.devices.push(body)
    } else if (method === 'DELETE') {
      if (s.points.some((p) => p.device === id) || s.events.some((e) => e.device === id))
        throw Error('有历史数据的设备仅可停用')
      s.devices = s.devices.filter((d) => d.id !== id)
    } else {
      if (
        s.events.some((e) => e.device === id && !e.recovered) &&
        (!body.enabled || body.limit !== d.limit)
      )
        throw Error('超限未恢复，暂不能停用或修改上限')
      Object.assign(d, { name: body.name, enabled: body.enabled, limit: body.limit })
    }
  }
  if (group === 'events') {
    const e = s.events.find((e) => e.id === Number(id))
    if (action === 'confirm' && !e.confirmed) {
      e.confirmed = latest(s)
      e.confirmedBy = '管理员'
    } else if (action === 'close' && e.confirmed && e.recovered && !e.closed && body.note?.trim()) {
      e.closed = latest(s)
      e.closedBy = '管理员'
      e.note = body.note.trim()
    } else throw Error('请核对事件当前状态与处理备注')
  }
  return s
}
export function fmt(t, full = false) {
  if (!t) return '—'
  const iso = new Date(Number(t) + 28800000).toISOString()
  return full ? iso.slice(0, 19).replace('T', ' ') : iso.slice(11, 16)
}
export const eventNo = (e) => 'AL-' + String(e.id).padStart(4, '0')
export const status = (e) => (e.closed ? '已关闭' : e.confirmed ? '已接手' : '待确认')
