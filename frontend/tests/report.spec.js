import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ReportView from '../src/views/ReportView.vue'
import { state } from '../src/store'

const EEG_CHANNELS = [
  'Fp1', 'F3', 'C3', 'P3', 'O1', 'F7', 'T3', 'T5', 'Fz',
  'Fp2', 'F4', 'C4', 'P4', 'O2', 'F8', 'T4', 'T6', 'Cz', 'Pz',
]

function buildEegVisualization() {
  const times = Array.from({ length: 256 }, (_, i) => Number(((i * 10) / 255).toFixed(3)))
  const channels = {}
  EEG_CHANNELS.forEach((channel, index) => {
    channels[channel] = times.map((t) => Number((Math.sin(t * 6 + index) * 12).toFixed(3)))
  })
  return {
    waveform: {
      sfreq_hz: 256,
      display_sfreq_hz: 25.6,
      start_sec: 0,
      window_sec: 10,
      unit: 'uV',
      channel_order: EEG_CHANNELS,
      times_sec: times,
      channels,
    },
    band_powers: {
      bands: ['delta', 'theta', 'alpha', 'beta'],
      band_ranges_hz: { delta: [1, 4], theta: [4, 8], alpha: [8, 13], beta: [13, 30] },
      total_band_hz: [1, 45],
      normalization: 'relative power',
      unit: 'relative power',
      channel_order: EEG_CHANNELS,
      channel_relative_power: {},
      global_relative_power: { delta: 0.28, theta: 0.18, alpha: 0.32, beta: 0.22 },
      global_absolute_power_uv2: { delta: 1, theta: 2, alpha: 3, beta: 4 },
    },
  }
}

function buildEegExplanation() {
  const feature = (name, label, raw, z, contribution) => ({
    index: 0,
    name,
    label,
    channel: label.split(' · ')[0],
    band: label.split(' · ')[1],
    raw_value: raw,
    training_mean: 0.25,
    training_scale: 0.1,
    z,
    contribution,
  })
  return {
    available: true,
    method: 'logistic_regression_coefficient_contribution',
    note: '贡献说明',
    model: {
      pipeline: ['StandardScaler', 'LogisticRegression'],
      n_features: 76,
      n_channels: 19,
      n_bands: 4,
      classes: [0, 1],
      class_mapping: { 0: 'archive_HC', 1: 'archive_MDD' },
      decision_logit: -1.2345678,
      probability_archive_MDD: 0.2254,
      predicted_label: 'archive_MDD',
      consistency_error_vs_decision_function: 0,
    },
    top_positive: [
      feature('C3_beta_rel', 'C3 · beta 相对功率', 0.31, 1.2, 0.12),
      feature('T3_beta_rel', 'T3 · beta 相对功率', 0.28, 0.9, 0.08),
      feature('Cz_theta_rel', 'Cz · theta 相对功率', 0.19, 0.7, 0.06),
      feature('Pz_theta_rel', 'Pz · theta 相对功率', 0.16, 0.5, 0.05),
      feature('F7_beta_rel', 'F7 · beta 相对功率', 0.21, 0.4, 0.04),
    ],
    top_negative: [
      feature('Fp1_alpha_rel', 'Fp1 · alpha 相对功率', 0.19, -1.1, -0.09),
      feature('O2_alpha_rel', 'O2 · alpha 相对功率', 0.15, -0.8, -0.06),
      feature('T6_alpha_rel', 'T6 · alpha 相对功率', 0.14, -0.6, -0.05),
      feature('O1_delta_rel', 'O1 · delta 相对功率', 0.12, -0.4, -0.04),
    ],
    band_contributions: { delta: 0.1, theta: -0.2, alpha: 0.3, beta: -0.1 },
    channel_contributions: { C3: 0.2, Fp1: -0.1 },
    reference_note: '训练集相对偏离说明',
    visualization_note: '四频段功率图为模型输入',
  }
}

function buildVoiceExplanation() {
  const feature = (name, label, raw, z, contribution) => ({
    index: 0,
    name,
    label,
    raw_value: raw,
    training_mean: 0.5,
    training_scale: 0.1,
    z,
    contribution,
    source: 'feature',
  })
  return {
    available: true,
    method: 'logistic_regression_coefficient_contribution',
    note: '贡献说明',
    model: {
      pipeline: ['SimpleImputer(median)', 'StandardScaler', 'LogisticRegression'],
      n_features: 21,
      classes: [0, 1],
      class_mapping: { 0: 'HC', 1: 'PT' },
      decision_logit: 0.7044,
      probability_pt: 0.6692,
      score_0_100: 66.9,
      score_from_command_line: 66.9,
      consistency_error_vs_decision_function: 0,
    },
    top_positive: [
      feature('mfcc4_mean', 'MFCC 4 均值', 0.23, 1.4, 0.13),
      feature('mfcc1_mean', 'MFCC 1 均值', 8.16, 1.2, 0.12),
    ],
    top_negative: [
      feature('pause_rate_per_s', '停顿频率（次/秒）', 0.31, -0.8, -0.07),
    ],
    features: [],
    missing_indicators: [],
    reference_note: '训练集相对偏离说明',
  }
}

function buildAnalysis(voiceAvailable = false) {
  return {
    status: voiceAvailable ? 'complete' : 'partial',
    voice: voiceAvailable
      ? {
          available: true,
          label: 'PT',
          label_text: 'PT（混合患者组）',
          score_text: '0–100 研究用模型输出分数 66.9（越高越偏向 PT；不是患病概率）',
          top_positive_text: 'MFCC 4 均值（贡献 +0.130）',
          top_negative_text: '停顿频率（贡献 -0.070）',
          deviation_text: 'MFCC 4 均值（z=+1.40）',
          explanation_available: true,
        }
      : {
          available: false,
          label: null,
          label_text: '语音模块本次未完成',
          score_text: '无可用的模型输出分数',
          reason: '语音模块暂未就绪：缺少模型与音频',
          top_positive_text: '',
          top_negative_text: '',
          deviation_text: '',
          explanation_available: false,
        },
    eeg: {
      available: true,
      label: 'archive_MDD',
      label_text: 'archive_MDD（数据集档案标签）',
      score_text: 'logit 决策分数 -1.235（正负号决定类别，0 为决策边界；不是患病概率）',
      top_positive_text: 'C3 · beta 相对功率（贡献 +0.120）',
      top_negative_text: 'Fp1 · alpha 相对功率（贡献 -0.090）',
      band_text: 'alpha +0.300、theta -0.200、beta -0.100、delta +0.100',
      quality_text: '伪迹比例 0.0%；干净分段 150/150',
      explanation_available: true,
    },
    observations: [
      { category: '语音模型判断', text: '语音模块本次未完成。' },
      { category: 'EEG 模型判断', text: 'EEG 模型将当前样本判为 archive_MDD。' },
      { category: 'EEG 特征贡献', text: '按频段汇总的贡献：alpha 为正向。' },
    ],
    cross_modal: {
      hypothetical: true,
      warning: '假设性双模态配对：两份样本没有真实受试者配对关系，不代表同一真实受试者。',
      can_observe: ['各自结果'],
      cannot_infer: [
        '不能把 PT 与 archive_MDD 当作同一疾病类别，也不能宣称两个结果一致或相互验证。',
        '不能计算融合分数、联合概率或跨模态诊断结论。',
      ],
      descriptive: '语音侧不可用；EEG 侧为 archive_MDD。两侧结果独立，不能据此判断一致性。',
    },
    limitations: [
      'EEG 标签来自数据集档案字段，不等于临床诊断。',
      '两个模型分数均未经校准，不是患病概率。',
    ],
    disclaimer: '本页所有内容为研究性分析，不构成临床诊断、疾病概率或治疗建议。',
  }
}

function buildResult() {
  return {
    overall_status: 'partial',
    analyzed_at: '2026-11-28T02:00:00+00:00',
    eeg: {
      module: 'eeg',
      status: 'success',
      sample_id: 'EEG-01',
      predicted_label: 'archive_MDD',
      model_score: -1.2345678,
      score_description: '模型决策分数，不是患病概率。',
      score_range: [-6, 6],
      quality: {
        n_scalp_channels_used: 19,
        n_epochs_clean: 150,
        n_epochs_total: 150,
        epoch_sec: 2,
        artifact_fraction: 0,
        duration_sec: 300,
      },
      visualization: buildEegVisualization(),
      explanation: buildEegExplanation(),
      source_note: 'NEMAR nm000114',
      // 内部字段用于确认前端不会渲染
      internal_subject_id: 'sub-EXAMPLE01',
      archive_label_of_record: 'archive_MDD',
    },
    voice: {
      module: 'voice',
      status: 'failed',
      sample_id: 'VOICE-NA',
      predicted_label: null,
      model_score: null,
      score_description: '',
      quality: {},
      visualization: {},
      source_note: 'Androids V2',
      error: { code: 'MODEL_MISSING', message: '语音模块暂未就绪：缺少模型与音频' },
    },
    analysis: buildAnalysis(false),
  }
}

function makeRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/analysis', component: { template: '<div />' } },
      { path: '/report', component: ReportView },
    ],
  })
  router.push('/report')
  return router
}

async function mountReport(result = buildResult()) {
  state.result = result
  const router = makeRouter()
  await router.isReady()
  const wrapper = mount(ReportView, { global: { plugins: [router] } })
  return wrapper
}

function expectNoProbabilityClaim(text) {
  const indices = []
  for (let i = text.indexOf('患病概率'); i >= 0; i = text.indexOf('患病概率', i + 1)) {
    indices.push(i)
  }
  expect(indices.length).toBeGreaterThan(0)
  for (const index of indices) {
    const prefix = text.slice(Math.max(0, index - 8), index)
    expect(prefix).toMatch(/不是|不构成|不生成/)
  }
}

beforeEach(() => {
  state.result = null
})

describe('ReportView（综合报告页）', () => {
  it('报告整合为 5 个主要区域，原有可视化全部保留', async () => {
    const wrapper = await mountReport()
    const sections = wrapper.findAll('[data-test^="section-"]')
    expect(sections.map((s) => s.attributes('data-test'))).toEqual([
      'section-summary',
      'section-voice-analysis',
      'section-eeg-analysis',
      'section-visualization',
      'section-limitations',
    ])
    expect(sections).toHaveLength(5)
  })

  it('研究性分析展示特征贡献与局限性，底部提示科学有效性', async () => {
    const wrapper = await mountReport()
    expect(wrapper.find('[data-test="analysis-observations"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="contributions-eeg-mdd"]').text()).toContain('C3 · beta 相对功率')
    expect(wrapper.find('[data-test="eeg-band-contributions"]').text()).toContain('alpha')
    expect(wrapper.find('[data-test="section-eeg-analysis"]').text()).toContain('archive_MDD')
    expect(wrapper.find('[data-test="pairing-warning"]').exists()).toBe(false)
    const validityFooter = wrapper.find('[data-test="eeg-scientific-validity-notice"]')
    expect(validityFooter.exists()).toBe(true)
    expect(validityFooter.text()).toContain('科学有效性提示')
    expect(validityFooter.text()).toContain('不用于个体风险判断或临床诊断')
    expect(wrapper.find('[data-test="section-limitations"]').text()).toContain('标签空间')
    expect(wrapper.find('[data-test="disclaimer"]').text()).toContain('不构成临床诊断')
    // 不生成任何未经支持的个体化临床判断
    expect(wrapper.text()).not.toContain('可能患有')
    expect(wrapper.text()).not.toMatch(/综合患病概率\s*[:：=]\s*\d/)
  })

  it('EEG 真实数据渲染：19 导联波形与四频段功率', async () => {
    const wrapper = await mountReport()
    const eegSvg = wrapper.find('[data-test="eeg-waveform-svg"]')
    expect(eegSvg.exists()).toBe(true)
    // 19 条导联折线
    expect(eegSvg.findAll('polyline')).toHaveLength(19)
    const bandSvg = wrapper.find('[data-test="band-power-svg"]')
    expect(bandSvg.exists()).toBe(true)
    expect(bandSvg.findAll('rect')).toHaveLength(4)
    const bandText = bandSvg.text()
    expect(bandText).toContain('0.280')
    expect(bandText).toContain('0.320')
    expect(bandText).toContain('Delta')
    expect(bandText).toContain('Beta')
  })

  it('模块结果卡片展示真实预测与模型分数，且分数不被称为患病概率', async () => {
    const wrapper = await mountReport()
    const text = wrapper.text()
    const eegCard = wrapper.find('[data-test="result-card-eeg"]')
    expect(eegCard.text()).toContain('MDD（数据集档案标签）')
    expect(eegCard.find('[data-test="model-score"]').text()).toBe('-1.235')
    expect(eegCard.text()).toContain('决策分数')
    expect(text).toContain('不是患病概率')
    expectNoProbabilityClaim(text)
  })

  it('语音缺失时展示简洁未就绪状态，不使用假图或假分数', async () => {
    const wrapper = await mountReport()
    const text = wrapper.text()
    expect(wrapper.find('[data-test="voice-waveform-placeholder"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="voice-spectrogram-placeholder"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="chart-voice-waveform"] svg').exists()).toBe(false)
    expect(wrapper.find('[data-test="chart-voice-spectrogram"] canvas').exists()).toBe(false)
    expect(text).toContain('语音模块暂未就绪')
    expect(wrapper.find('[data-test="partial-banner"]').exists()).toBe(true)
    // 语音卡片不得出现分数
    expect(wrapper.find('[data-test="result-card-voice"] [data-test="model-score"]').exists()).toBe(
      false,
    )
  })

  it('贡献默认 Top 3 并可展开全部；图表分组可收起；EEG 时长口径正确', async () => {
    const wrapper = await mountReport()
    const eegBox = wrapper.find('[data-test="contributions-eeg-mdd"]')
    expect(eegBox.findAll('.contribution-item')).toHaveLength(5)
    const more = eegBox.find('[data-test="toggle-more"]')
    expect(more.exists()).toBe(true)
    expect(more.text()).toContain('显示全部 5')
    await more.trigger('click')
    expect(eegBox.find('[data-test="toggle-more"]').text()).toContain('收起')

    const voiceToggle = wrapper.find('[data-test="toggle-voice-charts"]')
    expect(voiceToggle.text()).toContain('收起语音图表')
    await voiceToggle.trigger('click')
    expect(wrapper.find('[data-test="toggle-voice-charts"]').text()).toContain('展开语音图表')

    const duration = wrapper.find('[data-test="eeg-duration"]').text()
    expect(duration).toContain('300')
    expect(duration).toContain('前 10 秒')
    expect(duration).toContain('2 秒干净分段')
  })

  it('不泄露内部受试者编号、文件路径、JSON 或 API 信息', async () => {
    const wrapper = await mountReport()
    const text = wrapper.text()
    const html = wrapper.html()
    expect(text).not.toMatch(/sub-(HS|MDDS)/)
    expect(text).not.toContain('internal_subject_id')
    expect(text).not.toContain('archive_label_of_record')
    expect(html).not.toMatch(/D:\\|C:\\/)
    expect(text).not.toContain('{"')
    expect(text).not.toMatch(/127\.0\.0\.1|localhost|\/api\//)
  })

  it('两个模块结果独立并列，不生成融合结论', async () => {
    const wrapper = await mountReport()
    const text = wrapper.text()
    expect(wrapper.find('[data-test="result-card-voice"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="result-card-eeg"]').exists()).toBe(true)
    expect(text).toContain('两模型来自不同数据集与标签空间')
    expect(wrapper.find('[data-test="pairing-warning"]').exists()).toBe(false)
    expect(text).toContain('两个模块结果独立')
    // 不出现任何“综合患病概率 = 数值”式的融合输出
    expect(text).not.toMatch(/综合患病概率\s*[:：=]\s*\d/)
  })

  it('提供浏览器打印导出入口，且导出控件自身不进入打印内容', async () => {
    const printSpy = vi.spyOn(window, 'print').mockImplementation(() => {})
    const wrapper = await mountReport()
    const button = wrapper.find('[data-test="export-pdf"]')
    expect(button.exists()).toBe(true)
    expect(button.text()).toContain('导出 PDF')
    expect(wrapper.find('.report-toolbar').classes()).toContain('no-print')

    await button.trigger('click')
    expect(printSpy).toHaveBeenCalledTimes(1)
    printSpy.mockRestore()
  })

  it('模块超时时展示可理解的失败信息，不展示假分数', async () => {
    const result = buildResult()
    result.voice.error = { code: 'TIMEOUT', message: '模块分析超时' }
    const wrapper = await mountReport(result)
    const voiceCard = wrapper.find('[data-test="result-card-voice"]')
    expect(voiceCard.text()).toContain('超时')
    expect(voiceCard.find('[data-test="model-score"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="voice-waveform-placeholder"]').exists()).toBe(true)
  })

  it('语音成功时渲染语音波形与频谱（仅 UI 渲染测试，非真实语音推理）', async () => {
    const result = buildResult()
    result.overall_status = 'complete'
    result.analysis = buildAnalysis(true)
    result.voice = {
      module: 'voice',
      status: 'success',
      sample_id: 'VOICE-01',
      predicted_label: 'PT',
      model_score: 63.2,
      score_description: '模型输出分数，不是患病概率。',
      quality: { status: 'ok', duration_sec: 6.2, sample_rate: 16000, rms_dbfs: -27.4, clipping_ratio: 0 },
      explanation: buildVoiceExplanation(),
      visualization: {
        waveform: {
          sample_rate_hz: 16000,
          times_sec: [0, 0.5, 1.0, 1.5, 2.0],
          amplitude: [0.1, -0.2, 0.3, 0.0, -0.1],
        },
        spectrogram: {
          freqs_hz: [0, 100, 200],
          times_sec: [0, 0.1],
          power_db: [
            [-40, -30],
            [-50, -20],
            [-60, -10],
          ],
        },
      },
      source_note: 'Androids V2',
    }
    const wrapper = await mountReport(result)
    expect(wrapper.find('[data-test="chart-voice-waveform"] svg').exists()).toBe(true)
    expect(wrapper.find('[data-test="chart-voice-spectrogram"] canvas').exists()).toBe(true)
    expect(wrapper.find('[data-test="voice-waveform-placeholder"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="result-card-voice"] [data-test="model-score"]').text()).toBe('63.2')
    expect(wrapper.find('[data-test="contributions-pt"]').text()).toContain('MFCC 4 均值')
    expect(wrapper.findAll('[data-test^="section-"]')).toHaveLength(5)
  })

  it('无结果时给出明确空状态而非伪造报告', async () => {
    state.result = null
    const router = makeRouter()
    await router.isReady()
    const wrapper = mount(ReportView, { global: { plugins: [router] } })
    expect(wrapper.text()).toContain('暂无分析结果')
    expect(wrapper.findAll('[data-test^="section-"]')).toHaveLength(0)
  })
})
