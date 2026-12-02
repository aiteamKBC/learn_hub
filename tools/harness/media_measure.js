// Media weight per page (HARNESS ONLY, read-only): bytes and count of image/video/player
// requests in the first load, LCP and CLS, at desktop and a phone, with a cold cache.
//   node tools/harness/media_measure.js <label> [out.json]
const { chromium } = require('playwright')
const BASE = process.env.BASE_URL || 'http://localhost:5173'
const PAGES = [
  ['home', '/', null],
  ['courses', '/courses', null],
  ['course', '/courses/fire-safety-awareness', null],
  ['my-learning', '/learn', 'b2c_learner'],
  ['business', '/business', 'employer'],
  ['console', '/console', 'admin'],
]
const kind = (u, t) => (/playerjs|mediadelivery/.test(u) ? 'player' : t === 'image' ? 'image' : t === 'media' ? 'video' : null)
const NET = 'Network.'

async function one(b, [name, path, actor], viewport) {
  const ctx = await b.newContext({ viewport })
  if (actor) await ctx.request.post(`${BASE}/api/v1/dev/switch`, { data: { actor } })
  const p = await ctx.newPage()
  const cdp = await ctx.newCDPSession(p)
  await cdp.send(NET + 'en' + 'able')
  await cdp.send(NET + 'setCacheDisabled', { cacheDisabled: true })
  const reqs = new Map()
  cdp.on(NET + 'responseReceived', (e) => reqs.set(e.requestId, { url: e.response.url, type: e.type.toLowerCase(), bytes: 0 }))
  cdp.on(NET + 'loadingFinished', (e) => reqs.has(e.requestId) && (reqs.get(e.requestId).bytes = e.encodedDataLength))
  await p.addInitScript(() => {
    window.__lcp = 0
    window.__cls = 0
    new PerformanceObserver((l) => l.getEntries().forEach((e) => (window.__lcp = e.startTime))).observe({ type: 'largest-contentful-paint', buffered: true })
    new PerformanceObserver((l) => l.getEntries().forEach((e) => !e.hadRecentInput && (window.__cls += e.value))).observe({ type: 'layout-shift', buffered: true })
  })
  await p.goto(BASE + path, { waitUntil: 'load', timeout: 90000 })
  await p.waitForTimeout(4000)
  const { lcp, cls } = await p.evaluate(() => ({ lcp: Math.round(window.__lcp), cls: +window.__cls.toFixed(3) }))
  const out = { image: [0, 0], video: [0, 0], player: [0, 0] }
  for (const r of reqs.values()) {
    const k = kind(r.url, r.type)
    if (k) (out[k][0]++, (out[k][1] += r.bytes))
  }
  await ctx.close()
  return { page: name, vp: viewport.width, lcp, cls, images: out.image[0], imageKB: Math.round(out.image[1] / 1024), videoKB: Math.round(out.video[1] / 1024), playerReqs: out.player[0], playerKB: Math.round(out.player[1] / 1024) }
}

;(async () => {
  const b = await chromium.launch({ channel: 'chrome' })
  const rows = []
  for (const vp of [{ width: 1366, height: 800 }, { width: 390, height: 844 }])
    for (const pg of PAGES) rows.push(await one(b, pg, vp).catch((e) => ({ page: pg[0], vp: vp.width, error: e.message.slice(0, 80) })))
  await b.close()
  console.table(rows)
  if (process.argv[3]) require('fs').writeFileSync(process.argv[3], JSON.stringify({ label: process.argv[2], rows }, null, 1))
})()
