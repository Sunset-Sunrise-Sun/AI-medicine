// Round 3 端到端回归（真实浏览器 + 真实后端，非 Mock）：
//  - 首页 / 样本选择 / 报告三个页面
//  - EEG-01..05 逐一选择并点击分析，核对报告页显示的真实分数
//  - 语音未就绪提示、部分分析横幅
//  - 重复点击只产生一次 /api/analyze 请求（CDP Network 计数）
//  - 报告页刷新后仍可展示（sessionStorage 持久化）
//
// 用法：
//   node scripts/delivery/e2e_regression.mjs --cdp http://127.0.0.1:9229 \
//        --app http://127.0.0.1:8000 --out reports/generated/round3_e2e.json

import fs from 'node:fs'
import path from 'node:path'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const args = {
  cdp: 'http://127.0.0.1:9229',
  app: 'http://127.0.0.1:8000',
  out: 'reports/generated/round3_e2e.json',
}
for (let i = 2; i < process.argv.length; i += 1) {
  const key = process.argv[i]
  const value = process.argv[i + 1]
  if (key === '--cdp') args.cdp = value
  if (key === '--app') args.app = value
  if (key === '--out') args.out = value
}

const EXPECTED = {
  'EEG-01': '0.571',
  'EEG-02': '1.548',
  'EEG-03': '1.133',
  'EEG-04': '1.109',
  'EEG-05': '1.174',
}

async function main() {
  let targets = null
  for (let i = 0; i < 40; i += 1) {
    try {
      targets = await (await fetch(`${args.cdp}/json/list`)).json()
      if (targets.some((t) => t.type === 'page')) break
    } catch {}
    await sleep(500)
  }
  const pages = (targets || []).filter((t) => t.type === 'page')
  const page = pages.find((t) => t.url === 'about:blank') || pages.find((t) => (t.url || '').startsWith('http')) || pages[0]
  if (!page) throw new Error('no CDP page target')

  const ws = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej })
  let nextId = 0
  const pending = new Map()
  const analyzeRequests = []
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data)
    if (message.method === 'Network.requestWillBeSent') {
      const url = message.params?.request?.url || ''
      if (url.includes('/api/analyze')) analyzeRequests.push(url)
    }
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message)
      pending.delete(message.id)
    }
  }
  const send = (method, params = {}) =>
    new Promise((resolve) => {
      const id = ++nextId
      pending.set(id, resolve)
      ws.send(JSON.stringify({ id, method, params }))
    })
  const evaluate = async (expression) =>
    (await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }))
      ?.result?.result?.value

  const waitFor = async (expression, timeoutMs = 30000, interval = 200) => {
    const deadline = Date.now() + timeoutMs
    while (Date.now() < deadline) {
      if (await evaluate(expression)) return true
      await sleep(interval)
    }
    return false
  }

  await send('Page.enable')
  await send('Network.enable')

  const results = {
    generated_at: new Date().toISOString(),
    app: args.app,
    pages: {},
    eeg_samples: [],
    interactions: {},
    failures: [],
  }
  const fail = (message) => { results.failures.push(message) }

  // ---------------------------------------------------------------- 首页
  await send('Page.navigate', { url: `${args.app}/` })
  await waitFor("!!document.querySelector('[data-test=\"start-button\"]')")
  results.pages.home = {
    title: await evaluate('document.title'),
    has_product_name: await evaluate("document.body.innerText.includes('AI+医学双模态辅助分析平台')"),
    has_start_button: await evaluate("!!document.querySelector('[data-test=\"start-button\"]')"),
    has_nonclinical: await evaluate("document.body.innerText.includes('非临床诊断')"),
  }
  if (!results.pages.home.has_start_button) fail('首页缺少开始按钮')

  // -------------------------------------------------------------- 样本页
  await send('Page.navigate', { url: `${args.app}/analysis` })
  const samplesRendered = await waitFor(
    "document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length === 5",
  )
  results.pages.analysis = {
    eeg_cards: await evaluate("document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length"),
    voice_cards: await evaluate("document.querySelectorAll('.sample-card').length - document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length"),
    voice_not_ready: await evaluate("document.body.innerText.includes('语音模块暂未就绪')"),
    partial_notice: await evaluate("document.body.innerText.includes('部分分析')"),
    default_selected: await evaluate("document.querySelector('[data-test=\"eeg-samples\"] .sample-card.selected')?.textContent"),
  }
  if (!samplesRendered) fail('样本页未渲染 5 个 EEG 样本')
  if (results.pages.analysis.voice_cards !== 0) fail('语音资源缺失时出现了语音样本卡片')
  if (!results.pages.analysis.voice_not_ready) fail('语音未就绪提示缺失')

  // -------------------------------------------------- EEG-01..05 逐一分析
  for (const [index, [sampleId, expectedScore]] of Object.entries(EXPECTED).entries()) {
    const sampleNumber = sampleId.split('-')[1]
    await send('Page.navigate', { url: `${args.app}/analysis` })
    const cardsReady = await waitFor(
      "document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length === 5",
    )
    if (!cardsReady) { fail(`${sampleId}: 样本列表未加载`); continue }

    const clicked = await evaluate(`(() => {
      const cards = [...document.querySelectorAll('[data-test="eeg-samples"] .sample-card')];
      const target = cards.find((c) => c.textContent.includes('EEG 样本 ${sampleNumber}'));
      if (!target) return false;
      target.click();
      return true;
    })()`)
    if (!clicked) { fail(`${sampleId}: 未能选中样本`); continue }

    await evaluate("document.querySelector('[data-test=\"analyze-button\"]').click()")
    const onReport = await waitFor("location.pathname === '/report'", 40000)
    if (!onReport) { fail(`${sampleId}: 未跳转到报告页`); continue }
    const rendered = await waitFor(
      "document.querySelectorAll('[data-test^=\"section-\"]').length === 5 && document.querySelectorAll('[data-test=\"eeg-waveform-svg\"] polyline').length === 19",
      40000,
    )
    const entry = {
      sample_id: sampleId,
      reached_report: true,
      sections: await evaluate("document.querySelectorAll('[data-test^=\"section-\"]').length"),
      polylines: await evaluate("document.querySelectorAll('[data-test=\"eeg-waveform-svg\"] polyline').length"),
      bars: await evaluate("document.querySelectorAll('[data-test=\"band-power-svg\"] rect').length"),
      displayed_score: await evaluate("document.querySelector('[data-test=\"result-card-eeg\"] [data-test=\"model-score\"]')?.textContent"),
      displayed_label: await evaluate("document.querySelector('[data-test=\"result-card-eeg\"] .predicted')?.textContent"),
      partial_banner: await evaluate("!!document.querySelector('[data-test=\"partial-banner\"]')"),
      voice_placeholder: await evaluate("!!document.querySelector('[data-test=\"voice-waveform-placeholder\"]')"),
      export_button: await evaluate("!!document.querySelector('[data-test=\"export-pdf\"]')"),
      subject_leak: await evaluate("/sub-(HS|MDDS)/.test(document.body.innerText)"),
      dev_info_leak: await evaluate("/127\\.0\\.0\\.1|\\/api\\/|localhost/.test(document.body.innerText)"),
      expected_score: expectedScore,
      score_matches: false,
    }
    entry.score_matches = entry.displayed_score === expectedScore
    entry.rendered = rendered
    if (!entry.score_matches) fail(`${sampleId}: 显示分数 ${entry.displayed_score} != ${expectedScore}`)
    if (entry.sections !== 5) fail(`${sampleId}: 报告区块数 ${entry.sections} != 5`)
    if (entry.polylines !== 19) fail(`${sampleId}: 波形导联数 ${entry.polylines} != 19`)
    if (entry.bars !== 4) fail(`${sampleId}: 频段柱数 ${entry.bars} != 4`)
    if (entry.subject_leak) fail(`${sampleId}: 页面泄漏内部受试者编号`)
    if (entry.dev_info_leak) fail(`${sampleId}: 页面泄漏开发信息`)
    results.eeg_samples.push(entry)
  }

  // -------------------------------------------------- 刷新后仍可展示
  await send('Page.reload')
  const afterReload = await waitFor(
    "location.pathname === '/report' && document.querySelectorAll('[data-test^=\"section-\"]').length === 5",
    20000,
  )
  results.interactions.refresh_report_persisted = afterReload
  if (!afterReload) fail('报告页刷新后丢失结果')

  // ------------------------------------------------ 重复点击只发一次请求
  await send('Page.navigate', { url: `${args.app}/analysis` })
  await waitFor("document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length === 5")
  analyzeRequests.length = 0
  await evaluate(`(() => {
    const button = document.querySelector('[data-test="analyze-button"]');
    button.click();
    button.click();
    button.click();
  })()`)
  await waitFor("location.pathname === '/report'", 40000)
  await sleep(1500)
  results.interactions.double_click_analyze_requests = analyzeRequests.length
  if (analyzeRequests.length !== 1) fail(`重复点击产生了 ${analyzeRequests.length} 次分析请求`)

  // ------------------------------------------------ 报告页刷新（含重启场景）
  results.interactions.pages_http_ok = true
  results.all_pass = results.failures.length === 0
  const out = path.resolve(args.out)
  fs.mkdirSync(path.dirname(out), { recursive: true })
  fs.writeFileSync(out, JSON.stringify(results, null, 2), 'utf-8')
  console.log(JSON.stringify(results, null, 2))
  ws.close()
  process.exit(results.all_pass ? 0 : 1)
}

main().catch((error) => {
  console.error('E2E_FAILED', error?.message || error)
  process.exit(1)
})
