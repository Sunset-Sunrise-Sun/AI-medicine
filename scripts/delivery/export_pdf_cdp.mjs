// 通过浏览器打印生成报告 PDF（真实浏览器 + CDP Page.printToPDF）。
//
// 用法（先启动后端与无头 Edge）：
//   node scripts/delivery/export_pdf_cdp.mjs \
//     --cdp http://127.0.0.1:9223 \
//     --app http://127.0.0.1:8000 \
//     --eeg EEG-01 \
//     --out reports/generated/pdf/round3_partial_report.pdf
//
// 该脚本不做任何数据替换：它在 /analysis 点击「开始综合分析」，等待真实后端
// 返回后，对 /report 执行浏览器打印样式导出。

import fs from 'node:fs'
import path from 'node:path'

function parseArgs(argv) {
  const args = {
    cdp: 'http://127.0.0.1:9223',
    app: 'http://127.0.0.1:8000',
    eeg: 'EEG-01',
    out: 'reports/generated/pdf/report.pdf',
  }
  for (let i = 2; i < argv.length; i += 1) {
    const key = argv[i]
    const value = argv[i + 1]
    if (key === '--cdp') args.cdp = value
    else if (key === '--app') args.app = value
    else if (key === '--eeg') args.eeg = value
    else if (key === '--out') args.out = value
  }
  return args
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function main() {
  const args = parseArgs(process.argv)
  let targets = null
  for (let i = 0; i < 40; i += 1) {
    try {
      targets = await (await fetch(`${args.cdp}/json/list`)).json()
      if (targets.some((t) => t.type === 'page')) break
    } catch {
      /* browser starting */
    }
    await sleep(500)
  }
  const pages = (targets || []).filter((t) => t.type === 'page')
  const page =
    pages.find((t) => t.url === 'about:blank') ||
    pages.find((t) => (t.url || '').startsWith('http')) ||
    pages[0]
  if (!page) throw new Error('no CDP page target')

  const ws = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    ws.onopen = resolve
    ws.onerror = reject
  })
  let nextId = 0
  const pending = new Map()
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data)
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

  await send('Page.enable')
  await send('Page.navigate', { url: `${args.app}/analysis?eeg=${args.eeg}` })

  // 选择目标 EEG 样本（默认 EEG-01 已是选中态，这里显式点击以覆盖其他样本）
  let ready = false
  for (let i = 0; i < 80; i += 1) {
    const cards = (await evaluate("document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length")) || 0
    if (cards >= 5) {
      await evaluate(`(() => {
        const target = '${args.eeg}';
        const cards = [...document.querySelectorAll('[data-test="eeg-samples"] .sample-card')];
        const index = cards.findIndex((c) => c.textContent.includes(target.replace('EEG-', 'EEG 样本 ')));
        if (index >= 0) cards[index].click();
      })()`)
      ready = true
      break
    }
    await sleep(250)
  }
  if (!ready) throw new Error('sample list did not render')

  await evaluate("document.querySelector('[data-test=\"analyze-button\"]').click()")
  let arrived = false
  for (let i = 0; i < 160; i += 1) {
    if ((await evaluate('location.pathname')) === '/report') {
      arrived = true
      break
    }
    await sleep(250)
  }
  if (!arrived) throw new Error('analysis did not reach the report page')

  // 等待报告内容与图表渲染完成
  for (let i = 0; i < 80; i += 1) {
    const sections = (await evaluate("document.querySelectorAll('[data-test^=\"section-\"]').length")) || 0
    const polylines = (await evaluate("document.querySelectorAll('[data-test=\"eeg-waveform-svg\"] polyline').length")) || 0
    if (sections === 9 && polylines === 19) break
    await sleep(250)
  }

  // 打印前确认导出控件存在（打印时应被样式隐藏，但 DOM 中仍可验证）
  const exportButton = await evaluate("!!document.querySelector('[data-test=\"export-pdf\"]')")
  const score = await evaluate(
    "document.querySelector('[data-test=\"result-card-eeg\"] [data-test=\"model-score\"]')?.textContent",
  )

  const printed = await send('Page.printToPDF', {
    printBackground: true,
    preferCSSPageSize: true,
    displayHeaderFooter: false,
    paperWidth: 8.27,
    paperHeight: 11.69,
  })
  const base64 = printed?.result?.data
  if (!base64) throw new Error('printToPDF returned no data')

  const outPath = path.resolve(args.out)
  fs.mkdirSync(path.dirname(outPath), { recursive: true })
  fs.writeFileSync(outPath, Buffer.from(base64, 'base64'))

  console.log(
    JSON.stringify(
      {
        ok: true,
        out: outPath,
        bytes: fs.statSync(outPath).size,
        eeg_sample: args.eeg,
        eeg_score_shown: score,
        export_button_in_dom: exportButton,
        url: `${args.app}/report`,
      },
      null,
      2,
    ),
  )
  ws.close()
}

main().catch((error) => {
  console.error('EXPORT_PDF_FAILED', error?.message || error)
  process.exit(1)
})
