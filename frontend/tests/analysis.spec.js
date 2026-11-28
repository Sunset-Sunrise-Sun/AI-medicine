import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import AnalysisView from '../src/views/AnalysisView.vue'
import { state } from '../src/store'

const mocks = vi.hoisted(() => ({
  getSamples: vi.fn(),
  analyze: vi.fn(),
}))

vi.mock('../src/api', () => ({
  getSamples: mocks.getSamples,
  analyze: mocks.analyze,
  getHealth: vi.fn(),
}))

const EEG_SAMPLES = {
  ready: true,
  status: 'ready',
  message: null,
  samples: [
    { sample_id: 'EEG-01', display_name: 'EEG 样本 01', description: '闭眼静息态脑电记录' },
    { sample_id: 'EEG-02', display_name: 'EEG 样本 02', description: '闭眼静息态脑电记录' },
    { sample_id: 'EEG-03', display_name: 'EEG 样本 03', description: '闭眼静息态脑电记录' },
    { sample_id: 'EEG-04', display_name: 'EEG 样本 04', description: '闭眼静息态脑电记录' },
    { sample_id: 'EEG-05', display_name: 'EEG 样本 05', description: '闭眼静息态脑电记录' },
  ],
}

const VOICE_NOT_READY = {
  ready: false,
  status: 'not_ready',
  message: '语音模块暂未就绪',
  samples: [],
}

const VOICE_READY = {
  ready: true,
  status: 'ready',
  message: null,
  samples: [
    { sample_id: 'VOICE-01', display_name: '语音样本 01', description: '真实语音演示样本' },
    { sample_id: 'VOICE-02', display_name: '语音样本 02', description: '真实语音演示样本' },
  ],
}

function makeRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/analysis', component: AnalysisView },
      { path: '/report', component: { template: '<div data-test="report-target" />' } },
    ],
  })
  router.push('/analysis')
  return router
}

async function mountAnalysis() {
  const router = makeRouter()
  await router.isReady()
  const wrapper = mount(AnalysisView, { global: { plugins: [router] } })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  state.samples = null
  state.samplesError = ''
  state.error = ''
  state.loading = false
  state.selectedEeg = 'EEG-01'
  state.selectedVoice = null
  state.result = null
  window.sessionStorage.clear()
  mocks.getSamples.mockReset()
  mocks.analyze.mockReset()
})

describe('AnalysisView（样本选择页）', () => {
  it('语音未就绪时不展示虚构样本，并明确提示部分分析', async () => {
    mocks.getSamples.mockResolvedValue({ eeg: EEG_SAMPLES, voice: VOICE_NOT_READY })
    const { wrapper } = await mountAnalysis()
    const text = wrapper.text()

    expect(text).toContain('语音模块暂未就绪')
    expect(text).toContain('部分分析')
    // P2-4: not-ready copy must not claim the voice resources are "not delivered".
    expect(text).toContain('模型或演示音频不可用')
    expect(text).not.toContain('尚未交付')
    expect(wrapper.findAll('[data-test="voice-unavailable"]')).toHaveLength(1)
    // 不出现任何虚构语音样本卡片
    expect(wrapper.findAll('[data-test="eeg-samples"] .sample-card')).toHaveLength(5)
    expect(text).not.toMatch(/语音样本\s*0[1-5]/)
    // 不提前暴露真实标签或内部受试者编号
    expect(text).not.toMatch(/archive_(MDD|HC)/)
    expect(text).not.toMatch(/sub-(HS|MDDS)/)
    expect(wrapper.find('[data-test="analyze-button"]').text()).toContain('开始综合分析')
  })

  it('EEG 五份样本可选，默认选中 EEG-01', async () => {
    mocks.getSamples.mockResolvedValue({ eeg: EEG_SAMPLES, voice: VOICE_NOT_READY })
    const { wrapper } = await mountAnalysis()

    const cards = wrapper.findAll('[data-test="eeg-samples"] .sample-card')
    expect(cards.map((c) => c.text())).toEqual([
      expect.stringContaining('EEG 样本 01'),
      expect.stringContaining('EEG 样本 02'),
      expect.stringContaining('EEG 样本 03'),
      expect.stringContaining('EEG 样本 04'),
      expect.stringContaining('EEG 样本 05'),
    ])
    expect(cards[0].classes()).toContain('selected')
    expect(state.selectedEeg).toBe('EEG-01')

    await cards[2].trigger('click')
    expect(state.selectedEeg).toBe('EEG-03')
    expect(cards[2].classes()).toContain('selected')
  })

  it('点击开始分析调用真实 API 并跳转报告页', async () => {
    mocks.getSamples.mockResolvedValue({ eeg: EEG_SAMPLES, voice: VOICE_NOT_READY })
    mocks.analyze.mockResolvedValue({ overall_status: 'partial', eeg: {}, voice: {} })
    const { wrapper, router } = await mountAnalysis()

    await wrapper.find('[data-test="analyze-button"]').trigger('click')
    await flushPromises()

    expect(mocks.analyze).toHaveBeenCalledTimes(1)
    expect(mocks.analyze).toHaveBeenCalledWith({ eeg_sample_id: 'EEG-01' })
    expect(router.currentRoute.value.path).toBe('/report')
    expect(state.result).toEqual({ overall_status: 'partial', eeg: {}, voice: {} })
  })

  it('语音资源到位后可直接选择语音样本并一起提交', async () => {
    mocks.getSamples.mockResolvedValue({ eeg: EEG_SAMPLES, voice: VOICE_READY })
    mocks.analyze.mockResolvedValue({ overall_status: 'complete', eeg: {}, voice: {} })
    const { wrapper } = await mountAnalysis()

    const cards = wrapper.findAll('.sample-card')
    // 2 voice + 5 EEG
    expect(cards).toHaveLength(7)
    await cards[1].trigger('click') // VOICE-02
    expect(state.selectedVoice).toBe('VOICE-02')

    await wrapper.find('[data-test="analyze-button"]').trigger('click')
    await flushPromises()
    expect(mocks.analyze).toHaveBeenCalledWith({
      eeg_sample_id: 'EEG-01',
      voice_sample_id: 'VOICE-02',
    })
  })

  it('重复点击只发起一次分析请求', async () => {
    mocks.getSamples.mockResolvedValue({ eeg: EEG_SAMPLES, voice: VOICE_NOT_READY })
    let resolveAnalyze
    mocks.analyze.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveAnalyze = resolve
        }),
    )
    const { wrapper } = await mountAnalysis()
    const button = wrapper.find('[data-test="analyze-button"]')
    await button.trigger('click')
    await button.trigger('click')
    await button.trigger('click')
    expect(mocks.analyze).toHaveBeenCalledTimes(1)

    resolveAnalyze({ overall_status: 'partial', eeg: {}, voice: {} })
    await flushPromises()
  })
})
