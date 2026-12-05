import { CalendarClock, CalendarDays, Check, History, MessagesSquare, UserRoundCheck, Users, Video } from 'lucide-react'
import { useParams } from 'react-router-dom'

import { Avatar } from '@/components/ui/avatar'
import { BackLink } from '@/components/ui/back-link'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Progress } from '@/components/ui/progress'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { type CoachingBooking, type CoachLearner, useCoachLearner, useCoachLearners, useCoachMessages, useCoachSlots, useMarkSessionDone, useSendCoachMessage } from '@/features/coaching/api'
import { BookingStatusPill, byDay, ListSkeleton, MessageThread, PlanStatusPill, sendWith, sessionTime, timeOnly } from '@/features/coaching/ui'
import { LinkedInIcon } from '@/features/profile/linkedin'
import { relativeDate } from '@/lib/format'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

export function CoachWorkspacePage() {
  const { planId } = useParams()
  const q = useCoachLearners()

  if (q.error) return <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
  if (q.isLoading || !q.data) {
    return (
      <>
        <PageHeader title="Coach workspace" />
        <ListSkeleton />
      </>
    )
  }
  if (!q.data.is_coach) {
    return (
      <>
        <PageHeader title="Coach workspace" />
        <Card>
          <EmptyState icon={<UserRoundCheck />} title="This space is for coaches" body="You are not set up as a coach. If you think you should be, contact support." />
        </Card>
      </>
    )
  }
  if (planId) return <LearnerDetail planId={planId} />

  return (
    <>
      <PageHeader title="Coach workspace" description="Your learners, their progress and your sessions." />
      <Tabs defaultValue="learners">
        <TabsList aria-label="Coach workspace">
          <TabsTrigger value="learners">My learners</TabsTrigger>
          <TabsTrigger value="slots">My slots</TabsTrigger>
        </TabsList>
        <TabsContent value="learners" className="mt-5">
          {q.data.items.length ? (
            <ul className="stagger grid gap-3 md:grid-cols-2">
              {q.data.items.map((l) => (
                <li key={l.plan_id}>
                  <LearnerCard learner={l} />
                </li>
              ))}
            </ul>
          ) : (
            <Card>
              <EmptyState icon={<Users />} title="No learners yet" body="Learners appear here once an admin assigns them to you." />
            </Card>
          )}
        </TabsContent>
        <TabsContent value="slots" className="mt-5">
          <MySlots />
        </TabsContent>
      </Tabs>
    </>
  )
}

function LearnerCard({ learner: l }: { learner: CoachLearner }) {
  return (
    <Link to={`/coach/${l.plan_id}`} className="block rounded-xl border border-border bg-surface p-4 shadow-sm transition-lift hover:-translate-y-0.5 hover:shadow focus-visible:outline-2 focus-visible:outline-primary">
      <div className="flex items-center gap-3">
        <Avatar name={l.learner.name} src={l.learner.photo_url || undefined} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">{l.learner.name}</p>
          <p className="truncate text-[13px] text-muted">{l.course.title}</p>
        </div>
        <PlanStatusPill status={l.status} />
      </div>
      <Progress value={l.progress_pct} className="mt-3" label={`${l.learner.name}'s course progress`} />
      <dl className="mt-2 grid grid-cols-3 gap-2 text-[12px] text-muted">
        <div>
          <dt>Progress</dt>
          <dd className="font-medium text-text tabular">{Math.round(l.progress_pct)}%</dd>
        </div>
        <div>
          <dt>Sessions</dt>
          <dd className="font-medium text-text tabular">
            {l.sessions_used}/{l.sessions_total}
          </dd>
        </div>
        <div>
          <dt>Last active</dt>
          <dd className="truncate font-medium text-text">{l.last_active_at ? relativeDate(l.last_active_at) : 'Not yet'}</dd>
        </div>
      </dl>
      {l.next_session_at ? <p className="mt-2 text-[12px] text-primary">Next session: {sessionTime(l.next_session_at)}</p> : null}
    </Link>
  )
}

function LearnerDetail({ planId }: { planId: string }) {
  const q = useCoachLearner(planId)
  const msgs = useCoachMessages(planId)
  const send = useSendCoachMessage(planId)
  const done = useMarkSessionDone(planId)

  const back = (
    <BackLink to="/coach" className="mb-3">
      All learners
    </BackLink>
  )
  if (q.error) return (<>{back}<ErrorState message={q.error.message} onRetry={() => void q.refetch()} /></>)
  if (q.isLoading || !q.data) return (<>{back}<ListSkeleton /></>)
  const l = q.data
  const ended = l.status === 'ended'
  const started = (b: CoachingBooking) => new Date(b.starts_at).getTime() <= Date.now()

  return (
    <div className="animate-reveal">
      {back}
      <Card className="flex flex-wrap items-center gap-4 p-5">
        <Avatar name={l.learner.name} src={l.learner.photo_url || undefined} size="lg" />
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-semibold">{l.learner.name}</h1>
          <p className="flex flex-wrap items-center gap-x-3 text-sm text-muted">
            <span>{l.course.title}</span>
            {l.learner_linkedin_url ? (
              <a href={l.learner_linkedin_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-[#0A66C2] hover:underline dark:text-[#70B5F9]" aria-label={`${l.learner.name} on LinkedIn (opens in a new tab)`}>
                <LinkedInIcon className="size-3.5" /> LinkedIn
              </a>
            ) : null}
          </p>
        </div>
        <PlanStatusPill status={l.status} />
        <div className="w-full">
          <Progress value={l.progress_pct} label="Course progress" />
          <p className="mt-1.5 text-[13px] text-muted">
            {Math.round(l.progress_pct)}% complete · {l.sessions_used} of {l.sessions_total} sessions used · last active {l.last_active_at ? relativeDate(l.last_active_at) : 'not yet'}
          </p>
        </div>
      </Card>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold"><CalendarClock className="size-4 text-primary" /> Upcoming sessions</h2>
          {l.upcoming.length ? (
            <ul className="stagger grid gap-2">
              {l.upcoming.map((b) => (
                <li key={b.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-border px-4 py-3 text-sm">
                  <span className="min-w-0 flex-1 font-medium tabular">{sessionTime(b.starts_at, b.ends_at)}</span>
                  {b.join_url ? (
                    <Button asChild size="sm" variant="secondary">
                      <a href={b.join_url} target="_blank" rel="noreferrer noopener"><Video /> Join</a>
                    </Button>
                  ) : null}
                  {b.status === 'confirmed' && started(b) ? (
                    <Button size="sm" loading={done.isPending && done.variables === b.id} loadingText="Saving…" onClick={() => done.mutate(b.id, { onSuccess: () => toast.success('Marked as done.'), onError: (e) => toast.error(e.message) })}>
                      <Check /> Mark done
                    </Button>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">No sessions booked.</p>
          )}
          {l.past.length ? (
            <>
              <h3 className="mt-5 mb-2 flex items-center gap-2 text-sm font-semibold"><History className="size-4 text-primary" /> Past sessions</h3>
              <ul className="grid gap-2">
                {l.past.map((b) => (
                  <li key={b.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-border px-4 py-2.5 text-sm">
                    <span className="min-w-0 flex-1 tabular">{sessionTime(b.starts_at, b.ends_at)}</span>
                    {b.status === 'confirmed' ? (
                      <Button size="sm" variant="secondary" loading={done.isPending && done.variables === b.id} loadingText="Saving…" onClick={() => done.mutate(b.id, { onSuccess: () => toast.success('Marked as done.'), onError: (e) => toast.error(e.message) })}>
                        <Check /> Mark done
                      </Button>
                    ) : (
                      <BookingStatusPill status={b.status} />
                    )}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </Card>
        <Card className="p-5">
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold"><MessagesSquare className="size-4 text-primary" /> Messages</h2>
          <MessageThread
            messages={msgs.data?.items}
            loading={msgs.isLoading}
            error={msgs.error}
            onRetry={() => void msgs.refetch()}
            onSend={sendWith(send.mutate)}
            sending={send.isPending}
            disabled={ended}
            disabledText="This coaching has ended. The thread is closed."
          />
        </Card>
      </div>
    </div>
  )
}

function MySlots() {
  const q = useCoachSlots()
  if (q.error) return <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
  if (q.isLoading || !q.data) return <ListSkeleton />
  if (!q.data.items.length) {
    return (
      <Card>
        <EmptyState icon={<CalendarDays />} title="No slots yet" body="An admin adds your available times. They will show here." />
      </Card>
    )
  }
  return (
    <div className="grid animate-reveal gap-4">
      <p className="text-sm text-muted">An admin manages your times. Ask them if something needs to change.</p>
      {byDay(q.data.items).map((g) => (
        <Card key={g.day} className="p-4">
          <p className="mb-2 text-sm font-semibold">{g.day}</p>
          <ul className="stagger grid gap-2">
            {g.items.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span className="tabular">{timeOnly(s.starts_at)}–{timeOnly(s.ends_at)}</span>
                {s.booked_by ? <Badge tone="primary">Booked by {s.booked_by}</Badge> : <Badge tone="outline">Free</Badge>}
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  )
}
