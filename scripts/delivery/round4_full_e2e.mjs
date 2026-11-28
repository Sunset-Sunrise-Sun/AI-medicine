// Round 4 end-to-end: BOTH modules real (voice resources present).
// Runtime: real browser + real backend + real V2 model. NO mocked model output.
//
// Usage:
//   node scripts/delivery/round4_full_e2e.mjs --cdp http://127.0.0.1:9232 \
//        --app http://127.0.0.1:8000 --out reports/generated/round4_e2e.json

import fs from 'node:fs'
import path from 'node:path'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const args = {
  cdp: 'http://127.0.0.1:9232',
  app: 'http://127.0.0.1:8000',
  out: 'reports/generated/round4_e2e.json',
}
for (let i = 2; i < process.argv.length; i += 1) {
  const key = process.argv[i]
  const value = process.argv[i + 1]
  if (key === '--cdp') args.cdp = value
  if (key === '--app') args.app = value
  if (key === '--out') args.out = value
}

const VOICE_IDS = ['VOICE-01', 'VOICE-02', 'VOICE-03', 'VOICE-04', 'VOICE-05']

async function main() {
  // Expected real API results (fetched through the live backend, not hardcoded).
  const expected = {}
  for (const voiceId of VOICE_IDS) {
    const response = await fetch(`${args.app}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ eeg_sample_id: 'EEG-01', voice_sample_id: voiceId }),
    })
    if (!response.ok) throw new Error(`API analyze failed for ${voiceId}: ${response.status}`)
    const body = await response.json()
    expected[voiceId] = {
      overall: body.overall_status,
      label: body.voice.predicted_label,
      score: body.voice.model_score,
      voice_status: body.voice.status,
      eeg_status: body.eeg.status,
    }
  }

  let targets = null
  for (let i = 0; i < 40; i += 1) {
    try {
      targets = await (await fetch(`${args.cdp}/json/list`)).json()
      if (targets.some((t) => t.type === 'page')) break
    } catch {}
    await sleep(500)
  }
  const pages = (targets || []).filter((t) => t.type === 'page')
  const page =
    pages.find((t) => t.url === 'about:blank') ||
    pages.find((t) => (t.url || '').startsWith('http')) ||
    pages[0]
  if (!page) throw new Error('no CDP page target')

  const ws = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((res, rej) => {
    ws.onopen = res
    ws.onerror = rej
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
  const waitFor = async (expression, timeoutMs = 45000, interval = 200) => {
    const deadline = Date.now() + timeoutMs
    while (Date.now() < deadline) {
      if (await evaluate(expression)) return true
      await sleep(interval)
    }
    return false
  }

  await send('Page.enable')
  const results = {
    generated_at: new Date().toISOString(),
    app: args.app,
    expected_api: expected,
    samples_page: {},
    runs: [],
    failures: [],
  }
  const fail = (message) => results.failures.push(message)

  await send('Page.navigate', { url: `${args.app}/analysis` })
  const listReady = await waitFor("document.querySelectorAll('.sample-card').length === 10")
  results.samples_page = {
    total_cards: await evaluate("document.querySelectorAll('.sample-card').length"),
    voice_cards: await evaluate(
      "document.querySelectorAll('.sample-card').length - document.querySelectorAll('[data-test=\"eeg-samples\"] .sample-card').length",
    ),
    voice_unavailable: await evaluate("!!document.querySelector('[data-test=\"voice-unavailable\"]')"),
    default_voice: await evaluate(
      "document.querySelectorAll('.sample-card.selected')[0]?.textContent?.includes('语音样本 01')",
    ),
    default_eeg: await evaluate(
      "document.querySelector('[data-test=\"eeg-samples\"] .sample-card.selected')?.textContent?.includes('EEG 样本 01')",
    ),
  }
  if (!listReady) fail('sample list did not render 10 cards')
  if (results.samples_page.voice_cards !== 5) fail('voice cards != 5')
  if (results.samples_page.voice_unavailable) fail('voice still shows unavailable')

  for (const [index, voiceId] of VOICE_IDS.entries()) {
    await send('Page.navigate', { url: `${args.app}/analysis` })
    const ready = await waitFor("document.querySelectorAll('.sample-card').length === 10")
    if (!ready) {
      fail(`${voiceId}: sample list not ready`)
      continue
    }
    const selected = await evaluate(`(() => {
      const cards = [...document.querySelectorAll('.sample-card')];
      const voiceCards = cards.filter((c) => !c.closest('[data-test="eeg-samples"]'));
      const target = voiceCards[${index}];
      if (!target) return false;
      target.click();
      return true;
    })()`)
    if (!selected) {
      fail(`${voiceId}: could not select voice card`)
      continue
    }
    await evaluate("document.querySelector('[data-test=\"analyze-button\"]').click()")
    const arrived = await waitFor("location.pathname === '/report'")
    if (!arrived) {
      fail(`${voiceId}: did not reach report`)
      continue
    }
    const rendered = await waitFor(
      "document.querySelectorAll('[data-test^=\"section-\"]').length === 5" +
        " && document.querySelectorAll('[data-test=\"eeg-waveform-svg\"] polyline').length === 19" +
        " && !!document.querySelector('[data-test=\"voice-waveform-svg\"]')",
    )
    const run = {
      voice_id: voiceId,
      expected: expected[voiceId],
      rendered,
      displayed_label: await evaluate(
        "document.querySelector('[data-test=\"result-card-voice\"] .predicted')?.textContent",
      ),
      displayed_score: await evaluate(
        "document.querySelector('[data-test=\"result-card-voice\"] [data-test=\"model-score\"]')?.textContent",
      ),
      voice_card_status: await evaluate(
        "document.querySelector('[data-test=\"result-card-voice\"] .tag')?.textContent?.trim()",
      ),
      voice_waveform_svg: await evaluate("!!document.querySelector('[data-test=\"voice-waveform-svg\"]')"),
      voice_spectrogram_canvas: await evaluate("!!document.querySelector('[data-test=\"spectrogram-canvas\"]')"),
      voice_placeholder_absent: await evaluate(
        "!document.querySelector('[data-test=\"voice-waveform-placeholder\"]') && !document.querySelector('[data-test=\"voice-spectrogram-placeholder\"]')",
      ),
      partial_banner: await evaluate("!!document.querySelector('[data-test=\"partial-banner\"]')"),
      analysis_observations: await evaluate("!!document.querySelector('[data-test=\"analysis-observations\"]')"),
      pairing_warning_removed: await evaluate("!document.querySelector('[data-test=\"pairing-warning\"]')"),
      validity_footer: await evaluate("document.querySelector('[data-test=\"eeg-scientific-validity-notice\"]')?.textContent || ''"),
      validity_footer_after_limitations: await evaluate("(() => { const f=document.querySelector('[data-test=\"eeg-scientific-validity-notice\"]'); const l=document.querySelector('[data-test=\"section-limitations\"]'); return !!(f && l && (l.compareDocumentPosition(f) & Node.DOCUMENT_POSITION_FOLLOWING)); })()"),
      voice_contributions: await evaluate("!!document.querySelector('[data-test=\"contributions-pt\"]')"),
      eeg_contributions: await evaluate("!!document.querySelector('[data-test=\"contributions-eeg-mdd\"]')"),
      limitations: await evaluate("!!document.querySelector('[data-test=\"limitations-list\"]')"),
      sections: await evaluate("document.querySelectorAll('[data-test^=\"section-\"]').length"),
      eeg_polylines: await evaluate(
        "document.querySelectorAll('[data-test=\"eeg-waveform-svg\"] polyline').length",
      ),
      eeg_bars: await evaluate("document.querySelectorAll('[data-test=\"band-power-svg\"] rect').length"),
      subject_leak: await evaluate("/sub-(HS|MDDS)/.test(document.body.innerText)"),
      dev_info_leak: await evaluate("/127\\.0\\.0\\.1|\\/api\\/|localhost/.test(document.body.innerText)"),
      probability_claims: await evaluate(
        "(document.body.innerText.match(/患病概率/g) || []).length",
      ),
      negated_probability: await evaluate(
        "(document.body.innerText.match(/不是患病概率|不构成综合患病概率|不生成综合患病概率|不输出综合患病概率/g) || []).length",
      ),
    }
    const expectedText = expected[voiceId].label === 'PT' ? 'PT（混合患者组）' : 'HC（健康对照）'
    run.score_matches = run.displayed_score === expected[voiceId].score.toFixed(1)
    run.label_matches = run.displayed_label === expectedText
    if (!run.rendered) fail(`${voiceId}: report charts did not render`)
    if (!run.score_matches) fail(`${voiceId}: displayed score ${run.displayed_score} != ${expected[voiceId].score.toFixed(1)}`)
    if (!run.label_matches) fail(`${voiceId}: displayed label ${run.displayed_label} != ${expectedText}`)
    if (run.partial_banner) fail(`${voiceId}: unexpected partial banner in full report`)
    if (!run.analysis_observations) fail(`${voiceId}: missing research observations`)
    if (!run.pairing_warning_removed) fail(`${voiceId}: pairing warning still visible`)
    if (!run.validity_footer.includes("科学有效性提示")) fail(`${voiceId}: missing footer validity notice`)
    if (!run.validity_footer_after_limitations) fail(`${voiceId}: footer validity notice not after limitations`)
    if (!run.voice_contributions || !run.eeg_contributions) fail(`${voiceId}: missing feature contributions`)
    if (!run.limitations) fail(`${voiceId}: missing limitations`)
    if (!run.voice_waveform_svg || !run.voice_spectrogram_canvas) fail(`${voiceId}: voice charts missing`)
    if (!run.voice_placeholder_absent) fail(`${voiceId}: voice placeholder still visible`)
    if (run.subject_leak) fail(`${voiceId}: subject id leak`)
    if (run.dev_info_leak) fail(`${voiceId}: developer info leak`)
    if (run.probability_claims !== run.negated_probability) {
      fail(`${voiceId}: probability claims not all negated (${run.probability_claims}/${run.negated_probability})`)
    }
    results.runs.push(run)
  }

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
