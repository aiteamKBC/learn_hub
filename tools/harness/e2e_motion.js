// Micro-interactions on desktop: dialogs and menus open/close cleanly (focus moves in and
// back, Escape works, no overlay or scroll lock left behind), fast repeated toggling never
// sticks, the dialog does not jump while it opens, and all of it works with reduced motion.
// HARNESS ONLY, read-only. App must be running (default :5173).
//   node tools/harness/e2e_motion.js [shots-dir]
const { chromium } = require('playwright')

const BASE = process.env.BASE_URL || 'http://localhost:5173'
const results = []
const check = (name, ok, extra = '') => (results.push([name, ok]), console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? `  (${extra})` : ''}`))
const clean = (p) =>
  p.evaluate(() => ({
    overlays: document.querySelectorAll('[data-state="open"][role="dialog"], [data-radix-popper-content-wrapper]').length,
    locked: getComputedStyle(document.body).pointerEvents === 'none' || getComputedStyle(document.body).overflow === 'hidden',
  }))

async function run(b, motion) {
  const tag = motion === 'reduce' ? 'reduced motion' : 'motion on'
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: motion })
  await ctx.request.post(`${BASE}/api/v1/dev/switch`, { data: { actor: 'instructor' } })
  const p = await ctx.newPage()
  const errors = []
  p.on('pageerror', (e) => errors.push(e.message))
  await p.goto(`${BASE}/studio/courses`, { waitUntil: 'load' })
  const trigger = p.getByRole('button', { name: /create course/i }).first()
  await trigger.waitFor({ timeout: 30000 })

  // dialog: focus in, no jump while opening, Escape, focus back
  await trigger.focus()
  await p.keyboard.press('Enter')
  const dlg = p.getByRole('dialog')
  await dlg.waitFor()
  const samples = []
  for (let i = 0; i < 8; i++) {
    const r = await dlg.boundingBox()
    if (r) samples.push(Math.round(r.x + r.width / 2))
    await p.waitForTimeout(25)
  }
  const centre = 1440 / 2
  check(`${tag}: dialog opens in place (no slide from the corner)`, samples.every((x) => Math.abs(x - centre) < 40), samples.join(','))
  check(`${tag}: focus moves into the dialog`, await p.evaluate(() => !!document.activeElement?.closest('[role="dialog"]')))
  await p.keyboard.press('Tab')
  check(`${tag}: Tab stays inside the dialog`, await p.evaluate(() => !!document.activeElement?.closest('[role="dialog"]')))
  await p.keyboard.press('Escape')
  await dlg.waitFor({ state: 'detached', timeout: 3000 }).catch(() => null)
  await p.waitForTimeout(200)
  check(`${tag}: Escape closes; focus returns to "Create course"`, (await p.evaluate(() => document.activeElement?.textContent ?? '')).includes('Create course'))
  let c = await clean(p)
  check(`${tag}: nothing left blocking the page after closing`, !c.overlays && !c.locked, JSON.stringify(c))

  // fast repeated open/close
  for (let i = 0; i < 6; i++) {
    await trigger.click()
    await p.keyboard.press('Escape')
  }
  await p.waitForTimeout(400)
  c = await clean(p)
  check(`${tag}: 6 fast open/close: ends closed and usable`, !c.overlays && !c.locked && (await trigger.isEnabled()), JSON.stringify(c))
  await trigger.click()
  await p.getByRole('dialog').waitFor()
  check(`${tag}: opens again after fast toggling`, (await p.getByRole('dialog').count()) === 1)
  await p.keyboard.press('Escape')

  // menu: open by keyboard, arrow keys, Escape, focus back, fast toggling
  const menuBtn = p.getByRole('button', { name: 'Open account and website controls' })
  await menuBtn.focus()
  await p.keyboard.press('Enter')
  await p.getByRole('menu').waitFor()
  await p.keyboard.press('ArrowDown')
  check(`${tag}: menu opens from the keyboard; arrows move inside`, await p.evaluate(() => !!document.activeElement?.closest('[role="menu"]')))
  await p.keyboard.press('Escape')
  await p.getByRole('menu').waitFor({ state: 'detached', timeout: 3000 }).catch(() => null)
  check(`${tag}: Escape closes the menu; focus returns to its button`, await p.evaluate(() => document.activeElement?.getAttribute('aria-label') === 'Open account and website controls'))
  // while a menu is open Radix blocks clicks on the page behind it (by design), so toggle by keyboard
  await menuBtn.focus()
  for (let i = 0; i < 6; i++) (await p.keyboard.press('Enter'), await p.keyboard.press('Escape'))
  await p.waitForTimeout(400)
  await p.waitForTimeout(300)
  c = await clean(p)
  check(`${tag}: menu fast toggling ends closed, page usable`, !c.overlays && !c.locked, JSON.stringify(c))

  // navigating away with a dialog open leaves no overlay or lock behind
  await trigger.click()
  await p.getByRole('dialog').waitFor()
  await p.goBack().catch(() => null)
  await p.waitForTimeout(800)
  c = await clean(p)
  check(`${tag}: leaving the page with a dialog open leaves nothing behind`, !c.overlays && !c.locked, JSON.stringify(c))
  check(`${tag}: no page errors`, !errors.length, errors.join('; '))
  await ctx.close()
}

;(async () => {
  const b = await chromium.launch({ channel: 'chrome' })
  await run(b, 'no-preference')
  await run(b, 'reduce')
  await b.close()
  const failed = results.filter(([, ok]) => !ok)
  console.log(`\n${results.length - failed.length}/${results.length} passed`)
  process.exit(failed.length ? 1 : 0)
})().catch((e) => (console.error('FAILED', e.message), process.exit(1)))
