import { CreditCard, MessagesSquare, UserRoundPlus } from 'lucide-react'
import { useState } from 'react'

import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type CoachingPool, useBuyCoachingPlaces, useCompanyCoaching, useGiveCoach } from '@/features/coaching/api'
import { PlanStatusPill } from '@/features/coaching/ui'
import { gbp } from '@/features/corporate/format'
import { useIsOrgAdmin } from '@/features/org/api'
import { useCountUp } from '@/lib/motion'
import { toast } from '@/lib/toast'

export function CompanyCoachingPage() {
  const q = useCompanyCoaching()
  return (
    <>
      <PageHeader title="Coaching" description="Give your people a 1:1 coach for the courses they are taking." />
      {q.error ? (
        <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
      ) : q.isLoading ? (
        <div className="grid gap-4">
          <Skeleton className="h-48 rounded-xl" />
          <Skeleton className="h-48 rounded-xl" />
        </div>
      ) : !q.data?.items.length ? (
        <Card>
          <EmptyState icon={<MessagesSquare />} title="No coaching yet" body="When a course offers a coach, you can add coached seats as you buy them. They will show here." />
        </Card>
      ) : (
        <ul className="stagger grid gap-5">
          {q.data.items.map((p) => (
            <li key={p.course.id}>
              <Pool pool={p} />
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  const n = useCountUp(value)
  return (
    <div className="rounded-lg bg-surface-2 px-3 py-2 text-center">
      <p className="text-xl font-semibold tabular">{Math.round(n)}</p>
      <p className="text-[12px] text-muted">{label}</p>
    </div>
  )
}

function Pool({ pool }: { pool: CoachingPool }) {
  const admin = useIsOrgAdmin()
  const give = useGiveCoach()
  const buy = useBuyCoachingPlaces()
  const [qty, setQty] = useState(1)

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h2 className="text-base font-semibold">{pool.course.title}</h2>
          <p className="text-sm text-muted">
            {gbp(pool.price_gbp_minor)} per place · {pool.sessions} 1:1 {pool.sessions === 1 ? 'session' : 'sessions'}
          </p>
        </div>
        <div className="grid grid-cols-3 gap-2">
          <Stat label="Places" value={pool.total} />
          <Stat label="Given" value={pool.given} />
          <Stat label="Left" value={pool.left} />
        </div>
      </div>

      {pool.people.length ? (
        <ul className="mt-4 divide-y divide-border">
          {pool.people.map((person) => (
            <li key={person.user_id} className="flex flex-wrap items-center gap-3 py-3">
              <Avatar name={person.name || person.email} size="sm" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">{person.name || person.email}</p>
                <p className="truncate text-[12px] text-muted">{person.email}</p>
              </div>
              {person.plan_status ? (
                <div className="flex flex-wrap items-center gap-2">
                  {person.coach_name ? <Badge tone="outline">Coach: {person.coach_name}</Badge> : null}
                  <PlanStatusPill status={person.plan_status} />
                </div>
              ) : admin ? (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={pool.left <= 0 || give.isPending}
                  loading={give.isPending && give.variables?.userId === person.user_id && give.variables.courseId === pool.course.id}
                  loadingText="Giving…"
                  title={pool.left <= 0 ? 'No places left. Buy more first.' : undefined}
                  onClick={() =>
                    give.mutate({ courseId: pool.course.id, userId: person.user_id }, { onSuccess: () => toast.success(`${person.name || person.email} now has a coach place`), onError: (e) => toast.error(e.message) })
                  }
                >
                  <UserRoundPlus /> Give a coach
                </Button>
              ) : (
                <span className="text-[12px] text-muted">No coach</span>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-4 text-sm text-muted">Nobody in your company has this course yet.</p>
      )}

      {admin ? (
        <form
          className="mt-4 flex flex-wrap items-end gap-2 border-t border-border pt-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (qty < 1 || buy.isPending) return
            buy.mutate({ courseId: pool.course.id, quantity: qty }, { onSuccess: (r) => window.location.assign(r.checkout_url), onError: (err) => toast.error(err.message) })
          }}
        >
          <label className="grid gap-1 text-sm">
            <span className="font-medium">Buy more places</span>
            <Input type="number" min={1} max={500} value={qty} onChange={(e) => setQty(Math.max(1, Math.min(500, Math.floor(Number(e.target.value) || 1))))} className="h-9 w-24" />
          </label>
          <Button type="submit" size="sm" loading={buy.isPending} loadingText="Opening checkout…">
            <CreditCard /> Pay {gbp(pool.price_gbp_minor * qty)}
          </Button>
        </form>
      ) : null}
    </Card>
  )
}
