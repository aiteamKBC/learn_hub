/**
 * Live courses, option 1: book seats in an intake. The company picks the intake (a running
 * one stays open until its middle; recordings cover what was missed), names one employee
 * per seat (typed or CSV) and pays only the deposit now, which covers the first months.
 * The rest is paid in instalments before each paid period runs out (we email a reminder).
 */
import { CalendarDays, CreditCard, History, Info, Users } from 'lucide-react'
import { type ReactNode, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ErrorState } from '@/components/ui/misc'
import { shortDate } from '@/lib/format'
import { toast } from '@/lib/toast'

import { useLiveBook, useLiveOffer } from './api'
import { useEmployeeEntry } from './EmployeeList'
import { LiveCoachSeats, useLiveCoachOffer } from '@/features/coaching/LiveCoachOption'

import { gbp } from './format'

const MAX = 500

export function LiveBookForm({ courseId, footer, onRequestPrivate }: { courseId: string; footer?: ReactNode; onRequestPrivate?: () => void }) {
  const offer = useLiveOffer(courseId)
  const [qty, setQty] = useState(1)
  const entry = useEmployeeEntry(qty)
  const book = useLiveBook()
  const [picked, setPicked] = useState<string | null>(null)
  const [coached, setCoached] = useState(0)
  const coachOffer = useLiveCoachOffer(courseId)

  if (offer.isLoading) return <Skeleton className="h-48" />
  if (offer.error || !offer.data)
    return (
      <div className="grid gap-3">
        <ErrorState message={(offer.error as Error | null)?.message ?? 'Live booking is not open for this course yet.'} />
        {onRequestPrivate ? (
          <Button variant="secondary" onClick={onRequestPrivate}>
            Send a request to LearnHub instead
          </Button>
        ) : null}
      </div>
    )
  const o = offer.data
  const intakes = o.intakes ?? []
  const chosen = intakes.find((i) => i.id === picked) ?? intakes[0]
  const dueToo = chosen ? Math.max(0, chosen.pay_now_minor - o.deposit_minor) : 0
  const ok = qty >= 1 && entry.rows.length === qty && !entry.invalid && (!chosen || qty <= chosen.places_left)
  const pay = () =>
    !book.isPending &&
    book.mutate(
      { course_id: courseId, quantity: qty, employees: entry.rows, employees_source: entry.mode, cohort_id: chosen?.id ?? null, coached_seats: coachOffer ? Math.min(coached, qty) : 0 },
      { onSuccess: (r) => window.location.assign(r.checkout_url), onError: (e) => toast.error((e as Error).message) },
    )

  return (
    <div className="grid gap-4">
      <fieldset className="grid gap-2">
        <legend className="mb-1 text-sm font-medium">Choose an intake</legend>
        {intakes.length ? (
          <div role="radiogroup" aria-label="Intakes" className="stagger grid gap-2">
            {intakes.map((i) => {
              const on = chosen?.id === i.id
              const pct = i.sessions_total ? Math.round((i.sessions_held / i.sessions_total) * 100) : 0
              return (
                <button
                  key={i.id}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  disabled={!i.places_left}
                  onClick={() => setPicked(i.id)}
                  className={`grid gap-2 rounded-lg border p-3 text-left text-sm transition-colors focus-visible:outline-2 focus-visible:outline-primary disabled:opacity-50 ${on ? 'border-primary bg-primary-soft/40' : 'border-border hover:border-border-strong'}`}
                >
                  <span className="flex flex-wrap items-center justify-between gap-2">
                    <span className="flex items-center gap-2 font-medium">
                      <span aria-hidden className={`size-3.5 rounded-full border-2 ${on ? 'border-primary bg-primary' : 'border-border-strong'}`} />
                      {i.running ? 'Current intake' : 'Upcoming intake'}
                      <span className={`rounded-full px-2 py-0.5 text-xs ${i.running ? 'bg-warning-soft text-warning' : 'bg-info-soft text-info'}`}>{i.running ? 'Running now' : 'Not started'}</span>
                    </span>
                    <span className="flex items-center gap-1 text-xs text-muted">
                      <Users className="size-3.5" /> {i.places_left ? `${i.places_left} places left` : 'Full'}
                    </span>
                  </span>
                  <span className="flex items-center gap-1.5 text-muted">
                    <CalendarDays className="size-4" /> {i.running ? 'Started' : 'Starts'} {shortDate(String(i.starts_on))}
                    {i.ends_on ? ` · ends ${shortDate(String(i.ends_on))}` : ''}
                  </span>
                  {i.running ? (
                    <span className="grid gap-1">
                      <span className="h-1.5 overflow-hidden rounded-full bg-surface-2" aria-hidden>
                        <span className="block h-full rounded-full bg-primary" style={{ width: `${pct}%` }} />
                      </span>
                      <span className="flex items-start gap-1.5 text-xs text-muted">
                        <History className="mt-0.5 size-3.5 shrink-0" />
                        {i.sessions_held} of {i.sessions_total} sessions done. Your people catch up on those with recordings.
                        {i.joins_close_on ? ` Joining closes ${shortDate(String(i.joins_close_on))}.` : ''}
                      </span>
                    </span>
                  ) : (
                    <span className="text-xs text-muted">{i.sessions_total} sessions planned.</span>
                  )}
                </button>
              )
            })}
          </div>
        ) : (
          <p className="rounded-lg border border-border p-3 text-sm text-muted">No intake is open yet. Pay now and we place your seats as soon as LearnHub sets the dates.</p>
        )}
      </fieldset>

      <div className="grid gap-2 rounded-lg border border-border p-3 text-sm">
        <p className="font-medium">Payment plan ({o.programme_months} months)</p>
        <ul className="grid gap-1 text-muted">
          <li>
            <span className="font-medium text-text">Now: {gbp(o.deposit_minor)}</span> a seat, covers the first {o.deposit_months} months
          </li>
          {o.instalments.map((p, i) => (
            <li key={i}>
              Then {gbp(p.amount_minor)} a seat for the next {p.months} {p.months === 1 ? 'month' : 'months'}
            </li>
          ))}
          <li className="text-xs">Full price {gbp(o.seat_price_minor)} a seat. We email you a week before each paid period ends.</li>
        </ul>
      </div>

      <label className="grid gap-1 text-sm font-medium">
        Number of seats
        <input
          type="number"
          inputMode="numeric"
          min={1}
          max={MAX}
          value={qty}
          onChange={(e) => setQty(Math.max(1, Math.min(MAX, Math.floor(Number(e.target.value) || 1))))}
          className="h-10 w-28 rounded-lg border border-border bg-surface px-3 text-sm"
        />
      </label>

      <section className="grid gap-2 rounded-lg border border-border p-3" aria-label="Employees">
        <p className="text-sm font-medium">Your employees</p>
        {entry.ui}
        <p className={entry.rows.length === qty && !entry.invalid ? 'text-xs text-success' : 'text-xs text-muted'}>
          {entry.rows.length} of {qty} added
        </p>
      </section>

      <LiveCoachSeats courseId={courseId} max={qty} value={coached} onChange={setCoached} />

      <dl className="grid gap-1.5 rounded-lg bg-surface-2 p-4 text-sm">
        <div className="flex justify-between font-semibold">
          <dt>Deposit to pay now</dt>
          <dd className="tabular">{gbp(o.deposit_minor * qty)}</dd>
        </div>
        {coachOffer && Math.min(coached, qty) > 0 ? (
          <div className="flex justify-between">
            <dt>Coaching ({Math.min(coached, qty)} seat{Math.min(coached, qty) === 1 ? '' : 's'})</dt>
            <dd className="tabular">{gbp(coachOffer.price_gbp_minor * Math.min(coached, qty))}</dd>
          </div>
        ) : null}
        {dueToo ? (
          <div className="flex justify-between text-muted">
            <dt>Then due straight away (months already gone)</dt>
            <dd className="tabular">{gbp(dueToo * qty)}</dd>
          </div>
        ) : null}
        {chosen && qty > chosen.places_left ? <p className="text-xs text-danger">This intake has {chosen.places_left} places left.</p> : null}
        <p className="flex items-start gap-1.5 text-xs text-muted">
          <Info className="mt-0.5 size-3.5 shrink-0" />
          {chosen?.running
            ? 'Employees are emailed after payment and join this intake straight away.'
            : 'Employees are emailed after payment. They join the intake when it starts.'}
        </p>
      </dl>

      {onRequestPrivate && o.private_price_minor ? (
        <button type="button" onClick={onRequestPrivate} className="justify-self-start text-sm font-medium text-primary hover:underline">
          Want an intake just for your company? {gbp(o.private_price_minor)}. Ask LearnHub
        </button>
      ) : null}

      <div className="flex flex-wrap justify-end gap-2">
        {footer}
        <Button onClick={pay} loading={book.isPending} loadingText="Opening checkout…" disabled={!ok}>
          <CreditCard /> Pay deposit
        </Button>
      </div>
    </div>
  )
}
