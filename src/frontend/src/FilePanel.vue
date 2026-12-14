<script setup>
import { ref } from 'vue'
import { Download, Upload } from 'lucide-vue-next'
import Worker from './file-db.js?worker'
import { initial } from './data'

const props = defineProps(['state'])
const emit = defineEmits(['replace'])
const busy = ref(false),
  pending = ref(null),
  err = ref('')
async function convert(payload) {
  const worker = new Worker()
  try {
    return await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(Error('处理超时，请检查数据库大小')), 15000)
      worker.onmessage = ({ data }) => {
        clearTimeout(timer)
        data.error ? reject(Error(data.error)) : resolve(data.result)
      }
      worker.onerror = () => {
        clearTimeout(timer)
        reject(Error('数据库工具加载失败，请刷新重试'))
      }
      worker.postMessage(payload)
    })
  } finally {
    worker.terminate()
  }
}
async function download(template) {
  busy.value = true
  err.value = ''
  try {
    const bytes = await convert({
      state: template ? initial() : JSON.parse(JSON.stringify(props.state)),
    })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }))
    a.download = template ? 'lems-template.sqlite3' : 'lems-snapshot.sqlite3'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1500)
  } catch (e) {
    err.value = e.message
  } finally {
    busy.value = false
  }
}
async function selectFile(event) {
  const file = event.target.files[0]
  if (!file) return
  busy.value = true
  err.value = ''
  pending.value = null
  try {
    if (file.size > 8 * 1024 * 1024) throw Error('文件不能超过 8 MB')
    const bytes = new Uint8Array(await file.arrayBuffer())
    if (new TextDecoder().decode(bytes.slice(0, 15)) !== 'SQLite format 3')
      throw Error('请选用 SQLite 模板数据库')
    pending.value = await convert({ bytes })
  } catch (e) {
    err.value = '无法读取数据库 · ' + e.message
  } finally {
    busy.value = false
    event.target.value = ''
  }
}
</script>
<template>
  <p>使用 LEMS 格式的 SQLite 文件，数据仅在本机浏览器处理。导入会替换当前演示数据，建议先导出备份。</p>
  <div class="actions">
    <button class="btn" @click="download(true)" :disabled="busy"><Download />下载模板</button>
    <button class="btn" @click="download(false)" :disabled="busy"><Download />导出当前数据</button>
  </div>
  <label
    >选择 SQLite 文件（最大 8 MB）<input
      type="file"
      accept=".sqlite,.sqlite3,.db"
      :disabled="busy"
      @change="selectFile"
  /></label>
  <p v-if="busy">正在处理…</p>
  <div class="error" v-if="err">{{ err }}</div>
  <template v-if="pending">
    <p>
      读取到 {{ pending.labs.length }} 间实验室、{{ pending.devices.length }} 台设备、{{
        pending.points.length
      }}
      个采样点和 {{ pending.events.length }} 条事件。
    </p>
    <button class="btn primary" @click="emit('replace', pending)">确认替换本地演示数据</button>
  </template>
</template>
<style scoped>
input[type='file'] {
  padding: 8px;
  font-size: 13px;
}
.actions {
  flex-wrap: wrap;
  justify-content: flex-start;
}
</style>
