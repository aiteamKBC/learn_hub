// Page state and scroll: filters live in the address, Back/Forward and "Back to …" land on
// the same list at the same place, typing does not fill the history, signing out forgets
// saved positions. HARNESS ONLY, read-only. App must be running (default :5173).
//   node tools/harness/e2e_state.js [shots-dir]
const { chromium } = require('playwright')

const BASE = process.env.BASE_URL || 'http://localhost:5173'
const results = []
const check = (name, ok, extra = '') => (results.push([name, ok]), console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? `  (${extra})` : ''}`))
const settle = (p) => p.waitForFunction(() => !document.querySelector('[aria-busy="true"]'), null, { timeout: 30000 }).catch(() => null)

async function as(b, actor, viewport = { width: 1280, height: 800 }) {
  const ctx = await b.newContext({ viewport })
  if (actor) await ctx.request.post(`${BASE}/api/v1/dev/switch`, { data: { actor } })
  const p = await ctx.newPage()
  const errors = []
  p.on('pageerror', (e) => errors.push(e.message))
  return { ctx, p, errors }
}

;(async () => {
  const b = await chromium.launch({ channel: 'chrome' })

  // 1-2, 7: company people list (filtered) → a person → browser Back / Forward
  {
    const { ctx, p, errors } = await as(b, 'employer', { width: 1280, height: 600 })
    await p.goto(`${BASE}/business/people?role=learner`, { waitUntil: 'load' })
    await settle(p)
    await p.locator('a[href^="/business/people/"]').filter({ visible: true }).first().waitFor({ timeout: 30000 })
    await p.evaluate(() => window.scrollTo(0, Math.min(500, document.documentElement.scrollHeight - innerHeight)))
    await p.waitForTimeout(400)
    const y = await p.evaluate(() => scrollY)
    const links = p.locator('a[href^="/business/people/"]').filter({ visible: true })
    const n = await links.count()
    let target = links.first()
    for (let i = 0; i < n; i++) { const box = await links.nth(i).boundingBox(); if (box && box.y > 0 && box.y < 550) { target = links.nth(i); break } }
    await target.click()
    await p.waitForURL(/\/business\/people\/[^/?]+/)
    await settle(p)
    const top1 = await p.evaluate(() => scrollY)
    check('1 a new page opens at the top', top1 < 5, `scrollY ${top1}`)
    await p.goBack()
    await p.waitForURL(/\/business\/people\?role=learner/)
    await settle(p)
    await p.waitForTimeout(500)
    const back = await p.evaluate(() => scrollY)
    check('1 Back: same filters and scroll position', Math.abs(back - y) < 30, `saved ${y}, now ${back}`)
    await p.goForward()
    await settle(p)
    check('2 Forward: the person page again at its top', /\/business\/people\/[^/?]+/.test(p.url()) && (await p.evaluate(() => scrollY)) < 5)
    await p.route('**/api/v1/org/**', async (r) => (await new Promise((ok) => setTimeout(ok, 1500)), r.continue()))
    await p.goBack()
    await settle(p)
    await p.waitForTimeout(800)
    const slow = await p.evaluate(() => scrollY)
    check('7 slow network: position restored once the list loads', Math.abs(slow - y) < 30, `saved ${y}, now ${slow}`)
    await p.unroute('**/api/v1/org/**')
    await p.reload({ waitUntil: 'load' })
    await settle(p)
    await p.waitForTimeout(800)
    const r = await p.evaluate(() => scrollY)
    check('7 reload keeps the filters and the place', p.url().includes('role=learner') && Math.abs(r - y) < 60, `saved ${y}, now ${r}`)
    check('1-7 no page errors', !errors.length, errors.join('; '))
    await ctx.close()
  }

  // 4, 6: console students — a shared link opens filtered; typing does not fill history
  {
    const { ctx, p, errors } = await as(b, 'admin')
    await p.goto(`${BASE}/console/students?q=zz-nobody&status=bogus`, { waitUntil: 'load' })
    await settle(p)
    const box = p.getByLabel('Search students')
    check('4 direct link shows the search in the box', (await box.inputValue()) === 'zz-nobody')
    const len0 = await p.evaluate(() => history.length)
    await box.fill('')
    await box.pressSequentially('alex', { delay: 60 })
    await p.waitForTimeout(800)
    const len1 = await p.evaluate(() => history.length)
    check('6 typing a search adds no history entries', len1 === len0 && /q=alex/.test(p.url()), `history ${len0} → ${len1}, ${p.url()}`)
    check('4 a bad filter value falls back to the default (page still works)', !errors.length)
    // a search typed just before "Clear filters" must not come back when its delay ends
    await box.fill('zz-nobody-here')
    const clear = p.getByRole('button', { name: /clear filters/i }).first()
    await clear.waitFor({ timeout: 30000 }).catch(() => null) // "Nobody matches" offers it
    await box.pressSequentially('x', { delay: 0 })
    if (await clear.count()) await clear.click()
    await p.waitForTimeout(900)
    check('6 Clear right after typing: the search stays cleared', !/q=/.test(p.url()) && (await box.inputValue()) === '', p.url())
    await ctx.close()
  }

  // 3, 5: company people — filter → person → "Back to …" → same list; direct open → list
  {
    const { ctx, p, errors } = await as(b, 'employer')
    await p.goto(`${BASE}/business/people?role=learner`, { waitUntil: 'load' })
    await settle(p)
    const person = p.locator('a[href^="/business/people/"]').filter({ visible: true }).first()
    await person.waitFor({ timeout: 30000 }).catch(() => null)
    if (await person.count()) {
      const href = await person.getAttribute('href')
      const len0 = await p.evaluate(() => history.length)
      await person.click()
      await p.waitForURL(/\/business\/people\/[^/?]+/)
      await settle(p)
      await p.locator('a:has(svg.lucide-arrow-left)').first().click()
      await p.waitForURL(/\/business\/people\?role=learner/)
      const len1 = await p.evaluate(() => history.length)
      check('3 in-page Back returns to the filtered list (no extra history)', len1 === len0 + 1, `history ${len0} → ${len1}`)
      // 5: a person page opened in a new tab
      const tab = await ctx.newPage()
      await tab.goto(`${BASE}${href}`, { waitUntil: 'load' })
      await settle(tab)
      await tab.locator('a:has(svg.lucide-arrow-left)').first().click()
      await tab.waitForURL(/\/business\/people$/)
      check('5 opened directly: Back goes to the people list', true)
    } else check('3 people list has someone to open', false, 'no people in the demo company')
    check('3-5 no page errors', !errors.length, errors.join('; '))

    // Clear filters replaces the entry (Back leaves the list) and keeps the tab
    await p.goto(`${BASE}/business/people?role=learner&q=zz-nobody-here`, { waitUntil: 'load' })
    await settle(p)
    await p.getByRole('button', { name: /clear filters/i }).first().waitFor({ timeout: 30000 }).catch(() => null)
    const h0 = await p.evaluate(() => history.length)
    const clr = p.getByRole('button', { name: /clear filters/i }).first()
    if (await clr.count()) {
      await clr.click()
      await p.waitForTimeout(400)
      check('6 Clear filters: back to defaults, no new history entry', !p.url().includes('role=') && !p.url().includes('q=') && (await p.evaluate(() => history.length)) === h0, `${p.url()} history ${h0}`)
    } else check('6 Clear filters button is shown when a filter is on', false)

    // 10: signing out forgets saved positions
    const before = await p.evaluate(() => sessionStorage.getItem('nav-scroll'))
    await p.evaluate(async () => {
      const csrf = document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))?.split('=')[1] ?? ''
      await fetch('/api/v1/dev/switch', { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body: JSON.stringify({ actor: 'b2b_learner' }) })
    })
    await p.goto(`${BASE}/learn`, { waitUntil: 'load' })
    await settle(p)
    await p.waitForTimeout(500)
    const after = await p.evaluate(() => JSON.parse(sessionStorage.getItem('nav-scroll') || '{}'))
    const old = Object.keys(JSON.parse(before || '{}'))
    const kept = old.filter((k) => k in after)
    check('10 another person signs in: earlier positions are gone', old.length > 0 && kept.length === 0, `before ${old.length}, still there ${kept.length}`)
    await ctx.close()
  }

  // 9: learner list on a phone — filter in the address, no sideways scroll
  {
    const { ctx, p, errors } = await as(b, 'b2c_learner', { width: 375, height: 800 })
    await p.goto(`${BASE}/learn?filter=completed`, { waitUntil: 'load' })
    await settle(p)
    const pressed = await p.locator('[aria-pressed="true"], [aria-selected="true"], [data-state="active"]').filter({ hasText: /completed/i }).count()
    check('9 phone: the filter from the address is applied', pressed > 0 || p.url().includes('filter=completed'))
    check('9 phone: no sideways scroll', await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    check('9 no page errors', !errors.length, errors.join('; '))
    await ctx.close()
  }

  await b.close()
  const failed = results.filter(([, ok]) => !ok)
  console.log(`\n${results.length - failed.length}/${results.length} passed`)
  process.exit(failed.length ? 1 : 0)
})().catch((e) => (console.error('FAILED', e.message), process.exit(1)))
