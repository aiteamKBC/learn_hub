import { Award, BookOpen, Building2, CalendarClock, Coins, CreditCard, GraduationCap, PlayCircle, Radio, Settings, UserRound, Video } from 'lucide-react'
import { useState } from 'react'

import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { CourseThumb } from '@/components/ui/course-thumb'
import { EmptyState, ErrorState, PageHeader, StatCard } from '@/components/ui/misc'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { type QuickView, QuickViews } from '@/components/ui/quick-views'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useMe } from '@/features/identity/auth'
import { type MyProfile, type ProfileCourse, useMyProfile } from '@/features/profile/api'
import { LinkedInIcon } from '@/features/profile/linkedin'
import { cn } from '@/lib/cn'
import { count, shortDate } from '@/lib/format'
import { Link } from '@/lib/router'
import { useUrlState } from '@/lib/url-state'

/** How the learner got a course, in plain words. */
const PAID_WITH: Record<string, { label: string; tone: 'primary' | 'success' | 'warning' | 'info' | 'neutral' }> = {
  money: { label: 'Paid', tone: 'success' },
  tokens: { label: 'Tokens', tone: 'warning' },
  company: { label: 'From your company', tone: 'info' },
  subscription: { label: 'Unlimited plan', tone: 'primary' },
  free: { label: 'Free', tone: 'neutral' },
  gift: { label: 'Given by LearnHub', tone: 'neutral' },
}

type Delivery = 'all' | 'live' | 'recorded'

function Header({ profile }: { profile: MyProfile }) {
  const { data: me } = useMe()
  const name = me?.full_name || profile.full_name || profile.email
  const linkedin = me?.linkedin_url ?? profile.linkedin_url
  const orgs = [...new Set(profile.courses.map((c) => c.org_name).filter(Boolean))] as string[]
  return (
    <Card className="animate-reveal overflow-hidden rounded-2xl">
      <div aria-hidden className="h-20 bg-[radial-gradient(120%_140%_at_0%_0%,color-mix(in_oklab,var(--color-primary)_35%,transparent),transparent_60%),linear-gradient(90deg,var(--color-surface-2),color-mix(in_oklab,var(--color-primary)_12%,var(--color-surface)))] sm:h-24" />
      <div className="flex flex-wrap items-end gap-4 px-5 pb-5 sm:px-6">
        <Avatar name={name} src={me?.avatar_url || profile.avatar_url} size="lg" className="-mt-10 size-20 text-2xl ring-4 ring-surface" />
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-xl font-bold tracking-tight sm:text-2xl">{name}</h2>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            <span className="inline-flex items-center gap-1">
              <CalendarClock className="size-3.5" /> Joined {shortDate(profile.joined_at)}
            </span>
            {orgs.map((o) => (
              <span key={o} className="inline-flex items-center gap-1">
                <Building2 className="size-3.5" /> {o}
              </span>
            ))}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {linkedin ? (
            <Button variant="secondary" size="sm" asChild>
              <a href={linkedin} target="_blank" rel="noopener noreferrer" aria-label="Your LinkedIn profile (opens in a new tab)">
                <LinkedInIcon className="size-4 text-[#0A66C2] dark:text-[#70B5F9]" /> LinkedIn
              </a>
            </Button>
          ) : (
            <Button variant="soft" size="sm" asChild>
              <Link to="/account#profile">
                <LinkedInIcon className="size-4" /> Add LinkedIn
              </Link>
            </Button>
          )}
          <Button variant="ghost" size="sm" asChild>
            <Link to="/account">
              <Settings /> Edit profile
            </Link>
          </Button>
        </div>
      </div>
    </Card>
  )
}

function Stats({ s }: { s: MyProfile['stats'] }) {
  return (
    <div className="stagger grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      <StatCard label="Courses" value={s.courses} icon={<BookOpen />} hint={`${count(s.live)} live · ${count(s.recorded)} recorded`} />
      <StatCard label="Completed" value={s.completed} icon={<GraduationCap />} tone="success" hint={`${count(s.certificates)} ${s.certificates === 1 ? 'certificate' : 'certificates'}`} />
      <StatCard label="How you paid" value={s.paid_money + s.paid_tokens} icon={<CreditCard />} tone="info" hint={`${count(s.paid_money)} by card · ${count(s.paid_tokens)} with tokens${s.from_company ? ` · ${count(s.from_company)} from work` : ''}`} />
      <StatCard label="Token balance" value={s.tokens_balance} icon={<Coins />} tone="warning" hint={`${count(s.tokens_spent)} spent so far`} />
    </div>
  )
}

function CourseRow({ c }: { c: ProfileCourse }) {
  const paid = PAID_WITH[c.paid_with] ?? { label: 'Other', tone: 'neutral' as const }
  const progress = Math.round(c.progress_pct)
  return (
    <Link
      to={`/learn/${c.slug}`}
      className="group flex items-center gap-4 rounded-2xl border border-border bg-surface p-3 shadow-sm transition-lift hover:-translate-y-0.5 hover:shadow motion-reduce:transform-none"
    >
      <CourseThumb src={c.thumbnail_url} title={c.title} className="h-16 w-24 shrink-0 rounded-lg sm:h-20 sm:w-32" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={c.delivery === 'live' ? 'danger' : 'neutral'}>
            {c.delivery === 'live' ? <Radio className="size-3" /> : <PlayCircle className="size-3" />}
            {c.delivery === 'live' ? 'Live' : 'Recorded'}
          </Badge>
          <Badge tone={paid.tone}>{c.paid_with === 'company' && c.org_name ? c.org_name : paid.label}</Badge>
          {c.certificate_id ? (
            <Badge tone="success">
              <Award className="size-3" /> Certificate
            </Badge>
          ) : null}
        </div>
        <h3 className="mt-1.5 truncate font-semibold group-hover:text-primary">{c.title}</h3>
        <div className="mt-2 flex items-center gap-3">
          <Progress value={progress} label={`${c.title}: ${progress}% complete`} className="h-2 flex-1" />
          <span className="w-10 text-right text-xs font-medium text-muted tabular">{progress}%</span>
        </div>
        {c.delivery === 'live' ? (
          <p className="mt-1 text-xs text-muted">
            Attended {c.sessions_attended} of {c.sessions_held} {c.sessions_held === 1 ? 'session' : 'sessions'} so far
          </p>
        ) : null}
        {c.access_expires_at ? <p className="mt-1 text-xs text-muted">Access until {shortDate(c.access_expires_at)}</p> : null}
      </div>
    </Link>
  )
}

function CoursesTab({ courses }: { courses: ProfileCourse[] }) {
  const [delivery, setDelivery] = useState<Delivery>('all')
  const [paid, setPaid] = useState<'' | 'money' | 'tokens' | 'company'>('')
  const shown = courses.filter((c) => (delivery === 'all' || c.delivery === delivery) && (!paid || c.paid_with === paid))
  const views: QuickView<Delivery>[] = [
    { key: 'all', label: 'All', count: courses.length },
    { key: 'live', label: 'Live', count: courses.filter((c) => c.delivery === 'live').length, icon: <Radio /> },
    { key: 'recorded', label: 'Recorded', count: courses.filter((c) => c.delivery === 'recorded').length, icon: <PlayCircle /> },
  ]
  // only offer the ways of paying this learner actually has
  const paidOptions = (
    [
      { value: 'money', label: 'Card' },
      { value: 'tokens', label: 'Tokens' },
      { value: 'company', label: 'From work' },
    ] as const
  ).filter((o) => courses.some((c) => c.paid_with === o.value))
  if (!courses.length) {
    return (
      <Card className="rounded-2xl">
        <EmptyState icon={<BookOpen />} title="No courses yet" body="Courses you buy, unlock or get from work will show here." action={<Button asChild><Link to="/courses">Browse courses</Link></Button>} />
      </Card>
    )
  }
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <QuickViews label="Show courses" views={views} value={delivery} onChange={setDelivery} />
        {paidOptions.length > 1 ? (
          <div role="group" aria-label="Paid with" className="flex flex-wrap items-center gap-1.5 text-sm">
            <span className="text-xs text-muted">Paid with</span>
            {paidOptions.map((o) => (
              <button
                key={o.value}
                type="button"
                aria-pressed={paid === o.value}
                onClick={() => setPaid(paid === o.value ? '' : o.value)}
                className={cn(
                  'rounded-full border px-2.5 py-1 text-xs transition-[background-color,border-color,color] duration-200',
                  paid === o.value ? 'border-primary bg-primary-soft font-medium text-primary-soft-text' : 'border-border text-muted hover:text-text',
                )}
              >
                {o.label}
              </button>
            ))}
          </div>
        ) : null}
      </div>
      {shown.length ? (
        <div className="stagger grid gap-3">
          {shown.map((c) => (
            <CourseRow key={c.enrollment_id} c={c} />
          ))}
        </div>
      ) : (
        <Card className="rounded-2xl">
          <EmptyState icon={delivery === 'live' ? <Video /> : <PlayCircle />} title="Nothing matches" body="Try another view or payment filter." />
        </Card>
      )}
    </div>
  )
}

function ShortcutCard({ to, icon, title, body }: { to: string; icon: React.ReactNode; title: string; body: string }) {
  return (
    <Link to={to} className="group flex items-start gap-3 rounded-2xl border border-border bg-surface p-4 shadow-sm transition-lift hover:-translate-y-0.5 hover:shadow motion-reduce:transform-none">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text [&_svg]:size-5">{icon}</span>
      <span className="min-w-0">
        <span className="block font-semibold group-hover:text-primary">{title}</span>
        <span className="block text-sm text-muted">{body}</span>
      </span>
    </Link>
  )
}

function MoreTab({ s }: { s: MyProfile['stats'] }) {
  return (
    <div className="stagger grid gap-3 sm:grid-cols-2">
      <ShortcutCard to="/learn/achievements?section=certificates" icon={<Award />} title="Certificates" body={`${count(s.certificates)} earned. Download them or add them to LinkedIn.`} />
      <ShortcutCard to="/learn/live" icon={<Radio />} title="Live sessions" body="Your live places and the next sessions." />
      <ShortcutCard to="/learn/live?section=coaching" icon={<UserRound />} title="Coaching" body="Your coach, sessions left and messages." />
      <ShortcutCard to="/billing?section=tokens" icon={<Coins />} title="Token wallet" body={`${count(s.tokens_balance)} tokens left.`} />
      <ShortcutCard to="/billing?section=orders" icon={<CreditCard />} title="Purchase history" body="Orders, receipts and instalments." />
      <ShortcutCard to="/account" icon={<Settings />} title="Settings" body="Name, LinkedIn, password and notifications." />
    </div>
  )
}

/** The learner's own profile: who they are, what they learn (live or recorded) and how they paid. */
export function ProfilePage() {
  const { data, isLoading, error, refetch } = useMyProfile()
  const { value, set } = useUrlState({ tab: { kind: 'choice', options: ['courses', 'more'] as const, default: 'courses', push: true } })

  return (
    <>
      <PageHeader title="My profile" description="Your courses, how you take them and how you paid, in one place." />
      {isLoading ? (
        <div className="grid gap-4" aria-busy="true" aria-label="Loading your profile">
          <Skeleton className="h-44 rounded-2xl" />
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {Array.from({ length: 4 }, (_, i) => (
              <Skeleton key={i} className="h-28 rounded-xl" />
            ))}
          </div>
          <Skeleton className="h-24 rounded-2xl" />
        </div>
      ) : error || !data ? (
        <ErrorState message={error?.message ?? "We couldn't load your profile."} onRetry={() => void refetch()} />
      ) : (
        <div className="grid animate-reveal gap-6">
          <Header profile={data} />
          <Stats s={data.stats} />
          <Tabs value={value.tab} onValueChange={(v) => set({ tab: v })}>
            <TabsList>
              <TabsTrigger value="courses">
                <BookOpen className="mr-1.5 size-4" /> Courses
              </TabsTrigger>
              <TabsTrigger value="more">
                <Award className="mr-1.5 size-4" /> Certificates & more
              </TabsTrigger>
            </TabsList>
            <TabsContent value="courses" className="mt-4">
              <CoursesTab courses={data.courses} />
            </TabsContent>
            <TabsContent value="more" className="mt-4">
              <MoreTab s={data.stats} />
            </TabsContent>
          </Tabs>
        </div>
      )}
    </>
  )
}
