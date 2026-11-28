<template>
  <div class="spectrogram">
    <canvas ref="canvasEl" class="spectrogram-canvas" data-test="spectrogram-canvas"></canvas>
    <div class="spectrogram-axis">
      <span>0 s</span>
      <span class="axis-note">横轴：时间</span>
      <span>{{ endLabel }}</span>
    </div>
    <p class="chart-caption">
      纵轴：频率（{{ freqLabel }}）。颜色越暖表示该时频单元能量越高（相对 dB）。
    </p>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'

const props = defineProps({
  spectrogram: { type: Object, required: true },
})

const canvasEl = ref(null)

const times = computed(() => props.spectrogram.times_sec ?? [])
const freqs = computed(() => props.spectrogram.freqs_hz ?? [])
const power = computed(() => props.spectrogram.power_db ?? [])

const endLabel = computed(() => {
  const last = times.value[times.value.length - 1]
  return typeof last === 'number' ? `${last.toFixed(1)} s` : ''
})

const freqLabel = computed(() => {
  if (!freqs.value.length) return '—'
  const low = freqs.value[0]
  const high = freqs.value[freqs.value.length - 1]
  return `${Number(low).toFixed(0)}–${Number(high).toFixed(0)} Hz`
})

function colorFor(t) {
  // blue -> cyan -> yellow -> red, values normalized to [0, 1]
  const stops = [
    [0.0, [12, 32, 84]],
    [0.35, [30, 120, 180]],
    [0.65, [240, 200, 70]],
    [1.0, [180, 30, 30]],
  ]
  for (let i = 1; i < stops.length; i += 1) {
    if (t <= stops[i][0]) {
      const [t0, c0] = stops[i - 1]
      const [t1, c1] = stops[i]
      const ratio = (t - t0) / (t1 - t0 || 1)
      return c0.map((channel, idx) => Math.round(channel + (c1[idx] - channel) * ratio))
    }
  }
  return stops[stops.length - 1][1]
}

function draw() {
  const canvas = canvasEl.value
  if (!canvas) return
  let ctx = null
  try {
    ctx = canvas.getContext?.('2d') ?? null
  } catch {
    ctx = null
  }
  if (!ctx || typeof ctx.createImageData !== 'function') return

  const matrix = power.value
  if (!matrix.length || !matrix[0]?.length) return
  const rows = matrix.length
  const cols = matrix[0].length

  let min = Infinity
  let max = -Infinity
  for (const row of matrix) {
    for (const value of row) {
      if (value < min) min = value
      if (value > max) max = value
    }
  }
  const span = max - min || 1

  canvas.width = cols
  canvas.height = rows
  const image = ctx.createImageData(cols, rows)
  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) {
      const normalized = (matrix[r][c] - min) / span
      const [red, green, blue] = colorFor(normalized)
      const offset = ((rows - 1 - r) * cols + c) * 4
      image.data[offset] = red
      image.data[offset + 1] = green
      image.data[offset + 2] = blue
      image.data[offset + 3] = 255
    }
  }
  ctx.putImageData(image, 0, 0)
}

onMounted(draw)
watch(power, draw, { deep: true })
</script>

<style scoped>
.spectrogram-canvas {
  width: 100%;
  height: 240px;
  display: block;
  background: #0c2054;
  border-radius: 4px;
  image-rendering: pixelated;
}

.spectrogram-axis {
  display: flex;
  justify-content: space-between;
  color: #7b8798;
  font-size: 11px;
  margin-top: 4px;
}

.axis-note {
  color: #a7b1c0;
}
</style>
