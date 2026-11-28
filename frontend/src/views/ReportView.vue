<template>
  <section v-if="!result" class="empty-state">
    <h1>暂无分析结果</h1>
    <p>请先选择样本并开始综合分析。</p>
    <RouterLink class="btn btn-primary" to="/analysis">返回选择样本</RouterLink>
  </section>

  <section v-else>
    <h1 class="report-title">综合分析报告</h1>
    <p class="report-meta">
      生成时间：{{ formattedTime }}
      <span v-if="result.overall_status !== 'complete'"> · 部分分析</span>
    </p>

    <div class="report-toolbar no-print">
      <button type="button" class="btn btn-primary" data-test="export-pdf" @click="exportPdf">
        导出 PDF
      </button>
      <RouterLink class="btn btn-secondary" to="/analysis">重新选择样本</RouterLink>
    </div>
    <p class="toolbar-hint no-print">
      点击「导出 PDF」后，在浏览器打印对话框中选择「另存为 PDF」即可保存当前报告。
    </p>

    <p
      v-if="result.overall_status !== 'complete'"
      class="partial-note"
      data-test="partial-banner"
    >
      {{ partialMessage }}
    </p>

    <!-- 1. 综合摘要结果卡片（语音 + EEG） -->
    <section class="block" data-test="section-summary">
      <h2>1. 综合摘要结果</h2>
      <div class="result-grid">
        <ModuleResultCard title="语音模块" module-type="voice" :result="result.voice" />
        <ModuleResultCard title="EEG 模块" module-type="eeg" :result="result.eeg" />
      </div>
      <p class="note">
        两项结果来自不同数据来源与不同标签空间，相互独立；不生成综合患病概率，
        也不进行跨模态诊断推断。
      </p>
    </section>

    <!-- 2. 语音波形图 -->
    <section class="block" data-test="section-voice-waveform">
      <h2>2. 语音波形图</h2>
      <template v-if="voiceSuccess">
        <VoiceWaveformChart :waveform="result.voice.visualization.waveform" />
        <p class="chart-caption">图中波形为本次选中语音样本的真实录音波形。</p>
      </template>
      <div v-else class="chart-placeholder" data-test="voice-waveform-placeholder">
        <strong>语音波形图暂不可用</strong>
        <span>语音模块暂未就绪，无真实波形数据。</span>
      </div>
    </section>

    <!-- 3. 语音频谱图 -->
    <section class="block" data-test="section-voice-spectrogram">
      <h2>3. 语音频谱图</h2>
      <template v-if="voiceSuccess">
        <SpectrogramChart :spectrogram="result.voice.visualization.spectrogram" />
        <p class="chart-caption">图中频谱由同一段真实录音计算，不代表模型内部特征。</p>
      </template>
      <div v-else class="chart-placeholder" data-test="voice-spectrogram-placeholder">
        <strong>语音频谱图暂不可用</strong>
        <span>语音模块暂未就绪，无真实频谱数据。</span>
      </div>
    </section>

    <!-- 4. EEG 多导联波形图 -->
    <section class="block" data-test="section-eeg-waveform">
      <h2>4. EEG 多导联波形图</h2>
      <template v-if="eegSuccess">
        <EegWaveformChart :waveform="result.eeg.visualization.waveform" />
        <p class="chart-caption">
          19 个 10-20 头皮导联的真实滤波信号（显示前 {{ windowSeconds }} 秒），
          各导联以零线为基准按全局最大幅度等比缩放，单位为 µV。
        </p>
      </template>
      <div v-else class="chart-placeholder" data-test="eeg-waveform-placeholder">
        <strong>EEG 波形暂不可用</strong>
        <span>该模块本次未完成分析。</span>
      </div>
    </section>

    <!-- 5. EEG 四频段功率图 -->
    <section class="block" data-test="section-eeg-bandpower">
      <h2>5. EEG 四频段功率图</h2>
      <template v-if="eegSuccess">
        <BandPowerChart :band-powers="result.eeg.visualization.band_powers" />
        <p class="chart-caption">
          Delta / Theta / Alpha / Beta 相对功率 = 频段功率 ÷ 1–45 Hz 总功率，数值无量纲。
        </p>
      </template>
      <div v-else class="chart-placeholder" data-test="eeg-bandpower-placeholder">
        <strong>四频段功率暂不可用</strong>
        <span>该模块本次未完成分析。</span>
      </div>
    </section>

    <p class="report-footnote" data-test="report-footnote">
      数据来源：NEMAR nm000114 脑电数据集（CC-BY-4.0）与 Androids V2 语音研究模型。
      EEG 结果为数据集档案标签分类，存在采集格式混杂风险；语音标签为 PT/HC，
      不是单相抑郁诊断。两个模块结果独立，不代表临床诊断，也不构成综合患病概率。
    </p>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import ModuleResultCard from '../components/ModuleResultCard.vue'
import VoiceWaveformChart from '../components/VoiceWaveformChart.vue'
import SpectrogramChart from '../components/SpectrogramChart.vue'
import EegWaveformChart from '../components/EegWaveformChart.vue'
import BandPowerChart from '../components/BandPowerChart.vue'
import { state } from '../store'

const result = computed(() => state.result)
const voiceSuccess = computed(() => result.value?.voice?.status === 'success')
const eegSuccess = computed(() => result.value?.eeg?.status === 'success')

const formattedTime = computed(() => {
  const raw = result.value?.analyzed_at
  if (!raw) return '—'
  try {
    return new Date(raw).toLocaleString('zh-CN', { hour12: false })
  } catch {
    return '—'
  }
})

const windowSeconds = computed(() => {
  const window = result.value?.eeg?.visualization?.waveform?.window_sec
  return typeof window === 'number' ? window.toFixed(0) : '10'
})

const partialMessage = computed(() => {
  if (result.value?.voice?.error?.code === 'MODEL_MISSING') {
    return '部分分析：语音模块暂未就绪，本次仅展示 EEG 结果（EEG 结果不受影响）。'
  }
  if (result.value?.eeg?.status !== 'success') {
    return '部分分析：EEG 模块本次未完成，仅展示可用模块结果。'
  }
  return '部分分析：部分模块未完成，仅展示可用结果。'
})

// 浏览器打印导出 PDF：样式由 src/assets/styles.css 的 @media print 控制，
// 打印时隐藏导航、工具栏和交互控件，只保留报告内容。
function exportPdf() {
  window.print()
}
</script>
