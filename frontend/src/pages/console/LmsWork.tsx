import { CalendarClock, CheckCircle2, ClipboardCheck, FileText } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { openStaffLmsWorkFile, useLmsCancelCoachingSlot, useLmsCoaches, useLmsCreateCoachingSlot, useLmsStaffCoachingSlots, useLmsWorkQueue, useLmsWorkReview, useLmsWorkReviewDetail } from '@/features/console/lms-work'
import { useDebounced } from '@/features/org/ui'
import { toast } from '@/lib/toast'
import type { components } from '@/api/schema'

const STATUS: Record<string, string> = { submitted: 'Awaiting review', accepted: 'Accepted', partial: 'Partially accepted', returned: 'Returned for revision', draft: 'Draft', all: 'All work' }
const MONTHLY_TEXT = ['understood', 'gainedSkills', 'lmsReflection', 'integratedReflection', 'careerImpact', 'jobImpact', 'employerImpact', 'actionPlan', 'epaPreparedness'] as const
const LABELS: Record<string, string> = { understood: 'Understanding', gainedSkills: 'Skills gained', lmsReflection: 'Monthly reflection', integratedReflection: 'Integrated understanding', careerImpact: 'Career impact', jobImpact: 'Job impact', employerImpact: 'Employer impact', actionPlan: 'Action plan', epaPreparedness: 'EPA preparedness' }

function Review({ id, onClose }: { id: string; onClose: () => void }) {
  const query = useLmsWorkReviewDetail(id)
  const review = useLmsWorkReview(id)
  const [decision, setDecision] = useState<components['schemas']['LmsWorkReviewIn']['decision']>('accepted')
  const [feedback, setFeedback] = useState('')
  const [discard, setDiscard] = useState(false)
  const data = query.data
  const answers = data?.document.answers
  const monthly = answers?.monthlyAssignment
  return <><Dialog open onOpenChange={open => { if (!open) { if (feedback.trim() && !review.isSuccess) setDiscard(true); else onClose() } }}><DialogContent className="max-w-5xl" title="Review student work" description="Read the saved submission and its source requirements, then record your decision.">
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !data || !answers ? <Skeleton className="h-96" /> : <div className="grid min-w-0 gap-5"><header className="flex flex-wrap justify-between gap-3"><div><h3 className="font-semibold">{data.row.title}</h3><p className="mt-1 text-sm text-muted">{data.row.learner_name} · Topic {data.row.topic_id}{monthly?.month ? ` · ${monthly.month}` : ''}</p></div><Badge>{STATUS[data.document.status] ?? data.document.status}</Badge></header>
      <details className="rounded-xl border border-border p-4" open><summary className="cursor-pointer font-semibold">Assignment brief at submission</summary>{data.source_context.question ? <p className="mt-3 whitespace-pre-wrap break-words text-sm">{data.source_context.question}</p> : null}{data.source_context.instructions ? <p className="mt-3 whitespace-pre-wrap break-words text-sm text-muted">{data.source_context.instructions}</p> : null}</details>
      <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]"><article className="grid min-w-0 gap-4"><section className="rounded-xl border border-border p-4"><h4 className="font-semibold">Assignment answer</h4><p className="mt-2 whitespace-pre-wrap break-words text-sm">{answers.assignmentAnswer || 'Answer supplied as a private document.'}</p></section><section className="rounded-xl border border-border p-4"><h4 className="font-semibold">What the learner learned</h4><p className="mt-2 whitespace-pre-wrap text-sm">{answers.whatYouLearned}</p></section><section className="rounded-xl border border-border p-4"><h4 className="font-semibold">Business impact</h4><p className="mt-2 whitespace-pre-wrap text-sm">{answers.businessImpact}</p></section>{MONTHLY_TEXT.map(key => monthly?.[key] ? <details key={key} className="rounded-xl border border-border p-4"><summary className="cursor-pointer text-sm font-medium">{LABELS[key]}</summary><p className="mt-3 whitespace-pre-wrap text-sm">{monthly[key]}</p></details> : null)}
        {(monthly?.claims ?? []).map(claim => <section key={claim.code} className="rounded-xl border border-border p-4"><h4 className="font-semibold">{claim.code}</h4><p className="mt-2 whitespace-pre-wrap text-sm">{claim.explanation}</p></section>)}
        <section className="grid gap-2"><h4 className="font-semibold">Dated learning time · {answers.actualTimeHours} hours</h4>{monthly?.timeEntries?.map((entry, index) => <p key={index} className="text-sm text-muted">{entry.date} · {entry.topic} · {entry.hours} hours</p>)}</section>
        {data.files.filter(file => file.status === 'ready').map(file => <Button key={file.id} variant="secondary" className="justify-start" onClick={() => void openStaffLmsWorkFile(file.id).catch(error => toast.error(error.message))}><FileText /><span className="truncate">{file.filename}</span></Button>)}
        {(monthly?.evidence ?? []).filter(item => item.id.startsWith('link:') && /^https?:\/\//i.test(item.url)).map(item => <a key={item.id} className="break-all text-sm text-primary underline" href={item.url} target="_blank" rel="noopener noreferrer">{item.url}</a>)}
        {data.document.history.length ? <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Submission history</summary>{data.document.history.map(item => <div key={item.version} className="mt-3 border-t border-border pt-3 text-sm"><p>{STATUS[item.status] ?? item.status} · {new Date(item.changed_at).toLocaleString('en-GB')}</p>{item.feedback ? <p className="mt-1 whitespace-pre-wrap text-muted">{item.feedback}</p> : null}</div>)}</details> : null}
      </article><aside className="grid content-start gap-4"><Card className="grid gap-3 p-4"><h4 className="font-semibold">Submission checks</h4>{data.document.checks.map(check => <div key={check.key} className="flex items-start gap-2 text-xs"><CheckCircle2 className={`size-4 shrink-0 ${check.passed ? 'text-success' : 'text-warning'}`} /><span>{check.label}</span></div>)}</Card>{data.document.status === 'submitted' ? <Card className="grid gap-4 p-4"><Field label="Review decision">{props => <NativeSelect {...props} value={decision} onChange={event => setDecision(event.target.value as typeof decision)}><option value="accepted">Accept</option><option value="returned">Return for revision</option><option value="partial">Partially accept</option></NativeSelect>}</Field><Field label="Feedback to student">{props => <Textarea {...props} rows={7} maxLength={20000} value={feedback} onChange={event => setFeedback(event.target.value)} />}</Field><Button loading={review.isPending} disabled={feedback.trim().length < 8} onClick={() => review.mutate({ expected_version: data.document.version, decision, feedback }, { onSuccess: () => { toast.success('Review saved'); onClose() }, onError: error => toast.error(error.message) })}>Save review</Button></Card> : <p className="whitespace-pre-wrap rounded-xl bg-primary-soft p-4 text-sm">{data.document.feedback || 'This work has not been submitted for review.'}</p>}</aside></div>
    </div>}
  </DialogContent></Dialog><Dialog open={discard} onOpenChange={setDiscard}><DialogContent title="Unsaved reviewer feedback" description="Save the review before leaving, or discard this feedback."><div className="flex flex-wrap justify-end gap-2"><Button variant="secondary" onClick={() => setDiscard(false)}>Keep reviewing</Button><Button variant="ghost" onClick={onClose}>Discard feedback</Button></div></DialogContent></Dialog></>
}

export function LmsWorkQueue() {
  const [status, setStatus] = useState('submitted')
  const [selected, setSelected] = useState('')
  const query = useLmsWorkQueue(status)
  const rows = query.data?.pages.flatMap(page => page.items) ?? []
  return <section className="grid gap-5"><header className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-xl font-semibold">LMS student work</h2><p className="mt-1 text-sm text-muted">Review local submissions for source assignments.</p></div><NativeSelect aria-label="Filter student work" value={status} onChange={event => setStatus(event.target.value)}>{Object.entries(STATUS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect></header>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="h-80" /> : !rows.length ? <EmptyState icon={<ClipboardCheck />} title="No student work in this view" body="Submitted assignments appear here for review." /> : <><div className="overflow-x-auto"><Table><thead><Tr><Th>Student</Th><Th>Assignment</Th><Th>Status</Th><Th>Submitted</Th><Th>Review</Th></Tr></thead><tbody>{rows.map(row => <Tr key={row.id}><Td>{row.learner_name}</Td><Td><strong>{row.title}</strong><p className="text-xs text-muted">Topic {row.topic_id}</p></Td><Td><Badge>{STATUS[row.status] ?? row.status}</Badge></Td><Td>{row.submitted_at ? new Date(row.submitted_at).toLocaleDateString('en-GB') : 'Draft'}</Td><Td><Button size="sm" variant="secondary" onClick={() => setSelected(row.id)}>Open work</Button></Td></Tr>)}</tbody></Table></div>{query.hasNextPage ? <Button variant="secondary" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>More submissions</Button> : null}</>}
    {selected ? <Review key={selected} id={selected} onClose={() => setSelected('')} /> : null}
  </section>
}

export function LmsCoachingPlanner({ source }: { source: string }) {
  const [search, setSearch] = useState('')
  const coaches = useLmsCoaches(useDebounced(search))
  const [coach, setCoach] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [join, setJoin] = useState('')
  const slots = useLmsStaffCoachingSlots(source)
  const create = useLmsCreateCoachingSlot(source)
  const cancel = useLmsCancelCoachingSlot(source)
  return <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-semibold"><CalendarClock className="mr-2 inline size-4 text-primary" />Coaching availability</summary><div className="mt-4 grid gap-4"><p className="text-sm text-muted">Publish actual coaching availability for this delivery. Enter times in your local timezone; students see Europe/London times.</p><Field label="Find a coach">{props => <Input {...props} value={search} placeholder="Search staff and approved instructors" onChange={event => setSearch(event.target.value)} />}</Field>{coaches.error ? <ErrorState message={coaches.error.message} onRetry={() => void coaches.refetch()} /> : <Field label="Coach">{props => <NativeSelect {...props} value={coach} onChange={event => setCoach(event.target.value)}><option value="">Choose a coach</option>{coaches.data?.items.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</NativeSelect>}</Field>}<div className="grid gap-3 sm:grid-cols-2"><Field label="Coaching start">{props => <Input {...props} type="datetime-local" value={start} onChange={event => setStart(event.target.value)} />}</Field><Field label="Coaching end">{props => <Input {...props} type="datetime-local" value={end} onChange={event => setEnd(event.target.value)} />}</Field></div><Field label="Meeting link (optional)">{props => <Input {...props} type="url" value={join} onChange={event => setJoin(event.target.value)} placeholder="https://" />}</Field><Button variant="secondary" loading={create.isPending} disabled={!coach || !start || !end} onClick={() => create.mutate({ coach_id: coach, starts_at: new Date(start).toISOString(), ends_at: new Date(end).toISOString(), join_url: join }, { onSuccess: () => { setStart(''); setEnd(''); setJoin(''); toast.success('Coaching time published') }, onError: error => toast.error(error.message) })}>Publish coaching time</Button>
    {slots.error ? <ErrorState message={slots.error.message} onRetry={() => void slots.refetch()} /> : !slots.data ? <Skeleton className="h-16" /> : slots.data.items.map(slot => <div key={slot.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-2 p-3 text-sm"><span>{new Date(slot.starts_at).toLocaleString('en-GB')} · {slot.coach_name}</span><Button variant="ghost" size="sm" loading={cancel.isPending} onClick={() => cancel.mutate(slot.id, { onSuccess: () => toast.success('Availability removed'), onError: error => toast.error(error.message) })}>Remove availability</Button></div>)}
  </div></details>
}
