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
        artifact_fraction: 0,
        duration_sec: 300,
      },
      visualization: buildEegVisualization(),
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
  it('严格按冻结顺序展示五项固定内容，且不增加其他图表', async () => {
    const wrapper = await mountReport()
    const sections = wrapper.findAll('[data-test^="section-"]')
    expect(sections.map((s) => s.attributes('data-test'))).toEqual([
      'section-summary',
      'section-voice-waveform',
      'section-voice-spectrogram',
      'section-eeg-waveform',
      'section-eeg-bandpower',
    ])
    // 报告页只存在这 5 个图表/摘要区块，无额外图表
    expect(sections).toHaveLength(5)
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
    expect(wrapper.find('[data-test="section-voice-waveform"] svg').exists()).toBe(false)
    expect(wrapper.find('[data-test="section-voice-spectrogram"] canvas').exists()).toBe(false)
    expect(text).toContain('语音模块暂未就绪')
    expect(wrapper.find('[data-test="partial-banner"]').exists()).toBe(true)
    // 语音卡片不得出现分数
    expect(wrapper.find('[data-test="result-card-voice"] [data-test="model-score"]').exists()).toBe(
      false,
    )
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
    expect(text).toContain('两项结果来自不同数据来源与不同标签空间')
    expect(text).toContain('不生成综合患病概率')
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
    result.voice = {
      module: 'voice',
      status: 'success',
      sample_id: 'VOICE-01',
      predicted_label: 'PT',
      model_score: 63.2,
      score_description: '模型输出分数，不是患病概率。',
      quality: { status: 'ok', duration_sec: 6.2, sample_rate: 16000, rms_dbfs: -27.4, clipping_ratio: 0 },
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
    expect(wrapper.find('[data-test="section-voice-waveform"] svg').exists()).toBe(true)
    expect(wrapper.find('[data-test="section-voice-spectrogram"] canvas').exists()).toBe(true)
    expect(wrapper.find('[data-test="voice-waveform-placeholder"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="result-card-voice"] [data-test="model-score"]').text()).toBe('63.2')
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
