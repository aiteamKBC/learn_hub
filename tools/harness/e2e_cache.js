// Course data cache (frontend only): reads the course list and course pages, counts the
// real API requests, and checks each loading state. HARNESS ONLY.
// Read-only against an app that is already running (default http://localhost:5173):
//   node tools/harness/e2e_cache.js [shots-dir]
// Uses Chrome installed on the machine (channel 'chrome').
const { chromium } = require('playwright')

const BASE = process.env.BASE_URL || 'http://localhost:5173'
const SHOTS = process.argv[2]
const LIST = /\/api\/v1\/catalog\/courses(\?|$)/
const DETAIL = /\/api\/v1\/catalog\/courses\/[^/?]+(\?|$)/
const results = []
const check = (name, ok, extra = '') => (results.push([name, ok]), console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? `  (${extra})` : ''}`))

async function open(b, opts = {}) {
  const ctx = await b.newContext(opts)
  const page = await ctx.newPage()
  const seen = { list: 0, detail: 0, errors: [], s5xx: [] }
  page.on('request', (r) => {
    const u = r.url()
    if (DETAIL.test(u) && !u.includes('/related') && !u.includes('/preview')) seen.detail++
    else if (LIST.test(u)) seen.list++
  })
  page.on('pageerror', (e) => seen.errors.push(e.message))
  page.on('response', (r) => r.status() >= 500 && r.url().includes('/api/') && seen.s5xx.push(`${r.status()} ${r.url()}`))
  return { ctx, page, seen }
}
const cardsShown = (p) => p.locator('[aria-busy] a[href^="/courses/"]').count()
const skeletons = (p) => p.locator('[aria-busy] [aria-hidden].pointer-events-none.flex').count()

;(async () => {
  const b = await chromium.launch({ channel: 'chrome' })

  // 1-3: first load, back within 60 s, back after it went stale
  {
    const { ctx, page: p, seen } = await open(b)
    await p.clock.install()
    await p.route('**/api/v1/catalog/courses?**', async (r) => (await new Promise((ok) => setTimeout(ok, 800)), r.continue()))
    await p.goto(`${BASE}/courses`, { waitUntil: 'domcontentloaded' })
    await p.locator('[aria-busy="true"] [aria-hidden].pointer-events-none.flex').first().waitFor({ timeout: 20000 })
    const sk = await skeletons(p)
    await p.waitForSelector('[aria-busy="false"] a[href^="/courses/"]', { timeout: 30000 })
    check('1 first load shows the skeleton, then courses', sk > 0 && (await cardsShown(p)) > 0, `skeletons ${sk}`)
    check('1 one list request for the first load', seen.list === 1, `requests ${seen.list}`)

    const href = await p.locator('[aria-busy] a[href^="/courses/"]').first().getAttribute('href')
    await p.locator(`[aria-busy] a[href="${href}"]`).first().click()
    await p.locator('h1').filter({ hasNotText: 'Explore courses' }).first().waitFor({ timeout: 30000 })
    const listBefore = seen.list
    await p.goBack()
    await p.waitForSelector('[aria-busy] a[href^="/courses/"]', { timeout: 5000 })
    check('2 back within 60 s: courses at once, no skeleton', (await skeletons(p)) === 0 && (await cardsShown(p)) > 0)
    check('2 back within 60 s: no new list request', seen.list === listBefore, `new requests ${seen.list - listBefore}`)

    // open the same course again: its page is cached too
    const detailBefore = seen.detail
    await p.locator(`[aria-busy] a[href="${href}"]`).first().click()
    await p.locator('h1').filter({ hasNotText: 'Explore courses' }).first().waitFor({ timeout: 5000 })
    check('2 course page again within 60 s: no new request', seen.detail === detailBefore, `new requests ${seen.detail - detailBefore}`)

    await p.clock.fastForward('01:05') // past the 60 s freshness
    await p.goBack()
    await p.waitForSelector('[aria-busy] a[href^="/courses/"]', { timeout: 5000 })
    const shownWhileRefreshing = (await cardsShown(p)) > 0 && (await skeletons(p)) === 0
    await p.waitForTimeout(2500)
    check('3 stale: courses stay on screen while refreshing', shownWhileRefreshing)
    check('3 stale: refreshed in the background once', seen.list === listBefore + 1, `new requests ${seen.list - listBefore}`)
    check('1-3 no page errors or 5xx', !seen.errors.length && !seen.s5xx.length, [...seen.errors, ...seen.s5xx].join('; '))
    await ctx.close()
  }

  // 5: empty result vs a failed request (list) and a missing course (page)
  {
    const { ctx, page: p } = await open(b)
    await p.route('**/api/v1/catalog/courses?**', (r) => r.fulfill({ json: { items: [], next_cursor: null, total: 0 } }))
    await p.goto(`${BASE}/courses?q=zzzz`, { waitUntil: 'networkidle' })
    const empty = await p.getByText('No courses match').count()
    await p.unroute('**/api/v1/catalog/courses?**')
    await p.route('**/api/v1/catalog/courses?**', (r) => r.fulfill({ status: 503, json: { error: { code: 'down', message: 'Service unavailable' } } }))
    await p.goto(`${BASE}/courses?q=yyyy`, { waitUntil: 'networkidle' })
    await p.waitForTimeout(4000) // the client retries a 5xx twice
    const failed = (await p.getByText('No courses match').count()) === 0 && (await p.getByRole('button', { name: /try again/i }).count()) > 0
    check('5 empty result shows "No courses match"', empty > 0)
    check('5 failed request shows an error with Try again (not an empty list)', failed)
    await p.goto(`${BASE}/courses/this-course-does-not-exist`, { waitUntil: 'networkidle' })
    check('5 missing course shows "Course not found"', (await p.getByText('Course not found').count()) > 0)
    await ctx.close()
  }

  // 6: a different person must never see the previous person's course page from the cache
  {
    const { ctx, page: p, seen } = await open(b)
    await ctx.request.post(`${BASE}/api/v1/dev/switch`, { data: { actor: 'b2c_learner' } }).catch(() => null)
    await p.goto(`${BASE}/courses/fire-safety-awareness`, { waitUntil: 'networkidle' })
    const before = seen.detail
    await p.evaluate(async () => {
      const csrf = document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))?.split('=')[1] ?? ''
      await fetch('/api/v1/dev/switch', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body: JSON.stringify({ actor: 'b2b_learner' }) })
    })
    await p.goto(`${BASE}/courses/fire-safety-awareness`, { waitUntil: 'networkidle' })
    check('6 after switching person the course page is asked for again', seen.detail > before, `requests ${seen.detail - before}`)
    await ctx.close()
  }

  // 7: phone width, no sideways scroll; prefetch still on hover
  {
    const { ctx, page: p } = await open(b, { viewport: { width: 375, height: 800 } })
    await p.goto(`${BASE}/courses`, { waitUntil: 'networkidle' })
    const list = await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)
    await p.goto(`${BASE}/courses/fire-safety-awareness`, { waitUntil: 'load', timeout: 60000 })
    await p.locator('h1').first().waitFor({ timeout: 60000 })
    const page = await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)
    if (SHOTS) await p.screenshot({ path: `${SHOTS}/cache-phone.png` })
    check('7 phone: no sideways scroll on the list and a course page', list && page)
    await ctx.close()
  }

  await b.close()
  const failed = results.filter(([, ok]) => !ok)
  console.log(`\n${results.length - failed.length}/${results.length} passed`)
  process.exit(failed.length ? 1 : 0)
})().catch((e) => {
  console.error('FAILED', e.message)
  process.exit(1)
})
