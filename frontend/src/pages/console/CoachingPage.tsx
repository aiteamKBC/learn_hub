import { CalendarDays, CalendarPlus, Search, UserRoundCheck, Users, X } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { type CoachingQueueItem, useAddSlot, useAdminSlots, useAssignCoach, useCancelSlot, useCoachChoices, useCoachingQueue } from '@/features/coaching/api'
import { byDay, PlanStatusPill, timeOnly } from '@/features/coaching/ui'
import { useDebounced } from '@/features/org/ui'
import { shortDate } from '@/lib/format'
import { toast } from '@/lib/toast'

const TABS = [
  { value: 'awaiting_coach', label: 'Waiting for a coach' },
  { value: 'active', label: 'Active' },
  { value: 'ended', label: 'Ended' },
] as const

export function ConsoleCoachingPage() {
  return (
    <>
      <PageHeader title="Coaching" description="Match learners with a coach and manage coach availability." />
      <Tabs defaultValue="awaiting_coach">
        <TabsList aria-label="Coaching">
          {TABS.map((t) => (
            <TabsTrigger key={t.value} value={t.value}>
              {t.label}
            </TabsTrigger>
          ))}
          <TabsTrigger value="slots">Slots</TabsTrigger>
        </TabsList>
        {TABS.map((t) => (
          <TabsContent key={t.value} value={t.value} className="mt-5">
            <Queue status={t.value} />
          </TabsContent>
        ))}
        <TabsContent value="slots" className="mt-5">
          <Slots />
        </TabsContent>
      </Tabs>
    </>
  )
}

function Queue({ status }: { status: string }) {
  const q = useCoachingQueue(status)
  const [assigning, setAssigning] = useState<CoachingQueueItem | null>(null)
  const rows = q.data?.pages.flatMap((p) => p.items) ?? []

  if (q.error) return <ErrorState message={q.error.message} onRetry={() => void q.refetch()} />
  if (q.isLoading) return <Skeleton className="h-64 rounded-xl" />
  if (!rows.length) {
    return (
      <Card>
        <EmptyState icon={<Users />} title={status === 'awaiting_coach' ? 'Nobody is waiting' : 'Nothing here yet'} body={status === 'awaiting_coach' ? 'New coaching purchases will appear here.' : undefined} />
      </Card>
    )
  }
  return (
    <Card className="animate-reveal overflow-hidden">
      <Table>
        <thead>
          <tr>
            <Th>Learner</Th>
            <Th>Course</Th>
            <Th>Coach</Th>
            <Th>Sessions</Th>
            <Th>Bought</Th>
            <Th>
              <span className="sr-only">Actions</span>
            </Th>
          </tr>
        </thead>
        <tbody className="stagger">
          {rows.map((r) => (
            <Tr key={r.id}>
              <Td>
                <div className="flex items-center gap-2.5">
                  <Avatar name={r.learner.name} src={r.learner.photo_url || undefined} size="sm" />
                  <div className="min-w-0">
                    <p className="font-medium">{r.learner.name}</p>
                    <p className="text-[12px] text-muted">{r.learner_email}</p>
                  </div>
                </div>
              </Td>
              <Td>
                <p className="max-w-56 truncate">{r.course.title}</p>
                {r.company ? <p className="text-[12px] text-muted">{r.company}</p> : null}
              </Td>
              <Td>{r.coach ? r.coach.name : <PlanStatusPill status={r.status} />}</Td>
              <Td className="tabular">
                {r.sessions_used}/{r.sessions_total}
              </Td>
              <Td className="whitespace-nowrap">{shortDate(r.created_at)}</Td>
              <Td className="text-right">
                {r.status !== 'ended' ? (
                  <Button size="sm" variant={r.coach ? 'secondary' : 'primary'} onClick={() => setAssigning(r)}>
                    <UserRoundCheck /> {r.coach ? 'Change coach' : 'Assign'}
                  </Button>
                ) : null}
              </Td>
            </Tr>
          ))}
        </tbody>
      </Table>
      {q.hasNextPage ? (
        <div className="flex justify-center border-t border-border p-3">
          <Button variant="secondary" size="sm" loading={q.isFetchingNextPage} loadingText="Loading…" onClick={() => void q.fetchNextPage()}>
            Load more
          </Button>
        </div>
      ) : null}
      {assigning ? <AssignDialog plan={assigning} onClose={() => setAssigning(null)} /> : null}
    </Card>
  )
}

function AssignDialog({ plan, onClose }: { plan: CoachingQueueItem; onClose: () => void }) {
  const [q, setQ] = useState('')
  const coaches = useCoachChoices(useDebounced(q))
  const assign = useAssignCoach()
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent title={plan.coach ? 'Change coach' : 'Assign a coach'} description={`${plan.learner.name} · ${plan.course.title}`}>
        <div className="grid gap-3">
          <Input icon={<Search />} aria-label="Search coaches" placeholder="Search coaches" value={q} onChange={(e) => setQ(e.target.value)} />
          {coaches.error ? (
            <ErrorState message={coaches.error.message} onRetry={() => void coaches.refetch()} />
          ) : coaches.isLoading ? (
            <Skeleton className="h-40 rounded-lg" />
          ) : !coaches.data?.items.length ? (
            <p className="py-6 text-center text-sm text-muted">No coaches match.</p>
          ) : (
            <ul className="stagger grid max-h-80 gap-1 overflow-y-auto" data-lenis-prevent>
              {coaches.data.items.map((c) => {
                const current = plan.coach?.id === c.id
                return (
                  <li key={c.id}>
                    <button
                      type="button"
                      disabled={current || assign.isPending}
                      onClick={() =>
                        assign.mutate(
                          { planId: plan.id, coachId: c.id },
                          { onSuccess: () => (toast.success(`${c.name} is now the coach`), onClose()), onError: (e) => toast.error(e.message) },
                        )
                      }
                      className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-primary disabled:opacity-60"
                    >
                      <Avatar name={c.name} src={c.photo_url || undefined} size="sm" />
                      <span className="min-w-0 flex-1 truncate font-medium">{c.name}</span>
                      {current ? <Badge tone="primary">Current</Badge> : null}
                      <span className="text-[12px] text-muted tabular">
                        {c.learners} {c.learners === 1 ? 'learner' : 'learners'}
                      </span>
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

function Slots() {
  const coaches = useCoachChoices('')
  const [coachId, setCoachId] = useState('')
  const slots = useAdminSlots(coachId || undefined)
  const cancel = useCancelSlot(coachId || undefined)

  return (
    <div className="grid gap-5">
      <Card className="p-5">
        <Field label="Coach">
          {(p) => (
            <NativeSelect {...p} value={coachId} onChange={(e) => setCoachId(e.target.value)} disabled={coaches.isLoading}>
              <option value="">Choose a coach…</option>
              {coaches.data?.items.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </NativeSelect>
          )}
        </Field>
      </Card>
      {!coachId ? (
        <Card>
          <EmptyState icon={<CalendarDays />} title="Pick a coach" body="Choose a coach to see and add their times." />
        </Card>
      ) : (
        <div className="grid animate-reveal gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
          <Card className="p-5">
            <h2 className="mb-3 text-base font-semibold">Upcoming slots</h2>
            {slots.error ? (
              <ErrorState message={slots.error.message} onRetry={() => void slots.refetch()} />
            ) : slots.isLoading ? (
              <Skeleton className="h-40 rounded-lg" />
            ) : !slots.data?.items.length ? (
              <p className="text-sm text-muted">No upcoming slots. Add one.</p>
            ) : (
              <div className="grid gap-4">
                {byDay(slots.data.items).map((g) => (
                  <div key={g.day}>
                    <p className="mb-2 text-[13px] font-medium text-muted">{g.day}</p>
                    <ul className="stagger grid gap-2">
                      {g.items.map((s) => (
                        <li key={s.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-border px-3 py-2 text-sm">
                          <span className="tabular">
                            {timeOnly(s.starts_at)}–{timeOnly(s.ends_at)}
                          </span>
                          {s.booked_by ? <Badge tone="primary">Booked by {s.booked_by}</Badge> : <Badge tone="outline">Free</Badge>}
                          <Button
                            size="sm"
                            variant="ghost"
                            className="ml-auto text-danger"
                            loading={cancel.isPending && cancel.variables === s.id}
                            loadingText="Cancelling…"
                            onClick={() => cancel.mutate(s.id, { onSuccess: () => toast.success('Slot cancelled'), onError: (e) => toast.error(e.message) })}
                          >
                            <X /> Cancel
                          </Button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </Card>
          <AddSlotForm coachId={coachId} />
        </div>
      )}
    </div>
  )
}

function AddSlotForm({ coachId }: { coachId: string }) {
  const add = useAddSlot()
  const [date, setDate] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [link, setLink] = useState('')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const s = new Date(`${date}T${start}`)
    const en = new Date(`${date}T${end}`)
    if (Number.isNaN(s.getTime()) || Number.isNaN(en.getTime())) return toast.error('Enter a date, a start and an end time.')
    if (en <= s) return toast.error('The end time must be after the start time.')
    add.mutate(
      { coach_id: coachId, starts_at: s.toISOString(), ends_at: en.toISOString(), join_url: link.trim() },
      {
        onSuccess: () => {
          toast.success('Slot added')
          setStart('')
          setEnd('')
        },
        onError: (err) => toast.error(err.message),
      },
    )
  }
  return (
    <Card className="p-5">
      <h2 className="mb-3 flex items-center gap-2 text-base font-semibold">
        <CalendarPlus className="size-4 text-primary" /> Add a slot
      </h2>
      <form onSubmit={submit} className="grid gap-3">
        <Field label="Date">{(p) => <Input {...p} type="date" required value={date} onChange={(e) => setDate(e.target.value)} />}</Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Start">{(p) => <Input {...p} type="time" required value={start} onChange={(e) => setStart(e.target.value)} />}</Field>
          <Field label="End">{(p) => <Input {...p} type="time" required value={end} onChange={(e) => setEnd(e.target.value)} />}</Field>
        </div>
        <Field label="Meeting link (optional)">{(p) => <Input {...p} type="url" placeholder="https://" value={link} onChange={(e) => setLink(e.target.value)} />}</Field>
        <Button type="submit" loading={add.isPending} loadingText="Adding…">
          Add slot
        </Button>
      </form>
    </Card>
  )
}
