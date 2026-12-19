<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import {
  LayoutDashboard,
  Cpu,
  BellRing,
  Database,
  ChevronDown,
  RefreshCw,
  Plus,
  Thermometer,
  Droplets,
  ChevronRight,
  X,
  MapPin,
  ArrowRight,
  Download,
  Building2,
  Search,
  FlaskConical,
  Settings2,
  SquarePen,
  Trash2,
  Cable,
  RotateCcw,
  AlertCircle,
  SlidersHorizontal,
} from 'lucide-vue-next'
import { readDemo, initial, saveDemo, demoChange, latest, fmt, status, eventNo } from './data'
import FilePanel from './FilePanel.vue'
import Plot from './Plot.vue'
import WindowQuery from './WindowQuery.vue'
import Room from './Room.vue'
const pages = [
  ['监测总览', LayoutDashboard],
  ['设备管理', Cpu],
  ['报警事件', BellRing],
  ['采样记录', Database],
]
const state = ref(readDemo()),
  page = ref(0),
  labId = ref('A101'),
  sensor = ref('D001'),
  period = ref(30)
const temp = ref(true),
  hum = ref(true),
  modal = ref(''),
  menu = ref(false),
  form = ref({}),
  msg = ref(''),
  error = ref(''),
  busy = ref(false),
  query = ref(''),
  filter = ref('全部'),
  cursor = ref(0),
  selected = ref(),
  note = ref('')
const username = ref(''), password = ref(''), useToken = ref(false), personal = ref(false)
const server = ref(''),
  secret = ref(''),
  role = ref('管理员'),
  conn = ref(''),
  token = ref('')
const canWrite = computed(() => role.value === '管理员')
const visibleLabs = computed(() =>
  !server.value && !canWrite.value ? state.value.labs.slice(0, 1) : state.value.labs,
)
const lab = computed(() => state.value.labs.find((l) => l.id === labId.value))
const devices = computed(() => state.value.devices.filter((d) => d.lab === labId.value))
const device = computed(() => devices.value.find((d) => d.id === sensor.value))
const points = computed(() =>
  state.value.points.filter((p) => p.device === sensor.value).sort((a, b) => a.t - b.t),
)
const current = computed(() => points.value.at(-1))
const time = computed(() => latest(state.value))
const chartPoints = computed(() =>
  points.value.filter((p) => p.t >= current.value.t - period.value * 60000),
)
const events = computed(() =>
  state.value.events
    .filter((e) => devices.value.some((d) => d.id === e.device))
    .sort((a, b) => b.t - a.t || b.id - a.id),
)
const pending = computed(() => events.value.filter((e) => !e.confirmed).length)
const item = computed(() => events.value.find((e) => e.id === selected.value))
const trace = computed(() =>
  state.value.points
    .filter((p) => p.device === item.value?.device && Math.abs(p.t - item.value?.t) <= 600000)
    .sort((a, b) => a.t - b.t),
)
const last = (d) => state.value.points.findLast((p) => p.device === d?.id)
const online = (d) =>
  !!d?.enabled && !!last(d) && (server.value ? Date.now() : time.value) - last(d).t <= 120000
const nOnline = computed(() => devices.value.filter(online).length)
const historyRows = ref(null)
watch(historyRows, () => (cursor.value = 0))
const filtered = computed(() => {
  let list =
    page.value === 1 ? devices.value : page.value === 2 ? events.value : (historyRows.value ?? points.value).slice().reverse()
  return list.filter((i) => {
    const hay =
      page.value === 1 ? i.id + i.name : page.value === 2 ? eventNo(i) + i.device : fmt(i.t, true)
    return (
      hay.toLowerCase().includes(query.value.trim().toLowerCase()) &&
      (page.value !== 2 ||
        filter.value === '全部' ||
        status(i) === filter.value ||
        (filter.value === '未关闭' && !i.closed))
    )
  })
})
const rows = computed(() =>
  page.value === 0 ? events.value.slice(0, 4) : filtered.value.slice(cursor.value, cursor.value + 10),
)
function chooseLab() {
  sensor.value = devices.value[0]?.id || ''
  query.value = ''
  filter.value = '全部'
  cursor.value = 0
}
function navigate(i, f = '全部') {
  page.value = i
  filter.value = f
  query.value = ''
  cursor.value = 0
  menu.value = false
  window.scrollTo(0, 0)
}
watch([query, filter, sensor], () => (cursor.value = 0))
let timer
function toast(message) {
  msg.value = message
  clearTimeout(timer)
  timer = setTimeout(() => (msg.value = ''), 3300)
}
function open(name, obj) {
  menu.value = false
  error.value = ''
  modal.value = name
  if (name === '事件详情') {
    selected.value = obj.id
    note.value = ''
  }
  if (name === '添加设备') form.value = { lab: labId.value, id: '', name: '', enabled: true, limit: 30 }
  if (name === '编辑设备' || name === '删除设备') form.value = { ...obj }
  if (name === '模拟采样') {
    const id = device.value?.enabled ? sensor.value : devices.value.find((d) => d.enabled)?.id
    form.value = { device: id, temp: 26, hum: 65 }
  }
  if (name === '数据源设置') {
    conn.value = server.value || import.meta.env.VITE_API_URL || (location.port === '5174' ? 'http://127.0.0.1:8001' : 'http://127.0.0.1:8000')
    token.value = password.value = ''
  }
}
function close() {
  if (!busy.value) {
    password.value = token.value = ''
    modal.value = ''
    error.value = ''
  }
}
function escape(e) {
  if (e.key === 'Escape') {
    close()
    menu.value = false
  }
}
let poll
onMounted(() => {
  load(state.value)
  window.addEventListener('keydown', escape)
  const api = import.meta.env.VITE_API_URL
  if (api) {
    open('数据源设置')
    conn.value = api
  }
  poll = setInterval(() => {
    if (server.value && !busy.value && !modal.value) refresh(false)
  }, 30000)
})
onUnmounted(() => {
  clearInterval(poll)
  window.removeEventListener('keydown', escape)
})
async function request(path, method = 'GET', body, url = server.value, key = secret.value) {
  let res
  try {
    res = await fetch(url + '/api' + path, {
      method,
      headers: {
        ...(key ? { Authorization: 'Bearer ' + key } : {}),
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(10000),
      redirect: 'error',
    })
  } catch {
    throw Error('无法连接后端，请检查服务地址、网络及跨域设置')
  }
  if (res.status === 401 && server.value && key === secret.value && url === server.value && path !== '/auth/logout') {
    disconnect(false)
    throw Error('会话已失效，请重新登录')
  }
  const r = await res.json()
  if (!res.ok) throw Error(typeof r.detail === 'string' ? r.detail : '请求失败，请检查输入或服务配置')
  return r
}
function load(data) {
  if (server.value && Array.isArray(data.labs) && !data.labs.length) {
    disconnect()
    throw Error('已无实验室授权，已退出并返回演示模式')
  }
  if (!data.labs?.length || !data.devices || !data.events || !data.points)
    throw Error('没有可访问的实验室或响应格式不匹配')
  state.value = data
  if (!lab.value) labId.value = data.labs[0].id
  if (!device.value) chooseLab()
  if (cursor.value >= filtered.value.length) cursor.value = 0
}
async function run(fn) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await fn()
  } catch (e) {
    if (modal.value) error.value = e.message
    else toast(e.message)
  } finally {
    busy.value = false
  }
}
function connect() {
  run(async () => {
    const u = new URL(conn.value.trim())
    if (
      (u.protocol !== 'https:' && !['localhost', '127.0.0.1'].includes(u.hostname)) ||
      u.username ||
      u.password ||
      u.search ||
      u.hash
    )
      throw Error('请使用 HTTPS 地址或本机开发地址')
    const url = u.href.replace(/\/$/, '')
    const login = !useToken.value
    let key = login ? '' : token.value
    try {
      if (login) {
        const session = await request('/auth/login','POST',{username:username.value.trim(),password:password.value},url,'')
        key = session.token
      }
      load(await request('/state','GET',undefined,url,key))
    } catch (e) {
      if (login && key) await request('/auth/logout','POST',undefined,url,key).catch(()=>{})
      throw e
    } finally {
      password.value = token.value = ''
    }
    personal.value = login
    server.value = url
    secret.value = key
    role.value = state.value.role
    modal.value = ''
    navigate(0)
    toast('已连接 ' + (state.value.storageMode || '共享后端'))
  })
}
function showSensor(id) {
  sensor.value = id
  navigate(0)
}
function switchRole() {
  role.value = canWrite.value ? '教师' : '管理员'
  labId.value = visibleLabs.value[0].id
  chooseLab()
  navigate(0)
}
function disconnect(revoke = true) {
  if (revoke && personal.value) request('/auth/logout','POST').catch(()=>toast('本地已退出，服务端会话撤销未确认'))
  personal.value = false
  username.value = password.value = ''
  menu.value = false
  server.value = ''
  secret.value = ''
  token.value = ''
  role.value = '管理员'
  load(readDemo())
  navigate(0)
  modal.value = ''
}
function refresh(show = true) {
  run(async () => {
    const source=server.value
    const data=source?await request('/state'):readDemo()
    if(source!==server.value)return
    if (source) role.value=data.role
    load(data)
    if (show) toast('数据已刷新')
  })
}
function update(path, method, body, message) {
  if (!canWrite.value) return
  run(async () => {
    if (server.value) {
      await request(path, method, body)
      try {
        load(await request('/state'))
      } catch {
        modal.value = ''
        throw Error('已写入，请刷新获取最新数据')
      }
    } else {
      const s = demoChange(readDemo(), path, method, body)
      saveDemo(s)
      load(s)
    }
    if (path === '/samples' || (path === '/devices' && method === 'POST'))
      sensor.value = body.device || body.id
    modal.value = ''
    toast(message)
  })
}
const progress = ref(''), stopSeries = ref(false)
function startSeries() {
  const d = devices.value.find(x => x.id === form.value.device && x.enabled)
  if (!server.value || !d || !canWrite.value || busy.value) return
  const values = [-4,-1,2,3,0,-3]
  if (d.limit < -46 || d.limit > 117) {
    error.value = '上限超出演练范围，请使用单次采样'
    return
  }
  run(async () => {
    stopSeries.value = false
    try {
      for (const [i,delta] of values.entries()) {
        if (stopSeries.value) break
        const temp = Number((d.limit+delta).toFixed(1))
        progress.value = d.id+' · '+(i+1)+'/6 · '+temp+' °C'
        await request('/samples','POST',{device:d.id,t:Date.now(),temp,hum:63+i})
        if (i < values.length-1 && !stopSeries.value)
          await new Promise(resolve=>setTimeout(resolve,4000))
      }
      load(await request('/state'))
      sensor.value = d.id
      modal.value = ''
      toast(stopSeries.value?'已停止，已提交的读数保留':'演练完成，请查看报警事件')
    } finally {
      progress.value = ''
    }
  })
}
function submit() {
  const b = { ...form.value }
  if (modal.value === '模拟采样')
    return update(
      '/samples',
      'POST',
      { ...b, t: server.value ? Date.now() : (time.value || Date.now()) + 60000 },
      '已写入一条采样',
    )
  if (modal.value === '删除设备') return update('/devices/' + b.id, 'DELETE', null, '已删除设备')
  b.name = b.name.trim()
  if (!b.name) {
    error.value = '请输入设备名称'
    return
  }
  const edit = modal.value === '编辑设备'
  update('/devices' + (edit ? '/' + b.id : ''), edit ? 'PATCH' : 'POST', b, '设备信息已保存')
}
function toggle(which) {
  if (which === 'temp') {
    if (!hum.value) hum.value = true
    temp.value = !temp.value
  } else {
    if (!temp.value) temp.value = true
    hum.value = !hum.value
  }
}
function importData(data) {
  try {
    saveDemo(data)
    load(data)
    labId.value = data.labs[0].id
    chooseLab()
    navigate(0)
    close()
    toast('已导入本地数据库')
  } catch {
    error.value = '浏览器存储空间不足，请减小文件后重试'
  }
}
function reset() {
  saveDemo(initial())
  load(readDemo())
  labId.value = 'A101'
  chooseLab()
  navigate(0)
  close()
  toast('示例已还原至 10:06')
}
function download() {
  const csv = [
    'device_id,time_ms,temperature,humidity',
    ...filtered.value.map((p) => [p.device, p.t, p.temp, p.hum].join(',')),
  ].join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
  a.download = sensor.value + '.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 500)
}
const one = (n) => (n == null ? '—' : Number(n).toFixed(1))
const warning = computed(() => current.value?.temp > device.value?.limit)
const nowLabel = computed(() => fmt(time.value, true))
function spark(i) {
  const a = chartPoints.value.map((p) => (i ? p.hum : p.temp))
  const min = Math.min(...a),
    span = Math.max(...a) - min || 1
  return a
    .map((v, j) => (j ? 'L' : 'M') + (104 * j) / (a.length - 1) + ' ' + (39 - (31 * (v - min)) / span))
    .join(' ')
}
</script>

<template>
  <div @click="menu = false">
    <header>
      <div class="wrap top">
        <button class="logo" @click="navigate(0)"><img src="/logo.svg" alt="" />LEMS</button>
        <nav>
          <button
            v-for="([name, icon], i) in pages"
            :key="name"
            :class="{ on: page === i }"
            @click="navigate(i)"
          >
            <component :is="icon" />{{ name }}<b v-if="i === 2 && pending">{{ pending }}</b>
          </button>
        </nav>
        <div class="account">
          <button class="mode" @click="open('数据源设置')">
            <i></i>{{ server ? (state.curveError ? '时序读取异常' : '已连接') : '演示模式' }}
          </button>
          <button class="user" @click.stop="menu = !menu">
            <span>{{ role[0] }}</span
            >{{ role }}<ChevronDown />
          </button>
          <div v-if="menu" class="menu panel">
            <button v-if="!server && canWrite" @click="open('数据库文件')">
              <Database />数据库文件
            </button>
            <button @click="open('数据源设置')"><Cable />数据源设置</button>
            <button
              v-if="!server"
              @click="switchRole"
            >
              <Settings2 />切换为{{ canWrite ? '只读教师' : '管理员' }}
            </button>
            <button v-if="!server" @click="open('重置演示')"><RotateCcw />重置演示</button>
            <button v-else @click="disconnect()" :disabled="busy"><FlaskConical />退出并返回演示模式</button>
          </div>
        </div>
      </div>
    </header>

    <main class="wrap">
      <section class="pagehead">
        <div>
          <h1>{{ pages[page][0] }}</h1>
          <p>
            校园实验室环境监测系统 <span>·</span> {{ server ? (state.storageMode || '服务端') + ' · 最近采样' : '模拟时间' }} {{ nowLabel }}
          </p>
        </div>
        <div class="actions">
          <label class="select roomsel"
            ><Building2 /><select v-model="labId" @change="chooseLab" aria-label="实验室">
              <option v-for="l in visibleLabs" :value="l.id">{{ l.id }} · {{ l.name }}</option></select
            ><ChevronDown
          /></label>
          <button class="btn icon" title="刷新" aria-label="刷新" @click="refresh()" :disabled="busy">
            <RefreshCw :class="{ spin: busy }" />
          </button>
          <button v-if="canWrite && page === 1" class="btn primary" @click="open('添加设备')">
            <Plus />添加设备
          </button>
          <button
            v-else-if="canWrite && page !== 2"
            class="btn primary"
            @click="open('模拟采样')"
            :disabled="!devices.some((d) => d.enabled)"
          >
            <Plus />模拟采样
          </button>
        </div>
      </section>
      <div v-if="state.curveError" class="error"><AlertCircle/>时序服务暂不可用，当前环境状态未知。仍可查看报警与处置记录。</div>
      <template v-if="page === 0">
        <section class="stats">
          <article
            class="panel kpi"
            v-for="(card, i) in [
              [
                online(device) ? '当前温度' : '最近温度',
                one(current?.temp),
                '°C',
                Thermometer,
                'blue',
                !online(device) ? '暂无实时值' : warning ? '超限' : '正常',
              ],
              [
                '相对湿度',
                one(current?.hum),
                '%',
                Droplets,
                'green',
                online(device) ? sensor : '暂无实时值',
              ],
              [
                '在线设备',
                nOnline,
                '/ ' + devices.length,
                Cpu,
                'violet',
                nOnline === devices.length && nOnline ? '全部在线' : '查看设备',
              ],
              ['待确认报警', pending, '条', BellRing, 'orange', pending ? '待跟进' : '已清空'],
            ]"
            :key="card[0]"
          >
            <div>
              <div class="klabel">
                <span :class="'symbol ' + card[4]"><component :is="card[3]" /></span>{{ card[0] }}
              </div>
              <div class="value">
                {{ card[1] }}<small>{{ card[2] }}</small>
              </div>
              <div class="stale" v-if="i < 2 && !online(device)">当前状态未知</div>
            </div>
            <svg
              v-if="i < 2 && chartPoints.length > 1"
              class="spark"
              :class="card[4]"
              viewBox="0 0 104 46"
              preserveAspectRatio="none"
            >
              <defs>
                <linearGradient :id="'a' + i" x1="0" y1="0" x2="0" y2="1">
                  <stop stop-color="currentColor" stop-opacity=".22" />
                  <stop offset="1" stop-color="currentColor" stop-opacity=".01" />
                </linearGradient>
              </defs>
              <path :d="spark(i) + ' L104 46 L0 46Z'" :fill="'url(#a' + i + ')'" />
              <path
                :d="spark(i)"
                fill="none"
                stroke="currentColor"
                stroke-linejoin="round"
                stroke-width="2"
              />
            </svg>
            <button
              v-if="i >= 2"
              class="jump"
              :class="i === 3 && pending ? 'orange' : 'muted'"
              @click="navigate(i === 2 ? 1 : 2, i === 2 ? '全部' : '待确认')"
            >
              {{ card[5] }}<ChevronRight />
            </button>
          </article>
        </section>
        <section class="visuals">
          <article class="panel graph">
            <div class="bar">
              <h2>环境变化趋势</h2>
              <div class="switch">
                <button v-for="v in [15, 30, 60]" :class="{ current: period === v }" @click="period = v">
                  {{ v === 60 ? '1 小时' : v + ' 分钟' }}
                </button>
              </div>
            </div>
            <div class="legend">
              <button :class="{ faded: !temp }" @click="toggle('temp')"><i></i>温度 (°C)</button>
              <button :class="{ faded: !hum }" @click="toggle('hum')"><i></i>湿度 (%)</button>
              <label v-if="device" class="select small"
                ><select v-model="sensor" aria-label="趋势测点">
                  <option v-for="d in devices" :value="d.id">{{ d.id }} · {{ d.name }}</option></select
                ><ChevronDown
              /></label>
            </div>
            <Plot
              v-if="points.length"
              :points="chartPoints"
              :limit="device.limit"
              :temp="temp"
              :hum="hum"
            />
            <div v-else class="empty">暂无采样数据</div>
          </article>
          <article class="panel map">
            <div class="bar">
              <h2>实验室测点</h2>
              <button class="link" @click="navigate(1)">管理设备<ChevronRight /></button>
            </div>
            <Room :devices="devices" :active="sensor" :online="online" @select="sensor = $event" />
            <div class="caption">
              <MapPin />{{ lab?.id }} · {{ lab?.name }}<span><i></i>{{ nOnline }} 在线</span>
            </div>
          </article>
        </section>
      </template>
      <WindowQuery v-model:device="sensor" @history="historyRows = $event" v-if="server && (page===2 || page===3)" :key="JSON.stringify([page,labId,state.devices.map(d=>d.id)])" :ranking="page===2" :devices="devices" :end="time" :request="request" />
      <article class="panel tablepanel">
        <div class="bar tablebar" v-if="!page">
          <h2>最近报警</h2>
          <button class="link" @click="navigate(2)">全部事件<ArrowRight /></button>
        </div>
        <div v-else class="tablebar filters">
          <label class="find"
            ><Search /><input
              v-model="query"
              :placeholder="['', '搜索设备编号或名称', '搜索事件编号或设备', '搜索采样时间'][page]"
          /></label>
          <label class="select" v-if="page === 2"
            ><SlidersHorizontal /><select aria-label="筛选状态" v-model="filter">
              <option v-for="s of ['全部', '未关闭', '待确认', '已接手', '已关闭']">
                {{ s }}
              </option></select
            ><ChevronDown
          /></label>
          <label class="select" v-if="page === 3 && !server"
            ><select aria-label="历史测点" v-model="sensor">
              <option v-for="d in devices" :value="d.id">{{ d.id }} · {{ d.name }}</option></select
            ><ChevronDown
          /></label>
          <span v-if="page === 3 && server">{{sensor}} · {{historyRows === null ? '最近记录' : historyRows.length ? '区间结果' : '无可导出的区间记录'}}</span>
          <button v-if="page === 3 && !server && canWrite" class="btn" @click="open('数据库文件')">
            <Database />数据库文件
          </button>
          <button v-if="page === 3" class="btn" :disabled="!filtered.length" @click="download">
            <Download />导出 CSV
          </button>
        </div>
        <div class="scroll">
          <table v-if="page === 0 || page === 2">
            <thead>
              <tr>
                <th>事件编号</th>
                <th>监测设备</th>
                <th>报警类型</th>
                <th>触发值</th>
                <th>触发时间</th>
                <th>环境状态</th>
                <th>处理进度</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="e in rows" :key="e.id">
                <td>{{ eventNo(e) }}</td>
                <td>{{ e.device }}</td>
                <td>温度超限</td>
                <td class="highlight">{{ one(e.value) }} °C</td>
                <td>{{ fmt(e.t, true) }}</td>
                <td>
                  <span class="flag" :class="{ bad: !e.recovered }"
                    ><i></i>{{ e.recovered ? '已恢复' : '未恢复' }}</span
                  >
                </td>
                <td>
                  <span class="badge" :class="{ done: e.closed, working: e.confirmed && !e.closed }">{{
                    status(e)
                  }}</span>
                </td>
                <td><button class="link" @click="open('事件详情', e)">查看详情</button></td>
              </tr>
            </tbody>
          </table>
          <table v-if="page === 1">
            <thead>
              <tr>
                <th>设备编号</th>
                <th>测点名称</th>
                <th>设备状态</th>
                <th>温度上限</th>
                <th>最近采样</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in rows">
                <td>{{ d.id }}</td>
                <td>{{ d.name }}</td>
                <td>
                  <span class="flag" :class="{ bad: !online(d) }"
                    ><i></i>{{ !d.enabled ? '已停用' : online(d) ? '在线' : '数据缺失' }}</span
                  >
                </td>
                <td>{{ d.limit }} °C</td>
                <td>{{ fmt(last(d)?.t, true) }}</td>
                <td>
                  <div class="actions">
                    <button
                      class="link"
                      @click="showSensor(d.id)"
                    >
                      查看趋势</button
                    ><button v-if="canWrite" class="link" @click="open('编辑设备', d)">
                      <SquarePen />编辑</button
                    ><button v-if="canWrite && !state.curveError && !last(d)" class="danger" @click="open('删除设备', d)">
                      <Trash2 />删除
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
          <table v-if="page === 3">
            <thead>
              <tr>
                <th>测点</th>
                <th>采样时间（北京）</th>
                <th>温度</th>
                <th>相对湿度</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in rows">
                <td>{{ sensor }}</td>
                <td>{{ fmt(p.t, true) }}</td>
                <td>{{ one(p.temp) }} °C</td>
                <td>{{ one(p.hum) }} %</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="!rows.length" class="empty">
          {{ page === 2 || !page ? '暂无匹配的报警事件' : '暂无匹配数据' }}
        </div>
        <div class="pagination" v-if="page">
          共 {{ filtered.length }} 条
          <button class="btn" :disabled="!cursor" @click="cursor -= 10">上一页</button
          >{{ Math.floor(cursor / 10) + 1 }} / {{ Math.max(1, Math.ceil(filtered.length / 10))
          }}<button class="btn" :disabled="cursor + 10 >= filtered.length" @click="cursor += 10">
            下一页
          </button>
        </div>
      </article>
      <footer>
        {{ server ? (state.storageMode || '已连接服务端') + ' · 每 30 秒刷新' : '演示数据仅保存在当前浏览器' }} · 北京时间 (UTC+8)
      </footer>
    </main>

    <div v-if="modal" class="mask" @click.self="close">
      <section
        class="panel dialog"
        :class="{ large: modal === '事件详情' }"
        role="dialog"
        aria-modal="true"
        :aria-label="modal"
      >
        <div class="bar">
          <h2>{{ modal }}</h2>
          <button title="关闭弹窗" @click="close"><X /></button>
        </div>
        <div class="error" v-if="error"><AlertCircle />{{ error }}</div>
        <template v-if="modal === '事件详情' && item">
          <div class="summary">
            <strong>{{ eventNo(item) }} · {{ labId }} / {{ item.device }}</strong
            ><span
              class="badge"
              :class="{ done: item.closed, working: item.confirmed && !item.closed }"
              >{{ status(item) }}</span
            >
          </div>
          <p>温度超限 · 触发值 {{ one(item.value) }} °C，当时上限 {{ item.limit }} °C</p>
          <Plot v-if="trace.length" :points="trace" :limit="item.limit" :temp="true" :hum="false" />
          <p v-else>{{ state.curveError ? '曲线暂时无法读取' : '该时段无采样' }}</p>
          <dl>
            <dt>触发时间</dt>
            <dd>{{ fmt(item.t, true) }}</dd>
            <dt>观测恢复</dt>
            <dd>{{ item.recovered ? fmt(item.recovered, true) : '尚未恢复' }}</dd>
            <dt>接手记录</dt>
            <dd>
              {{ item.confirmed ? item.confirmedBy + ' · ' + fmt(item.confirmed, true) : '尚未确认' }}
            </dd>
            <dt>关闭记录</dt>
            <dd>{{ item.closed ? item.closedBy + ' · ' + fmt(item.closed, true) : '尚未关闭' }}</dd>
            <template v-if="item.closed"
              ><dt>处置备注</dt>
              <dd>{{ item.note }}</dd></template
            >
          </dl>
          <template v-if="canWrite && !item.closed">
            <button
              class="btn primary"
              v-if="!item.confirmed"
              @click="update('/events/' + item.id + '/confirm', 'POST', {}, '已确认接手')"
              :disabled="busy"
            >
              确认接手
            </button>
            <template v-else-if="item.recovered">
              <textarea v-model="note" placeholder="填写处置备注后关闭事件" maxlength="500"></textarea
              ><button
                class="btn primary"
                :disabled="!note.trim() || busy"
                @click="update('/events/' + item.id + '/close', 'POST', { note }, '事件已关闭')"
              >
                关闭事件
              </button></template
            >
            <p v-else>需等新采样显示已恢复后才能关闭。</p>
          </template>
        </template>
        <FilePanel v-else-if="modal === '数据库文件'" :state="state" @replace="importData" />
        <form v-else-if="modal === '数据源设置'" @submit.prevent="connect">
          <p>
            {{
              server
                ? '当前使用后端数据，连接信息仅保存在本页内存。'
                : '当前使用本地示例。仅向可信的 FastAPI 服务登录，演示数据不会上传。'
            }}
          </p>
          <button v-if="!server && canWrite" type="button" class="link" @click="open('数据库文件')">
            <Database />导入或导出 SQLite 文件
          </button>
          <label
            v-if="!server">服务地址<input v-model="conn" type="url" required placeholder="https://api.example.com"
          /></label>
          <template v-if="!server">
            <label>登录方式<select v-model="useToken" :disabled="busy"><option :value="false">个人账号</option><option :value="true">访问令牌</option></select></label>
            <label v-if="useToken">访问令牌<input v-model="token" required type="password" autocomplete="off" /></label>
            <template v-else>
              <label>用户名<input v-model="username" required autocomplete="username" /></label>
              <label>密码<input v-model="password" required type="password" autocomplete="current-password" /></label>
            </template>
          </template>
          <p v-else>{{username || '令牌连接'}} · {{role}}</p>
          <div class="actions">
            <button v-if="server" type="button" class="btn" @click="disconnect()" :disabled="busy">返回演示</button
            ><button v-else class="btn primary" :disabled="busy">{{useToken?'连接服务':'登录'}}</button>
          </div>
        </form>
        <template v-else-if="modal === '重置演示'"
          ><p>将清除本浏览器内的演示修改并回到七点样例的 10:06 时刻。</p>
          <button class="btn primary" @click="reset">还原演示数据</button></template
        >
        <form v-else @submit.prevent="submit">
          <template v-if="modal === '模拟采样'">
            <p>
              {{
                server ? '将以当前时间写入已连接的数据库。' : '将模拟时间前进一分钟，只更新所选测点。'
              }}
              温度严格高于上限才会触发报警。
            </p>
            <label
              >采样测点<select :disabled="busy" v-model="form.device" required>
                <option v-for="d in devices.filter((x) => x.enabled)" :value="d.id">
                  {{ d.id }} · {{ d.name }}（上限 {{ d.limit }} °C）
                </option>
              </select></label
            >
            <label
              >温度 (°C)<input
                required
                type="number"
                min="-50"
                max="120"
                step="0.1"
                v-model.number="form.temp"
            /></label>
            <label
              >相对湿度 (%)<input
                required
                type="number"
                min="0"
                max="100"
                step="0.1"
                v-model.number="form.hum"
            /></label>
          </template>
          <p v-else-if="modal === '删除设备'">确认删除无历史记录的 {{ form.id }} 吗？</p>
          <template v-else
            ><label
              >设备编号<input
                required
                v-model.trim="form.id"
                placeholder="例如 D007"
                pattern="[A-Za-z][A-Za-z0-9_]{0,31}"
                maxlength="32"
                :disabled="modal === '编辑设备'"
            /></label>
            <label>测点名称<input v-model.trim="form.name" required maxlength="32" /></label>
            <label
              >温度上限 (°C)<input
                v-model.number="form.limit"
                required
                type="number"
                min="-50"
                max="120"
                step="0.1"
            /></label>
            <label
              >采集状态<select v-model="form.enabled">
                <option :value="true">启用</option>
                <option :value="false">停用</option>
              </select></label
            >
          </template>
          <div v-if="server && modal==='模拟采样'" style="margin:12px 0;padding:12px;background:#f2f6fc;border-radius:10px">
            <p>连续演练将忽略手填值，按当前上限模拟升温、连续超限和恢复。每约 4 秒写入一组，共 6 组，会产生真实记录。</p>
            <button type="button" v-if="!progress" class="btn" :disabled="busy || !form.device" @click="startSeries">开始连续演练</button>
            <button type="button" v-else class="btn" :disabled="stopSeries" @click="stopSeries=true">{{ progress }} · {{ stopSeries?'停止中':'停止' }}</button>
          </div>
          <div class="actions">
            <button type="button" class="btn" :disabled="busy" @click="close">取消</button
            ><button class="btn primary" :disabled="busy">
              {{ modal === '模拟采样' ? '写入采样' : modal === '删除设备' ? '确认删除' : '保存设备' }}
            </button>
          </div>
        </form>
      </section>
    </div>
    <div class="toast" v-if="msg" role="status">{{ msg }}</div>
  </div>
</template>
