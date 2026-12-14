<script setup>
import { computed } from 'vue'
const props = defineProps(['devices', 'active', 'online'])
defineEmits(['select'])
// Isometric projection. Keep object edges aligned on the same grid.
const project = (x, y, h = 0) => [200 + (x - y) * 0.93, 92 + (x + y) * 0.47 - h]
const poly = (...a) => a.map((p) => project(...p).join(',')).join(' ')
const faces = computed(() => {
  let layers = []
  const box = (x, y, z, w, d, h, top, left, right, stroke = '#94b4ed44') => {
    const a = [x, y + d, z],
      b = [x + w, y + d, z],
      c = [x + w, y, z]
    const up = ([x, y, z]) => [x, y, z + h]
    for (const [pts, fill] of [
      [poly(a, b, up(b), up(a)), left],
      [poly(b, c, up(c), up(b)), right],
      [poly(up(a), up(b), up(c), [x, y, z + h]), top],
    ])
      layers.push({ pts, fill, stroke })
  }
  const ice = ['#f7fbff', '#ccdef7', '#b2cbed'],
    blue = ['#92bcff', '#6496ec', '#4079da']
  const dark = ['#5378ae', '#355787', '#284779']
  box(-3, -3, -10, 178, 178, 8, ...blue)
  box(-4, -4, -5, 180, 180, 6, '#f4f9ff', '#dbeaff', '#c1d9fd')
  box(0, 0, 1, 172, 172, 1, '#e2edff', '#c7dbfa', '#c7dbfa')
  for (let i = 1; i < 8; i++) {
    box(i * 21.5, 0, 2, 0.28, 172, 0, '#c9dcf7', '', '', 'none')
    box(0, i * 21.5, 2, 172, 0.28, 0, '#c9dcf7', '', '', 'none')
  }
  box(-4, -4, 1, 5, 180, 66, ...ice)
  box(1, -4, 1, 175, 5, 66, '#f6fbff', '#d6e6ff', '#b5ccf4')
  for (let i = 0; i < 4; i++) {
    box(1, 13 + 38 * i, 19, 2, 31, 39, '#ffffff', '#afcbff', '#8bbafd')
    box(3, 14 + 38 * i, 21, 1, 29, 35, '#accffd', '#bad9ff', 'url(#glass)')
    box(4, 28 + 38 * i, 20, 1, 1, 37, ...ice)
    box(3, 12 + 38 * i, 18, 5, 34, 2, ...ice)
  }
  box(18, 1, 24, 82, 3, 34, ...dark)
  box(20, 4, 26, 78, 1, 30, '#fff', '#f9fcff', '#a4bde6')
  for (let i = 0; i < 3; i++) box(26, 5, 46 - i * 5, 29 - i * 4, 1, 1.6, ...blue)
  for (let i = 0; i < 5; i++) box(68 + i * 5, 5, 31, 3, 1, [5, 10, 8, 16, 21][i], ...blue)
  box(119, 3, 2, 39, 15, 48, ...ice)
  for (let i = 0; i < 2; i++) {
    box(120 + i * 19, 18, 3, 18, 1, 46, ...ice)
    box(134 + i * 5, 19, 22, 1, 1, 6, ...dark)
  }
  const desk = (x, y, w, n) => {
    box(x - 2, y - 1, 2.2, w + 4, 30, 0.2, '#b7cef485', '', '', 'none')
    for (const dx of [0, w - 4]) box(x + dx, y, 2, 4, 21, 17, ...ice)
    box(x, y, 12, w, 2, 7, ...ice)
    box(x - 1, y - 1, 19, w + 2, 24, 3, ...ice)
    for (let i = 0; i < n; i++) {
      let a = x + (w * (i + 0.5)) / n
      box(a - 5, y + 4, 22, 10, 5, 1, ...dark)
      box(a - 1, y + 6, 23, 2, 1, 4, ...dark)
      box(a - 10, y + 5, 26, 20, 2, 13, ...dark)
      box(a - 9, y + 7, 27, 18, 0.3, 11, '#2967bf', 'url(#screen)', '#527af6')
      box(a - 8, y + 14, 22, 16, 5, 1, '#728eb9', '#6582b4', '#5374a9')
      box(a + 11, y + 14, 22, 3, 4, 1, ...blue)
      box(a - 6, y + 29, 2, 12, 3, 1, ...dark)
      box(a - 1, y + 29, 3, 2, 2, 9, ...dark)
      box(a - 7, y + 24, 11, 14, 12, 3, ...blue)
      box(a - 7, y + 35, 12, 14, 2, 13, ...blue)
    }
  }
  for (let i = 0; i < 3; i++) {
    desk(19, 19 + 49 * i, 58, 2)
    desk(99, 19 + 49 * i, 58, 2)
  }
  return layers
})
const locations = [
  [51, 26],
  [73, 55],
  [31, 60],
]
</script>
<template>
  <div class="room">
    <svg viewBox="0 0 400 274" aria-label="实验室测点示意图">
      <defs>
        <linearGradient id="glass" x1="0" y1="0" x2="1" y2="1">
          <stop stop-color="#78affb" />
          <stop offset="1" stop-color="#e6f7ff" />
        </linearGradient>
        <linearGradient id="screen" x1="0" y1="0" x2="1" y2="1">
          <stop stop-color="#71d3ff" />
          <stop offset="1" stop-color="#2465ee" />
        </linearGradient>
      </defs>
      <polygon
        v-for="(face, i) in faces"
        :key="i"
        :points="face.pts"
        :fill="face.fill"
        :stroke="face.stroke"
        stroke-width=".4"
        stroke-linejoin="round"
      />
    </svg>
    <button
      v-for="(d, i) in devices.slice(0, 3)"
      :key="d.id"
      class="pin"
      :class="{ active: d.id === active, off: !online(d) }"
      :style="{ left: locations[i][0] + '%', top: locations[i][1] + '%' }"
      @click="$emit('select', d.id)"
      :aria-label="d.name"
      :title="d.name"
    >
      {{ d.id }}
    </button>
  </div>
</template>
