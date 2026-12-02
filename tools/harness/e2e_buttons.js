// Save buttons in the course builder: pending text, fixed size, no double submit, server
// field errors keep what was typed, one toast on success. HARNESS ONLY; writes nothing
// (the create request is answered by the test). App must be running (default :5173).
//   node tools/harness/e2e_buttons.js [shots-dir]
const { chromium } = require('playwright')

const BASE = process.env.BASE_URL || 'http://localhost:5173'
const SHOTS = process.argv[2]
const results = []
const check = (name, ok, extra = '') => (results.push([name, ok]), console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? `  (${extra})` : ''}`))
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

async function run(b, viewport) {
  const ctx = await b.newContext({ viewport })
  await ctx.request.post(`${BASE}/api/v1/dev/switch`, { data: { actor: 'instructor' } })
  const p = await ctx.newPage()
  const errors = []
  p.on('pageerror', (e) => errors.push(e.message))
  let posts = 0
  let mode = '422'
  await p.route('**/api/v1/studio/courses', async (r) => {
    if (r.request().method() !== 'POST') return r.continue()
    posts++
    await wait(3000)
    if (mode === '422')
      return r.fulfill({ status: 422, json: { error: { code: 'invalid', message: 'Invalid input.', details: [{ loc: ['body', 'payload', 'title'], msg: 'Value error, A course with this title already exists.' }] } } })
    return r.fulfill({ json: { id: '00000000-0000-0000-0000-000000000000', title: 'x' } })
  })
  await p.goto(`${BASE}/studio/courses`, { waitUntil: 'load' })
  await p.getByRole('button', { name: /create course/i }).first().click()
  const dlg = p.getByRole('dialog')
  const btn = dlg.getByRole('button', { name: /create and open builder|creating/i })
  const tag = viewport.width < 500 ? 'phone' : 'desktop'

  // validation first: nothing is sent
  await btn.click()
  await wait(300)
  check(`${tag}: empty title shows the field error and sends nothing`, posts === 0 && (await dlg.getByText('Use at least 3 characters.').count()) > 0)

  const input = dlg.getByLabel('Course title')
  await input.fill('Fire safety basics')
  const before = await btn.boundingBox()
  await btn.dblclick()
  await input.press('Enter')
  await wait(400)
  const during = await btn.boundingBox()
  const text = await btn.innerText()
  check(`${tag}: pending shows "Creating…", disabled, aria-busy`, /Creating…/.test(text) && (await btn.isDisabled()) && (await btn.getAttribute('aria-busy')) === 'true', text.replace(/\n/g, ' | '))
  check(`${tag}: button keeps its size while pending`, Math.abs(before.width - during.width) < 1 && Math.abs(before.height - during.height) < 1, `${before.width}x${before.height} → ${during.width}x${during.height}`)
  check(`${tag}: screen readers hear the status`, (await btn.getByRole('status').count()) === 1)
  if (SHOTS) await p.screenshot({ path: `${SHOTS}/buttons-pending-${tag}.png` })
  await wait(3200)
  check(`${tag}: double click + Enter sent one request`, posts === 1, `requests ${posts}`)
  check(`${tag}: server field error shown, input kept, button back`, (await dlg.getByText('A course with this title already exists.').count()) > 0 && (await input.inputValue()) === 'Fire safety basics' && !(await btn.isDisabled()))
  check(`${tag}: no error toast when the field shows it`, (await p.locator('[data-sonner-toast][data-type="error"]').count()) === 0)

  mode = 'ok'
  posts = 0
  await btn.click()
  await p.waitForURL(/\/studio\/courses\/0{8}-/, { timeout: 10000 })
  await wait(300)
  const toasts = await p.locator('[role=dialog], [role=alertdialog], [role=status], [role=alert]').filter({ hasText: /Course created/ }).count()
  check(`${tag}: success: one request, one toast, opens the builder`, posts === 1 && toasts === 1, `requests ${posts}, toasts ${toasts}`)
  check(`${tag}: no sideways scroll`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  check(`${tag}: no page errors`, !errors.length, errors.join('; '))
  await ctx.close()
}

;(async () => {
  const b = await chromium.launch({ channel: 'chrome' })
  await run(b, { width: 1280, height: 800 })
  await run(b, { width: 375, height: 800 })
  await b.close()
  const failed = results.filter(([, ok]) => !ok)
  console.log(`\n${results.length - failed.length}/${results.length} passed`)
  process.exit(failed.length ? 1 : 0)
})().catch((e) => (console.error('FAILED', e.message), process.exit(1)))
