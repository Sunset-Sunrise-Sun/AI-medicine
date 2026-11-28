<template>
  <div class="chart-box">
    <svg
      viewBox="0 0 520 260"
      :style="{ width: '100%', maxWidth: '620px', height: '260px' }"
      role="img"
      aria-label="EEG 四频段相对功率图"
      data-test="band-power-svg"
    >
      <line
        v-for="tick in yTicks"
        :key="`grid-${tick}`"
        :x1="leftPad"
        :x2="width - rightPad"
        :y1="yFor(tick)"
        :y2="yFor(tick)"
        stroke="#eef2f7"
      />
      <text
        v-for="tick in yTicks"
        :key="`label-${tick}`"
        :x="leftPad - 8"
        :y="yFor(tick) + 3"
        text-anchor="end"
        font-size="10"
        fill="#7b8798"
      >
        {{ tick.toFixed(2) }}
      </text>

      <g v-for="(band, index) in bands" :key="band">
        <rect
          :x="barX(index)"
          :y="yFor(valueOf(band))"
          :width="barWidth"
          :height="Math.max(0, baselineY - yFor(valueOf(band)))"
          :fill="colorOf(band)"
          rx="3"
        />
        <text
          :x="barX(index) + barWidth / 2"
          :y="yFor(valueOf(band)) - 6"
          text-anchor="middle"
          font-size="11"
          fill="#1a2332"
        >
          {{ valueOf(band).toFixed(3) }}
        </text>
        <text
          :x="barX(index) + barWidth / 2"
          :y="baselineY + 16"
          text-anchor="middle"
          font-size="11"
          fill="#4a5668"
        >
          {{ labelOf(band) }}
        </text>
        <text
          :x="barX(index) + barWidth / 2"
          :y="baselineY + 30"
          text-anchor="middle"
          font-size="9"
          fill="#7b8798"
        >
          {{ rangeOf(band) }}
        </text>
      </g>

      <text :x="8" :y="14" font-size="10" fill="#7b8798">相对功率（无量纲）</text>
    </svg>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  bandPowers: { type: Object, required: true },
})

const width = 520
const leftPad = 44
const rightPad = 14
const baselineY = 200
const plotTop = 34

const bands = computed(() => props.bandPowers.bands ?? [])
const globalPower = computed(() => props.bandPowers.global_relative_power ?? {})

const maxValue = computed(() => {
  const values = bands.value.map((band) => Number(globalPower.value[band]) || 0)
  const peak = Math.max(0.25, ...values)
  return Math.min(1, Math.ceil(peak * 10) / 10)
})

const yTicks = computed(() => [0, 0.25, 0.5, 0.75, 1].filter((v) => v <= maxValue.value))

const barGap = 18
const barWidth = computed(() => {
  const count = bands.value.length || 1
  return (width - leftPad - rightPad - barGap * (count + 1)) / count
})

function barX(index) {
  return leftPad + barGap + index * (barWidth.value + barGap)
}

function yFor(value) {
  const clamped = Math.max(0, Math.min(maxValue.value, Number(value) || 0))
  return baselineY - (clamped / maxValue.value) * (baselineY - plotTop)
}

function valueOf(band) {
  return Number(globalPower.value[band]) || 0
}

const colors = {
  delta: '#4a7fb5',
  theta: '#3f9c96',
  alpha: '#6b9f4a',
  beta: '#a8863f',
}

function colorOf(band) {
  return colors[band] ?? '#4a7fb5'
}

const displayNames = { delta: 'Delta', theta: 'Theta', alpha: 'Alpha', beta: 'Beta' }

function labelOf(band) {
  return displayNames[band] ?? band
}

const ranges = {
  delta: '1–4 Hz',
  theta: '4–8 Hz',
  alpha: '8–13 Hz',
  beta: '13–30 Hz',
}

function rangeOf(band) {
  return ranges[band] ?? ''
}
</script>
