import { CalendarClock, CalendarDays, CheckCircle2, CreditCard, Loader2, MapPin, Send, Trash2, UserPlus, Users, Video, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { toast } from '@/lib/toast'

import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardHeader } from '@/components/ui/card'
import { Dialog, DialogClose, DialogContent } from '@/components/ui/dialog'
import { PageHeader } from '@/components/ui/misc'
import { Progress } from '@/components/ui/progress'
import {
  BOOKING_STATUS,
  type LiveBooking,
  MODE_LABEL,
  REQUEST_STATUS,
  type TrainingRequest,
  useAddAttendee,
  useAcceptIncludedLiveBooking,
  useAttendees,
  useBookingSchedule,
  useCancelTrainingRequest,
  useLiveBookings,
  useLiveSeatBookings,
  useLiveCheckout,
  useRemoveAttendee,
  useTrainingRequests,
} from '@/features/corporate/api'
import { fullDate, gbp } from '@/features/corporate/format'
import { PersonPicker, QueryBlock, StatusBadge } from '@/features/corporate/ui'
import { LiveCoachSeats, useLiveCoachOffer } from '@/features/coaching/LiveCoachOption'
import { useIsOrgAdmin } from '@/features/org/api'
import { CANCEL_STATUS, CANCEL_TYPE, useCancellations, useLivePayNext } from '@/features/corporate/api'
import { RequestDialog, type RequestTarget } from './CancellationsPage'
import { relativeDate, shortDate } from '@/lib/format'
import { Link } from '@/lib/router'
import { PrivateIntakes } from '@/features/corporate/PrivateIntake'
import { CompanyLiveCertificates } from '@/features/corporate/LiveCertificates'

const PAYABLE = ['offered', 'pending_pay']
const NAMEABLE = ['included', 'paid', 'active']
const LOCKED_COHORT = ['in_progress', 'completed', 'cancelled']
const CHANGEABLE = ['offered', 'pending_pay', 'included', 'paid', 'active'] // what the server accepts requests for

/** Ask to move or cancel this booking (admins). Requests already sent for it are shown
 * with their status and a link to all requests; the same kind cannot be sent twice. */
function BookingChanges({ b }: { b: LiveBooking }) {
  const q = useCancellations()
  const [target, setTarget] = useState<RequestTarget | null>(null)
  const mine = (q.data ?? []).filter((c) => c.cohort_company_id === b.id)
  const open = (type: string) => mine.some((c) => c.type === type && (c.status === 'submitted' || c.status === 'under_review'))
  const label = `${b.course_title}${b.cohort_title ? ` · ${b.cohort_title}` : ''} · ${b.approved_seats} ${b.approved_seats === 1 ? 'place' : 'places'}`
  return (
    <section className="grid gap-3 border-t border-border pt-4" aria-labelledby={`changes-${b.id}`}>
      <h3 id={`changes-${b.id}`} className="text-sm font-semibold">
        Changes
      </h3>
      {mine.length ? (
        <ul className="grid gap-1.5 text-sm">
          {mine.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {CANCEL_TYPE[c.type] ?? c.type} <span className="text-xs text-muted">· sent {relativeDate(c.created_at)}</span>
              </span>
              <StatusBadge map={CANCEL_STATUS} status={c.status} />
            </li>
          ))}
        </ul>
      ) : null}
      {CHANGEABLE.includes(b.status) ? (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" disabled={open('postponement')} onClick={() => setTarget({ type: 'postponement', id: b.id, label })}>
            <CalendarClock /> Request reschedule
          </Button>
          <Button size="sm" variant="secondary" className="text-danger hover:text-danger" disabled={open('cohort_cancel')} onClick={() => setTarget({ type: 'cohort_cancel', id: b.id, label })}>
            <X /> Request cancellation
          </Button>
        </div>
      ) : null}
      <Link to="/business/purchases-and-seats?tab=requests" className="text-xs font-medium text-primary hover:underline">
        See all requests
      </Link>
      <RequestDialog target={target} onClose={() => setTarget(null)} />
    </section>
  )
}

// ---------------------------------------------------------------- requests

function CancelRequest({ r }: { r: TrainingRequest }) {
  const cancel = useCancelTrainingRequest()
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)}>
        Cancel
      </Button>
      <DialogContent title="Cancel this request?" description={`We will stop planning ${r.course_title} for your team.`}>
        <div className="flex flex-wrap justify-end gap-2">
          <DialogClose asChild>
            <Button variant="secondary">Keep it</Button>
          </DialogClose>
          <Button variant="danger" loading={cancel.isPending} loadingText="Cancelling…" onClick={() => cancel.mutate(r.id, { onSuccess: () => (toast.success('Request cancelled'), setOpen(false)), onError: (e) => toast.error((e as Error).message) })}>
            Cancel request
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  )
}

function Requests() {
  const q = useTrainingRequests()
  return (
    <Card>
      <CardHeader
        title="Your requests"
        description="We plan a group, then send you dates and a price."
        action={
          <Button asChild variant="secondary" size="sm">
            <Link to="/business/packages?tab=live">
              <Send /> New request
            </Link>
          </Button>
        }
      />
      <div className="mt-3">
        <QueryBlock query={q} rows={2} empty={{ icon: <Send />, title: 'No requests yet', body: 'Ask for live training from the course packages page.' }}>
          {(rows) => (
            <ul className="stagger divide-y divide-border">
              {rows.map((r) => (
                <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{r.course_title}</p>
                    <p className="text-xs text-muted">
                      {r.requested_seats} {r.requested_seats === 1 ? 'person' : 'people'}
                      {r.preferred_intake ? ` · ${r.preferred_intake}` : ''}
                      {r.preferred_delivery_mode ? ` · ${MODE_LABEL[r.preferred_delivery_mode] ?? r.preferred_delivery_mode}` : ''} · sent {relativeDate(r.created_at)}
                    </p>
                    {r.company_message ? <p className="mt-1 line-clamp-3 text-sm text-muted">Your message: {r.company_message}</p> : null}
                    {r.admin_reply ? <p className="mt-2 rounded-md bg-primary-soft p-2 text-sm text-primary-soft-text">LearnHub admin: {r.admin_reply}</p> : null}
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge map={REQUEST_STATUS} status={r.status} />
                    {['submitted', 'under_review', 'scheduling'].includes(r.status) ? <CancelRequest r={r} /> : null}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </QueryBlock>
      </div>
    </Card>
  )
}

// ---------------------------------------------------------------- booking detail

function Schedule({ b }: { b: LiveBooking }) {
  const q = useBookingSchedule(b.id)
  return (
    <section aria-labelledby="schedule-h">
      <h3 id="schedule-h" className="mb-2 text-sm font-semibold">
        Schedule
      </h3>
      <QueryBlock query={q} rows={2} empty={{ icon: <CalendarDays />, title: 'Dates not set yet', body: 'We will add the sessions before asking you to pay.' }}>
        {(sessions) => (
          <ol className="stagger grid gap-2">
            {sessions.map((s) => (
              <li key={s.sequence} className="rounded-lg border border-border p-3 text-sm">
                <p className="font-medium">{s.title || `Session ${s.sequence}`}</p>
                <p className="text-muted">
                  {fullDate(s.scheduled_at)} · {s.duration_min} min
                </p>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
                  {s.delivery_mode === 'in_person' ? <MapPin className="size-3.5" /> : <Video className="size-3.5" />}
                  {MODE_LABEL[s.delivery_mode] ?? s.delivery_mode}
                  {s.location ? ` · ${s.location}` : ''}
                  {s.status === 'completed' ? (
                    <Badge tone="success" className="ml-1">
                      Done
                    </Badge>
                  ) : null}
                </p>
              </li>
            ))}
          </ol>
        )}
      </QueryBlock>
    </section>
  )
}

function Attendees({ b, admin }: { b: LiveBooking; admin: boolean }) {
  const q = useAttendees(b.id)
  const add = useAddAttendee(b.id)
  const remove = useRemoveAttendee(b.id)
  const [adding, setAdding] = useState(false)
  const canEdit = admin && NAMEABLE.includes(b.status) && !LOCKED_COHORT.includes(b.cohort_status)
  const taken = q.data?.length ?? 0
  const left = b.approved_seats - taken
  return (
    <section aria-labelledby="att-h" className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 id="att-h" className="text-sm font-semibold">
          Who is attending
        </h3>
        <span className="text-xs text-muted">
          {taken} of {b.approved_seats} places named
        </span>
      </div>
      <Progress value={b.approved_seats ? (taken / b.approved_seats) * 100 : 0} label={`${taken} of ${b.approved_seats} places named`} />
      {!NAMEABLE.includes(b.status) ? <p className="text-sm text-muted">You can name your people once the places are included or paid.</p> : null}
      <QueryBlock query={q} rows={2}>
        {(rows) =>
          rows.length ? (
            <ul className="stagger grid gap-1">
              {rows.map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-2 rounded-lg px-2 py-1.5">
                  <span className="flex min-w-0 items-center gap-2.5">
                    <Avatar name={a.user_name} size="sm" />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{a.user_name}</span>
                      <span className="block truncate text-xs text-muted">{a.user_email}</span>
                    </span>
                  </span>
                  {canEdit ? (
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove ${a.user_name}`}
                      disabled={remove.isPending}
                      onClick={() => remove.mutate(a.id, { onSuccess: () => toast.success(`${a.user_name} removed`), onError: (e) => toast.error((e as Error).message) })}
                    >
                      <Trash2 />
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : NAMEABLE.includes(b.status) ? (
            <p className="text-sm text-muted">Nobody named yet.</p>
          ) : null
        }
      </QueryBlock>
      {canEdit && left > 0 ? (
        adding ? (
          <div className="rounded-lg border border-border p-3">
            <div className="mb-2 flex justify-end">
              <Button variant="ghost" size="icon-sm" aria-label="Close" onClick={() => setAdding(false)}>
                <X />
              </Button>
            </div>
            <PersonPicker
              label="Add a person"
              exclude={q.data?.map((a) => a.user_id)}
              disabled={add.isPending}
              onPick={(p) => add.mutate(p.user_id, { onSuccess: () => toast.success(`${p.name || p.email} added`), onError: (e) => toast.error((e as Error).message) })}
            />
          </div>
        ) : (
          <Button variant="secondary" onClick={() => setAdding(true)}>
            <UserPlus /> Add people ({left} left)
          </Button>
        )
      ) : null}
    </section>
  )
}

function PayButton({ b }: { b: LiveBooking }) {
  const pay = useLiveCheckout()
  const included = useAcceptIncludedLiveBooking()
  const [coached, setCoached] = useState(0)
  const coachOffer = useLiveCoachOffer(b.course_id || undefined)
  const hasTeamCap = b.included_live_seats_remaining != null
  const canUseIncluded = hasTeamCap && b.included_live_seats_remaining! >= b.approved_seats
  if (hasTeamCap) {
    return (
      <div className="grid gap-2">
        <p className="text-sm text-muted">
          {canUseIncluded
            ? `${b.included_live_seats_remaining} included Live ${b.included_live_seats_remaining === 1 ? 'seat' : 'seats'} remain this billing period.`
            : `This booking needs ${b.approved_seats} seats; ${b.included_live_seats_remaining} included seats remain. More seats are available after renewal.`}
        </p>
        <Button
          disabled={!canUseIncluded}
          loading={included.isPending} loadingText="Accepting…"
          onClick={() => included.mutate(b.id, { onSuccess: () => toast.success('Included Live places accepted.'), onError: (e) => toast.error((e as Error).message) })}
        >
          <CheckCircle2 /> Accept included places
        </Button>
      </div>
    )
  }
  const coachN = coachOffer ? Math.min(coached, b.approved_seats) : 0
  const total = b.total_minor != null ? b.total_minor + coachN * (coachOffer?.price_gbp_minor ?? 0) : null
  return (
    <div className="grid gap-2">
      {b.course_id ? <LiveCoachSeats courseId={b.course_id} max={b.approved_seats} value={coached} onChange={setCoached} /> : null}
      <Button
        loading={pay.isPending} loadingText="Opening checkout…"
        onClick={() => pay.mutate({ ccId: b.id, coachedSeats: coachN }, { onSuccess: (r) => window.location.assign(r.checkout_url), onError: (e) => toast.error((e as Error).message) })}
      >
        <CreditCard /> Pay {total != null ? gbp(total) : ''}
      </Button>
    </div>
  )
}

function BookingDetail({ b, admin, onClose }: { b: LiveBooking; admin: boolean; onClose: () => void }) {
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent side="right" title={b.course_title} description={b.cohort_title || (b.intake ? `${b.intake} group` : 'Live training group')}>
        <div className="grid gap-6">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge map={BOOKING_STATUS} status={b.status} />
            <Badge tone="outline">{MODE_LABEL[b.delivery_mode] ?? b.delivery_mode}</Badge>
            <Badge tone="outline">
              {b.approved_seats} {b.approved_seats === 1 ? 'place' : 'places'}
            </Badge>
          </div>
          {admin && PAYABLE.includes(b.status) ? (
            <div className="grid gap-2 rounded-lg bg-surface-2 p-4 text-sm">
              <p>
                {b.approved_seats} × {b.unit_price_minor != null ? gbp(b.unit_price_minor) : 'n/a'} = <strong>{b.total_minor != null ? gbp(b.total_minor) : 'n/a'}</strong>
              </p>
              {b.payment_deadline ? <p className="text-muted">Please pay by {fullDate(b.payment_deadline)}.</p> : null}
              <PayButton b={b} />
            </div>
          ) : null}
          <Schedule b={b} />
          <Attendees b={b} admin={admin} />
          {admin ? <BookingChanges b={b} /> : null}
        </div>
      </DialogContent>
    </Dialog>
  )
}

// ---------------------------------------------------------------- bookings

function BookingCard({ b, onOpen }: { b: LiveBooking; onOpen: () => void }) {
  const due = b.payment_deadline && PAYABLE.includes(b.status)
  return (
    <Card className="flex flex-col gap-3 p-5">
      <div className="flex items-start justify-between gap-2">
        <h3 className="line-clamp-2 font-semibold">{b.course_title}</h3>
        <StatusBadge map={BOOKING_STATUS} status={b.status} />
      </div>
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
        <span className="inline-flex items-center gap-1">
          <Users className="size-3.5" /> {b.approved_seats} {b.approved_seats === 1 ? 'place' : 'places'}
        </span>
        <span className="inline-flex items-center gap-1">
          <Video className="size-3.5" /> {MODE_LABEL[b.delivery_mode] ?? b.delivery_mode}
        </span>
        {b.scheduled_start ? (
          <span className="inline-flex items-center gap-1">
            <CalendarDays className="size-3.5" /> {shortDate(b.scheduled_start)}
          </span>
        ) : null}
      </p>
      {due ? <p className="text-sm text-warning">Pay by {fullDate(b.payment_deadline!)}</p> : null}
      {NAMEABLE.includes(b.status) ? (
        <p className="text-sm text-muted">
          {b.attendee_count} of {b.approved_seats} people named
        </p>
      ) : null}
      <div className="mt-auto flex flex-wrap gap-2">
        <Button variant={PAYABLE.includes(b.status) ? 'primary' : 'secondary'} size="sm" onClick={onOpen}>
          {PAYABLE.includes(b.status) ? 'Review and pay' : NAMEABLE.includes(b.status) ? 'Manage people' : 'View details'}
        </Button>
      </div>
    </Card>
  )
}

function PaymentNotice({ status }: { status: 'pending' | 'confirmed' | 'unknown' }) {
  return (
    <Card className="flex items-start gap-3 p-4 animate-reveal" role="status" aria-live="polite">
      {status === 'pending' ? <Loader2 className="mt-0.5 size-5 shrink-0 animate-spin text-info motion-reduce:animate-none" /> : status === 'confirmed' ? <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-success" /> : <CreditCard className="mt-0.5 size-5 shrink-0 text-muted" />}
      <div className="text-sm">
        <p className="font-medium">{status === 'pending' ? 'Confirming your payment…' : status === 'confirmed' ? 'Payment confirmed' : 'Check payment status'}</p>
        <p className="text-muted">{status === 'pending' ? 'This usually takes a few seconds.' : status === 'confirmed' ? 'Now name the people who will attend.' : 'Check the booking status below. If it is not paid, contact support.'}</p>
      </div>
    </Card>
  )
}

const SEAT_STATUS: Record<string, { label: string; tone: 'warning' | 'success' | 'info' | 'neutral' }> = {
  waiting_intake: { label: 'Waiting for the next intake', tone: 'warning' },
  placed: { label: 'In an intake', tone: 'success' },
  cancelled: { label: 'Cancelled', tone: 'neutral' },
}
const PERSON_STATUS: Record<string, string> = { named: 'Named', invited: 'Invited', joined: 'Joined', cancelled: 'Cancelled' }

/** Seats booked in the next intake with a deposit (option 1). */
function SeatBookings() {
  const q = useLiveSeatBookings()
  const payNext = useLivePayNext()
  const admin = useIsOrgAdmin()
  return (
    <Card>
      <CardHeader title="Seat bookings" description="Seats you booked in the next intake. The deposit covers the first months." />
      <div className="mt-3 p-5 pt-0">
        <QueryBlock query={q} rows={2} empty={{ icon: <CalendarDays />, title: 'No seat bookings yet', body: 'Book seats from a live course: pay the deposit and your employees join the next intake.' }}>
          {(rows) => (
            <ul className="stagger grid gap-3">
              {rows.map((b) => {
                const st = SEAT_STATUS[b.status] ?? { label: b.status, tone: 'neutral' as const }
                return (
                  <li key={b.id} className="grid gap-2 rounded-lg border border-border p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-medium">{b.course_title}</p>
                      <Badge tone={st.tone}>{st.label}</Badge>
                    </div>
                    <p className="text-sm text-muted">
                      {b.quantity} {b.quantity === 1 ? 'seat' : 'seats'} · deposit {gbp(b.deposit_total_minor)} paid (first {b.deposit_months} months)
                      {b.intake_starts_on ? ` · starts ${shortDate(b.intake_starts_on)}` : ' · start date coming soon'}
                    </p>
                    <ul className="flex flex-wrap gap-1.5 text-xs">
                      {b.people.map((p) => (
                        <li key={p.email} className="rounded-full bg-surface-2 px-2.5 py-1">
                          {p.full_name || p.email} · <span className="text-muted">{PERSON_STATUS[p.status] ?? p.status}</span>
                        </li>
                      ))}
                    </ul>
                    {b.next_due_minor != null ? (
                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-surface-2 p-3 text-sm">
                        <p>
                          Paid until <span className="font-medium">{b.paid_until ? shortDate(b.paid_until) : 'the start'}</span>. Next: {gbp(b.next_due_minor)} for {b.next_due_months} more months
                          {b.next_due_on ? `, due ${shortDate(b.next_due_on)}` : ''} · {b.instalments_left} left
                        </p>
                        {admin ? (
                          <Button size="sm" loading={payNext.isPending && payNext.variables === b.id} loadingText="Opening checkout…" onClick={() => payNext.mutate(b.id, { onError: (e) => toast.error((e as Error).message) })}>
                            <CreditCard /> Pay next instalment
                          </Button>
                        ) : null}
                      </div>
                    ) : b.status === 'placed' ? (
                      <p className="text-sm text-success">Fully paid.</p>
                    ) : null}
                  </li>
                )
              })}
            </ul>
          )}
        </QueryBlock>
      </div>
    </Card>
  )
}

export function LiveTrainingPage() {
  const admin = useIsOrgAdmin()
  const [params, setParams] = useSearchParams()
  const back = params.get('success') === '1'
  const q = useLiveBookings(back)
  const openId = params.get('booking')
  const open = q.data?.find((b) => b.id === openId)
  const paidBooking = q.data?.find((b) => b.id === params.get('paid_booking'))
  const paymentStatus = paidBooking?.status === 'paid' || paidBooking?.status === 'active' ? 'confirmed' : paidBooking?.status === 'pending_pay' || (!q.data && !q.error) ? 'pending' : 'unknown'
  const setOpen = (id: string | null) =>
    setParams(
      (p) => {
        if (id) p.set('booking', id)
        else p.delete('booking')
        return p
      },
      { replace: true },
    )
  useEffect(() => {
    document.title = 'Live training · LearnHub'
  }, [])
  return (
    <>
      <PageHeader title="Live training" description="Group sessions led by a tutor, in intakes through the year." />
      <div className="grid gap-6">
        {back ? <PaymentNotice status={paymentStatus} /> : null}
        <SeatBookings />
        <PrivateIntakes />
        <CompanyLiveCertificates />
        <Card>
          <CardHeader title="Bookings" description="Groups your company has a place in" />
          <div className="mt-3 p-5 pt-0">
            <QueryBlock query={q} rows={2} empty={{ icon: <CalendarDays />, title: 'No bookings yet', body: 'When we have planned a group for your request, it will appear here.' }}>
              {(rows) => (
                <div className="stagger grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                  {rows.map((b) => (
                    <BookingCard key={b.id} b={b} onOpen={() => setOpen(b.id)} />
                  ))}
                </div>
              )}
            </QueryBlock>
          </div>
        </Card>
        {admin ? <Requests /> : null}
      </div>
      {open ? <BookingDetail b={open} admin={admin} onClose={() => setOpen(null)} /> : null}
    </>
  )
}
