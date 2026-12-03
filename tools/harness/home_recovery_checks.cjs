// Behaviour checks for recovery paths, without a browser or any external requests.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const { test } = require('node:test')
const root = path.resolve(__dirname, '../..')
const { transformSync } = require(require.resolve('rolldown/utils', { paths: [path.join(root, 'frontend')] }))

async function load(relative, globals, modules) {
  const source = fs.readFileSync(path.join(root, relative), 'utf8').replaceAll('import.meta.env.DEV', 'false')
  const output = transformSync(relative, source, { lang: relative.endsWith('.tsx') ? 'tsx' : 'ts', jsx: { runtime: 'automatic' }, tsconfig: false })
  assert.equal(output.errors.length, 0)
  const jsx = (type, props) => ({ type, props })
  const context = vm.createContext({ URL, URLSearchParams, ...globals })
  const module = new vm.SourceTextModule(output.code, { context, identifier: relative })
  await module.link((name) => {
    const unused = Object.fromEntries(['useQuery', 'useEffect', 'useState', 'useLocation', 'useNavigate', 'Layers3', 'LogOut', 'Menu', 'MenuContent', 'MenuItem', 'MenuLabel', 'MenuRadioGroup', 'MenuRadioItem', 'MenuSeparator', 'MenuTrigger', 'usePublicSettings', 'announceSignOut', 'announceWorkspaceChange', 'cn', 'Link', 'toast', 'setCurrentOrgId', 'setStaffOrgWorkspace'].map((key) => [key, () => {}]))
    const values = name === 'react/jsx-runtime' ? { jsx, jsxs: jsx, Fragment: 'fragment' } : { ...unused, ...modules[name] }
    return new vm.SyntheticModule(Object.keys(values), function () { for (const [key, value] of Object.entries(values)) this.setExport(key, value) }, { context })
  })
  await module.evaluate()
  return module.namespace
}

async function workspace(response = { ok: true, status: 200, data: { enabled: true, unlocked: true } }) {
  const requests = [], destinations = []
  const origin = 'https://workspace.example'
  const globals = {
    window: { location: { origin, replace: (url) => destinations.push(url) } },
    fetch: async (url, options) => {
      requests.push({ url, options })
      return url.endsWith('/csrf') ? { ok: true } : { ...response, json: async () => response.data }
    },
  }
  const helpers = await load('frontend/src/lib/next.ts', {}, {})
  const functions = await load('frontend/src/components/dev/ActorSwitcher.tsx', globals, { '@/api/client': { csrfToken: () => 'test-csrf' }, '@/lib/next': helpers })
  return { ...functions, requests, destinations, origin }
}

test('private-link activation sends the capability only in a CSRF-protected POST and reloads', async () => {
  const app = await workspace()
  await app.activateWorkspace(app.origin + '/workspaces#workspace-access=local-test-capability', '/console/courses?tab=categories')
  assert.equal(app.requests.length, 2)
  assert.equal(app.requests[1].url, '/api/v1/dev/activate')
  assert.equal(app.requests[1].options.method, 'POST')
  assert.equal(app.requests[1].options.headers['X-CSRFToken'], 'test-csrf')
  assert.equal(JSON.parse(app.requests[1].options.body).secret, 'local-test-capability')
  assert.equal(app.destinations[0], '/workspaces?next=%2Fconsole%2Fcourses%3Ftab%3Dcategories')
  assert.ok(app.requests.every(({ url }) => !url.includes('local-test-capability')))
})

test('activation rejects another site or an empty link before making a request', async () => {
  for (const link of ['https://outside.example/workspaces#workspace-access=test', 'https://workspace.example/workspaces', '']) {
    const app = await workspace()
    await assert.rejects(app.activateWorkspace(link))
    assert.equal(app.requests.length, 0)
  }
})

test('direct links select only a fixed demo role appropriate to the route', async () => {
  const app = await workspace()
  for (const [url, role] of [['/console/courses', 'admin'], ['/studio/courses', 'instructor'], ['/business/people', 'employer'], ['/learn', 'b2c_learner'], ['/account', 'b2c_learner'], ['/console-other', 'b2c_learner']]) {
    assert.equal(app.workspaceForPath(url), role)
  }
})

test('an invalid capability stays on the access form; an expired switch returns there', async () => {
  const app = await workspace({ ok: false, status: 403, data: { error: { code: 'workspace_locked', message: 'Access expired' } } })
  await assert.rejects(app.activateWorkspace('test-expired-capability'))
  assert.equal(app.destinations.length, 0)
  await assert.rejects(app.switchActor('admin'))
  assert.equal(app.destinations[0], '/workspaces?access=expired')
})

async function intro(reduced = false) {
  const states = [], refs = [], effects = [], timers = [], intervals = []
  let now = 0
  const document = { hidden: false }
  const hooks = {
    useCallback: (callback) => callback,
    useRef: (value) => { const ref = { current: value }; refs.push(ref); return ref },
    useState: (initial) => { const index = states.length; states.push(typeof initial === 'function' ? initial() : initial); return [states[index], (value) => { states[index] = typeof value === 'function' ? value(states[index]) : value }] },
    useEffect: (effect) => effects.push(effect),
  }
  const window = { addEventListener() {}, removeEventListener() {}, setTimeout: (callback) => timers.push(callback), clearTimeout() {}, setInterval: (callback) => intervals.push(callback), clearInterval() {} }
  const module = await load('frontend/src/components/home/HeroIntro.tsx', { window, document, performance: { now: () => now } }, { react: hooks, '@/lib/cn': { cn: (...values) => values.join(' ') }, '@/lib/motion': { reducedMotion: () => reduced } })
  const element = module.HeroIntro()
  let pauses = 0
  const video = { currentTime: 0, duration: 16.274, paused: false, pause: () => pauses++, play: async () => {} }
  refs[0].current = video
  effects.forEach((effect) => effect())
  const media = element?.props.children.find((child) => child?.type === 'video')
  return { element, states, document, video, media, intervals, timers, pauses: () => pauses, tick: (ms, time = video.currentTime) => { now += ms; video.currentTime = time; intervals.forEach((callback) => callback()) } }
}

test('an intro that never starts releases the site after six seconds', async () => {
  const app = await intro()
  app.tick(5500)
  assert.equal(app.states[1], false)
  app.tick(500)
  assert.equal(app.states[1], true)
  assert.equal(app.pauses(), 1)
  app.timers[0]()
  assert.equal(app.states[0], false)
})

test('normal intro playback is not cut short; a stall after playback is released', async () => {
  const playing = await intro()
  for (let i = 1; i <= 32; i++) playing.tick(500, i / 2)
  assert.equal(playing.states[1], false)
  playing.media.props.onEnded()
  assert.equal(playing.states[1], true)
  const stalled = await intro()
  stalled.tick(500, 0.5)
  stalled.tick(6000)
  assert.equal(stalled.states[1], true)
})

test('hidden tabs and reduced motion do not trap or interrupt the intro', async () => {
  const app = await intro()
  app.document.hidden = true
  app.tick(60000)
  assert.equal(app.states[1], false)
  app.document.hidden = false
  app.tick(500, 0.5)
  assert.equal(app.states[1], false)
  const reduced = await intro(true)
  assert.equal(reduced.element, null)
  assert.equal(reduced.intervals.length, 0)
})
