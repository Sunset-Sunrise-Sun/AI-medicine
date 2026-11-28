<template>
  <div class="chart-box">
    <svg
      viewBox="0 0 920 220"
      :style="{ width: '100%', height: '220px' }"
      role="img"
      aria-label="语音波形图"
      data-test="voice-waveform-svg"
    >
      <line
        v-for="tick in timeTicks"
        :key="`grid-${tick.value}`"
        :x1="xForTime(tick.value)"
        :y1="topPad"
        :x2="xForTime(tick.value)"
        :y2="height - bottomPad"
        stroke="#eef2f7"
      />
      <line :x1="leftPad" :y1="centerY" :x2="width - rightPad" :y2="centerY" stroke="#dde4ed" />
      <text
        v-for="tick in timeTicks"
        :key="`tick-${tick.value}`"
        :x="xForTime(tick.value)"
        :y="height - 6"
        text-anchor="middle"
        font-size="10"
        fill="#7b8798"
      >
        {{ tick.label }}
      </text>
      <text :x="8" :y="16" font-size="10" fill="#7b8798">相对幅度</text>
      <polyline
        :points="points"
        fill="none"
        stroke="#1f5fa8"
        stroke-width="1"
        stroke-linejoin="round"
      />
    </svg>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  waveform: { type: Object, required: true },
})

const width = 920
const height = 220
const leftPad = 40
const rightPad = 14
const topPad = 18
const bottomPad = 22
const centerY = (topPad + height - bottomPad) / 2
const halfHeight = (height - topPad - bottomPad) / 2 - 4

const times = computed(() => props.waveform.times_sec ?? [])
const amplitudes = computed(() => props.waveform.amplitude ?? [])
const duration = computed(() => {
  const last = times.value[times.value.length - 1]
  return typeof last === 'number' && last > 0 ? last : 1
})

const maxAbs = computed(() => {
  let maxValue = 0
  for (const value of amplitudes.value) {
    const abs = Math.abs(value)
    if (abs > maxValue) maxValue = abs
  }
  return maxValue || 1
})

const points = computed(() => {
  const count = amplitudes.value.length
  if (!count) return ''
  return amplitudes.value
    .map((value, index) => {
      const x = leftPad + (index / Math.max(1, count - 1)) * (width - leftPad - rightPad)
      const y = centerY - (value / maxAbs.value) * halfHeight
      return `${x.toFixed(2)},${y.toFixed(2)}`
    })
    .join(' ')
})

function xForTime(seconds) {
  return leftPad + (seconds / duration.value) * (width - leftPad - rightPad)
}

const timeTicks = computed(() => {
  const ticks = []
  for (let i = 0; i <= 4; i += 1) {
    const value = (duration.value * i) / 4
    ticks.push({ value, label: `${value.toFixed(1)}s` })
  }
  return ticks
})
</script>
