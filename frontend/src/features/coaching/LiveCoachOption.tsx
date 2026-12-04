/**
 * C1: adding a coach while paying for live training. Hidden unless an admin switched
 * coaching on for the course. After payment LearnHub assigns a suitable coach.
 */
import { UserRound } from 'lucide-react'

import { Input } from '@/components/ui/input'
import { money } from '@/lib/format'

import { useCoachingOffer } from './api'

const sessionsText = (n: number) => `${n} 1:1 ${n === 1 ? 'session' : 'sessions'}`

/** The coaching offer for a course, or null when there is none to show. */
export function useLiveCoachOffer(courseId: string | undefined, enabled = true) {
  const { data } = useCoachingOffer(courseId, enabled)
  return data?.available ? data : null
}

/** A learner booking their own live place: one tick box. */
export function LiveCoachTick({ courseId, checked, onChange }: { courseId: string; checked: boolean; onChange: (on: boolean) => void }) {
  const offer = useLiveCoachOffer(courseId)
  if (!offer || offer.plan_id) return null
  return (
    <label className="flex animate-reveal cursor-pointer items-start gap-3 rounded-lg border border-border bg-surface-2/60 p-3 text-sm transition-colors duration-200 hover:border-primary/50">
      <input type="checkbox" className="mt-0.5 size-4 accent-[var(--color-primary)]" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span className="min-w-0">
        <span className="flex items-center gap-1.5 font-medium">
          <UserRound className="size-4 text-primary" /> Add a coach · {money(offer.price_gbp_minor, 'GBP')}
        </span>
        <span className="block text-xs text-muted">
          {sessionsText(offer.sessions)}, messages and progress check-ins. We match you with a coach after you pay.
        </span>
      </span>
    </label>
  )
}

/** A company booking live seats: how many of them include a coach. */
export function LiveCoachSeats({ courseId, max, value, onChange }: { courseId: string; max: number; value: number; onChange: (n: number) => void }) {
  const offer = useLiveCoachOffer(courseId)
  if (!offer) return null
  return (
    <label className="flex animate-reveal flex-wrap items-center justify-between gap-3 rounded-md bg-surface-2/60 px-3 py-2 text-sm">
      <span className="min-w-0">
        <span className="block font-medium">Seats with a coach</span>
        <span className="block text-xs text-muted">
          {money(offer.price_gbp_minor, 'GBP')} a seat · {sessionsText(offer.sessions)} each. You choose who gets one; LearnHub assigns the coach.
        </span>
      </span>
      <Input
        type="number"
        inputMode="numeric"
        min={0}
        max={max}
        className="h-9 w-24"
        value={Math.min(value, max)}
        onChange={(e) => onChange(Math.max(0, Math.min(max, Math.floor(Number(e.target.value) || 0))))}
        aria-label="Seats with a coach"
      />
    </label>
  )
}
