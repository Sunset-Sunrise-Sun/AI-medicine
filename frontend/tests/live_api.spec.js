import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ReportView from '../src/views/ReportView.vue'
import { state } from '../src/store'

// 真实后端联调测试：仅在设置 LIVE_API_BASE 时运行（需先启动 FastAPI）。
// 例：$env:LIVE_API_BASE='http://127.0.0.1:8000'; npm test
// Round 4 P2 整改：语音资源已交付，联调用例必须真实覆盖双模块成功链路，
// 不得再用“语音模块暂未就绪”的旧现实作为通过条件。
const BASE = process.env.LIVE_API_BASE
const maybe = BASE ? describe : describe.skip

maybe('真实后端联调（LIVE_API_BASE）', () => {
  it(
    'health 显示语音就绪，且双模块报告真实渲染语音/EEG 图表与分数',
    { timeout: 60000 },
    async () => {
    const healthResponse = await fetch(`${BASE}/api/health`)
    expect(healthResponse.ok).toBe(true)
    const health = await healthResponse.json()
    expect(health.modules.voice.ready).toBe(true)
    expect(health.modules.voice.n_samples).toBe(5)

    const response = await fetch(`${BASE}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        eeg_sample_id: 'EEG-01',
        voice_sample_id: 'VOICE-01',
      }),
    })
    expect(response.ok).toBe(true)
    const result = await response.json()
    expect(result.overall_status).toBe('complete')
    expect(result.eeg.status).toBe('success')
    expect(result.voice.status).toBe('success')
    expect(['PT', 'HC']).toContain(result.voice.predicted_label)
    expect(result.voice.model_score).toBeGreaterThanOrEqual(0)
    expect(result.voice.model_score).toBeLessThanOrEqual(100)

    state.result = result
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: '/', component: { template: '<div />' } },
        { path: '/analysis', component: { template: '<div />' } },
        { path: '/report', component: ReportView },
      ],
    })
    router.push('/report')
    await router.isReady()
    const wrapper = mount(ReportView, { global: { plugins: [router] } })

    expect(wrapper.findAll('[data-test^="section-"]')).toHaveLength(5)
    expect(wrapper.findAll('[data-test="eeg-waveform-svg"] polyline')).toHaveLength(19)
    expect(wrapper.findAll('[data-test="band-power-svg"] rect')).toHaveLength(4)
    expect(wrapper.find('[data-test="voice-waveform-svg"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="spectrogram-canvas"]').exists()).toBe(true)
    expect(result.voice.explanation.available).toBe(true)
    expect(result.voice.explanation.top_positive.length).toBeGreaterThan(0)
    expect(result.eeg.explanation.available).toBe(true)
    expect(result.eeg.explanation.top_positive.length).toBeGreaterThan(0)
    expect(result.analysis.cross_modal.hypothetical).toBe(true)
    expect(wrapper.find('[data-test="pairing-warning"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="eeg-scientific-validity-notice"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="analysis-observations"]').exists()).toBe(true)
    expect(wrapper.find('[data-test="eeg-band-contributions"]').exists()).toBe(true)
    expect(
      wrapper.find('[data-test="result-card-eeg"] [data-test="model-score"]').text(),
    ).toBe(result.eeg.model_score.toFixed(3))
    expect(
      wrapper.find('[data-test="result-card-voice"] [data-test="model-score"]').text(),
    ).toBe(result.voice.model_score.toFixed(1))
    expect(wrapper.text()).not.toContain('语音模块暂未就绪')
    expect(wrapper.text()).not.toContain('部分分析')
    expect(wrapper.text()).not.toMatch(/sub-(HS|MDDS)/)
    },
  )
})
