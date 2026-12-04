import { CreditCard, Send } from 'lucide-react'
import { type ReactNode, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Dialog, DialogClose, DialogContent } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'

import { type Package, recordedOptions, usePackages } from './api'
import { BasketForm } from './BasketDialog'
import { LiveBookForm } from './LiveBookForm'
import { PrivateAskForm } from './PrivateIntake'

/** Buying for a company: seats on a recorded course, or a request for live training.
 * The forms are shared by the packages page and the "Buy for your team" window on
 * each course page (company admins only; the server checks again). */

export const MAX_SEATS = 500

/** Seats on a recorded course, then Stripe. Starts with this course; "Add another course"
 * adds more (each at its own seat price), all paid together. Every seat needs an employee
 * email before payment (checked again by the server); invites go out after payment. */
export function SeatsForm({ pkg }: { pkg: Package; footer?: ReactNode }) {
  const packages = usePackages()
  if (packages.isLoading) return <Skeleton className="h-40" />
  const options = recordedOptions(packages.data ?? [])
  // the opened course always comes first, even if the list has not caught up yet
  if (!options.some((o) => o.course_id === pkg.course_id)) options.unshift({ course_id: pkg.course_id, title: pkg.course_title, price_minor: pkg.price_gbp_minor })
  return <BasketForm options={options} initial={pkg.course_id} />
}

const cancel = (
  <DialogClose asChild>
    <Button type="button" variant="secondary">
      Cancel
    </Button>
  </DialogClose>
)

export function BuySeats({ pkg }: { pkg: Package }) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Button onClick={() => setOpen(true)}>
        <CreditCard /> Buy seats
      </Button>
      <DialogContent title={`Buy seats: ${pkg.course_title}`} description="Choose the seats and employees for this course. Need more courses? Add them below and pay once.">
        {open ? <SeatsForm pkg={pkg} footer={cancel} /> : null}
      </DialogContent>
    </Dialog>
  )
}

export function RequestLive({ pkg }: { pkg: Package }) {
  const [open, setOpen] = useState(false)
  const [ask, setAsk] = useState(false)
  return (
    <Dialog open={open} onOpenChange={(o) => { setOpen(o); if (!o) setAsk(false) }}>
      <Button variant="soft" onClick={() => setOpen(true)}>
        <Send /> Book seats
      </Button>
      <DialogContent title={`Live training: ${pkg.course_title}`} description="Pick an intake. One that has not started runs from the first session; one already running lets people catch up on what they missed with recordings. Pay a deposit now, the rest in instalments.">
        {open ? (
          ask ? (
            <div className="grid gap-3">
              <button type="button" onClick={() => setAsk(false)} className="justify-self-start text-sm font-medium text-primary hover:underline">
                ‹ Back to booking an intake
              </button>
              <PrivateAskForm courseId={pkg.course_id} onSent={() => setOpen(false)} footer={cancel} />
            </div>
          ) : (
            <LiveBookForm courseId={pkg.course_id} footer={cancel} onRequestPrivate={() => setAsk(true)} />
          )
        ) : null}
      </DialogContent>
    </Dialog>
  )
}
