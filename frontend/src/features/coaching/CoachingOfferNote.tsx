import { ArrowRight, UserRound } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { money } from '@/lib/format'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

import { useCoachingCheckout, useCoachingOffer } from './api'

/** The coach add-on on a course page. Hidden unless an admin switched it on. */
export function CoachingOfferNote({ courseId, owned }: { courseId: string; owned: boolean }) {
  const { data: offer } = useCoachingOffer(courseId)
  const checkout = useCoachingCheckout()
  if (!offer?.available) return null
  const price = money(offer.price_gbp_minor, 'GBP')
  const sessions = `${offer.sessions} 1:1 ${offer.sessions === 1 ? 'session' : 'sessions'}`

  return (
    <div className="mt-4 flex animate-reveal gap-3 rounded-lg border border-border bg-surface-2/60 p-4">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary-soft-text">
        <UserRound className="size-4" />
      </span>
      <div className="min-w-0 flex-1">
        {offer.plan_id ? (
          <>
            <p className="text-sm font-semibold">You have a coach for this course</p>
            <Link to="/learn/coaching" className="mt-1 inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
              Go to my coaching <ArrowRight className="size-4" />
            </Link>
          </>
        ) : offer.can_buy ? (
          <>
            <p className="text-sm font-semibold">Add a coach</p>
            <p className="mt-0.5 text-sm text-muted">
              {price} for {sessions}, messages and progress check-ins.
            </p>
            <Button
              size="sm"
              className="mt-3"
              loading={checkout.isPending}
              loadingText="Opening checkout…"
              onClick={() => checkout.mutate(courseId, { onSuccess: (r) => window.location.assign(r.checkout_url), onError: (e) => toast.error(e.message) })}
            >
              Add a coach
            </Button>
          </>
        ) : !owned ? (
          <p className="text-sm text-muted">
            <span className="font-semibold text-text">Coaching available:</span> add a coach in your cart (+{price}, {sessions}).
          </p>
        ) : (
          <p className="text-sm text-muted">Coaching is available for this course.</p>
        )}
      </div>
    </div>
  )
}
