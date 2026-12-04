/**
 * Course page: the live intakes an individual can join. A running intake stays open until
 * its middle; what was missed is covered by recordings, and instalments already due are
 * paid with the deposit.
 */
import { CalendarDays, History, Users, Video } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { gbp } from '@/features/corporate/format'
import { LiveCoachTick, useLiveCoachOffer } from '@/features/coaching/LiveCoachOption'
import { useMe } from '@/features/identity/auth'
import { shortDate } from '@/lib/format'
import { useState } from 'react'

import { Link, useNavigate } from '@/lib/router'
import { toast } from '@/lib/toast'

import { type LiveIntake, useBookLiveIntake, useLiveIntakes } from './api'

function IntakeRow({ i, mine, slug, coach, coachMinor }: { i: LiveIntake; mine: boolean; slug: string; coach: boolean; coachMinor: number }) {
  const book = useBookLiveIntake()
  const me = useMe()
  const navigate = useNavigate()
  const onBook = () => {
    if (!me.data) return navigate(`/login?next=${encodeURIComponent(`/courses/${slug}`)}`)
    book.mutate({ cohortId: i.id, withCoaching: coach }, { onError: (e) => toast.error((e as Error).message) })
  }
  return (
    <li className="grid gap-3 rounded-xl border border-border p-4 sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="grid gap-1 text-sm">
        <p className="flex flex-wrap items-center gap-2 font-semibold">
          {i.title || 'Intake'} {i.running ? <Badge tone="warning">Running now</Badge> : <Badge tone="info">Upcoming</Badge>}
        </p>
        <p className="flex items-center gap-1.5 text-muted">
          <CalendarDays className="size-4" /> {i.running ? 'Started' : 'Starts'} {shortDate(String(i.starts_on))}
          {i.ends_on ? ` · ends ${shortDate(String(i.ends_on))}` : ''}
        </p>
        {i.running ? (
          <p className="flex items-start gap-1.5 text-xs text-muted">
            <History className="mt-0.5 size-3.5 shrink-0" />
            {i.sessions_held} session{i.sessions_held === 1 ? '' : 's'} held so far. You catch up with recordings. Joining closes {i.joins_close_on ? shortDate(String(i.joins_close_on)) : 'soon'}.
          </p>
        ) : null}
        <p className="flex items-center gap-1.5 text-xs text-muted">
          <Users className="size-3.5" /> {i.places_left ? `${i.places_left} place${i.places_left === 1 ? '' : 's'} left` : 'Full'}
        </p>
      </div>
      <div className="grid gap-1 sm:justify-items-end">
        <span className="text-sm">
          Pay now <strong className="tabular">{gbp(i.pay_now_minor + (coach ? coachMinor : 0))}</strong>
        </span>
        {mine ? (
          <Button asChild variant="secondary" size="sm">
            <Link to="/learn/live">You have a place</Link>
          </Button>
        ) : (
          <Button size="sm" onClick={onBook} loading={book.isPending} loadingText="Booking…" disabled={!i.places_left}>
            Book a place
          </Button>
        )}
      </div>
    </li>
  )
}

export function LiveIntakes({ slug, courseId }: { slug: string; courseId?: string }) {
  const q = useLiveIntakes(slug)
  const me = useMe()
  const [coach, setCoach] = useState(false)
  const offer = useLiveCoachOffer(courseId, !!me.data)
  const withCoach = coach && !!offer && !offer.plan_id
  if (q.isLoading) return <Skeleton className="h-40 rounded-2xl" />
  const o = q.data
  if (!o?.available || !o.plan) return null
  const plan = o.plan
  return (
    <section id="live-intakes" aria-labelledby="live-intakes-title" className="animate-reveal scroll-mt-24 rounded-2xl border border-border bg-surface p-5 shadow-sm sm:p-6">
      <div className="flex items-center gap-3">
        <span className="flex size-9 items-center justify-center rounded-full bg-primary-soft text-primary">
          <Video className="size-5" />
        </span>
        <h2 id="live-intakes-title" className="text-lg font-bold tracking-tight">
          Live intakes
        </h2>
      </div>
      <p className="mt-2 text-sm text-muted">
        {plan.programme_months} months with a tutor. {gbp(plan.deposit_minor)} deposit covers the first {plan.deposit_months} months
        {plan.instalments.length ? `, then ${plan.instalments.map((p) => `${gbp(p.amount_minor)} for ${p.months} months`).join(', ')}` : ''}. Total {gbp(plan.seat_price_minor)}.
      </p>
      {courseId && me.data && o.intakes.length ? (
        <div className="mt-4">
          <LiveCoachTick courseId={courseId} checked={coach} onChange={setCoach} />
        </div>
      ) : null}
      {o.intakes.length ? (
        <ul className="stagger mt-4 grid gap-3">
          {o.intakes.map((i) => (
            <IntakeRow key={i.id} i={i} mine={o.my_seat_cohort_id === i.id} slug={slug} coach={withCoach} coachMinor={offer?.price_gbp_minor ?? 0} />
          ))}
        </ul>
      ) : (
        <p className="mt-4 text-sm text-muted">No intakes are open right now. New dates appear here.</p>
      )}
    </section>
  )
}
