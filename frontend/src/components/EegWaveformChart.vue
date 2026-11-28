<template>
  <div class="chart-box">
    <svg
      :viewBox="`0 0 ${width} ${height}`"
      :style="{ width: '100%', height: `${height}px` }"
      role="img"
      aria-label="EEG 多导联波形图"
      data-test="eeg-waveform-svg"
    >
      <g>
        <line
          v-for="tick in timeTicks"
          :key="`grid-${tick.value}`"
          :x1="xForTime(tick.value)"
          :y1="topPad"
          :x2="xForTime(tick.value)"
          :y2="height - bottomPad"
          stroke="#eef2f7"
        />
        <text
          v-for="tick in timeTicks"
          :key="`tick-${tick.value}`"
          :x="xForTime(tick.value)"
          :y="height - 5"
          text-anchor="middle"
          font-size="10"
          fill="#7b8798"
        >
          {{ tick.label }}
        </text>
      </g>

      <g v-for="(channel, idx) in channelOrder" :key="channel">
        <text :x="8" :y="baseline(idx) + 3" font-size="9" fill="#4a5668">{{ channel }}</text>
        <polyline
          :points="pointsFor(channel, idx)"
          fill="none"
          stroke="#1f5fa8"
          stroke-width="1"
          stroke-linejoin="round"
        />
      </g>

      <text :x="8" :y="12" font-size="10" fill="#7b8798">µV</text>
    </svg>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  waveform: { type: Object, required: true },
})

const width = 920
const leftPad = 40
const rightPad = 14
const topPad = 20
const bottomPad = 18
const rowHeight = 24

const channelOrder = computed(() => props.waveform.channel_order ?? [])
const times = computed(() => props.waveform.times_sec ?? [])
const height = computed(() => topPad + bottomPad + rowHeight * channelOrder.value.length)
const pointCount = computed(() => times.value.length)
const windowSec = computed(() => {
  if (typeof props.waveform.window_sec === 'number') return props.waveform.window_sec
  const last = times.value[times.value.length - 1]
  return typeof last === 'number' ? last : 0
})

const maxAbs = computed(() => {
  let maxValue = 0
  for (const channel of channelOrder.value) {
    const values = props.waveform.channels?.[channel] ?? []
    for (const value of values) {
      const abs = Math.abs(value)
      if (abs > maxValue) maxValue = abs
    }
  }
  return maxValue || 1
})

function baseline(index) {
  return topPad + index * rowHeight + rowHeight / 2
}

function xForIndex(index) {
  if (pointCount.value <= 1) return leftPad
  return leftPad + (index / (pointCount.value - 1)) * (width - leftPad - rightPad)
}

function xForTime(seconds) {
  if (!windowSec.value) return leftPad
  return leftPad + (seconds / windowSec.value) * (width - leftPad - rightPad)
}

function pointsFor(channel, index) {
  const values = props.waveform.channels?.[channel] ?? []
  const scale = (rowHeight * 0.42) / maxAbs.value
  return values
    .map((value, i) => `${xForIndex(i).toFixed(2)},${(baseline(index) - value * scale).toFixed(2)}`)
    .join(' ')
}

const timeTicks = computed(() => {
  const end = windowSec.value
  const ticks = []
  for (let i = 0; i <= 4; i += 1) {
    const value = (end * i) / 4
    ticks.push({ value, label: `${value.toFixed(1)}s` })
  }
  return ticks
})
</script>
