import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import HomeView from '../src/views/HomeView.vue'

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: HomeView },
      { path: '/analysis', component: { template: '<div />' } },
    ],
  })
}

describe('HomeView（首页）', () => {
  it('只展示产品介绍、双模态说明、开始按钮和非临床提示', async () => {
    const router = makeRouter()
    router.push('/')
    await router.isReady()
    const wrapper = mount(HomeView, { global: { plugins: [router] } })
    const text = wrapper.text()

    expect(text).toContain('AI+医学双模态辅助分析平台')
    expect(text).toContain('语音分析')
    expect(text).toContain('脑电分析')
    expect(text).toContain('PT')
    expect(text).toContain('MDD')
    expect(text).toContain('非临床诊断')

    const start = wrapper.find('[data-test="start-button"]')
    expect(start.exists()).toBe(true)
    expect(start.text()).toContain('开始综合分析')
    expect(start.attributes('href')).toBe('/analysis')

    // 首页不出现开发信息
    expect(text).not.toMatch(/API|JSON|localhost|127\.0\.0\.1|\/api\//)
    expect(text).not.toMatch(/sub-(HS|MDDS)/)
  })
})
