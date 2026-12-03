import { AlertTriangle, CalendarClock, CalendarPlus, CheckCircle2, History, MessagesSquare, Video, X } from 'lucide-react'
import { useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'

import { Avatar } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Ring } from '@/components/ui/ring'
import {
  type CoachingBooking,
  type CoachingPlan,
  type CoachingPlanDetail,
  useBookSlot,
  useCancelBooking,
  useCoachingPlan,
  useMyCoaching,
  usePlanMessages,
  useSendPlanMessage,
} from '@/features/coaching/api'
import { BookingStatusPill, byDay, ListSkeleton, MessageThread, PlanStatusPill, sendWith, sessionTime, timeOnly } from '@/features/coaching/ui'
import { cn } from '@/lib/cn'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

export function CoachingPage() {
  const { planId } = useParams()
  const [params, setParams] = useSearchParams()
  const q = useMyCoaching()
  const plans = q.data?.items ?? []
  const selectedId = planId ?? (plans.length === 1 ? plans[0]!.id : undefined)

  return (
    <>
      <PageHeader title="My coaching" description="Book 1:1 sessions, message your coach and keep track of what is left." />
      {params.get('coaching') === 'paid' ? (
        <div role="status" className="mb-5 flex animate-reveal items-start gap-3 rounded-lg border border-success/30 bg-success-soft px-4 py-3 text-sm text-success">
          <CheckCircle2 className="mt-0.5 size-4 shrink-0" />
          <p className="flex-1">Payment received. We will match you with a coach soon and let you know.</p>
          <button
            type="button"
            aria-label="Dismiss"
            className="rounded p-0.5 hover:bg-success/10"
            onClick={() => {
              params.delete('coaching')
              setParams(params, { replace: true })
            }}
          >
            <X className="size-4" />
          </button>
        </div>
      ) : null}
      {q.error ? (
        <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
      ) : q.isLoading ? (
        <ListSkeleton rows={2} />
      ) : !plans.length ? (
        <Card>
          <EmptyState
            icon={<MessagesSquare />}
            title="No coaching yet"
            body="Some courses offer a coach. Add one in your cart or on the course page."
            action={
              <Button asChild variant="secondary">
                <Link to="/learn/browse">Browse courses</Link>
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid animate-reveal gap-6 lg:grid-cols-[320px_minmax(0,1fr)]">
          <ul className="stagger grid content-start gap-3" aria-label="Your coaching plans">
            {plans.map((p) => (
              <li key={p.id}>
                <PlanCard plan={p} selected={p.id === selectedId} />
              </li>
            ))}
          </ul>
          <div className="min-w-0">
            {selectedId ? (
              <PlanDetail key={selectedId} planId={selectedId} />
            ) : (
              <Card>
                <EmptyState icon={<MessagesSquare />} title="Pick a plan" body="Choose a course on the left to see sessions and messages." />
              </Card>
            )}
          </div>
        </div>
      )}
    </>
  )
}

function PlanCard({ plan, selected }: { plan: CoachingPlan; selected: boolean }) {
  const pctLeft = plan.sessions_total ? (plan.sessions_left / plan.sessions_total) * 100 : 0
  return (
    <Link
      to={`/learn/coaching/${plan.id}`}
      aria-current={selected ? 'page' : undefined}
      className={cn(
        'flex items-center gap-3 rounded-xl border bg-surface p-4 shadow-sm transition-lift hover:-translate-y-0.5 hover:shadow focus-visible:outline-2 focus-visible:outline-primary',
        selected ? 'border-primary' : 'border-border',
      )}
    >
      {plan.coach ? <Avatar name={plan.coach.name} src={plan.coach.photo_url || undefined} size="lg" /> : <Avatar name="?" size="lg" />}
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold">{plan.course.title}</p>
        <p className="truncate text-[13px] text-muted">{plan.coach ? plan.coach.name : 'No coach yet'}</p>
        {plan.company ? <p className="truncate text-[12px] text-subtle">Via {plan.company}</p> : null}
        <div className="mt-1.5">
          <PlanStatusPill status={plan.status} />
        </div>
      </div>
      <div className="shrink-0 text-center">
        <Ring value={pctLeft} size={58} stroke={6} />
        <p className="mt-1 text-[11px] text-muted tabular">
          {plan.sessions_left}/{plan.sessions_total} left
        </p>
      </div>
    </Link>
  )
}

function PlanDetail({ planId }: { planId: string }) {
  const q = useCoachingPlan(planId)
  if (q.error) return <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
  if (q.isLoading || !q.data) return <ListSkeleton rows={3} />
  const plan = q.data
  const ended = plan.status === 'ended'
  return (
    <div className="grid animate-reveal gap-5">
      <Card className="flex flex-wrap items-center gap-4 p-5">
        {plan.coach ? <Avatar name={plan.coach.name} src={plan.coach.photo_url || undefined} size="lg" /> : <Avatar name="?" size="lg" />}
        <div className="min-w-0 flex-1">
          <p className="text-[13px] text-muted">{plan.course.title}</p>
          <p className="text-lg font-semibold">{plan.coach ? plan.coach.name : 'Waiting for a coach'}</p>
          <p className="text-sm text-muted">
            {plan.sessions_left} of {plan.sessions_total} sessions left
          </p>
        </div>
        <PlanStatusPill status={plan.status} />
      </Card>

      {plan.status === 'awaiting_coach' ? (
        <p className="rounded-lg bg-warning-soft px-4 py-3 text-sm text-warning">We are choosing a coach for you. You can book sessions once they are assigned.</p>
      ) : null}
      {ended ? <p className="rounded-lg bg-surface-2 px-4 py-3 text-sm text-muted">This coaching has ended. Your history stays here to read.</p> : null}

      <Section icon={<CalendarClock />} title="Upcoming sessions">
        {plan.upcoming.length ? (
          <ul className="stagger grid gap-2">
            {plan.upcoming.map((b) => (
              <li key={b.id}>
                <UpcomingRow booking={b} planId={plan.id} />
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted">No sessions booked.</p>
        )}
      </Section>

      {!ended && plan.coach ? <OpenSlots plan={plan} /> : null}

      <Section icon={<MessagesSquare />} title="Messages">
        <Messages planId={plan.id} disabled={ended} />
      </Section>

      {plan.past.length ? (
        <Section icon={<History />} title="Past sessions">
          <ul className="grid gap-2">
            {plan.past.map((b) => (
              <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-4 py-3 text-sm">
                <span className="tabular">{sessionTime(b.starts_at, b.ends_at)}</span>
                <BookingStatusPill status={b.status} />
              </li>
            ))}
          </ul>
        </Section>
      ) : null}
    </div>
  )
}

function Section({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <Card className="p-5">
      <h2 className="mb-3 flex items-center gap-2 text-base font-semibold [&_svg]:size-4 [&_svg]:text-primary">
        {icon} {title}
      </h2>
      {children}
    </Card>
  )
}

function UpcomingRow({ booking, planId }: { booking: CoachingBooking; planId: string }) {
  const cancel = useCancelBooking(planId)
  const [confirming, setConfirming] = useState(false)
  const doCancel = () =>
    cancel.mutate(booking.id, {
      onSuccess: () => toast.success(booking.late_cancel ? 'Session cancelled. It still counts as used.' : 'Session cancelled. It is back in your plan.'),
      onError: (e) => toast.error(e.message),
    })
  return (
    <div className="rounded-lg border border-border px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 flex-1 text-sm font-medium tabular">{sessionTime(booking.starts_at, booking.ends_at)}</span>
        {booking.join_url ? (
          <Button asChild size="sm">
            <a href={booking.join_url} target="_blank" rel="noreferrer noopener">
              <Video /> Join
            </a>
          </Button>
        ) : null}
        {booking.can_cancel && !confirming ? (
          <Button size="sm" variant="ghost" onClick={() => (booking.late_cancel ? setConfirming(true) : doCancel())} loading={cancel.isPending} loadingText="Cancelling…">
            Cancel
          </Button>
        ) : null}
      </div>
      {confirming ? (
        <div role="alertdialog" aria-label="Confirm late cancel" className="mt-3 animate-reveal rounded-md bg-warning-soft p-3 text-sm text-warning">
          <p className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 size-4 shrink-0" /> This session starts in less than 24 hours. If you cancel now, it still counts as used.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button size="sm" variant="danger" loading={cancel.isPending} loadingText="Cancelling…" onClick={doCancel}>
              Cancel anyway
            </Button>
            <Button size="sm" variant="secondary" onClick={() => setConfirming(false)}>
              Keep it
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function OpenSlots({ plan }: { plan: CoachingPlanDetail }) {
  const book = useBookSlot(plan.id)
  const none = plan.sessions_left <= 0
  return (
    <Section icon={<CalendarPlus />} title="Book a session">
      {none ? (
        <p className="text-sm text-muted">You have used all your sessions.</p>
      ) : !plan.open_slots.length ? (
        <p className="text-sm text-muted">Your coach has no free times right now. Check back soon.</p>
      ) : (
        <div className="grid gap-4">
          {byDay(plan.open_slots).map((g) => (
            <div key={g.day}>
              <p className="mb-2 text-[13px] font-medium text-muted">{g.day}</p>
              <ul className="stagger flex flex-wrap gap-2">
                {g.items.map((s) => (
                  <li key={s.id}>
                    <Button
                      size="sm"
                      variant="secondary"
                      className="tabular"
                      aria-label={`Book ${sessionTime(s.starts_at, s.ends_at)}`}
                      loading={book.isPending && book.variables === s.id}
                      loadingText="Booking…"
                      disabled={book.isPending}
                      onClick={() => book.mutate(s.id, { onSuccess: () => toast.success('Session booked.'), onError: (e) => toast.error(e.message) })}
                    >
                      {timeOnly(s.starts_at)}–{timeOnly(s.ends_at)}
                    </Button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </Section>
  )
}

function Messages({ planId, disabled }: { planId: string; disabled: boolean }) {
  const q = usePlanMessages(planId)
  const send = useSendPlanMessage(planId)
  return (
    <MessageThread
      messages={q.data?.items}
      loading={q.isLoading}
      error={q.error}
      onRetry={() => void q.refetch()}
      onSend={sendWith(send.mutate)}
      sending={send.isPending}
      disabled={disabled}
      disabledText="This thread is closed."
    />
  )
}
