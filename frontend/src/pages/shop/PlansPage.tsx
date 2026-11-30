import { ArrowRight, BookOpen, Check, CheckCircle2, Coins, Infinity as InfinityIcon, Package, Plus } from 'lucide-react'

import { DashboardBackdrop } from '@/components/art/dashboard-backdrop'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useSubscriptionPlans } from '@/features/b2c/api'
import { useMySubscriptions } from '@/features/commerce/api'
import { useMe } from '@/features/identity/auth'
import { money, shortDate } from '@/lib/format'
import { useNavigate } from '@/lib/router'

const SUB_FEATURES = [
  'Every course marked “included”, on any device',
  'Access depends on the plan and course eligibility',
  'Cancel any time: access lasts to the end of the period',
]

// Glassmorphic aura lift: a card rises a touch on hover with a soft primary-tinted
// glow. Pure transform + shadow, so nothing around it shifts. Stilled for reduced motion.
const CARD_HOVER =
  'transition-[transform,box-shadow] duration-300 ease-out will-change-transform hover:-translate-y-2 hover:shadow-[0_26px_55px_-18px_color-mix(in_oklab,var(--color-primary)_45%,transparent)] motion-reduce:transform-none motion-reduce:transition-none'

/** The three ways to pay for learning — the unlimited subscription, one-off course bundles,
 * and pay-as-you-go tokens. Shared by the public /plans page and the home "plans" section. */
/** Company accounts (employers and their employees): no personal subscription or tokens.
 * A company buys seats on a single course, or on a bundle of courses. */
function CompanyPlans() {
  const navigate = useNavigate()
  const cards = [
    {
      Icon: BookOpen,
      title: 'A single course',
      sub: 'Seats on one course for your team.',
      head: 'Recorded or live',
      points: ['Pick any course, then the number of seats', 'Name your employees or upload a CSV', 'Add more courses before you pay'],
      cta: 'Browse courses',
      to: '/courses',
    },
    {
      Icon: Package,
      title: 'Bundles',
      sub: 'A set of courses at one seat price.',
      head: 'Split seats your way',
      points: ['Courses chosen by LearnHub', 'Give each course as many seats as you need', 'The same person can join more than one course'],
      cta: 'See bundles',
      to: '/business/packages?tab=bundles',
    },
  ]
  return (
    <div className="relative mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:py-16">
      <div className="mx-auto max-w-2xl animate-reveal text-center">
        <Badge tone="primary">For your company</Badge>
        <h1 className="mt-4 text-2xl font-bold tracking-tight sm:text-5xl">Train your team.</h1>
        <p className="mt-4 text-lg text-muted">Buy seats on a single course, or on a bundle of courses.</p>
      </div>
      <div className="stagger mt-12 grid items-stretch gap-6 md:grid-cols-2">
        {cards.map(({ Icon, title, sub, head, points, cta, to }) => (
          <Card key={title} className={`flex flex-col p-7 ${CARD_HOVER}`}>
            <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text">
              <Icon className="size-6" />
            </span>
            <h2 className="mt-5 text-xl font-semibold">{title}</h2>
            <p className="mt-1 text-sm text-muted">{sub}</p>
            <p className="mt-5 text-lg font-semibold text-text">{head}</p>
            <ul className="mt-6 grid gap-2.5 text-sm">
              {points.map((t) => (
                <li key={t} className="flex gap-2.5">
                  <Check className="mt-0.5 size-4 shrink-0 text-success" /> {t}
                </li>
              ))}
            </ul>
            <div className="mt-auto pt-7">
              <Button size="lg" variant="secondary" className="w-full" onClick={() => navigate(to)}>
                {cta} <ArrowRight />
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}

export function PricingPlans() {
  const { data: me } = useMe()
  if (me?.memberships.length) return <><CompanyPlans /><div className="mx-auto max-w-6xl px-4 pb-8 text-sm text-muted">Existing personal learning remains available. <Button variant="link" onClick={() => window.location.assign('/account/billing')}>Personal billing history</Button><Button variant="link" onClick={() => window.location.assign('/learn')}>My learning</Button></div></>
  return <PersonalPlans />
}

function PersonalPlans() {
  const { data: me } = useMe()
  const { data: plans, isLoading, error, refetch } = useSubscriptionPlans()
  const navigate = useNavigate()
  const { data: subs } = useMySubscriptions(!!me)

  const monthly = plans?.find((p) => p.interval === 'month')
  const yearly = plans?.find((p) => p.interval === 'year')
  const live = subs?.find((s) => s.audience === 'personal' && ['active', 'trialing', 'past_due'].includes(s.status))
  const savePct = monthly && yearly && monthly.currency === yearly.currency && monthly.amount_minor > 0 ? Math.round((1 - yearly.amount_minor / (monthly.amount_minor * 12)) * 100) : 0

  const goAuthed = (path: string) => (me ? navigate(path) : navigate(`/login?next=${encodeURIComponent(path)}`))

  return (
    <div className="relative mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-16">
        <div className="mx-auto max-w-2xl animate-reveal text-center">
          <Badge tone="primary">Pricing</Badge>
          <h1 className="mt-4 text-2xl font-bold tracking-tight sm:text-5xl">Choose how you want to learn.</h1>
          <p className="mt-4 text-lg text-muted">Compare eligible subscription courses and course packages. New token content unlocks are temporarily unavailable.</p>
        </div>

        <div className="stagger mt-12 grid items-stretch gap-6 lg:grid-cols-3">
          {/* 1) Course bundles */}
          <Card className={`flex flex-col p-7 ${CARD_HOVER}`}>
            <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text">
              <Package className="size-6" />
            </span>
            <h2 className="mt-5 text-xl font-semibold">Packages</h2>
            <p className="mt-1 text-sm text-muted">Hand-picked sets of courses for one price.</p>
            <p className="mt-5 text-lg font-semibold text-text">One purchase, configured access period</p>
            <ul className="mt-6 grid gap-2.5 text-sm">
              <li className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-success" /> A themed group of courses together</li>
              <li className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-success" /> See current prices and any savings before checkout</li>
              <li className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-success" /> Access follows the terms shown for each package</li>
            </ul>
            <div className="mt-auto pt-7">
              <Button size="lg" variant="secondary" className="w-full" onClick={() => goAuthed('/packages')}>
                Browse packages <ArrowRight />
              </Button>
            </div>
          </Card>

          {/* 2) Subscription — the headline option, centred */}
          <Card className={`relative flex flex-col p-7 ring-2 ring-primary ${CARD_HOVER}`}>
            <Badge tone="primary" className="absolute -top-3 right-6">Personal learning</Badge>
            <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text">
              <InfinityIcon className="size-6" />
            </span>
            <h2 className="mt-5 text-xl font-semibold">Unlimited subscription</h2>
            <p className="mt-1 text-sm text-muted">Every included course, one simple plan.</p>
            <p className="mt-5 text-4xl font-bold tracking-tight tabular">
              {monthly ? money(monthly.amount_minor, monthly.currency, monthly.exponent) : isLoading ? <Skeleton className="h-10 w-28" /> : '—'}
              <span className="ml-1 text-base font-normal text-muted">/ month</span>
            </p>
            {yearly ? (
              <p className="mt-1 text-sm text-muted">
                or <span className="font-semibold text-text">{money(yearly.amount_minor, yearly.currency, yearly.exponent)}</span> / year
                {savePct > 0 ? <Badge tone="success" className="ml-2">Save {savePct}%</Badge> : null}
              </p>
            ) : null}
            {error ? <ErrorState message="We could not load the current plans." onRetry={() => void refetch()} /> : !isLoading && !monthly && !yearly ? <p className="mt-3 text-sm text-muted">No published subscription plans are available.</p> : null}
            {monthly?.trial_days ? <p className="mt-2 text-sm font-medium text-success">{monthly.trial_days}-day free trial</p> : null}
            <ul className="mt-6 grid gap-2.5 text-sm">
              {SUB_FEATURES.map((t) => (
                <li key={t} className="flex gap-2.5">
                  <Check className="mt-0.5 size-4 shrink-0 text-success" /> {t}
                </li>
              ))}
            </ul>
            <div className="mt-auto pt-7">
              {live ? (
                <div className="rounded-lg bg-success-soft p-4 text-sm text-success">
                  <p className="inline-flex items-center gap-2 font-semibold">
                    <CheckCircle2 className="size-4" /> You're subscribed{live.status === 'trialing' ? ' (free trial)' : ''}
                  </p>
                  <p className="mt-1 text-success/90">{live.cancel_at_period_end ? 'Ends' : 'Renews'} {live.current_period_end ? shortDate(live.current_period_end) : 'soon'}.</p>
                  <Button variant="secondary" size="sm" className="mt-3" onClick={() => navigate('/subscription')}>
                    Manage subscription
                  </Button>
                </div>
              ) : (
                <Button size="lg" className="w-full" disabled={!monthly && !yearly} onClick={() => goAuthed('/subscription')}>
                  {monthly?.trial_days ? 'Start free trial' : 'Choose a plan'}
                </Button>
              )}
            </div>
          </Card>

          {/* 3) Tokens — pay as you go */}
          <Card className={`flex flex-col p-7 ${CARD_HOVER}`}>
            <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text">
              <Coins className="size-6" />
            </span>
            <h2 className="mt-5 text-xl font-semibold">Tokens</h2>
            <p className="mt-1 text-sm text-muted">View your token balance and purchase history.</p>
            <p className="mt-5 text-lg font-semibold text-text">New content unlocks unavailable</p>
            <ul className="mt-6 grid gap-2.5 text-sm">
              <li className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-success" /> Buy a token pack or a custom amount</li>
              <li className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-success" /> Buying tokens does not currently unlock content</li>
              <li className="flex gap-2.5"><Check className="mt-0.5 size-4 shrink-0 text-success" /> Bonus-token campaigns are not currently available</li>
            </ul>
            <div className="mt-auto pt-7">
              <Button size="lg" variant="secondary" className="w-full" onClick={() => goAuthed('/wallet')}>
                View wallet <ArrowRight />
              </Button>
            </div>
          </Card>
        </div>

        <p className="mt-6 text-center text-sm text-muted">
          Running a company?{' '}
          <a className="font-medium text-primary hover:underline" href="mailto:business@learnhub.example.com?subject=LearnHub%20for%20teams">
            Talk to our team
          </a>{' '}
          about training for your whole team.
        </p>

        <section className="mx-auto mt-16 max-w-3xl">
          <h2 className="text-center text-xl font-semibold tracking-tight">Questions</h2>
          <div className="mt-6 grid gap-3">
            {[
              ['Can I mix these?', 'Eligible subscriptions and course packages can coexist. New token course, lecture and material unlocks are temporarily unavailable.'],
              ['Can I cancel the subscription?', 'Any time from Manage billing. You keep access until the end of the period you paid for.'],
              ['What happens to courses I bought or unlocked?', 'Existing personal access keeps its original scope and expiry. Check the access period for each purchase; access is not always permanent.'],
              ['Do certificates expire when my plan ends?', 'A subscription ending does not itself revoke an earned certificate. Any configured certificate expiry or revocation still applies.'],
            ].map(([q, a]) => (
              <details key={q} className="group rounded-xl border border-border-strong bg-surface p-4 shadow-sm transition-colors duration-200 open:border-primary/50 open:shadow hover:border-primary/40">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium">
                  {q}
                  <span className="flex size-7 shrink-0 items-center justify-center rounded-full border border-border bg-surface-2 text-muted transition-all duration-300 ease-out group-open:rotate-45 group-open:border-primary/40 group-open:bg-primary-soft group-open:text-primary-soft-text">
                    <Plus className="size-4" strokeWidth={2} />
                  </span>
                </summary>
                <p className="mt-2 text-sm text-muted">{a}</p>
              </details>
            ))}
          </div>
        </section>
    </div>
  )
}

/** Public pricing page: the shared pricing block over the dashboard backdrop. */
export function PlansPage() {
  return (
    <div className="relative isolate">
      <DashboardBackdrop className="animate-fade-in fixed inset-0 -z-10" />
      {/* Plans page: warm cream wash in light mode (dark mode keeps the artwork). Remove this line to revert. */}
      <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 bg-[#F6F3EF] dark:bg-transparent" />
      <PricingPlans />
    </div>
  )
}
