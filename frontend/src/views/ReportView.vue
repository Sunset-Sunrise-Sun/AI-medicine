<template>
  <section v-if="!result" class="empty-state">
    <h1>暂无分析结果</h1>
    <p>请先选择样本并开始综合分析。</p>
    <RouterLink class="btn btn-primary" to="/analysis">返回选择样本</RouterLink>
  </section>

  <section v-else class="report-page">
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
      <button type="button" class="btn btn-secondary" data-test="toggle-all-charts" @click="toggleAllCharts">
        {{ chartsExpanded ? '收起图表' : '展开全部图表' }}
      </button>
    </div>

    <p
      v-if="result.overall_status !== 'complete'"
      class="partial-note"
      data-test="partial-banner"
    >
      {{ partialMessage }}
    </p>

    <!-- 01 本次分析结论 -->
    <section class="report-section report-card" data-test="section-summary">
      <h2><span class="section-number">01</span>本次分析结论</h2>
      <div class="summary-cards">
        <div class="sub-card result-subcard">
          <ModuleResultCard title="语音模块" module-type="voice" :result="result.voice" />
        </div>
        <div class="sub-card result-subcard">
          <ModuleResultCard title="EEG 模块" module-type="eeg" :result="result.eeg" />
        </div>
      </div>
      <p class="analysis-lead">{{ conclusionText }}</p>
      <div v-if="observations.length" class="sub-card observation-subcard">
        <ul class="observation-list" data-test="analysis-observations">
          <li v-for="(item, index) in observations.slice(0, 3)" :key="index">
            <strong>{{ item.category }}：</strong>{{ item.text }}
          </li>
        </ul>
      </div>
      <p class="pairing-warning sub-note" data-test="pairing-warning">
        假设性双模态配对：两份样本没有真实受试者配对关系，不代表同一真实受试者。
        两个模型结果独立呈现，不生成疾病概率、联合概率或临床诊断结论。
      </p>
    </section>

    <!-- 02 语音模型分析 -->
    <section class="report-section report-card" data-test="section-voice-analysis">
      <h2><span class="section-number">02</span>语音模型分析</h2>
      <div class="validity-notice validity-notice-voice" data-test="voice-reliability-notice">
        <strong>语音结果说明</strong>
        <p>已完成真实 V2 推理接入；官方第五折指标尚未在本项目本地独立复算，不能作为本产品的独立验证结果。</p>
        <p>5 份演示样本仅用于端到端演示，不构成独立准确率评估；分数不是患病概率。</p>
      </div>
      <template v-if="voiceSuccess">
        <div class="analysis-headline">
          <strong>{{ voiceAnalysis.label_text }}</strong>
          <span class="score-pill">{{ voiceScoreText }}</span>
        </div>
        <p class="note">{{ voiceAnalysis.score_text }}</p>
        <div v-if="voiceExplanationAvailable" class="contributions-grid">
          <FeatureContributionList
            title="对 PT 方向贡献较大的特征"
            direction="pt"
            :items="voiceTopPositive"
            :limit="3"
          />
          <FeatureContributionList
            title="对 HC 方向贡献较大的特征"
            direction="hc"
            :items="voiceTopNegative"
            :limit="3"
          />
        </div>
        <p v-else class="note">本次未能计算语音特征贡献：{{ voiceExplanationNote }}</p>
        <div class="sub-card meta-group">
          <p class="note" data-test="voice-deviation">
            训练集相对偏离：{{ voiceDeviationText }}。
          </p>
          <details class="term-hint" data-test="voice-details">
          <summary>特征说明与计算方式</summary>
          <dl>
            <dt>MFCC（均值 / 标准差）</dt>
            <dd>梅尔频率倒谱系数，是语音频谱包络的统计摘要；均值描述整体音色，标准差描述帧间变化。</dd>
            <dt>RMS</dt>
            <dd>帧能量（均方根），反映音量强弱与动态范围。</dd>
            <dt>基频（Hz）</dt>
            <dd>自相关估计的发声基频，反映音高及其波动。</dd>
            <dt>停顿</dt>
            <dd>≥0.2 秒的静音段；停顿频率、平均长度与总占比描述语流节奏。</dd>
            <dt>贡献值</dt>
            <dd>LogisticRegression 系数 × 训练集标准化值；Σ贡献 + 截距 = decision_function。</dd>
          </dl>
          <p class="note">以上均为语音统计量，不赋予医学含义；贡献只说明模型如何加权，不是临床证据。</p>
        </details>
        </div>
      </template>
      <p v-else class="note" data-test="voice-analysis-unavailable">
        语音模块本次未完成：{{ result.voice?.error?.message || '语音模块暂未就绪' }}。
        因此不展示语音特征贡献。
      </p>
    </section>

    <!-- 03 EEG 模型分析 -->
    <section class="report-section report-card" data-test="section-eeg-analysis">
      <h2><span class="section-number">03</span>EEG 模型分析</h2>
      <div class="validity-notice validity-notice-eeg" data-test="eeg-scientific-validity-notice">
        <strong>科学有效性提示（重要）</strong>
        <ul class="validity-list">
          <li>20/22 通道与 archive 标签高度相关；仅通道数或文件元数据即可达到较高 BACC。</li>
          <li>同格式（20 通道）实验的平衡准确率约 0.53，接近随机；该子集 HC 仅 5 人，22 通道子集 MDD 仅 1 人，类别严重不平衡。</li>
          <li>现有分类结果不能证明模型识别了抑郁相关脑电信号；按当前数据，EEG 分类性能研究判定为 NO-GO，仅保留研究演示与信号可视化。</li>
          <li>不用于个体风险判断或临床诊断。</li>
        </ul>
      </div>
      <template v-if="eegSuccess">
        <div class="analysis-headline">
          <strong>{{ eegAnalysis.label_text }}</strong>
          <span class="score-pill">{{ eegScoreText }}</span>
        </div>
        <p class="note">{{ eegAnalysis.score_text }}</p>
        <div v-if="eegExplanationAvailable" class="contributions-grid">
          <FeatureContributionList
            title="对 archive_MDD 方向贡献较大的特征"
            direction="eeg-mdd"
            :items="eegTopPositive"
            :limit="3"
          />
          <FeatureContributionList
            title="对 archive_HC 方向贡献较大的特征"
            direction="eeg-hc"
            :items="eegTopNegative"
            :limit="3"
          />
        </div>
        <p v-else class="note">本次未能计算 EEG 特征贡献：{{ eegExplanationNote }}</p>
        <div class="sub-card meta-group">
          <div v-if="bandContributionEntries.length" class="band-chips" data-test="eeg-band-contributions">
            <span v-for="[band, value] in bandContributionEntries" :key="band" class="band-chip">
              {{ band }}<em :class="value >= 0 ? 'contribution-positive' : 'contribution-negative'">{{ formatSigned(value) }}</em>
            </span>
          </div>
          <p class="note" data-test="eeg-quality">
            EEG 信号质量：{{ eegQualityText }}。
          </p>
          <p class="note" data-test="eeg-duration">
            原始记录时长：{{ eegRecordDuration }}；模型分析范围：完整记录的 {{ eegEpochText }}；
            波形展示窗口：前 {{ windowSeconds }} 秒（仅展示，不改变模型输入）。
          </p>
        </div>
        <details class="term-hint" data-test="eeg-details">
          <summary>导联、频段与输入说明</summary>
          <dl>
            <dt>19 导联</dt>
            <dd>10-20 系统头皮电极位置（如 Fp1 额极、C3 中央、O1 枕区、Pz 顶中线）。</dd>
            <dt>相对功率</dt>
            <dd>各频段功率 ÷ 1–45 Hz 总功率；以 19 导联 × 4 频段 = 76 维作为模型输入。</dd>
            <dt>Delta / Theta / Alpha / Beta</dt>
            <dd>1–4 / 4–8 / 8–13 / 13–30 Hz 频段；报告中的四频段功率图就是模型输入特征。</dd>
            <dt>贡献与医学判断的区别</dt>
            <dd>贡献是模型系数 × 训练集标准化值，只描述模型如何加权；没有匹配的临床参考范围，不能据此判定“异常”。</dd>
          </dl>
          <p class="note">以上为方法学说明，不构成临床诊断或疾病机制解释。</p>
        </details>
      </template>
      <p v-else class="note" data-test="eeg-analysis-unavailable">
        EEG 模块本次未完成：{{ result.eeg?.error?.message || 'EEG 模块未完成' }}。
        因此不展示 EEG 特征贡献。
      </p>
    </section>

    <!-- 04 信号可视化 -->
    <section class="report-section report-card" data-test="section-visualization">
      <h2><span class="section-number">04</span>信号可视化</h2>
      <p class="note">图表按模态分组，可展开/收起；PDF 导出时自动完整呈现。</p>

      <div class="chart-group chart-group-voice">
        <div class="chart-group-head">
          <h3>语音</h3>
          <button type="button" class="link-button" data-test="toggle-voice-charts" @click="voiceChartsExpanded = !voiceChartsExpanded">
            {{ voiceChartsExpanded ? '收起语音图表' : '展开语音图表' }}
          </button>
        </div>
        <div v-show="voiceChartsExpanded" class="chart-group-body" data-test="chart-group-voice-body">
          <div class="chart-block" data-test="chart-voice-waveform">
            <h4>语音波形图</h4>
            <template v-if="voiceSuccess">
              <VoiceWaveformChart :waveform="result.voice.visualization.waveform" />
            </template>
            <div v-else class="chart-placeholder" data-test="voice-waveform-placeholder">
              <strong>语音波形图暂不可用</strong>
              <span>语音模块暂未就绪，无真实波形数据。</span>
            </div>
          </div>
          <div class="chart-block" data-test="chart-voice-spectrogram">
            <h4>语音频谱图</h4>
            <template v-if="voiceSuccess">
              <SpectrogramChart :spectrogram="result.voice.visualization.spectrogram" />
            </template>
            <div v-else class="chart-placeholder" data-test="voice-spectrogram-placeholder">
              <strong>语音频谱图暂不可用</strong>
              <span>语音模块暂未就绪，无真实频谱数据。</span>
            </div>
          </div>
        </div>
      </div>

      <div class="chart-group chart-group-eeg">
        <div class="chart-group-head">
          <h3>EEG</h3>
          <button type="button" class="link-button" data-test="toggle-eeg-charts" @click="eegChartsExpanded = !eegChartsExpanded">
            {{ eegChartsExpanded ? '收起 EEG 图表' : '展开 EEG 图表' }}
          </button>
        </div>
        <div v-show="eegChartsExpanded" class="chart-group-body" data-test="chart-group-eeg-body">
          <div class="chart-block" data-test="chart-eeg-waveform">
            <h4>EEG 多导联波形图</h4>
            <template v-if="eegSuccess">
              <EegWaveformChart :waveform="result.eeg.visualization.waveform" />
            </template>
            <div v-else class="chart-placeholder" data-test="eeg-waveform-placeholder">
              <strong>EEG 波形暂不可用</strong>
              <span>该模块本次未完成分析。</span>
            </div>
          </div>
          <div class="chart-block" data-test="chart-eeg-bandpower">
            <h4>EEG 四频段功率图</h4>
            <template v-if="eegSuccess">
              <BandPowerChart :band-powers="result.eeg.visualization.band_powers" />
            </template>
            <div v-else class="chart-placeholder" data-test="eeg-bandpower-placeholder">
              <strong>四频段功率暂不可用</strong>
              <span>该模块本次未完成分析。</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 05 研究方法与局限 -->
    <section class="report-section report-card" data-test="section-limitations">
      <h2><span class="section-number">05</span>研究方法与局限</h2>
      <dl class="method-list">
        <dt>数据来源与标签空间</dt>
        <dd>语音：Androids Corpus 意大利语朗读任务，标签 PT / HC（混合患者组 / 健康对照）；EEG：NEMAR nm000114 档案标签 archive_MDD / archive_HC。两者数据来源与标签空间不同。</dd>
        <dt>为什么独立分析</dt>
        <dd>两份样本没有真实受试者配对关系；PT 与 archive_MDD 不是同一疾病类别，因此不融合分数、不计算联合概率、不判断一致性。</dd>
        <dt>研究性限制</dt>
        <dd data-test="limitations-list">
          <span v-for="(item, index) in limitations" :key="index">{{ item }}<br /></span>
        </dd>
      </dl>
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
import { computed, ref } from 'vue'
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

const voiceChartsExpanded = ref(true)
const eegChartsExpanded = ref(true)
const chartsExpanded = computed(() => voiceChartsExpanded.value || eegChartsExpanded.value)

function toggleAllCharts() {
  const next = !chartsExpanded.value
  voiceChartsExpanded.value = next
  eegChartsExpanded.value = next
}

const conclusionText = computed(() => {
  const voice = voiceAnalysis.value.available
    ? `语音模型判为 ${voiceAnalysis.value.label_text}`
    : '语音模块本次未完成'
  const eeg = eegAnalysis.value.available
    ? `EEG 模型判为 ${eegAnalysis.value.label_text}`
    : 'EEG 模块本次未完成'
  return `${voice}；${eeg}。两模型来自不同数据集与标签空间，结果独立呈现，不做融合。`
})

const voiceScoreText = computed(() => {
  const score = result.value?.voice?.model_score
  return typeof score === 'number' ? `模型输出分数 ${score.toFixed(1)} / 100` : '分数不可用'
})
const eegScoreText = computed(() => {
  const score = result.value?.eeg?.model_score
  return typeof score === 'number' ? `决策分数 ${score.toFixed(3)}` : '分数不可用'
})

const voiceDeviationText = computed(() => voiceAnalysis.value.deviation_text || '不可用')
const eegQualityText = computed(() => eegAnalysis.value.quality_text || '不可用')

const bandContributionEntries = computed(() => {
  const bands = eegExplanation.value.band_contributions || {}
  return Object.entries(bands)
    .filter(([, value]) => typeof value === 'number')
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
})

const eegRecordDuration = computed(() => {
  const duration = result.value?.eeg?.quality?.duration_sec
  return typeof duration === 'number' ? `${duration.toFixed(0)} 秒` : '未提供'
})
const eegEpochText = computed(() => {
  const clean = result.value?.eeg?.quality?.n_epochs_clean
  const total = result.value?.eeg?.quality?.n_epochs_total
  const epoch = result.value?.eeg?.quality?.epoch_sec
  if (clean != null && total != null && epoch != null) {
    return `${clean}/${total} 个 ${epoch} 秒干净分段`
  }
  return '完整记录（分段信息未提供）'
})

const windowSeconds = computed(() => {
  const window = result.value?.eeg?.visualization?.waveform?.window_sec
  return typeof window === 'number' ? window.toFixed(0) : '10'
})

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
  () => analysis.value.disclaimer || '本页所有内容为研究性分析，不构成临床诊断、疾病概率或治疗建议。',
)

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
// 打印时隐藏导航、工具栏和交互控件，并强制展开图表，只保留报告内容。
function exportPdf() {
  window.print()
}
</script>
