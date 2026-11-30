/** Offline component contracts: transpile the real TSX; replace hooks and UI primitives.
 * No browser, HTTP, database, payment provider or application server is used.
 */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import vm from 'node:vm'
import { transformSync } from '../../frontend/node_modules/rolldown/dist/utils-index.mjs'

const h = (type, props, ...children) => ({ type, props: { ...props, children } })
const stub = name => props => ({ type: name, props })
function load(path, exports, mocks = {}, env = {}) {
  const source = readFileSync(new URL(`../../frontend/src/${path}`, import.meta.url), 'utf8')
    .replaceAll('import.meta.env.DEV', String(env.dev ?? true))
    .replaceAll('import.meta.env.VITE_DEV_AUTO_SIGN_IN', JSON.stringify(env.auto ?? 'false'))
  const result = transformSync(path, source, { lang: 'tsx', jsx: { runtime: 'classic', pragma: 'h', pragmaFrag: 'Fragment' } })
  assert.deepEqual(result.errors, [])
  const code = result.code.replace(/import\s*\{([^}]+)\}\s*from\s*["']([^"']+)["'];?/g, (_, names, module) => `const {${names.replaceAll(/\s+as\s+/g, ': ')}} = imports(${JSON.stringify(module)});`)
    .replace(/export\s+(?=(?:async|function|const)\b)/g, '')
  const defaults = {
    useState: value => [value, () => {}], useEffect: () => {}, useRef: value => ({ current: value }),
    useMe: () => ({ data: null }), useNavigate: () => () => {}, useLocation: () => ({ pathname: '/courses/test', search: '' }),
    useCurrency: () => ({ code: 'GBP' }), useAccess: () => ({}), useCourseInstalmentOffer: () => ({}),
    useAddToCart: () => ({}), useCheckout: () => ({}), usePlanEnroll: () => ({}), useStartCourseInstalments: () => ({}),
    cn: (...values) => values.filter(Boolean).join(' '), minutes: sec => `${sec / 60}m`, duration: sec => `${sec / 60}m`,
    money: (value, currency) => `${currency} ${value / 100}`, relativeDate: () => 'Today',
    certificatePreviewUrl: id => `/api/v1/learning/enrollments/${id}/certificate-preview`, certificatePdfUrl: id => `/certificates/${id}/pdf`,
    useMySubscriptions: () => ({}), useSearchParams: () => [new URLSearchParams()],
  }
  const imports = () => new Proxy({ ...defaults, ...mocks }, { get: (obj, name) => name in obj ? obj[name] : stub(String(name)) })
  return vm.runInNewContext(`${code}\n;({${exports.join(',')}})`, { imports, h, Fragment: 'fragment', URLSearchParams, Date, window: { location: { search: '' } } })
}
function nodes(value) {
  if (Array.isArray(value)) return value.flatMap(nodes)
  if (!value || typeof value !== 'object') return []
  if (typeof value.type === 'function') return nodes(value.type(value.props))
  return [value, ...nodes(value.props?.children)]
}
function text(value) {
  if (Array.isArray(value)) return value.map(text).join(' ')
  if (value == null || typeof value === 'boolean') return ''
  if (typeof value !== 'object') return String(value)
  if (typeof value.type === 'function') return text(value.type(value.props))
  return text(value.props?.children)
}
const course = {
  id: 'course', slug: 'test', title: 'Configured course', viewer: {}, price: { free: false, currency: 'GBP', list_minor: 2000, exponent: 2 },
  sections: [], delivery: ['recorded'], certificate_available: true, cpd_hours: null, language: 'ar', in_subscription: false,
  access_days: 30, total_duration_sec: 600, level: 'all', rating_count: 1, rating_avg: 5, rating_breakdown: {5: 1},
}

test('written reviews retain public content, replies, reporting and pagination', () => {
  let fetched = 0
  const { Reviews } = load('pages/CoursePage.tsx', ['Reviews'], {
    useReviews: () => ({ data: { pages: [{ items: [{ id: 'review-1', author: { id: 'author', name: 'Author' }, rating: 5, body: 'Written feedback', instructor_reply: 'Real reply' }] }] }, hasNextPage: true, fetchNextPage: () => fetched++ }),
  })
  const result = Reviews({ course })
  assert.match(text(result), /Written feedback/)
  assert.match(text(result), /Real reply/)
  const report = nodes(result).find(node => node.type === 'ReportButton')
  assert.equal(report.props.id, 'review-1')
  assert.equal(report.props.kind, 'review')
  nodes(result).find(node => node.type === 'Button' && text(node).includes('Show more reviews')).props.onClick()
  assert.equal(fetched, 1)
})

test('review failures expose retry rather than silently hiding reviews', () => {
  let retried = 0
  const { ReviewList } = load('pages/CoursePage.tsx', ['ReviewList'], { useReviews: () => ({ error: new Error('Offline'), refetch: () => retried++ }) })
  const error = nodes(ReviewList({ courseId: 'course' })).find(node => node.type === 'ErrorState')
  assert.equal(error.props.message, 'Offline')
  error.props.onRetry()
  assert.equal(retried, 1)
})

test('company members retain historical enrolment and plan access but cannot buy', () => {
  const { BuyBox } = load('pages/CoursePage.tsx', ['BuyBox'])
  const restricted = text(BuyBox({ course, companyAccount: true }))
  assert.match(restricted, /company account/)
  assert.doesNotMatch(restricted, /Add to cart|Buy now|Enrol for free/)
  for (const viewer of [{ enrollment_id: 'old-personal', progress_pct: 50 }, { plan_access: true }]) {
    const output = text(BuyBox({ course: { ...course, viewer }, companyAccount: true }))
    assert.match(output, /Continue learning|Start learning/)
    assert.doesNotMatch(output, /sign up with a personal email/)
  }
})

test('course facts use eligibility, configured access, language, delivery and certificate policy', () => {
  const { BuyBox, CourseStats } = load('pages/CoursePage.tsx', ['BuyBox', 'CourseStats'])
  const output = text(BuyBox({ course }))
  assert.match(output, /30 days/)
  assert.match(output, /Not included/)
  assert.match(output, /Online \(self-paced\)/)
  assert.match(output, /ar/)
  assert.match(output, /Certificate included/)
  assert.match(text(CourseStats({ course })), /Included Certificate/)
})

test('subscription empty state never invents prices', () => {
  const { Plans } = load('pages/b2c/SubscriptionPage.tsx', ['Plans'], { useSubscriptionPlans: () => ({ data: [] }) })
  const output = text(Plans({ justCheckedOut: false }))
  assert.match(output, /No subscription plans available/)
  assert.doesNotMatch(output, /29\.99|299\.99|CA\$|Preview only/)
})

test('wallet and Plans explain blocked unlocks and do not promise perpetual access', () => {
  const { TokenUseGuide } = load('pages/b2c/WalletPage.tsx', ['TokenUseGuide'])
  assert.match(text(TokenUseGuide()), /temporarily unavailable/)
  assert.match(text(TokenUseGuide()), /Bonus-token campaigns are not currently available/)
  const { PersonalPlans } = load('pages/shop/PlansPage.tsx', ['PersonalPlans'], { useSubscriptionPlans: () => ({ data: [] }) })
  const output = text(PersonalPlans())
  assert.match(output, /New content unlocks unavailable/)
  assert.doesNotMatch(output, /keep for life|Yours forever|Top up, then unlock|Subscribe for everything/)
})

test('player overview uses actual content and counts unfinished duration without trusting seeks', () => {
  const { Overview } = load('pages/learn/PlayerPage.tsx', ['Overview'])
  const player = { enrollment_id: 'e', slug: 'course', description: '<p>Real description</p>', outcomes: ['Real outcome'], progress_pct: 50, sections: [{ lectures: [{ duration_sec: 60, completed: true }, { duration_sec: 120, completed: false, position_sec: 119 }] }] }
  const result = Overview({ player, lecture: { title: 'Lifting', resources: [] } })
  assert.match(text(result), /Course duration 3m/)
  assert.match(text(result), /Unfinished lesson time 2m/)
  assert.match(text(result), /Real outcome/)
  assert.equal(nodes(result).find(node => node.props.dangerouslySetInnerHTML)?.props.dangerouslySetInnerHTML.__html, '<p>Real description</p>')
  assert.doesNotMatch(text(result), /safe lifting|Build practical knowledge/)
})

test('player shortcuts keep course, certificates, earned download and theme control', () => {
  const { PlayerTopNav } = load('pages/learn/PlayerPage.tsx', ['PlayerTopNav'])
  const result = PlayerTopNav({ player: { title: 'Real title', subtitle: 'Real subtitle', slug: 'course', progress_pct: 100, certificate_id: 'earned' }, doneCount: 1, total: 1 })
  assert.match(text(result), /Real subtitle/)
  assert.match(text(result), /Download certificate/)
  assert(nodes(result).some(node => node.type === 'ThemeToggle'))
  assert(nodes(result).some(node => node.props.to === '/courses/course'))
})

test('certificate preview uses authenticated configured renderer, never fictitious credentials', () => {
  const { CertificatePreview } = load('pages/learner/CertificatesPage.tsx', ['CertificatePreview'])
  const result = CertificatePreview({ course: { enrollment_id: 'owned', progress_pct: 25 } })
  assert.match(text(result), /Preview only — not issued/)
  assert.equal(nodes(result).find(node => node.type === 'object').props.data, '/api/v1/learning/enrollments/owned/certificate-preview')
  assert.doesNotMatch(text(result), /Verified credential|proudly presented|LearnHub Academy/)
  assert.equal(nodes(CertificatePreview({})).some(node => node.type === 'object'), false)
})

test('automatic demo login is explicit opt-in and impossible in production', () => {
  for (const [dev, auto, expected] of [[true, 'false', false], [true, 'true', true], [false, 'true', false]]) {
    const config = load('components/dev/ActorSwitcher.tsx', ['DEV_SWITCH', 'DEV_AUTO_SIGN_IN'], {}, { dev, auto })
    assert.equal(config.DEV_SWITCH, dev)
    assert.equal(config.DEV_AUTO_SIGN_IN, expected)
  }
  const { RequireGuest, RequireAuth } = load('app/guards.tsx', ['RequireGuest', 'RequireAuth'], { DEV_AUTO_SIGN_IN: false, useDevAutoSignIn: () => null })
  assert.equal(RequireGuest({ children: 'Registration form' }), 'Registration form')
  assert.equal(nodes(RequireAuth({ children: 'Protected' }))[0].props.to, '/login?next=%2Fcourses%2Ftest')
})
