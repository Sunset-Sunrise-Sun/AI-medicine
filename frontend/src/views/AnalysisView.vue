<template>
  <section>
    <header class="page-head">
      <h1>选择分析样本</h1>
      <p>语音与 EEG 各选择一份预置样本，然后开始综合分析。</p>
    </header>

    <p v-if="state.samplesError" class="alert alert-error" data-test="samples-error">
      {{ state.samplesError }}
    </p>
    <p v-else-if="!state.samples" class="muted">正在加载样本…</p>

    <template v-else>
      <section class="block">
        <div class="block-head">
          <h2>语音样本</h2>
          <span class="tag" :class="voice.ready ? 'ready' : 'not-ready'">
            {{ voice.ready ? '可用' : '暂未就绪' }}
          </span>
        </div>

        <div v-if="!voice.ready" class="module-unavailable" data-test="voice-unavailable">
          <strong>语音模块暂未就绪</strong>
          <p>
            语音模块暂未就绪（模型或演示音频不可用）。本次将仅完成 EEG 部分分析，
            并在报告中明确标记为「部分分析」。
          </p>
        </div>
        <div v-else class="sample-grid">
          <button
            v-for="item in voice.samples"
            :key="item.sample_id"
            type="button"
            class="sample-card"
            :class="{ selected: state.selectedVoice === item.sample_id }"
            :aria-pressed="state.selectedVoice === item.sample_id"
            @click="state.selectedVoice = item.sample_id"
          >
            <span class="sample-name">{{ item.display_name }}</span>
            <span class="sample-desc">{{ item.description }}</span>
          </button>
        </div>
      </section>

      <section class="block">
        <div class="block-head">
          <h2>EEG 样本</h2>
          <span class="tag ready">可用</span>
        </div>
        <div class="sample-grid" data-test="eeg-samples">
          <button
            v-for="item in eeg.samples"
            :key="item.sample_id"
            type="button"
            class="sample-card"
            :class="{ selected: state.selectedEeg === item.sample_id }"
            :aria-pressed="state.selectedEeg === item.sample_id"
            @click="state.selectedEeg = item.sample_id"
          >
            <span class="sample-name">{{ item.display_name }}</span>
            <span class="sample-desc">{{ item.description }}</span>
          </button>
        </div>
      </section>

      <div class="analysis-actions">
        <p v-if="!voice.ready" class="partial-note" data-test="partial-note">
          部分分析：语音模块暂未就绪，本次仅生成 EEG 结果。
        </p>
        <button
          type="button"
          class="btn btn-primary"
          data-test="analyze-button"
          :disabled="state.loading || !state.selectedEeg"
          @click="runAnalysis"
        >
          {{ state.loading ? '正在分析…' : '开始综合分析' }}
        </button>
        <p v-if="state.error" class="alert alert-error" data-test="analyze-error">
          {{ state.error }}
        </p>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { analyze, getSamples } from '../api'
import { setResult, setSamples, state, voiceReady } from '../store'

const router = useRouter()

const eeg = computed(() => state.samples?.eeg ?? { ready: false, samples: [] })
const voice = computed(() => state.samples?.voice ?? { ready: false, samples: [] })

async function loadSamples() {
  state.samplesError = ''
  try {
    const data = await getSamples()
    setSamples(data)
  } catch (error) {
    state.samplesError = error.message || '样本加载失败，请稍后重试。'
  }
}

async function runAnalysis() {
  if (state.loading) return // 防止重复点击重复发起推理
  state.loading = true
  state.error = ''
  try {
    const payload = { eeg_sample_id: state.selectedEeg }
    if (voiceReady()) payload.voice_sample_id = state.selectedVoice
    const result = await analyze(payload)
    setResult(result)
    router.push('/report')
  } catch (error) {
    state.error = error.message || '分析失败，请稍后重试。'
  } finally {
    state.loading = false
  }
}

onMounted(() => {
  if (!state.samples) loadSamples()
})
</script>
