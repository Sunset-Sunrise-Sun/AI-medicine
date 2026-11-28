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

    <!-- 1. 综合分析摘要 -->
    <section class="block" data-test="section-summary">
      <h2>1. 综合摘要结果与研究性观察</h2>
      <div class="result-grid">
        <ModuleResultCard title="语音模块" module-type="voice" :result="result.voice" />
        <ModuleResultCard title="EEG 模块" module-type="eeg" :result="result.eeg" />
      </div>
      <p class="note">
        两项结果来自不同数据来源与不同标签空间，相互独立；不生成综合患病概率，
        也不进行跨模态诊断推断。
      </p>
      <div v-if="observations.length" class="analysis-observations" data-test="analysis-observations">
        <h3>研究性观察摘要</h3>
        <ul>
          <li v-for="(item, index) in observations.slice(0, 4)" :key="index">
            <strong>{{ item.category }}：</strong>{{ item.text }}
          </li>
        </ul>
      </div>
    </section>

    <!-- 2. 语音模型分析 -->
    <section class="block" data-test="section-voice-analysis">
      <h2>2. 语音模型分析</h2>
      <template v-if="voiceSuccess">
        <p class="analysis-lead" data-test="voice-analysis-summary">
          {{ voiceSummaryText }}
        </p>
        <p class="note">模型：{{ voiceModelText }}</p>
        <div v-if="voiceExplanationAvailable" class="contributions-grid">
          <FeatureContributionList
            title="对 PT 方向贡献较大的特征"
            direction="pt"
            :items="voiceTopPositive"
          />
          <FeatureContributionList
            title="对 HC 方向贡献较大的特征"
            direction="hc"
            :items="voiceTopNegative"
          />
        </div>
        <p v-else class="note" data-test="voice-explanation-unavailable">
          本次未能计算语音特征贡献：{{ voiceExplanationNote }}
        </p>
        <p class="note" data-test="voice-deviation">
          训练集相对偏离：{{ voiceDeviationText }}。
        </p>
        <p class="note">
          贡献 = LogisticRegression 系数 × 训练集标准化值；Σ贡献 + 截距 = decision_function。
          特征均为语音统计量，贡献只说明模型如何使用这些数值，不是医学机制或临床证据。
        </p>
      </template>
      <p v-else class="note" data-test="voice-analysis-unavailable">
        语音模块本次未完成：{{ result.voice?.error?.message || '语音模块暂未就绪' }}。
        因此不展示语音特征贡献。
      </p>
    </section>

    <!-- 3. EEG 模型分析 -->
    <section class="block" data-test="section-eeg-analysis">
      <h2>3. EEG 模型分析</h2>
      <template v-if="eegSuccess">
        <p class="analysis-lead" data-test="eeg-analysis-summary">
          {{ eegSummaryText }}
        </p>
        <p class="note">模型输入：{{ eegModelText }}</p>
        <div v-if="eegExplanationAvailable" class="contributions-grid">
          <FeatureContributionList
            title="对 archive_MDD 方向贡献较大的特征"
            direction="eeg-mdd"
            :items="eegTopPositive"
          />
          <FeatureContributionList
            title="对 archive_HC 方向贡献较大的特征"
            direction="eeg-hc"
            :items="eegTopNegative"
          />
        </div>
        <p v-else class="note" data-test="eeg-explanation-unavailable">
          本次未能计算 EEG 特征贡献：{{ eegExplanationNote }}
        </p>
        <div v-if="bandContributionEntries.length" class="band-contribution" data-test="eeg-band-contributions">
          <h3>按频段汇总的贡献</h3>
          <ul>
            <li v-for="[band, value] in bandContributionEntries" :key="band">
              <span>{{ band }}</span>
              <span class="contribution-value" :class="value >= 0 ? 'contribution-positive' : 'contribution-negative'">
                {{ formatSigned(value) }}
              </span>
            </li>
          </ul>
        </div>
        <p class="note" data-test="eeg-quality">
          EEG 信号质量：{{ eegQualityText }}。
        </p>
        <p class="note">
          图中四频段功率图展示的是模型输入的 19×4 相对频段功率（缺失导联以同类均值填补），
          不是事后解释图；贡献不是临床证据。
        </p>
      </template>
      <p v-else class="note" data-test="eeg-analysis-unavailable">
        EEG 模块本次未完成：{{ result.eeg?.error?.message || 'EEG 模块未完成' }}。
        因此不展示 EEG 特征贡献。
      </p>
    </section>

    <!-- 4. 假设性双模态配对分析 -->
    <section class="block" data-test="section-cross-modal">
      <h2>4. 假设性双模态配对分析</h2>
      <p class="pairing-warning" data-test="pairing-warning">
        假设性双模态配对：两份样本没有真实受试者配对关系，不代表同一真实受试者。
      </p>
      <div class="cross-modal-grid">
        <div class="result-card">
          <h3>语音侧</h3>
          <p class="predicted">{{ voiceCrossLabel }}</p>
          <p class="note">{{ voiceCrossScore }}</p>
          <p class="note">标签空间：Androids PT / HC（混合患者组 / 健康对照）</p>
        </div>
        <div class="result-card">
          <h3>EEG 侧</h3>
          <p class="predicted">{{ eegCrossLabel }}</p>
          <p class="note">{{ eegCrossScore }}</p>
          <p class="note">标签空间：NEMAR 档案字段 archive_MDD / archive_HC</p>
        </div>
      </div>
      <p class="note" data-test="cross-modal-text">{{ crossModalText }}</p>
      <ul class="cross-modal-cannot" data-test="cross-modal-cannot">
        <li v-for="(item, index) in crossCannotInfer" :key="index">{{ item }}</li>
      </ul>
      <p class="note">
        不计算融合分数、联合概率，也不宣称两个模型结果一致或相互验证。
      </p>
    </section>

    <!-- 5. 语音波形图 -->
    <section class="block" data-test="section-voice-waveform">
      <h2>5. 语音波形图</h2>
      <template v-if="voiceSuccess">
        <VoiceWaveformChart :waveform="result.voice.visualization.waveform" />
        <p class="chart-caption">图中波形为本次选中语音样本的真实录音波形。</p>
      </template>
      <div v-else class="chart-placeholder" data-test="voice-waveform-placeholder">
        <strong>语音波形图暂不可用</strong>
        <span>语音模块暂未就绪，无真实波形数据。</span>
      </div>
    </section>

    <!-- 6. 语音频谱图 -->
    <section class="block" data-test="section-voice-spectrogram">
      <h2>6. 语音频谱图</h2>
      <template v-if="voiceSuccess">
        <SpectrogramChart :spectrogram="result.voice.visualization.spectrogram" />
        <p class="chart-caption">图中频谱由同一段真实录音计算，不代表模型内部特征。</p>
      </template>
      <div v-else class="chart-placeholder" data-test="voice-spectrogram-placeholder">
        <strong>语音频谱图暂不可用</strong>
        <span>语音模块暂未就绪，无真实频谱数据。</span>
      </div>
    </section>

    <!-- 7. EEG 多导联波形图 -->
    <section class="block" data-test="section-eeg-waveform">
      <h2>7. EEG 多导联波形图</h2>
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

    <!-- 8. EEG 四频段功率图 -->
    <section class="block" data-test="section-eeg-bandpower">
      <h2>8. EEG 四频段功率图</h2>
      <template v-if="eegSuccess">
        <BandPowerChart :band-powers="result.eeg.visualization.band_powers" />
        <p class="chart-caption">
          Delta / Theta / Alpha / Beta 相对功率 = 频段功率 ÷ 1–45 Hz 总功率，数值无量纲；
          该 19×4 相对功率即 EEG 模型的输入特征。
        </p>
      </template>
      <div v-else class="chart-placeholder" data-test="eeg-bandpower-placeholder">
        <strong>四频段功率暂不可用</strong>
        <span>该模块本次未完成分析。</span>
      </div>
    </section>

    <!-- 9. 研究局限与注意事项 -->
    <section class="block" data-test="section-limitations">
      <h2>9. 研究局限与注意事项</h2>
      <ul class="limitation-list" data-test="limitations-list">
        <li v-for="(item, index) in limitations" :key="index">{{ item }}</li>
      </ul>
      <p class="note" data-test="disclaimer">{{ disclaimer }}</p>
      <p class="report-footnote" data-test="report-footnote">
        数据来源：NEMAR nm000114 脑电数据集（CC-BY-4.0）与 Androids V2 语音研究模型。
        EEG 结果为数据集档案标签分类，存在采集格式混杂风险；语音标签为 PT/HC，
        不是单相抑郁诊断。两个模块结果独立，不代表临床诊断，也不构成综合患病概率。
      </p>
    </section>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import ModuleResultCard from '../components/ModuleResultCard.vue'
import FeatureContributionList from '../components/FeatureContributionList.vue'
import VoiceWaveformChart from '../components/VoiceWaveformChart.vue'
import SpectrogramChart from '../components/SpectrogramChart.vue'
import EegWaveformChart from '../components/EegWaveformChart.vue'
import BandPowerChart from '../components/BandPowerChart.vue'
import { state } from '../store'

const result = computed(() => state.result)
const voiceSuccess = computed(() => result.value?.voice?.status === 'success')
const eegSuccess = computed(() => result.value?.eeg?.status === 'success')

const analysis = computed(() => result.value?.analysis || {})
const voiceAnalysis = computed(() => analysis.value.voice || {})
const eegAnalysis = computed(() => analysis.value.eeg || {})
const observations = computed(() => analysis.value.observations || [])

const voiceExplanation = computed(() => result.value?.voice?.explanation || {})
const eegExplanation = computed(() => result.value?.eeg?.explanation || {})
const voiceExplanationAvailable = computed(() => Boolean(voiceExplanation.value.available))
const eegExplanationAvailable = computed(() => Boolean(eegExplanation.value.available))
const voiceTopPositive = computed(() => voiceExplanation.value.top_positive || [])
const voiceTopNegative = computed(() => voiceExplanation.value.top_negative || [])
const eegTopPositive = computed(() => eegExplanation.value.top_positive || [])
const eegTopNegative = computed(() => eegExplanation.value.top_negative || [])
const voiceExplanationNote = computed(() => voiceExplanation.value.reason || '特征贡献不可用')
const eegExplanationNote = computed(() => eegExplanation.value.reason || '特征贡献不可用')

const voiceSummaryText = computed(() => {
  if (voiceAnalysis.value.available) {
    return `${voiceAnalysis.value.label_text}；${voiceAnalysis.value.score_text}。`
  }
  return '语音模型已完成，但研究性分析摘要不可用。'
})
const eegSummaryText = computed(() => {
  if (eegAnalysis.value.available) {
    return `${eegAnalysis.value.label_text}；${eegAnalysis.value.score_text}。`
  }
  return 'EEG 模型已完成，但研究性分析摘要不可用。'
})
const voiceDeviationText = computed(() => voiceAnalysis.value.deviation_text || '不可用')
const eegQualityText = computed(() => eegAnalysis.value.quality_text || '不可用')

const voiceModelText = computed(() => {
  const model = voiceExplanation.value.model
  if (!model) return 'Androids V2（SimpleImputer → StandardScaler → LogisticRegression），21 维语音统计特征'
  return `Androids V2（${(model.pipeline || []).join(' → ')}），${model.n_features} 维语音统计特征；类别映射 ${formatMapping(model.class_mapping)}`
})
const eegModelText = computed(() => {
  const model = eegExplanation.value.model
  if (!model) return '19 导联 × 4 频段相对功率（76 维）→ StandardScaler → LogisticRegression'
  return `${model.n_channels} 导联 × ${model.n_bands} 频段相对功率（${model.n_features} 维）→ ${(model.pipeline || []).join(' → ')}；类别映射 ${formatMapping(model.class_mapping)}`
})

const bandContributionEntries = computed(() => {
  const bands = eegExplanation.value.band_contributions || {}
  return Object.entries(bands)
    .filter(([, value]) => typeof value === 'number')
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
})

const crossModal = computed(() => analysis.value.cross_modal || null)
const crossModalText = computed(() => {
  if (crossModal.value?.descriptive) return crossModal.value.descriptive
  return '两侧结果独立、标签空间不同，不能据此判断一致或不一致，也不能融合为单一结论。'
})
const crossCannotInfer = computed(() => {
  if (Array.isArray(crossModal.value?.cannot_infer) && crossModal.value.cannot_infer.length) {
    return crossModal.value.cannot_infer
  }
  return [
    '不能把 PT 与 archive_MDD 当作同一疾病类别，也不能宣称两个结果一致或相互验证。',
    '不能计算融合分数、联合概率或跨模态诊断结论。',
  ]
})
const voiceCrossLabel = computed(() => voiceAnalysis.value.label_text || (voiceSuccess.value ? '语音结果可用' : '语音模块未完成'))
const eegCrossLabel = computed(() => eegAnalysis.value.label_text || (eegSuccess.value ? 'EEG 结果可用' : 'EEG 模块未完成'))
const voiceCrossScore = computed(() => voiceAnalysis.value.score_text || '模型输出不可用')
const eegCrossScore = computed(() => eegAnalysis.value.score_text || '模型输出不可用')

const limitations = computed(() => {
  if (Array.isArray(analysis.value.limitations) && analysis.value.limitations.length) {
    return analysis.value.limitations
  }
  return [
    'EEG 标签来自数据集档案字段，语音标签为 Androids PT/HC，均不等同于临床诊断。',
    '两个模型分数均未经校准，不是患病概率，不能相加或融合。',
    '当前证据不足以支持任何临床结论或个人健康判断。',
  ]
})
const disclaimer = computed(
  () =>
    analysis.value.disclaimer ||
    '本页所有内容为研究性分析，不构成临床诊断、疾病概率或治疗建议。',
)

function formatMapping(mapping) {
  if (!mapping || typeof mapping !== 'object') return '—'
  return Object.entries(mapping)
    .map(([key, value]) => `${value}=${key}`)
    .join(' / ')
}

function formatSigned(value) {
  if (typeof value !== 'number') return '—'
  return `${value >= 0 ? '+' : ''}${value.toFixed(3)}`
}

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
