<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'
import Plot from './Plot.vue'
const props = defineProps(['request','devices','end','ranking'])
const localMinute = ms => new Date(ms + 8*3600000).toISOString().slice(0,16)
const endMs = Math.floor((props.end || Date.now()) / 60000)*60000+60000
const start = ref(localMinute(endMs-420000)), end = ref(localMinute(endMs))
const device = defineModel('device')
const emit = defineEmits(['history'])
let sequence = 0
function clearResult(unmount = false) {
  sequence++
  rows.value = null
  // null 表示默认的最近记录。区间变动或请求失败时，不能把最近记录当作查询结果导出。
  if (!props.ranking) emit('history', unmount ? null : [])
}
onBeforeUnmount(() => clearResult(true))
const rows = ref(null), pending = ref(false), error = ref('')
watch([start,end,device],()=>{ clearResult();error.value='' })
async function query(){
  const a = Date.parse(start.value+'+08:00'), b = Date.parse(end.value+'+08:00')
  clearResult()
  const id = sequence
  error.value=''
  if (!(a<b)) { error.value='结束时间须晚于开始时间'; return }
  pending.value=true
  try {
    const params = new URLSearchParams({start_ms:a,end_ms:b})
    if (!props.ranking) params.set('device_id',device.value)
    const result=await props.request((props.ranking?'/statistics/alarms?':'/monitoring/history?')+params)
    if (id !== sequence) return
    rows.value = result
    if (!props.ranking) emit('history', result)
  } catch(e) {if (id === sequence) error.value=e.message}
  finally {pending.value=false}
}
</script>
<template>
  <article class="panel interval">
    <h2>{{ranking?'报警排行 · 全部授权实验室':'历史曲线 · 当前实验室'}}</h2>
    <form @submit.prevent="query">
      <label v-if="!ranking">设备<select aria-label="历史测点" v-model="device" required :disabled="pending"><option v-for="d in devices" :key="d.id" :value="d.id">{{d.id}} · {{d.name}}</option></select></label>
      <label>开始（北京时间）<input type="datetime-local" required v-model="start" :disabled="pending"/></label>
      <label>结束（不含）<input type="datetime-local" required v-model="end" :disabled="pending"/></label>
      <button class="btn primary" :disabled="pending">{{pending?'查询中…':'查询区间'}}</button>
    </form>
    <p v-if="error" role="alert">{{error}}</p>
    <template v-if="rows">
      <p v-if="!rows.length">该区间暂无数据</p>
      <div v-else-if="ranking" class="ranks">
        <div v-for="r in rows" :key="r.device_id">
          <span>{{r.lab_code}} · {{r.device_id}}</span>
          <meter :max="Math.max(1,rows[0].alarm_count)" :value="r.alarm_count"></meter>
          <strong>{{r.alarm_count}} 次</strong>
        </div>
      </div>
      <template v-else>
        <p>{{device}} · {{rows.length}} 组温湿度读数 · 参考线为当前上限</p>
        <Plot :points="rows" :limit="devices.find(d=>d.id===device)?.limit" :temp="true" :hum="true"/>
      </template>
    </template>
  </article>
</template>
<style scoped>
.interval{padding:20px;margin-bottom:18px}
.interval form,.ranks>div{display:flex;align-items:end;gap:14px;flex-wrap:wrap;margin-top:14px}
.interval label{display:grid;gap:6px;font-size:13px;color:#475569;max-width:100%}
.interval input,.interval select{min-width:0;border:1px solid #cedae2;border-radius:8px;background:white;padding:8px;color:#183450;height:40px}
.ranks{max-height:240px;overflow:auto;font-size:14px}
.ranks>div{align-items:center}
.ranks span{min-width:115px}
.ranks meter{flex:1;height:18px}
.interval p{margin-top:16px;font-size:14px}
.interval [role=alert]{color:#ac3434}
.interval .plot{height:300px}
</style>
