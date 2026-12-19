<script setup>
import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
import * as charts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  MarkPointComponent,
  MarkLineComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { fmt } from './data'
charts.use([
  LineChart,
  GridComponent,
  TooltipComponent,
  MarkPointComponent,
  MarkLineComponent,
  CanvasRenderer,
])
const props = defineProps(['points', 'limit', 'temp', 'hum'])
const host = ref()
let chart, observer
function draw() {
  if (!chart) return
  const { points, limit, temp, hum } = props
  let end = points.at(-1)?.t
  const yAxis = (i, vals, min, max) => ({
    show: i ? hum : temp,
    type: 'value',
    min: Math.min(min, Math.floor(Math.min(...vals) - 1)),
    max: Math.max(max, Math.ceil(Math.max(...vals) + 1)),
    splitNumber: 5,
    axisLabel: { color: '#8592aa', fontSize: 11 },
    splitLine: { show: !i || !temp, lineStyle: { color: '#e5ebf4', type: 'dashed' } },
    name: i ? '%' : '°C',
    nameTextStyle: { color: '#73829c', align: 'center' },
    nameGap: 13,
  })
  function line(i, key, color, name) {
    return {
      name,
      type: 'line',
      yAxisIndex: i,
      smooth: false,
      clip: false,
      showSymbol: true,
      symbol: 'circle',
      symbolSize: 0,
      lineStyle: { color, width: 2.5 },
      itemStyle: { color },
      connectNulls: false,
      areaStyle: {
        color: new charts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: color + '33' },
          { offset: 1, color: color + '01' },
        ]),
      },
      data: points.flatMap((p, k) => {
        // Keep isolated measurements visible without interpolating across outages.
        const isolated = (!k || p.t - points[k-1].t > 120000) &&
          (!points[k+1] || points[k+1].t - p.t > 120000)
        const data = { value: [p.t,p[key]], symbolSize: isolated || points.length <= 12 ? 7 : 0 }
        return k > 0 && p.t - points[k - 1].t > 120000 ? [[p.t - 1, null], data] : [data]
      }),
      markPoint:
        i || limit == null
          ? undefined
          : {
              symbol: 'circle',
              symbolSize: 7,
              itemStyle: { color: '#ff7955', borderColor: '#fff', borderWidth: 1.4 },
              label: { show: false },
              data: points.filter((p) => p.temp > limit).map((p) => ({ coord: [p.t, p.temp] })),
            },
      markLine:
        !i && limit != null
          ? {
              silent: true,
              symbol: 'none',
              lineStyle: { color: '#fb9675', type: 'dashed', width: 1.2 },
              label: {
                position: 'insideStartTop',
                formatter: '上限 ' + limit + '°C',
                color: '#eb7547',
                fontSize: 11,
              },
              data: [{ yAxis: limit }],
            }
          : undefined,
      tooltip: { valueFormatter: (v) => v + (i ? ' %' : ' °C') },
    }
  }
  const temperatures = points.map((p) => p.temp),
    humidity = points.map((p) => p.hum)
  chart.setOption(
    {
      animation: false,
      grid: { top: 32, bottom: 30, left: 30, right: 30 },
      tooltip: {
        trigger: 'axis',
        confine: true,
        renderMode: 'richText',
        axisPointer: { type: 'line' },
        formatter: (rows) =>
          rows.length
            ? [
                fmt(rows[0].value[0]),
                ...rows.map(
                  (r) => r.seriesName + '   ' + r.value[1] + (r.seriesName === '温度' ? ' °C' : ' %'),
                ),
              ].join('\n')
            : '',
      },
      xAxis: {
        type: 'time',
        minInterval: 60000,
        min: points.length === 1 ? end - 60000 : points[0]?.t,
        max: end,
        splitNumber: host.value.clientWidth < 460 ? 4 : 7,
        axisLabel: {
          formatter: (v) => fmt(v),
          hideOverlap: true,
          margin: 12,
          color: '#8291a8',
          fontSize: 11,
        },
        axisTick: { show: false },
        axisLine: { lineStyle: { color: '#e5ebf4' } },
      },
      yAxis: [yAxis(0, [...temperatures, limit ?? 30], 20, 35), yAxis(1, humidity, 44, 76)],
      series: [
        ...(temp ? [line(0, 'temp', '#3266fa', '温度')] : []),
        ...(hum ? [line(1, 'hum', '#10bba2', '湿度')] : []),
      ],
    },
    true,
  )
}
onMounted(() => {
  chart = charts.init(host.value)
  observer = new ResizeObserver(() => {
    chart.resize()
    draw()
  })
  observer.observe(host.value)
  draw()
})
watch(() => [props.points, props.limit, props.temp, props.hum], draw)
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>
<template><div ref="host" class="plot" role="img" aria-label="环境采样时间曲线"></div></template>
