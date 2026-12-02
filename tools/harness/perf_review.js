// Front-end timings per role on a build (HARNESS ONLY, read-only), median of N runs:
//  - cold load: LCP, CLS, request count, JS and image KB (browser cache off)
//  - internal navigation: click a sidebar link → the new page's heading shows (data cache warm)
//  - back to the list: Back → content shown again
//  - interaction delay: the longest event (Event Timing API, local lab value, not field INP)
//   BASE_URL=http://localhost:4173 node tools/harness/perf_review.js <label> [runs] [out.json]
const { chromium } = require('playwright')
const BASE = process.env.BASE_URL || 'http://localhost:4173'
const RUNS = Number(process.argv[3] || 3)
const FLOWS = [
  { role: 'public', actor: null, start: '/', nav: 'a[href="/courses"]' },
  { role: 'learner', actor: 'b2c_learner', start: '/learn', nav: 'nav a[href="/learn/certificates"], nav a[href^="/certificates"]' },
  { role: 'company', actor: 'employer', start: '/business/people', nav: 'nav a[href="/business/training-plans"]' },
  { role: 'admin', actor: 'admin', start: '/console/students', nav: 'nav a[href="/console/enrolments"]' },
  { role: 'instructor', actor: 'instructor', start: '/studio/courses', nav: 'nav a[href="/studio/students"]' },
]
const NET = 'Network.'
const median = (xs) => (xs = xs.filter((x) => Number.isFinite(x)).sort((a, b) => a - b), xs.length ? xs[Math.floor(xs.length / 2)] : null)
const settled = (p) => p.waitForFunction(() => !document.querySelector('[aria-busy="true"]') && document.querySelector('h1'), null, { timeout: 45000 })

async function once(b, f) {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } })
  if (f.actor) await ctx.request.post(`${BASE}/api/v1/dev/switch`, { data: { actor: f.actor } })
  const p = await ctx.newPage()
  const cdp = await ctx.newCDPSession(p)
  await cdp.send(NET + 'en' + 'able')
  await cdp.send(NET + 'setCacheDisabled', { cacheDisabled: true })
  const reqs = new Map()
  cdp.on(NET + 'responseReceived', (e) => reqs.set(e.requestId, { type: e.type, bytes: 0 }))
  cdp.on(NET + 'loadingFinished', (e) => reqs.has(e.requestId) && (reqs.get(e.requestId).bytes = e.encodedDataLength))
  await p.addInitScript(() => {
    window.__lcp = 0
    window.__cls = 0
    window.__ev = 0
    new PerformanceObserver((l) => l.getEntries().forEach((e) => (window.__lcp = e.startTime))).observe({ type: 'largest-contentful-paint', buffered: true })
    new PerformanceObserver((l) => l.getEntries().forEach((e) => !e.hadRecentInput && (window.__cls += e.value))).observe({ type: 'layout-shift', buffered: true })
    new PerformanceObserver((l) => l.getEntries().forEach((e) => (window.__ev = Math.max(window.__ev, e.duration)))).observe({ type: 'event', durationThreshold: 16, buffered: true })
  })
  const t0 = Date.now()
  await p.goto(BASE + f.start, { waitUntil: 'load', timeout: 90000 })
  await settled(p)
  const ready = Date.now() - t0
  await p.waitForTimeout(1500)
  const cold = await p.evaluate(() => ({ lcp: Math.round(window.__lcp), cls: +window.__cls.toFixed(3) }))
  let js = 0, img = 0
  for (const r of reqs.values()) (r.type === 'Script' && (js += r.bytes), r.type === 'Image' && (img += r.bytes))
  const coldReqs = reqs.size
  await cdp.send(NET + 'setCacheDisabled', { cacheDisabled: false })

  // internal navigation
  let navMs = null, backMs = null, docReloads = 0
  // the home page plays its intro clip first (product behaviour); skip it like the header links do
  await p.evaluate(() => window.dispatchEvent(new Event('learnhub:skip-intro')))
  await p.waitForTimeout(400)
  await p.evaluate(() => (window.__sameDoc = 1)) // gone if the document reloads
  const link = p.locator(f.nav).filter({ visible: true }).first()
  if (await link.count()) {
    const t1 = Date.now()
    await link.click()
    await p.waitForURL((u) => u.pathname !== f.start, { timeout: 30000 })
    await settled(p)
    navMs = Date.now() - t1
    const t2 = Date.now()
    await p.goBack()
    await p.waitForURL((u) => u.pathname === f.start, { timeout: 30000 })
    await settled(p)
    backMs = Date.now() - t2
    docReloads = (await p.evaluate(() => window.__sameDoc)) === 1 ? 0 : 1
  }
  const ev = await p.evaluate(() => Math.round(window.__ev))
  await ctx.close()
  return { ready, lcp: cold.lcp, cls: cold.cls, reqs: coldReqs, jsKB: Math.round(js / 1024), imgKB: Math.round(img / 1024), navMs, backMs, eventMs: ev, fullReloads: docReloads }
}

;(async () => {
  const b = await chromium.launch({ channel: 'chrome' })
  const rows = []
  for (const f of FLOWS) {
    const runs = []
    for (let i = 0; i < RUNS; i++) runs.push(await once(b, f).catch((e) => ({ error: e.message.slice(0, 100) })))
    const ok = runs.filter((r) => !r.error)
    const row = { role: f.role, page: f.start, runs: ok.length }
    for (const k of ['ready', 'lcp', 'cls', 'reqs', 'jsKB', 'imgKB', 'navMs', 'backMs', 'eventMs', 'fullReloads']) row[k] = median(ok.map((r) => r[k]))
    if (!ok.length) row.error = runs[0].error
    rows.push(row)
  }
  await b.close()
  console.table(rows)
  if (process.argv[4]) require('fs').writeFileSync(process.argv[4], JSON.stringify({ label: process.argv[2], base: BASE, rows }, null, 1))
})()
