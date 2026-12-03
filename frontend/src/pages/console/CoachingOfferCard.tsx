import { type FormEvent, useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { useConsoleCoachingOffer, useSaveCoachingOffer } from '@/features/coaching/api'
import { toast } from '@/lib/toast'

/** Console › course › Coaching: switch the coach add-on on, with its price and sessions. */
export function CoachingOfferCard({ courseId }: { courseId: string }) {
  const q = useConsoleCoachingOffer(courseId)
  const save = useSaveCoachingOffer(courseId)
  const [enabled, setEnabled] = useState(false)
  const [price, setPrice] = useState('')
  const [sessions, setSessions] = useState('')

  useEffect(() => {
    if (!q.data) return
    setEnabled(q.data.enabled)
    setPrice(q.data.price_gbp_minor != null ? (q.data.price_gbp_minor / 100).toFixed(2).replace(/\.00$/, '') : '')
    setSessions(q.data.sessions != null ? String(q.data.sessions) : '')
  }, [q.data])

  const pence = Math.round(Number(price) * 100)
  const count = Number(sessions)
  const valid = /^\d+(\.\d{1,2})?$/.test(price.trim()) && pence > 0 && Number.isInteger(count) && count > 0
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!valid) return toast.error('Enter a price and a number of sessions (1 to 50).')
    save.mutate(
      { enabled, price_gbp_minor: pence, sessions: count },
      { onSuccess: () => toast.success(enabled ? 'Coaching is on for this course' : 'Coaching is off for this course'), onError: (err) => toast.error(err.message) },
    )
  }

  return (
    <Card className="p-4">
      <form onSubmit={submit} className="grid gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold">Coaching</h3>
            <p className="mt-1 text-sm text-muted">Sell a coach with this course. It shows to learners once the course is on sale.</p>
          </div>
          <label className="flex items-center gap-2 text-sm">
            Offer coaching <Switch checked={enabled} onCheckedChange={setEnabled} aria-label="Offer coaching" disabled={q.isLoading} />
          </label>
        </div>
        {q.error ? (
          <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
        ) : q.isLoading ? (
          <Skeleton className="h-16 rounded-lg" />
        ) : (
          <div className="grid animate-reveal gap-3 sm:grid-cols-2">
            <Field label="Price (£)" hint="One-off, in pounds.">
              {(p) => <Input {...p} inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="e.g. 149" />}
            </Field>
            <Field label="Sessions included" hint="Number of 1:1 sessions.">
              {(p) => <Input {...p} type="number" min={1} max={50} value={sessions} onChange={(e) => setSessions(e.target.value)} placeholder="e.g. 4" />}
            </Field>
          </div>
        )}
        <div>
          <Button type="submit" size="sm" variant="secondary" loading={save.isPending} loadingText="Saving…" disabled={q.isLoading || !!q.error}>
            Save coaching
          </Button>
        </div>
      </form>
    </Card>
  )
}
