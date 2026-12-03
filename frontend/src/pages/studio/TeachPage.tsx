import {
  ArrowLeft,
  ArrowRight,
  BadgeCheck,
  ChartNoAxesColumnIncreasing,
  Check,
  CircleSlash,
  Clock,
  FileText,
  GraduationCap,
  Layers,
  LifeBuoy,
  Link2,
  Search,
  Sparkles,
  UserRound,
  Users,
  X,
} from 'lucide-react'
import { type FormEvent, type KeyboardEvent, useRef, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Field, Input, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useMe } from '@/features/identity/auth'
import { useApplyToTeach } from '@/features/studio/api'
import { cn } from '@/lib/cn'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

const MAX_TOPICS = 10
const MIN_BIO = 30

const REASONS = [
  { Icon: Users, title: 'Reach more learners', body: 'Share what you know with individual learners and company teams.' },
  { Icon: Layers, title: 'Teach your way', body: 'Create recorded courses, live sessions, or both.' },
  { Icon: ChartNoAxesColumnIncreasing, title: 'Build your profile', body: 'Your name and headline appear on every course you publish.' },
]

const PROCESS = [
  { Icon: FileText, title: 'Submit your application', body: 'Your profile and the topics you teach.' },
  { Icon: Search, title: 'We review it', body: 'Our team checks every application before you can publish.' },
  { Icon: Check, title: 'Get a decision', body: "We'll let you know as soon as you're approved." },
  { Icon: GraduationCap, title: 'Open your studio', body: 'Build courses and live sessions, then send them for review.' },
]

// ---------------------------------------------------------------- artwork
/** A mortarboard drawn in our own palette: says "teaching" at a glance, decorative only. */
function CapArt({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 160 112" aria-hidden className={cn('h-24 w-auto', className)}>
      <ellipse cx="82" cy="104" rx="46" ry="5" className="fill-text/10" />
      <path d="M48 52v28c0 10 15 18 34 18s34-8 34-18V52" className="fill-text/85" />
      <path d="M48 80c0 10 15 18 34 18s34-8 34-18" className="fill-none stroke-text/30" strokeWidth="2" />
      <path d="M82 18 152 46 82 74 12 46Z" className="fill-text" />
      <path d="M82 18 152 46 82 74 12 46Z" className="fill-none stroke-white/15" strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M82 46 42 60v30" className="fill-none stroke-primary" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="82" cy="46" r="5" className="fill-primary" />
      <path d="M36 90h12l3 14H33Z" className="fill-primary" />
    </svg>
  )
}

// ---------------------------------------------------------------- form pieces
function StepTabs({ step, onPick, locked }: { step: 0 | 1; onPick: (s: 0 | 1) => void; locked: boolean }) {
  const items = [
    { title: 'Your profile', body: 'Tell us about yourself' },
    { title: 'Teaching expertise', body: 'What you teach and your work' },
  ]
  return (
    <ol className="grid gap-3 sm:grid-cols-2" aria-label="Application steps">
      {items.map((it, i) => {
        const active = step === i
        const done = step > i
        // step 2 stays clickable while locked: a click shows what's missing in step 1
        const waiting = i === 1 && locked && !active
        return (
          <li key={it.title}>
            <button
              type="button"
              onClick={() => onPick(i as 0 | 1)}
              aria-current={active ? 'step' : undefined}
              aria-disabled={waiting || undefined}
              title={waiting ? 'Finish your profile first' : undefined}
              className={cn(
                'flex w-full items-center gap-3 rounded-2xl border p-3 text-left transition-[background-color,border-color,box-shadow,opacity] duration-200 focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-primary/25',
                active ? 'border-primary/60 bg-primary-soft/60 shadow-sm' : 'border-border bg-surface-2/60 hover:border-border-strong',
                waiting && 'cursor-not-allowed opacity-60 hover:border-border',
              )}
            >
              <span
                className={cn(
                  'flex size-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold tabular transition-colors duration-200',
                  active ? 'bg-primary text-on-primary' : done ? 'bg-primary-soft text-primary-soft-text' : 'bg-surface text-muted ring-1 ring-border',
                )}
              >
                {done ? <Check className="size-4" /> : `0${i + 1}`}
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-semibold text-text">{it.title}</span>
                <span className="block truncate text-[13px] text-muted">{it.body}</span>
              </span>
            </button>
          </li>
        )
      })}
    </ol>
  )
}

/** Free-text topics as removable chips: Enter or a comma adds one, Backspace on an empty box removes the last. */
function TopicsInput({
  value,
  onChange,
  fieldProps,
}: {
  value: string[]
  onChange: (v: string[]) => void
  fieldProps: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }
}) {
  const [draft, setDraft] = useState('')
  const full = value.length >= MAX_TOPICS
  const add = () => {
    const t = draft.replace(/,/g, ' ').trim().slice(0, 60)
    setDraft('')
    if (!t || full || value.some((v) => v.toLowerCase() === t.toLowerCase())) return
    onChange([...value, t])
  }
  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault()
      add()
    } else if (e.key === 'Backspace' && !draft && value.length) {
      onChange(value.slice(0, -1))
    }
  }
  return (
    <div
      className={cn(
        'flex min-h-10 flex-wrap items-center gap-1.5 rounded-2xl border border-border bg-surface px-2 py-1.5 shadow-sm transition-colors focus-within:border-primary focus-within:ring-3 focus-within:ring-primary/20 hover:border-border-strong',
        fieldProps['aria-invalid'] && 'border-danger focus-within:ring-danger/20',
      )}
    >
      <ul className="contents" aria-label="Topics added">
        {value.map((t) => (
          <li key={t} className="animate-reveal inline-flex items-center gap-1 rounded-full bg-primary-soft py-1 pl-3 pr-1 text-[13px] font-medium text-primary-soft-text">
            {t}
            <button
              type="button"
              onClick={() => onChange(value.filter((v) => v !== t))}
              className="flex size-5 items-center justify-center rounded-full transition-colors hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
              aria-label={`Remove ${t}`}
            >
              <X className="size-3.5" />
            </button>
          </li>
        ))}
      </ul>
      <input
        {...fieldProps}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKey}
        onBlur={add}
        disabled={full}
        maxLength={60}
        placeholder={full ? 'Ten topics added' : value.length ? 'Add another topic' : 'e.g. Fire safety, First aid, Excel'}
        className="h-7 min-w-40 flex-1 bg-transparent px-1.5 text-sm text-text placeholder:text-subtle focus:outline-none disabled:cursor-not-allowed"
      />
    </div>
  )
}

function ApplyForm({ again, onDone }: { again?: boolean; onDone?: () => void }) {
  const apply = useApplyToTeach()
  const [step, setStep] = useState<0 | 1>(0)
  const [headline, setHeadline] = useState('')
  const [bio, setBio] = useState('')
  const [topics, setTopics] = useState<string[]>([])
  const [website, setWebsite] = useState('')
  const [touched, setTouched] = useState<[boolean, boolean]>([false, false])

  const errors = {
    headline: headline.trim().length < 3 ? 'Write a headline of at least 3 characters.' : undefined,
    bio: bio.trim().length < MIN_BIO ? `Tell learners a little more: at least ${MIN_BIO} characters.` : undefined,
    topics: topics.length ? undefined : 'Add at least one topic you teach.',
    website: website.trim() && !website.trim().startsWith('https://') ? 'Use a link that starts with https://' : undefined,
  }
  const profileOk = !errors.headline && !errors.bio
  const show = (s: 0 | 1, e?: string) => (touched[s] ? e : undefined)
  const headlineRef = useRef<HTMLInputElement>(null)
  const bioRef = useRef<HTMLTextAreaElement>(null)
  const bioLeft = MIN_BIO - bio.trim().length

  // Moving forward checks the profile first and puts the cursor on what's missing;
  // going back is always allowed.
  const go = (s: 0 | 1) => {
    if (s === 1 && !profileOk) {
      setTouched(([, b]) => [true, b])
      setStep(0)
      requestAnimationFrame(() => (errors.headline ? headlineRef : bioRef).current?.focus())
      return
    }
    setStep(s)
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (step === 0) return go(1)
    setTouched([true, true])
    if (!profileOk) return setStep(0)
    if (errors.topics || errors.website) return
    apply.mutate(
      { headline: headline.trim(), bio: bio.trim(), website_url: website.trim(), expertise: topics },
      {
        onSuccess: () => (toast.success(again ? 'Application updated' : 'Application sent'), onDone?.()),
        onError: (err) => toast.error((err as Error).message),
      },
    )
  }

  return (
    <Card className="min-w-0">
      <CardBody className="grid gap-6">
        <StepTabs step={step} onPick={go} locked={!profileOk} />
        <form onSubmit={submit} className="grid gap-5" noValidate>
          <div key={step} className="animate-reveal grid gap-5">
            {step === 0 ? (
              <>
                <div>
                  <h2 className="text-lg font-semibold tracking-tight text-text">{again ? 'Update your profile' : 'Your profile'}</h2>
                  <p className="mt-0.5 text-sm text-muted">Your headline appears on your courses. Our team reads all of it when reviewing. Plain text only.</p>
                </div>
                <Field label="Professional headline" hint="For example: Health and safety trainer with 12 years in construction" error={show(0, errors.headline)}>
                  {(p) => <Input {...p} ref={headlineRef} icon={<UserRound />} value={headline} onChange={(e) => setHeadline(e.target.value)} maxLength={160} required autoComplete="off" />}
                </Field>
                <Field
                  label="About you"
                  hint={
                    bioLeft > 0
                      ? `${bio.trim().length} / ${MIN_BIO} characters minimum · your background, what you teach, and why learners can trust you`
                      : `${bio.length} / 5000 · your background, what you teach, and why learners can trust you`
                  }
                  error={show(0, errors.bio && `${errors.bio} ${bioLeft} more to go.`)}
                >
                  {(p) => <Textarea {...p} ref={bioRef} value={bio} onChange={(e) => setBio(e.target.value)} maxLength={5000} rows={6} required />}
                </Field>
              </>
            ) : (
              <>
                <div>
                  <h2 className="text-lg font-semibold tracking-tight text-text">Teaching expertise</h2>
                  <p className="mt-0.5 text-sm text-muted">The topics you'd teach help our team review your application.</p>
                </div>
                <Field label="Topics you teach" hint={`Press Enter after each topic · ${topics.length} of ${MAX_TOPICS}`} error={show(1, errors.topics)}>
                  {(p) => <TopicsInput value={topics} onChange={setTopics} fieldProps={p} />}
                </Field>
                <Field label="Website or portfolio (optional)" hint="Your site or a professional profile, such as LinkedIn" error={show(1, errors.website)}>
                  {(p) => (
                    <Input {...p} icon={<Link2 />} type="url" inputMode="url" placeholder="https://" value={website} onChange={(e) => setWebsite(e.target.value)} maxLength={500} />
                  )}
                </Field>
              </>
            )}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5">
            {step === 1 ? (
              <Button type="button" variant="ghost" onClick={() => go(0)}>
                <ArrowLeft /> Back to your profile
              </Button>
            ) : touched[0] && !profileOk ? (
              // says exactly why step 2 won't open yet, right next to the button
              <p role="status" className="animate-reveal text-sm font-medium text-danger">
                {errors.headline ? 'Add your headline to continue.' : `Add ${bioLeft} more character${bioLeft === 1 ? '' : 's'} to "About you" to continue.`}
              </p>
            ) : (
              <span />
            )}
            {step === 0 ? (
              <Button type="submit">
                Continue to teaching expertise <ArrowRight />
              </Button>
            ) : (
              <Button type="submit" loading={apply.isPending}>
                {again ? 'Send update' : 'Send application'} <ArrowRight />
              </Button>
            )}
          </div>
        </form>
      </CardBody>
    </Card>
  )
}

// ---------------------------------------------------------------- side panels
function Reasons() {
  return (
    <Card>
      <CardHeader title="Why teach on LearnHub?" />
      <CardBody>
        <ul className="stagger grid gap-4">
          {REASONS.map(({ Icon, title, body }) => (
            <li key={title} className="flex gap-3">
              <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text [&_svg]:size-5">
                <Icon />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-text">{title}</p>
                <p className="text-[13px] text-muted">{body}</p>
              </div>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  )
}

/** The real path from applicant to instructor; `current` is where this person is now. */
function Process({ current }: { current: number }) {
  return (
    <Card>
      <CardHeader title="How it works" />
      <CardBody>
        <ol className="stagger grid">
          {PROCESS.map(({ Icon, title, body }, i) => {
            const done = i < current
            const now = i === current
            return (
              <li key={title} className="relative flex gap-3 pb-5 last:pb-0" aria-current={now ? 'step' : undefined}>
                {i < PROCESS.length - 1 ? (
                  <span aria-hidden className={cn('absolute left-[19px] top-10 bottom-0 w-0.5', done ? 'bg-primary/50' : 'bg-border')} />
                ) : null}
                <span
                  className={cn(
                    'relative flex size-10 shrink-0 items-center justify-center rounded-full [&_svg]:size-[18px]',
                    now ? 'bg-primary text-on-primary shadow-[0_0_0_5px_var(--primary-soft)]' : done ? 'bg-primary-soft text-primary-soft-text' : 'bg-surface-2 text-muted ring-1 ring-border',
                  )}
                >
                  {done ? <Check /> : <Icon />}
                </span>
                <div className="min-w-0 pt-0.5">
                  <p className={cn('text-sm font-semibold', now || done ? 'text-text' : 'text-muted')}>
                    {title}
                    {now ? <span className="sr-only"> (you are here)</span> : null}
                  </p>
                  <p className="text-[13px] text-muted">{body}</p>
                </div>
              </li>
            )
          })}
        </ol>
      </CardBody>
    </Card>
  )
}

function Aside({ current }: { current: number }) {
  return (
    <div className="grid h-fit gap-6">
      <Reasons />
      <Process current={current} />
    </div>
  )
}

// ---------------------------------------------------------------- page
export function TeachPage() {
  const { data: me, isLoading, error, refetch } = useMe()
  const [editing, setEditing] = useState(false)
  const status = me?.instructor_status ?? 'none'

  const header = (
    <PageHeader
      back={
        <Button variant="ghost" size="sm" className="-ml-2 mb-2" asChild>
          <Link to="/">
            <ArrowLeft className="size-4" /> Back to home
          </Link>
        </Button>
      }
      title="Teach on LearnHub"
      description="Share what you know with learners and professionals across the UK."
      actions={<CapArt className="hidden md:block" />}
    />
  )

  if (error) return <ErrorState message={(error as Error).message} onRetry={() => void refetch()} />
  if (isLoading || !me)
    return (
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <Skeleton className="h-[30rem] rounded-2xl" />
        <div className="grid h-fit gap-6">
          <Skeleton className="h-56 rounded-2xl" />
          <Skeleton className="h-72 rounded-2xl" />
        </div>
      </div>
    )

  return (
    <div className="animate-reveal">
      {header}
      {status === 'approved' ? (
        <Card>
          <EmptyState
            icon={<BadgeCheck />}
            title="You're an approved instructor"
            body="Your studio is ready. Create a course, build its lessons and send it for review."
            action={
              <Button asChild>
                <Link to="/studio">
                  Open the studio <ArrowRight />
                </Link>
              </Button>
            }
          />
        </Card>
      ) : status === 'suspended' ? (
        <Card>
          <EmptyState
            icon={<CircleSlash />}
            title="Your instructor account is paused"
            body="You can't use the studio at the moment. Contact support and we'll explain what happens next."
            action={
              <Button variant="secondary" asChild>
                <Link to="/support">
                  <LifeBuoy /> Contact support
                </Link>
              </Button>
            }
          />
        </Card>
      ) : status === 'pending' && !editing ? (
        <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
          <Card className="h-fit min-w-0">
            <EmptyState
              icon={<Clock />}
              title="We're reviewing your application"
              body="Thanks for applying. Our team will look at your profile soon, and we'll let you know the decision."
              action={
                <Button variant="secondary" onClick={() => setEditing(true)}>
                  Update my application
                </Button>
              }
            />
          </Card>
          <Aside current={1} />
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
          <div className="grid h-fit min-w-0 gap-4">
            {status === 'rejected' ? (
              <p className="flex gap-2 rounded-lg border border-warning/40 bg-warning-soft p-3 text-sm text-text">
                <Sparkles className="mt-0.5 size-4 shrink-0 text-warning" />
                Your last application wasn't approved. You're welcome to apply again with more detail about what you teach.
              </p>
            ) : null}
            <ApplyForm again={status === 'pending'} onDone={() => setEditing(false)} />
          </div>
          <Aside current={status === 'pending' ? 1 : 0} />
        </div>
      )}
    </div>
  )
}
