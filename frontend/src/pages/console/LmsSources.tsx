import { LmsCoachingPlanner } from './LmsWork'
import { LmsAttendance } from './LmsAttendance'
import { LmsOffers } from './LmsOffers'
import { BookOpen, CheckCircle2, Eye, EyeOff, RefreshCw, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, Td, Th, Tr } from '@/components/ui/table'
import { useConsoleCategories, useConsoleCourse, useConsoleCourses, useSetCoursePrice } from '@/features/console/courses'
import { useConsoleProgrammes } from '@/features/catalogue/api'
import { type LmsSourceDetail, useLmsActivityPreview, useLmsArchive, useLmsGrant, useLmsGrants, useLmsPatch, useLmsPreview, useLmsPublication, useLmsRevoke, useLmsDeliveryPreview, useLmsDeliveryUpdate, useLmsSource, useLmsSources, useLmsSync } from '@/features/console/lms-sources'
import { useStudents } from '@/features/console/people'
import { toast } from '@/lib/toast'
import { useDebounced } from '@/features/org/ui'
import { Checkbox } from '@/components/ui/switch'
import { Link } from '@/lib/router'

const ISSUE_LABELS: Record<string, string> = {
  not_synchronised: 'Download the content for review.', missing_media: 'A media file is missing.',
  missing_quiz: 'The quiz definition is missing.', unsupported_quiz: 'The quiz needs a supported grading definition.',
  unsupported_legacy: 'This imported activity needs a content adapter.', unsupported_type: 'This activity type needs review.',
  empty_reading: 'A reading activity has no content.', recording_or_schedule_review: 'Review the session schedule and recording availability.',
  evidence_workflow_required: 'This activity needs the evidence submission workflow.', attempt_policy_review: 'Confirm the source quiz attempt limit.',
  empty_curriculum: 'No learning activities are available.',
  missing_schedule: 'Link this activity to a valid source session before publishing.',
  delivery_identity_changed: 'The source delivery group changed. Hide and review this offering before publishing it again.',
  recording_not_ready: 'A required session recording is still being prepared or hidden.',
  coaching_availability_required: 'Publish actual coaching availability before offering this assignment course.',
  assignment_policy_review: 'The source assignment rules need a compatibility review.',
  reflection_policy_review: 'The LMS activity reflection workflow needs review.',
  assignment_ksbs_missing: 'The source programme needs authored KSB definitions for this assignment.',
  assignment_topics_missing: 'The source assignment needs its authored topics.',
  playback_policy_review: 'Confirm the source playback duration and completion percentage.',
  unsupported_media: 'A file provider needs a supported playback method.',
}

function SourcePrice({ id }: { id: string }) {
  const query = useConsoleCourse(id)
  const save = useSetCoursePrice(id)
  const [choice, setChoice] = useState<string | null>(null)
  const value = choice ?? (query.data?.is_free ? 'free' : query.data?.price_tier_id ?? '')
  return <section className="grid gap-3 rounded-lg border border-border p-4"><h3 className="font-medium">Price and purchase access</h3>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="h-16" /> : <>
      <Field label="Course price">{props => <NativeSelect {...props} value={value} onChange={event => setChoice(event.target.value)}><option value="">Choose a price</option><option value="free">Free</option>{query.data.tiers.map(tier => <option key={tier.id} value={tier.id}>{tier.name} · {new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' }).format(tier.gbp_minor / 100)}</option>)}</NativeSelect>}</Field>
      <Button variant="secondary" disabled={!value} loading={save.isPending} onClick={() => save.mutate({ free: value === 'free', tier_id: value === 'free' ? null : value }, { onSuccess: () => toast.success('Course price saved'), onError: error => toast.error(error.message) })}>Save course price</Button>
      <Link className="text-sm text-primary underline" to={`/console/courses?tab=all&course=${id}`}>Access duration, subscriptions and course settings</Link>
    </>}
  </section>
}

function ActivityPreview({ source, id, title }: { source: string; id: string; title: string }) {
  const [open, setOpen] = useState(false)
  const query = useLmsActivityPreview(source, id, open)
  return <details className="rounded-lg bg-surface-2 p-3" onToggle={event => setOpen(event.currentTarget.open)}><summary className="cursor-pointer text-sm">{title}</summary>{open ? <div className="mt-3">{query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="h-16" /> : <><p className="mb-3 text-xs text-muted">{query.data.kind} · {query.data.asset_count} files · {query.data.question_count} questions</p>{query.data.body ? <div className="prose max-w-none break-words text-sm dark:prose-invert" dangerouslySetInnerHTML={{ __html: query.data.body }} /> : <p className="text-sm text-muted">This activity uses its attached material or assessment.</p>}</>}</div> : null}</details>
}

function UpdateDelivery({ source, access }: { source: string; access: string }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const preview = useLmsDeliveryPreview(source, access, open)
  const update = useLmsDeliveryUpdate(source, access)
  return <><Button size="sm" variant="ghost" onClick={() => setOpen(true)}>Review delivery dates</Button><Dialog open={open} onOpenChange={setOpen}><DialogContent title="Review learner delivery dates" description="Apply the current dates for the same delivery. Purchase expiry and the purchased delivery mode are retained.">
    {preview.error ? <ErrorState message={preview.error.message} onRetry={() => void preview.refetch()} /> : !preview.data ? <Skeleton className="h-32" /> : <div className="grid gap-4"><dl className="grid gap-3 rounded-xl bg-surface-2 p-4 text-sm"><div><dt className="font-medium">Current delivery</dt><dd>{preview.data.current_start ?? 'No start restriction'} → {preview.data.current_end ?? 'No end restriction'}</dd></div><div><dt className="font-medium">Current source dates</dt><dd>{preview.data.proposed_start ?? 'No start restriction'} → {preview.data.proposed_end ?? 'No end restriction'}</dd></div><div><dt className="font-medium">Purchase access expires</dt><dd>{preview.data.access_expires_at ? new Date(preview.data.access_expires_at).toLocaleDateString('en-GB') : 'No expiry'}</dd></div></dl>
      <Field label="Reason for updating delivery dates">{props => <Textarea {...props} value={reason} maxLength={500} onChange={event => setReason(event.target.value)} />}</Field><Button disabled={reason.trim().length < 8 || preview.isFetching} loading={update.isPending} onClick={() => update.mutate({ reason, expected_fingerprint: preview.data.fingerprint }, { onSuccess: () => { toast.success('Learner delivery dates updated'); setOpen(false) }, onError: error => { toast.error(error.message); void preview.refetch() } })}>Apply reviewed delivery dates</Button>
    </div>}
  </DialogContent></Dialog></>
}

function LearnerAccess({ source }: { source: LmsSourceDetail }) {
  const [search, setSearch] = useState('')
  const [learner, setLearner] = useState('')
  const [reference, setReference] = useState(() => `staff:${crypto.randomUUID()}`)
  const students = useStudents({ q: search, status: 'active' })
  const grants = useLmsGrants(source.id)
  const grant = useLmsGrant(source.id)
  const revoke = useLmsRevoke(source.id)
  return <details className="rounded-lg border border-border p-4"><summary className="cursor-pointer text-sm font-medium">Manage learner access</summary><div className="mt-4 grid gap-4">
    <p className="text-sm text-muted">Assign an existing Evidrise learner. Their progress and attempts are saved here. No LMS account is created.</p>
    <Field label="Find learner">{props => <Input {...props} value={search} onChange={event => setSearch(event.target.value)} placeholder="Name or email" />}</Field>
    <Field label="Learner">{props => <NativeSelect {...props} value={learner} onChange={event => setLearner(event.target.value)}><option value="">Choose an existing learner</option>{students.data?.pages.flatMap(page => page.items).map(item => <option key={item.id} value={item.id}>{item.name || item.email} · {item.email}</option>)}</NativeSelect>}</Field>
    {students.hasNextPage ? <Button variant="ghost" size="sm" onClick={() => void students.fetchNextPage()}>Load more learners</Button> : null}
    <Button disabled={!learner || !source.published_revision_id || source.archived || source.delivery_kind === 'review'} loading={grant.isPending} onClick={() => grant.mutate({ user_id: learner, grant_key: reference }, { onSuccess: () => { setReference(`staff:${crypto.randomUUID()}`); toast.success('Learner access granted') }, onError: error => toast.error(error.message) })}>Grant personal access</Button>
    {grants.error ? <ErrorState message={grants.error.message} onRetry={() => void grants.refetch()} /> : grants.data?.pages.flatMap(page => page.items).map(item => <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-2 p-3"><div className="min-w-0"><p className="break-words text-sm font-medium">{item.learner_name || item.learner_email}</p><p className="break-all text-xs text-muted">{item.learner_email} · {item.status}</p></div><LmsAttendance source={source.id} access={item.id} />{item.status === 'active' && 'delivery_end_date' in item ? <UpdateDelivery source={source.id} access={item.id} /> : null}{item.status === 'active' ? <Button size="sm" variant="ghost" disabled={revoke.isPending} onClick={() => revoke.mutate(item.id, { onSuccess: () => toast.success('Learner access revoked'), onError: error => toast.error(error.message) })}>Revoke access</Button> : null}</div>)}
    {grants.hasNextPage ? <Button variant="ghost" size="sm" onClick={() => void grants.fetchNextPage()}>Load more access records</Button> : null}
  </div></details>
}

function EditSource({ source }: { source: LmsSourceDetail }) {
  const [title, setTitle] = useState(source.title || source.source_title)
  const [caption, setCaption] = useState(source.caption)
  const [lecturer, setLecturer] = useState(source.lecturer_name)
  const [group, setGroup] = useState(source.group_label)
  const [kind, setKind] = useState(source.delivery_kind)
  const [category, setCategory] = useState(source.category_id ?? '')
  const [programme, setProgramme] = useState(source.programme_id ?? '')
  const [course, setCourse] = useState(source.course_id ?? '')
  const [courseSearch, setCourseSearch] = useState('')
  const [overview, setOverview] = useState(source.overview)
  const [image, setImage] = useState(source.image_url)
  const [lecturerImage, setLecturerImage] = useState(source.lecturer_image_url)
  const [featured, setFeatured] = useState(source.featured ?? false)
  const [sortOrder, setSortOrder] = useState(source.sort_order ?? 0)
  const courses = useConsoleCourses({ tab: 'all', q: courseSearch })
  const archive = useLmsArchive(source.id)
  const preview = useLmsPreview(source.id, source.latest_revision_id)
  const categories = useConsoleCategories()
  const programmes = useConsoleProgrammes()
  const save = useLmsPatch(source.id)
  const publication = useLmsPublication(source.id)
  const issues = [...new Set(source.readiness_errors.map(issue => issue.split(':')[0]))]
  return <div className="grid gap-5">
    <div className="rounded-lg border border-border bg-surface-2 p-4 text-sm"><p className="font-medium">{source.week_count} weeks · {source.component_count} activities</p><p className="mt-1 text-muted">Display details and learner access are kept here. Source synchronisation preserves your edits.</p></div>
    <p className="text-sm text-muted">Initial mapping: {(source.mapping_method || 'manual').replaceAll('_', ' ')}{source.source_programme ? ` · ${source.source_programme}` : ''}{source.reference_id ? ` · Evidrise ${source.reference_id}` : ''}. You can change or remove these links.</p>
    <form className="grid gap-4" onSubmit={event => { event.preventDefault(); save.mutate({ title, caption, overview, image_url: image, lecturer_image_url: lecturerImage, lecturer_name: lecturer, group_label: group, delivery_kind: kind, course_id: course || null, category_id: category || null, programme_id: programme || null, featured, sort_order: sortOrder }, { onSuccess: () => toast.success('Display details saved'), onError: error => toast.error(error.message) }) }}>
      <Field label="Display title">{props => <Input {...props} value={title} maxLength={160} onChange={event => setTitle(event.target.value)} />}</Field>
      <Field label="Caption">{props => <Textarea {...props} value={caption} maxLength={240} onChange={event => setCaption(event.target.value)} />}</Field>
      <Field label="Overview">{props => <Textarea {...props} value={overview} maxLength={20000} onChange={event => setOverview(event.target.value)} />}</Field>
      <Field label="Cover image URL">{props => <Input {...props} type="url" value={image} maxLength={500} onChange={event => setImage(event.target.value)} />}</Field>
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Lecturer">{props => <Input {...props} value={lecturer} maxLength={160} onChange={event => setLecturer(event.target.value)} />}</Field><Field label="Group or edition">{props => <Input {...props} value={group} maxLength={160} onChange={event => setGroup(event.target.value)} />}</Field></div>
      <Field label="Delivery type">{props => <NativeSelect {...props} value={kind} onChange={event => setKind(event.target.value)}><option value="review">Needs review</option><option value="recorded">Recorded</option><option value="live">Live</option><option value="mix">Mix</option></NativeSelect>}</Field>
      <Field label="Lecturer image URL">{props => <Input {...props} type="url" value={lecturerImage} maxLength={500} onChange={event => setLecturerImage(event.target.value)} />}</Field>
      <Field label="Find catalogue course">{props => <Input {...props} value={courseSearch} onChange={event => setCourseSearch(event.target.value)} placeholder="Search by course title" />}</Field>
      <Field label="Catalogue course">{props => <NativeSelect {...props} value={course} onChange={event => setCourse(event.target.value)}><option value="">Keep as an assigned learning material</option>{course && !courses.data?.pages.some(page => page.items.some(item => item.id === course)) ? <option value={course}>Current course mapping</option> : null}{courses.data?.pages.flatMap(page => page.items).map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</NativeSelect>}</Field>
      {courses.hasNextPage ? <Button type="button" variant="ghost" size="sm" onClick={() => void courses.fetchNextPage()}>Load more courses</Button> : null}
      <Field label="Category">{props => <NativeSelect {...props} value={category} onChange={event => setCategory(event.target.value)}><option value="">Choose a category</option>{categories.data?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</NativeSelect>}</Field>
      <Field label="Programme">{props => <NativeSelect {...props} value={programme} onChange={event => setProgramme(event.target.value)}><option value="">Choose a programme</option>{programmes.data?.items.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</NativeSelect>}</Field>
      <Link className="text-sm text-primary underline" to="/console/catalogue">Programme visibility, presentation and home-page placement</Link>
      <label className="flex items-center gap-3 text-sm"><Checkbox checked={featured} onCheckedChange={value => setFeatured(value === true)} />Feature this course on the home page</label>
      <Field label="Display order on home page">{props => <Input {...props} type="number" min={0} max={100000} value={sortOrder} onChange={event => setSortOrder(Number(event.target.value))} />}</Field>
      <Button type="submit" loading={save.isPending}>Save display details</Button>
    </form>
    {course ? <SourcePrice key={course} id={course} /> : null}
    <LmsCoachingPlanner source={source.id} />
    {course && source.content_storage === 'source' ? <LmsOffers source={source.id} /> : null}
    {issues.length ? <div className="rounded-lg border border-warning/30 bg-warning/5 p-4"><h3 className="font-medium">Content needs attention</h3><ul className="mt-2 list-disc space-y-2 pl-5 text-sm text-muted">{issues.map(code => <li key={code}>{ISSUE_LABELS[code] ?? 'An activity needs review before learning can be enabled.'}</li>)}</ul></div> : <p className="flex items-center gap-2 text-sm text-success"><CheckCircle2 className="size-4" /> The source activities are ready for publication.</p>}
    <Button variant="secondary" disabled={publication.isPending || (!source.is_public && (issues.length > 0 || kind === 'review' || !source.source_present))} onClick={() => publication.mutate({ visible: !source.is_public, revision_id: source.latest_revision_id }, { onSuccess: () => toast.success(source.is_public ? 'Material hidden' : 'Material approved'), onError: error => toast.error(error.message) })}>{source.is_public ? <EyeOff /> : <Eye />}{source.is_public ? 'Hide material' : 'Approve reviewed material'}</Button>
    <Button variant="ghost" loading={archive.isPending} onClick={() => archive.mutate(!source.archived, { onSuccess: () => toast.success(source.archived ? 'Material restored and hidden' : 'Material archived'), onError: error => toast.error(error.message) })}>{source.archived ? 'Restore material' : 'Archive material'}</Button>
    <LearnerAccess source={source} />
    {source.has_content ? <details className="rounded-lg border border-border p-4"><summary className="cursor-pointer text-sm font-medium">Review learning activities</summary><div className="mt-4 grid gap-3">{preview.error ? <ErrorState message={preview.error.message} onRetry={() => void preview.refetch()} /> : !preview.data ? <Skeleton className="h-20" /> : preview.data.pages.flatMap(page => page.items).map(item => <ActivityPreview key={item.id} source={source.id} id={item.id} title={`${item.week_title} · ${item.title}`} />)}{preview.hasNextPage ? <Button variant="secondary" size="sm" loading={preview.isFetchingNextPage} onClick={() => void preview.fetchNextPage()}>Review more activities</Button> : null}</div></details> : null}
    <details className="rounded-lg border border-border p-4 text-xs text-muted"><summary className="cursor-pointer font-medium">Source reference</summary><p className="mt-3 break-all">{source.external_id}</p><p className="mt-2">Source title: {source.source_title}</p></details>
  </div>
}

function Detail({ id }: { id: string }) {
  const query = useLmsSource(id)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-80" />
  return <EditSource key={query.data.id} source={query.data} />
}

export function LmsSources() {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('active')
  const [delivery, setDelivery] = useState('')
  const term = useDebounced(search, 300)
  const query = useLmsSources({ q: term, state: status, delivery })
  const sync = useLmsSync()
  const [selected, setSelected] = useState<string | null>(null)
  const rows = query.data?.pages.flatMap(page => page.items) ?? []
  const state = query.data?.pages[0]
  const pull = (moduleId?: string) => sync.mutate({ module_ids: moduleId ? [moduleId] : [], full: false, background: true }, { onSuccess: result => toast.success(result.queued ? 'Catalogue refresh requested. The list will update when it finishes.' : `Updated the catalogue: ${result.inventory_items} LMS materials.`), onError: error => toast.error(error.message) })
  return <div className="grid gap-4">
    <div className="flex items-start gap-3 rounded-xl border border-primary/20 bg-primary-soft/40 p-4"><ShieldCheck className="mt-0.5 size-5 shrink-0 text-primary" /><div><h2 className="font-semibold">LMS course catalogue</h2><p className="mt-1 text-sm text-muted">Lessons, files and quizzes are read from the LMS when opened. Review the initial course links, choose your prices and publish what learners should see.</p></div></div>
    <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted">{state?.synchronising ? 'Refreshing the catalogue…' : state?.last_success_at ? `Last completed sync: ${new Date(state.last_success_at).toLocaleString('en-GB')}` : 'No completed synchronisation yet.'}</p><Button loading={sync.isPending || state?.synchronising} onClick={() => pull()}><RefreshCw /> Synchronise materials</Button></div>
    <div className="grid gap-3 sm:grid-cols-3"><Field label="Search LMS courses">{props => <Input {...props} value={search} onChange={event => setSearch(event.target.value)} placeholder="Course title, ID or edition" />}</Field><Field label="Visibility">{props => <NativeSelect {...props} value={status} onChange={event => setStatus(event.target.value)}><option value="active">Active source courses</option><option value="published">Published here</option><option value="archived">Archived or removed at source</option><option value="">All source records</option></NativeSelect>}</Field><Field label="Delivery">{props => <NativeSelect {...props} value={delivery} onChange={event => setDelivery(event.target.value)}><option value="">All delivery types</option><option value="recorded">Recorded</option><option value="live">Live</option><option value="mix">Mix</option><option value="review">Needs review</option></NativeSelect>}</Field></div>
    {state ? <p className="text-sm text-muted">{rows.length} of {state.total} matching courses</p> : null}
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isLoading ? <Skeleton className="h-60" /> : !rows.length ? <Card><EmptyState icon={<BookOpen />} title="No matching LMS courses" body="Change the filters or synchronise the LMS catalogue." /></Card> : <Card className="overflow-hidden"><Table><thead><Tr><Th>Course and programme</Th><Th>Learning content</Th><Th>Visibility</Th><Th><span className="sr-only">Actions</span></Th></Tr></thead><tbody>{rows.map(row => <Tr key={row.id}><Td><button type="button" className="max-w-80 text-left font-medium hover:text-primary" onClick={() => setSelected(row.id)}>{row.title || row.source_title}</button><p className="mt-1 max-w-80 break-words text-xs text-muted">{row.source_programme || (row.delivery_kind === 'review' ? 'Delivery needs review' : row.delivery_kind)}</p></Td><Td><p>{row.week_count} weeks · {row.component_count} activities</p><p className="mt-1 text-xs text-muted">{row.content_storage === 'source' ? 'Read from LMS' : 'Historical version'} · {row.delivery_kind}</p></Td><Td><Badge tone={row.is_public ? 'success' : 'warning'}>{!row.source_present ? 'Removed at source' : row.archived ? 'Archived' : row.is_public ? 'Published' : 'Hidden'}</Badge></Td><Td><Button size="sm" variant="ghost" onClick={() => setSelected(row.id)}>Review and edit</Button></Td></Tr>)}</tbody></Table>{query.hasNextPage ? <Button variant="secondary" className="m-4" onClick={() => void query.fetchNextPage()} loading={query.isFetchingNextPage}>Load more courses</Button> : null}</Card>}
    <Dialog open={!!selected} onOpenChange={open => { if (!open) setSelected(null) }}><DialogContent title="Review LMS material" description="Confirm this material before enabling learning.">{selected ? <Detail id={selected} /> : null}</DialogContent></Dialog>
  </div>
}
