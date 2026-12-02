/**
 * Live sessions page: the learner's own live places (booked without a company). Sessions,
 * join links (none after the paid months), the next instalment and catch-up recordings.
 */
import { CalendarDays, CreditCard, ExternalLink, History, Lock, PlayCircle } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { fullDate, gbp } from '@/features/corporate/format'
import { lectureUrl } from '@/pages/learn/shared'
import { shortDate } from '@/lib/format'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

import { type MyLivePlace, useMyLivePlaces, usePayLiveInstalment } from './api'

const when = new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const dateTime = (iso: string) => when.format(new Date(iso))

function NextPayment({ p }: { p: MyLivePlace }) {
  const pay = usePayLiveInstalment()
  const next = p.instalments.find((i) => i.status !== 'paid')
  if (!next) return <p className="text-xs text-success">Fully paid.</p>
  const overdue = new Date(next.due_at).getTime() <= Date.now()
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-2 px-3 py-2 text-sm">
      <span>
        Instalment {next.sequence}: <strong className="tabular">{gbp(next.amount_minor)}</strong> {overdue ? 'is due now' : `due ${shortDate(next.due_at)}`}
        {p.paid_until ? <span className="block text-xs text-muted">Sessions from {shortDate(p.paid_until)} open once it is paid.</span> : null}
      </span>
      <Button size="sm" variant={overdue ? 'primary' : 'secondary'} loading={pay.isPending} loadingText="Paying…" onClick={() => pay.mutate(next.id, { onError: (e) => toast.error((e as Error).message) })}>
        <CreditCard /> Pay now
      </Button>
    </div>
  )
}

function Place({ p }: { p: MyLivePlace }) {
  const toWatch = p.catch_up.filter((c) => !c.caught_up)
  return (
    <Card className="grid gap-4 p-5">
      <div>
        <h3 className="font-semibold">{p.course_title}</h3>
        <p className="flex items-center gap-1.5 text-xs text-muted">
          <CalendarDays className="size-3.5" /> {p.starts_on ? shortDate(p.starts_on) : 'Dates soon'}
          {p.ends_on ? ` to ${shortDate(p.ends_on)}` : ''}
        </p>
      </div>
      <NextPayment p={p} />
      {p.sessions.length ? (
        <ol className="stagger grid gap-2">
          {p.sessions.map((s) => (
            <li key={s.sequence} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-sm">
              <span>
                <span className="font-medium">{s.title}</span>
                <span className="block text-xs text-muted">
                  {dateTime(s.scheduled_at)} · {s.duration_min} min
                </span>
              </span>
              {s.join_url ? (
                <Button asChild size="sm">
                  <a href={s.join_url} target="_blank" rel="noopener noreferrer">
                    <ExternalLink /> Join
                  </a>
                </Button>
              ) : s.locked ? (
                <Badge tone="warning">
                  <Lock className="size-3" /> Pay to join
                </Badge>
              ) : null}
            </li>
          ))}
        </ol>
      ) : (
        <p className="text-sm text-muted">Session dates will appear here soon.</p>
      )}
      {p.more_sessions_hidden ? <p className="text-xs text-muted">The rest of the timetable appears after your first session.</p> : null}
      {p.catch_up.length ? (
        <section className="grid gap-2" aria-label="Sessions to catch up on">
          <p className="flex items-center gap-1.5 text-xs text-muted">
            <History className="size-3.5" /> You joined after {p.catch_up.length} session{p.catch_up.length === 1 ? '' : 's'}. {toWatch.length ? `${toWatch.length} to watch.` : 'All caught up.'}
          </p>
          <ul className="grid gap-2">
            {p.catch_up.map((c) => (
              <li key={c.sequence} className="grid gap-1.5 rounded-lg border border-border p-3 text-sm">
                <span className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium">{c.title}</span>
                  {c.caught_up ? <Badge tone="success">Caught up</Badge> : <Badge tone="warning">To watch</Badge>}
                </span>
                <span className="text-xs text-muted">Held {fullDate(c.scheduled_at)}</span>
                {c.lessons.length ? (
                  <span className="flex flex-wrap gap-2">
                    {c.lessons.map((l) => (
                      <Button key={l.key} asChild size="sm" variant={l.completed ? 'ghost' : 'secondary'}>
                        <Link to={lectureUrl(p.course_slug, l.key)}>
                          <PlayCircle /> {l.title}
                        </Link>
                      </Button>
                    ))}
                  </span>
                ) : (
                  <span className="text-xs text-muted">The recording will appear here soon.</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </Card>
  )
}

export function MyLivePlaces() {
  const q = useMyLivePlaces()
  if (q.isLoading) return <Skeleton className="h-40 rounded-2xl" />
  if (q.error && q.data === undefined) return <ErrorState message={(q.error as Error).message} onRetry={() => void q.refetch()} />
  if (!q.data?.length) return null
  return (
    <section aria-labelledby="my-live-places" className="animate-reveal grid gap-3">
      <h2 id="my-live-places" className="text-sm font-semibold text-muted">
        Your live courses
      </h2>
      <div className="stagger grid gap-4 lg:grid-cols-2">
        {q.data.map((p) => (
          <Place key={p.seat_id} p={p} />
        ))}
      </div>
    </section>
  )
}
