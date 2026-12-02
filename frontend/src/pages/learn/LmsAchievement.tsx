import { Award, ClipboardList, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useLmsAchievement, useLmsClaimCertificate } from '@/features/learning/lms-achievement'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

const time = (value: number) => `${value.toLocaleString('en-GB', { maximumFractionDigits: 2 })} h`

export function LmsAchievement({ access }: { access: string }) {
  const [open, setOpen] = useState(false)
  const query = useLmsAchievement(access, open)
  const claim = useLmsClaimCertificate(access)
  const data = query.data
  return <Card className="mt-5 min-w-0 p-4 sm:p-5"><Button variant="ghost" className="w-full justify-between" aria-expanded={open} onClick={() => setOpen(value => !value)}><span className="flex items-center gap-2"><ClipboardList />Learning record and certificate</span><span aria-hidden="true">{open ? '−' : '+'}</span></Button>{open ? <div className="mt-4 grid gap-5 animate-reveal">{query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !data ? <Skeleton className="h-40" /> : <>
    <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">Your course record</h2><p className="mt-1 text-sm text-muted">{data.required_completed_count} of {data.required_count} Required activities completed</p></div><Badge>{data.progress_pct}%</Badge></div>
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">{[
      ['Allocated learning', data.allocated_hours], ['Completed allocation', data.completed_allocated_hours], ['Measured playback', data.watched_hours],
      ['Measured attendance', data.verified_attendance_hours], ['Declared time', data.declared_hours], ['Reviewed declared time', data.reviewed_declared_hours],
    ].map(([label, value]) => <div key={String(label)} className="min-w-0 rounded-xl bg-surface-2 p-3"><dt className="break-words text-xs text-muted">{label}</dt><dd className="mt-2 text-lg font-semibold tabular-nums">{time(Number(value))}</dd></div>)}</dl>
    <p className="text-xs leading-relaxed text-muted">{data.verified_attendance_count} staff-verified sessions. Attendance without a measured duration adds no measured time. These figures can overlap and are shown separately. This course record does not award official apprenticeship OTJ hours.</p>
    <div className="rounded-xl border border-border p-4"><h3 className="flex items-center gap-2 font-semibold"><Award className="size-5 text-primary" />Course completion certificate</h3><p className="mt-2 text-sm text-muted">Complete all Required activities to receive your platform certificate. Optional activities remain available in the course.</p>{data.certificate_id ? <Button asChild className="mt-3" variant="secondary"><Link to="/learn/certificates">View your certificate</Link></Button> : data.certificate_eligible ? <Button className="mt-3" loading={claim.isPending} onClick={() => claim.mutate(undefined, { onSuccess: () => toast.success('Your completion certificate is ready'), onError: error => toast.error(error.message) })}>Get completion certificate</Button> : <ul className="mt-3 grid gap-1 text-sm text-muted">{data.certificate_reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}</div>
    <Button variant="ghost" size="sm" className="justify-self-start" loading={query.isFetching} onClick={() => void query.refetch()}><RefreshCw />Refresh learning record</Button>
  </>}</div> : null}</Card>
}
