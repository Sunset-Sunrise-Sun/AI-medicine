import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ReportView from '../src/views/ReportView.vue'
import { state } from '../src/store'

// 真实后端联调测试：仅在设置 LIVE_API_BASE 时运行（需先启动 FastAPI）。
// 例：$env:LIVE_API_BASE='http://127.0.0.1:8000'; npm test
const BASE = process.env.LIVE_API_BASE
const maybe = BASE ? describe : describe.skip

maybe('真实后端联调（LIVE_API_BASE）', () => {
  it('真实 API 结果可渲染为报告：19 导联波形 + 四频段功率 + 真实分数', async () => {
    const response = await fetch(`${BASE}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ eeg_sample_id: 'EEG-01' }),
    })
    expect(response.ok).toBe(true)
    const result = await response.json()
    expect(result.eeg.status).toBe('success')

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
    expect(
      wrapper.find('[data-test="result-card-eeg"] [data-test="model-score"]').text(),
    ).toBe(result.eeg.model_score.toFixed(3))
    expect(wrapper.text()).toContain('语音模块暂未就绪')
    expect(wrapper.text()).not.toMatch(/sub-(HS|MDDS)/)
  })
})
