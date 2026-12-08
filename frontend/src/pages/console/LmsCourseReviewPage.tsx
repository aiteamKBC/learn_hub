import { LearningDetails } from '@/components/learning/LearningTools'
import { PreparationChecklist, ReviewTeam } from './LmsCoursePreparation'
import { CourseInstalments } from './CourseInstalments'
import { ArrowLeft, BookOpen, ChevronDown, Eye, EyeOff, ListTree, PanelLeftClose, Save, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Progress } from '@/components/ui/progress'
import { SectionCards } from '@/components/learning/SectionCards'
import { ActivityHeading, ActivityIcon, ActivityNavigation, activityType, sectionTitle } from '@/components/learning/CourseWorkspace'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { type ReviewData, type ReviewWorkspace, useCoursePricingOptions, useDiscardLmsReview, useLmsReview, usePublishLmsReview, useSaveLmsReview, useReviewReadiness, useLmsReviewWeek, useLmsReviewPrices } from '@/features/console/lms-review'
import { useLmsArchive, useLmsPublication } from '@/features/console/lms-sources'
import { ConfirmDialog } from '@/features/console/ui'
import { cn } from '@/lib/cn'
import { duration, money } from '@/lib/format'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import { useUnsavedChanges } from '@/pages/studio/builder/unsaved'
import { LmsComponentPreview } from './LmsComponentPreview'
import { LmsStructureEditor } from './LmsStructureEditor'
import { LmsMaterialsEditor } from './LmsMaterialsEditor'
import { LmsContentEditor, WeekSyncPolicy } from './LmsContentEditor'
import { ReviewDisplay, ReviewPricing } from './LmsReviewSettings'
import { LearnerAccess } from './LmsSources'
import { ISSUE_LABELS } from '@/features/console/lms-labels'
import { LmsCoachingPlanner } from './LmsWork'
import './LmsCourseLayout.css'

const SECTIONS = { content: 'Course content', display: 'Course setup', team: 'Teaching team', pricing: 'Pricing', instalments: 'Stage instalments', learners: 'Delivery & learners', publish: 'Review & publish' } as const
type Section = keyof typeof SECTIONS

function DraftStagePayments({ workspace, data, change }: { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void }) {
  const currency = data.cash_price === 'manual' ? data.pricing?.currency ?? 'GBP' : 'GBP'
  const options = useCoursePricingOptions(workspace.source.id)
  const exponent = options.data?.currencies.find(item => item.code === currency)?.exponent ?? 2
  const total = data.cash_price === 'manual' ? (data.pricing?.amount_minor ?? 0) + (data.pricing?.coaching_extra_minor ?? 0) : data.cash_price_minor ?? 0
  const stages = data.bundles
  const assignmentCounts = new Map<string, number>()
  stages.flatMap(stage => stage.component_ids).forEach(id => assignmentCounts.set(id, (assignmentCounts.get(id) ?? 0) + 1))
  const visible = workspace.activities.filter(activity => !activity.hidden && !activity.removed)
  const visibleIds = new Set(visible.map(activity => activity.id))
  const complete = workspace.activities.length === workspace.activity_count && stages.length > 0 && stages.length <= 120 && visible.every(activity => assignmentCounts.get(activity.id) === 1) && [...assignmentCounts.keys()].every(id => visibleIds.has(id))
  const enabled = !!data.stage_payment_plan
  const parts = stages.map((stage, index) => {
    const base = stages.length ? Math.floor(total / stages.length) : 0
    const remainder = stages.length ? total % stages.length : 0
    return { ...stage, amount: base + (index === stages.length - 1 ? remainder : 0) }
  })
  return <Card className="grid gap-5 p-5 sm:p-7">
    <div><h2 className="text-xl font-semibold">Cash instalments by stage</h2><p className="mt-2 text-muted">Set this in the course draft. The course price is split evenly across its stages, and any remaining pence go on the final payment.</p></div>
    <label className="flex items-center gap-3"><input type="checkbox" checked={enabled} onChange={event => change({ ...data, stage_payment_plan: event.target.checked ? (data.stage_payment_plan ?? { enabled: true, schedule_start: '', early_release: 'immediate' }) : null })} />Prepare this course for cash instalments after publication</label>
    {!enabled ? <p className="text-sm text-muted">Turn this on to preview the course price split across its stages.</p> : !total ? <p role="alert" className="rounded-xl bg-surface-2 p-4">Set a paid course price in Pricing before preparing cash instalments.</p> : <><div className="rounded-xl bg-surface-2 p-4"><p className="text-sm text-muted">Course price</p><p className="mt-1 text-2xl font-semibold">{money(total, currency, exponent)}</p><p className="mt-1 text-sm text-muted">{stages.length} stages · {stages.length ? money(Math.floor(total / stages.length), currency, exponent) : '—'} per stage</p></div>
    {stages.length > total && total > 0 ? <p role="alert" className="rounded-xl border border-warning p-4">This price is too small for {stages.length} stages. Increase the total or reduce the number of stages.</p> : !complete ? <p role="alert" className="rounded-xl border border-border p-4">Assign every visible activity to exactly one stage in Pricing (up to 120 stages). Then come back here to prepare the payment schedule.</p> : <><Field label="First payment date">{props => <Input {...props} required type="date" value={data.stage_payment_plan?.schedule_start ?? ''} onChange={event => change({ ...data, stage_payment_plan: { enabled: true, schedule_start: event.target.value, early_release: data.stage_payment_plan?.early_release ?? 'immediate' } })} />}</Field><Field label="Stage access timing">{props => <NativeSelect {...props} value={data.stage_payment_plan?.early_release ?? 'immediate'} onChange={event => change({ ...data, stage_payment_plan: { enabled: true, schedule_start: data.stage_payment_plan?.schedule_start ?? '', early_release: event.target.value as 'immediate' | 'scheduled' } })}><option value="immediate">Unlock each stage after its payment is recorded</option><option value="scheduled">Unlock each stage on its scheduled date</option></NativeSelect>}</Field><div className="grid gap-3">{parts.map((stage, index) => <div key={`${stage.offer_id ?? index}`} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border p-4"><div><p className="text-sm text-muted">Payment {index + 1} · stage unlock</p><h3 className="font-semibold">{stage.title}</h3><p className="mt-1 text-sm text-muted">{stage.component_ids.length} activities · scheduled {index === 0 ? 'on the first payment date' : `${index} month${index === 1 ? '' : 's'} later`}</p></div><p className="text-lg font-semibold">{money(stage.amount, currency, exponent)}</p></div>)}</div><p className="text-sm text-muted">Save the course draft once. The plan is prepared when the course is published. Automatic card collection is not connected yet; an admin must review the published plan before enabling it.</p></>}</>}
  </Card>
}

function CourseWorkspace({ workspace, source }: { workspace: ReviewWorkspace; source: string }) {
  const [params, setParams] = useSearchParams()
  const section = ((params.get('section') ?? '') in SECTIONS ? params.get('section') : 'content') as Section
  const workspaceElement = useRef<HTMLDivElement>(null)
  const [draft, setDraft] = useState<ReviewData | null>(null)
  const [draftBase, setDraftBase] = useState<{ version: number; signature: string; fingerprint: string } | null>(null)
  const [pricesComplete, setPricesComplete] = useState(false)
  const [search, setSearch] = useState('')
  const [kind, setKind] = useState('')
  const [preview, setPreview] = useState(false)
  const [editing, setEditing] = useState(false)
  const [instalmentDirty, setInstalmentDirty] = useState(false)
  const [outlineOpen, setOutlineOpen] = useState(true)
  const [drawer, setDrawer] = useState(false)
  const [activityTab, setActivityTab] = useState('preview')
  const [confirm, setConfirm] = useState<'discard' | 'archive' | 'publish-unresolved' | null>(null)
  const [publishWarnings, setPublishWarnings] = useState<string[]>([])
  const save = useSaveLmsReview(source)
  const publish = usePublishLmsReview(source)
  const discard = useDiscardLmsReview(source)
  const visibility = useLmsPublication(source)
  const archive = useLmsArchive(source)
  const checks = useReviewReadiness(source, workspace.version)
  const failedChecks = publish.error instanceof ApiError && publish.error.details && typeof publish.error.details === 'object' && 'issues' in publish.error.details && Array.isArray(publish.error.details.issues) ? publish.error.details.issues.filter((item): item is string => typeof item === 'string') : null
  const issues = failedChecks ?? checks.data?.issues ?? []
  useEffect(() => { publish.reset() }, [workspace.version, publish.reset])
  const pricing = useLmsReviewPrices(source, section === 'pricing' || section === 'instalments')
  const weekId = params.get('week') ?? ''
  const week = useLmsReviewWeek(source, weekId)
  useEffect(() => { setSearch(''); setKind('') }, [weekId])
  const activities = week.data?.pages.flatMap(page => page.activities) ?? []
  const baseData = pricing.data?.version === workspace.version ? pricing.data.data : workspace.data
  const mergedPrices = new Map(baseData.components.map(item => [item.component_id, item]))
  for (const item of draft?.components ?? []) mergedPrices.set(item.component_id, item)
  const data = draft ? { ...draft, components: [...mergedPrices.values()], bundles: pricesComplete ? draft.bundles : baseData.bundles } : baseData
  const dirty = draft !== null && JSON.stringify(data) !== JSON.stringify(baseData)
  const concurrentDraft = draftBase !== null && (draftBase.version !== workspace.version || draftBase.fingerprint !== workspace.source_fingerprint || draftBase.signature !== workspace.base_signature)
  useUnsavedChanges(dirty || editing || instalmentDirty)
  const set = (key: string, value: string) => { if (key === 'section' && section === 'pricing' && value !== section && !validateFields()) return; if (key === 'section' && section === 'instalments' && value !== section && instalmentDirty && !window.confirm('Leave without saving the instalment plan edits?')) return; setParams(previous => { const next = new URLSearchParams(previous); next.set(key, value); return next }, { replace: true, preventScrollReset: true }) }
  const back = params.get('back')
  const backPath = back?.startsWith('/console/courses?') ? back : '/console/courses?tab=lms-content'
  const selectedId = params.get('activity') ?? ''
  const selected = activities.find(item => item.id === selectedId)
  const visibleActivities = activities.filter(item => (!preview || (!item.hidden && !item.removed)) && (!kind || item.kind === kind) && item.title.toLocaleLowerCase().includes(search.toLocaleLowerCase()))
  const busy = save.isPending || publish.isPending || discard.isPending
  const changed = workspace.stale || concurrentDraft
  const instalmentCourseId = workspace.current.presentation.course_id
  const change = (next: ReviewData) => { if (!draftBase) setDraftBase({ version: workspace.version, signature: workspace.base_signature, fingerprint: workspace.source_fingerprint }); setDraft(next) }
  const error = (failure: Error) => toast.error(failure.message)
  function validateFields() {
    const invalid = workspaceElement.current?.querySelector<HTMLElement>('input:invalid, textarea:invalid, [aria-invalid="true"]')
    if (invalid) {
      invalid.scrollIntoView({ block: 'center', behavior: 'smooth' })
      invalid.focus()
      if (invalid instanceof HTMLInputElement) invalid.reportValidity()
      toast.message('Review the highlighted field before saving. Complete dates with a time and check price limits.')
      return false
    }
    return true
  }
  const persist = () => {
    if (!validateFields()) return
    save.mutate({ expected_version: draftBase?.version ?? workspace.version, base_signature: draftBase?.signature ?? workspace.base_signature, source_fingerprint: draftBase?.fingerprint ?? workspace.source_fingerprint, partial_prices: !pricesComplete, data }, { onSuccess: () => { setDraft(null); setDraftBase(null); setPricesComplete(false); toast.success('Draft saved. Public course unchanged.') }, onError: error })
  }
  const publishSaved = (allowUnresolvedWarnings = false) => publish.mutate({ expected_version: workspace.version, reason: 'Reviewed course content, prices and placement.', allow_unresolved_warnings: allowUnresolvedWarnings }, { onSuccess: () => { setConfirm(null); setDraft(null); setDraftBase(null); setPricesComplete(false); toast.success('Course published') }, onError: error })
  const requestPublish = async () => {
    const result = await checks.refetch()
    if (result.error) { toast.error(result.error.message); return }
    const currentIssues = result.data?.issues ?? []
    if (currentIssues.length) { setPublishWarnings(currentIssues); setConfirm('publish-unresolved'); return }
    publishSaved()
  }
  const selectedPrice = data.components.find(item => item.component_id === selectedId) ?? week.data?.pages.flatMap(page => page.prices).find(item => item.component_id === selectedId)
  const changePrice = (patch: { token_price?: number | null; estimated_minutes?: number | null }) => { if (selectedPrice) change({ ...data, components: [...data.components.filter(item => item.component_id !== selectedId), { ...selectedPrice, ...patch }] }) }
  const activeIndex = visibleActivities.findIndex(item => item.id === selectedId)
  const previousActivity = visibleActivities[activeIndex - 1]
  const nextActivity = visibleActivities[activeIndex + 1]
  const currentWeek = workspace.weeks.find(item => item.id === weekId)
  const goWeek = (id: string) => editing ? toast.error('Save or cancel your activity edits first') : setParams(previous => { const next = new URLSearchParams(previous); if (weekId === id) next.delete('week'); else next.set('week', id); next.delete('activity'); return next }, { replace: true, preventScrollReset: true })
  const togglePreview = () => { if (!preview) setParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'content'); return next }, { replace: true, preventScrollReset: true }); setPreview(!preview) }
  const allSections = () => setParams(previous => { const next = new URLSearchParams(previous); next.delete('week'); next.delete('activity'); return next }, { replace: true, preventScrollReset: true })
  const openSection = (id: string) => { if (id !== weekId) goWeek(id) }
  const pickActivity = (id: string) => { if (editing) toast.error('Save or cancel your activity edits first'); else { set('activity', id); setDrawer(false) } }
  const materialChecks = (<details className="rounded-xl border border-border bg-surface p-4" open={issues.length > 0 || undefined}><summary className="cursor-pointer font-medium">Publication checks{issues.length ? ` ? ${issues.length} to review` : checks.data?.ready ? ' ? Passed' : ''}</summary><div className="mt-4 grid gap-3"><Button className="justify-self-start" variant="secondary" disabled={dirty || editing || busy} loading={checks.isFetching} onClick={() => void checks.refetch()}>Check course readiness</Button>{checks.error ? <ErrorState message={checks.error.message} onRetry={() => void checks.refetch()} /> : null}{issues.map((issue, index) => { const [code, ...identity] = issue.split(':'); const id = identity.join(':'); const activity = activities.find(item => item.id === id); return <div key={`${issue}-${index}`} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-2 p-4"><div><p>{code === 'token_pricing_review' ? identity.join(':') : ISSUE_LABELS[code!] ?? 'This activity needs review before publication.'}</p>{activity ? <p className="mt-1 text-sm text-muted">{activity.title}</p> : null}</div>{activity ? <Button variant="ghost" onClick={() => { if (!editing) { setParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'content'); next.set('activity', id); return next }, { replace: true, preventScrollReset: true }) } }}>Open activity</Button> : code === 'token_pricing_review' ? <Button variant="ghost" onClick={() => set('section', 'pricing')}>Review token pricing</Button> : ['home_coach_required', 'course_coach_required'].includes(code!) ? <Button variant="ghost" onClick={() => set('section', 'team')}>Choose a coach</Button> : code === 'coaching_availability_required' ? <Button variant="ghost" onClick={() => set('section', 'learners')}>Coaching availability</Button> : null}</div> })}</div></details>)
  const outline = <div className="course-outline">
    <div className="course-outline-header"><div><h2><BookOpen />Course contents</h2><p>{workspace.weeks.length} Sections · {workspace.activity_count} activities to review</p></div><Button variant="ghost" size="icon-sm" className="hidden min-[1100px]:inline-flex" aria-label="Hide course contents" onClick={() => setOutlineOpen(false)}><PanelLeftClose /></Button></div>
    <div className="course-outline-filters"><Input icon={<Search />} aria-label="Find an activity" placeholder="Search activities…" value={search} onChange={event => setSearch(event.target.value)} /><LearningDetails title="Filter by activity type"><NativeSelect aria-label="Activity type" value={kind} onChange={event => setKind(event.target.value)}><option value="">All activity types</option>{Object.keys(workspace.counts).map(type => <option key={type} value={type}>{activityType(type).label}</option>)}</NativeSelect></LearningDetails></div>
    <div className="course-outline-scroll" data-lenis-prevent>{workspace.weeks.map((item, number) => <section key={item.id} className="course-outline-section">
      <button type="button" aria-expanded={weekId === item.id} className="course-section-trigger" onClick={() => goWeek(item.id)}><span className="course-section-number">{number + 1}</span><span className="course-section-text"><strong>{sectionTitle(item.title)}</strong><small>{item.component_count} activities{item.origin === 'local' ? ' · Created here' : ''}</small></span><ChevronDown /></button>
      {weekId === item.id ? <div className="course-outline-activities">{week.error ? <ErrorState message={week.error.message} onRetry={() => void week.refetch()} /> : week.isPending ? <Skeleton className="h-32" /> : <nav aria-label={sectionTitle(item.title)}>{visibleActivities.map(activity => <button type="button" key={activity.id} aria-current={selectedId === activity.id ? 'page' : undefined} className="course-outline-activity" onClick={() => pickActivity(activity.id)}><ActivityIcon kind={activity.kind} /><span><strong>{activity.title}</strong><small>{activityType(activity.kind).label}{activity.duration_seconds ? ` · ${duration(activity.duration_seconds)}` : ''}</small>{activity.hidden || activity.removed ? <small className="course-outline-status"><EyeOff />{activity.removed ? 'Removed here' : 'Hidden here'}</small> : null}</span></button>)}</nav>}{!week.isPending && !week.error && !visibleActivities.length ? <p className="p-3 text-sm text-muted">No activities match your search in this section.</p> : null}{week.hasNextPage ? <Button variant="ghost" loading={week.isFetchingNextPage} onClick={() => void week.fetchNextPage()}>More activities</Button> : null}{!preview && item.origin !== 'local' ? <LearningDetails title="Section sync settings"><WeekSyncPolicy source={source} workspace={workspace} week={item.id} disabled={dirty || editing || busy} /></LearningDetails> : null}</div> : null}
    </section>)}</div>
  </div>
  const firstVisible = visibleActivities[0]
  const previewOutline = <div className="course-outline" aria-label="Section contents">
    <div className="course-outline-header"><div className="min-w-0"><button type="button" onClick={allSections} className="mb-2 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-primary"><ArrowLeft className="size-4" />All sections</button><h2><BookOpen />{currentWeek ? `Section ${workspace.weeks.findIndex(item => item.id === weekId) + 1}` : 'Section'}</h2><p>{currentWeek ? `0 of ${currentWeek.component_count} activities completed` : ''}</p><Progress value={0} label="Section progress" className="mt-2 h-1.5" /></div></div>
    <div className="course-outline-scroll" data-lenis-prevent>{week.error ? <ErrorState message={week.error.message} onRetry={() => void week.refetch()} /> : week.isPending ? <Skeleton className="m-3 h-32" /> : <nav aria-label={currentWeek ? sectionTitle(currentWeek.title) : 'Section activities'} className="course-outline-activities">{visibleActivities.map(activity => <button type="button" key={activity.id} aria-current={selectedId === activity.id ? 'page' : undefined} className="course-outline-activity" onClick={() => pickActivity(activity.id)}><ActivityIcon kind={activity.kind} /><span><strong>{activity.title}</strong><small>{activityType(activity.kind).label}{activity.duration_seconds ? ` · ${duration(activity.duration_seconds)}` : ''}</small></span></button>)}{week.hasNextPage ? <Button variant="ghost" loading={week.isFetchingNextPage} onClick={() => void week.fetchNextPage()}>More activities</Button> : null}</nav>}</div>
  </div>
  const learnerPreview = <div className="grid gap-4 animate-reveal">
    <p className="flex items-start gap-2 rounded-xl bg-surface-2 p-4 text-sm text-muted"><Eye className="mt-0.5 size-4 shrink-0" />Learner preview: this is what learners see. Answers and progress are not saved, and hidden activities are left out.</p>
    {!currentWeek ? <>
      <div><h2 className="text-xl font-semibold tracking-tight">{data.presentation.title || workspace.source.source_title}</h2><p className="text-sm text-muted">{workspace.weeks.length} sections · {workspace.activity_count} activities · Choose a section to start learning.</p></div>
      {workspace.weeks.length ? <SectionCards weeks={workspace.weeks} open={openSection} /> : <div className="course-content-card"><EmptyState icon={<BookOpen />} title="No sections yet" body="This course has no sections to show yet." /></div>}
    </> : <div className="course-columns">
      <aside aria-label="Section contents">{previewOutline}</aside>
      <div className="course-main">
        <Button variant="secondary" className="course-mobile-contents" onClick={() => setDrawer(true)}><ListTree />Section contents</Button>
        <div className="course-content-card lms-review-activity">{selectedId ? <>
          {selected ? <ActivityHeading title={selected.title} kind={selected.kind} duration={selected.duration_seconds ? duration(selected.duration_seconds) : undefined} context={`${sectionTitle(currentWeek.title)} · Activity ${activeIndex + 1} of ${visibleActivities.length}`} /> : null}
          <LmsComponentPreview hideHeader={!!selected} key={`learner-${selectedId}`} source={source} component={selectedId} activity={selected} learnerPreview />
          <ActivityNavigation previous={previousActivity?.title} next={nextActivity?.title ?? (week.hasNextPage ? 'More activities in this section' : undefined)} onPrevious={() => previousActivity && pickActivity(previousActivity.id)} onNext={() => nextActivity ? pickActivity(nextActivity.id) : void week.fetchNextPage()} />
        </> : <EmptyState icon={<BookOpen />} title="Ready to start this section" body={sectionTitle(currentWeek.title)} action={firstVisible ? <Button onClick={() => pickActivity(firstVisible.id)}>Start learning</Button> : null} />}</div>
      </div>
    </div>}
  </div>
  return <div ref={workspaceElement} className={cn("lms-review-workspace course-workspace grid gap-4 text-base leading-relaxed [&_input]:min-w-0 [&_input]:text-base [&_input[type=file]]:w-full [&_textarea]:text-base [&_[role=combobox]]:min-w-0 [&_[role=combobox]]:text-base [&_label]:text-base", !outlineOpen && section === 'content' && 'is-focused')}>
    <header className="lms-review-heading">
      <Button asChild variant="secondary"><Link to={backPath}><ArrowLeft />Back to courses</Link></Button>
      <div className="min-w-0 flex-1"><h1 className="text-xl font-bold leading-snug sm:text-2xl">{data.presentation.title || workspace.source.source_title}</h1><div className="lms-review-status"><span role="status" className={dirty ? 'text-warning' : undefined}>{dirty ? 'Unsaved changes' : workspace.saved_at ? 'Draft saved' : 'Review and save your draft'}</span><span className="inline-flex items-center gap-1.5">{workspace.is_public ? <Eye className="size-3.5" /> : <EyeOff className="size-3.5" />}{workspace.is_public ? 'Shown to learners' : 'Hidden from learners'}</span></div></div>
      <div className="lms-review-actions lms-review-desktop-actions"><Button variant="secondary" disabled={editing} onClick={togglePreview}><Eye />{preview ? 'Back to admin view' : 'Preview as learner'}</Button><Button disabled={busy || changed || editing || (!dirty && !!workspace.saved_at)} loading={save.isPending} onClick={persist}><Save />Save draft</Button></div>
      <LearningDetails title="Course actions" className="lms-review-mobile-actions"><div className="lms-review-actions"><Button variant="secondary" disabled={editing} onClick={togglePreview}><Eye />{preview ? 'Back to admin view' : 'Preview as learner'}</Button><Button disabled={busy || changed || editing || (!dirty && !!workspace.saved_at)} loading={save.isPending} onClick={persist}><Save />Save draft</Button></div></LearningDetails>
    </header>
    {workspace.source.archived ? <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-5"><p>This listing is archived here. Existing learners keep access.</p><Button variant="secondary" loading={archive.isPending} onClick={() => archive.mutate(false, { onSuccess: () => toast.success('Restored as a hidden listing'), onError: error })}>Restore local listing</Button></div> : null}
    {changed || workspace.source_changed || workspace.catalogue_changed ? <p role="alert" className="rounded-xl border border-warning/30 bg-warning-soft p-5">{workspace.stale || workspace.catalogue_changed ? 'The course settings or prices changed.' : 'The LMS activity list changed.'} Review the latest course, then save the draft before publishing.{workspace.stale ? ' Discard the old draft to start from the current published settings.' : ''}</p> : null}
    {concurrentDraft ? <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning-soft p-5"><p>Another admin saved this draft. Your unsaved edits have not replaced their changes.</p><Button variant="secondary" onClick={() => { if (window.confirm('Discard your unsaved edits and show the latest saved draft?')) { setDraft(null); setDraftBase(null) } }}>Use latest saved draft</Button></div> : null}
    {preview ? null : <><label className="lms-review-mobile-nav">Manage course<NativeSelect aria-label="Manage course" value={section} onChange={event => editing ? toast.error('Save or cancel the activity editor first') : set('section', event.target.value)}>{Object.entries(SECTIONS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</NativeSelect></label><nav aria-label="Course management" className="lms-review-management flex flex-wrap gap-1 border-b border-border">{Object.entries(SECTIONS).map(([key, label]) => <button type="button" key={key} aria-current={section === key ? 'page' : undefined} onClick={() => editing ? toast.error('Save or cancel the activity editor first') : set('section', key)} className={cn('min-h-12 border-b-2 px-4 py-3 font-medium', section === key ? 'border-primary text-primary' : 'border-transparent text-muted hover:text-text')}>{label}</button>)}</nav></>}
    {preview ? learnerPreview : section === 'content' ? <>
      <div className={cn('course-columns', !outlineOpen && 'is-outline-hidden')}>
        {outlineOpen ? <aside aria-label="Course contents">{outline}</aside> : null}
        <div className="course-main"><div className="course-view-tools"><Button variant="ghost" className="hidden min-[1100px]:inline-flex" aria-pressed={!outlineOpen} onClick={() => setOutlineOpen(value => !value)}>{outlineOpen ? 'Focus on activity' : 'Show course contents'}</Button></div>
          <Button variant="secondary" className="course-mobile-contents" onClick={() => { if (window.matchMedia('(min-width: 1100px)').matches) setOutlineOpen(true); else setDrawer(true) }}><ListTree />Course contents</Button>
          <div className="course-content-card lms-review-activity">{selectedId ? <>
            {selected ? <ActivityHeading title={selected.title} kind={selected.kind} duration={selected.duration_seconds ? duration(selected.duration_seconds) : undefined} context={currentWeek ? `${sectionTitle(currentWeek.title)} · Activity ${activities.findIndex(item => item.id === selectedId) + 1} of ${currentWeek.component_count}` : undefined}><span>{selected.origin === 'local' ? 'Created here' : ''}</span></ActivityHeading> : null}
            {!preview ? <Tabs value={activityTab} onValueChange={value => editing ? toast.error('Save or cancel the activity editor first') : setActivityTab(value)}>
              <label className="lms-activity-mobile-nav">Activity view<NativeSelect aria-label="Activity view" value={activityTab} onChange={event => editing ? toast.error('Save or cancel the activity editor first') : setActivityTab(event.target.value)}>{[['preview', 'Preview'], ['settings', 'Content settings'], ['resources', 'Resources'], ['edit', 'Edit content']].map(([value, label]) => <option key={value} value={value} disabled={value === 'edit' && (dirty || busy || week.isFetching)}>{label}</option>)}</NativeSelect></label>
              <TabsList indicator={false} aria-label="Activity views" className="lms-review-activity-tabs">{[['preview', 'Preview'], ['settings', 'Content settings'], ['resources', 'Resources'], ['edit', 'Edit content']].map(([value, label]) => <TabsTrigger key={value} value={value!} disabled={value === 'edit' && (dirty || busy || week.isFetching)}>{label}</TabsTrigger>)}</TabsList>
              <TabsContent value={activityTab}>
                {activityTab === 'settings' ? <div className="grid gap-6"><div className="lms-review-price-fields"><label className="grid gap-2 font-medium">Activity token price<span className="text-sm font-normal text-muted">Leave blank for course or stage access only.</span><Input aria-label="Selected activity token price" disabled={editing || !selectedPrice || selected?.hidden || selected?.removed} type="number" min={1} placeholder="Included with course only" value={selectedPrice?.token_price ?? ''} onChange={event => changePrice({ token_price: event.target.value === '' ? null : Number(event.target.value) })} /></label><label className="grid gap-2 font-medium">Estimated duration (minutes)<Input disabled={editing || !selectedPrice} type="number" min={1} value={selectedPrice?.estimated_minutes ?? ''} onChange={event => changePrice({ estimated_minutes: event.target.value === '' ? null : Number(event.target.value) })} /></label></div><LmsContentEditor key={`settings-${selectedId}`} source={source} workspace={{ ...workspace, activities }} component={selectedId} disabled={dirty || busy || week.isFetching} onEditing={setEditing} /></div>
                  : activityTab === 'resources' ? <LmsMaterialsEditor key={selectedId} source={source} component={selectedId} version={workspace.version} disabled={dirty || editing || busy} />
                    : activityTab === 'edit' ? <LmsContentEditor initiallyOpen key={`editor-${selectedId}`} source={source} workspace={{ ...workspace, activities }} component={selectedId} disabled={dirty || busy || week.isFetching} onEditing={setEditing} />
                      : <><p className="mb-5 flex items-start gap-2 text-sm text-muted"><Eye className="mt-0.5 size-4 shrink-0" />Preview · Learner progress is not recorded here.</p><LmsComponentPreview hideHeader={!!selected} key={`preview-${selectedId}`} source={source} component={selectedId} activity={selected} /></>}
              </TabsContent>
            </Tabs> : <><p className="rounded-xl bg-surface-2 p-4 text-sm text-muted">Learner preview. Answers and viewing progress are not saved.</p><LmsComponentPreview hideHeader={!!selected} key={`learner-${selectedId}`} source={source} component={selectedId} activity={selected} learnerPreview /></>}
            <ActivityNavigation previous={previousActivity?.title} next={nextActivity?.title ?? (week.hasNextPage ? 'More activities in this section' : undefined)} disabled={editing} onPrevious={() => previousActivity && pickActivity(previousActivity.id)} onNext={() => nextActivity ? pickActivity(nextActivity.id) : void week.fetchNextPage()} />
          </> : <EmptyState icon={<BookOpen />} title={weekId ? 'Choose an activity' : 'Choose a section'} body="Open a section in Course contents, then choose an activity to review." />}</div>
        </div>
      </div>
          {!preview ? <LearningDetails title="Organise sections and activities"><LmsStructureEditor source={source} workspace={workspace} week={weekId} activity={selectedId} activities={activities} complete={!week.hasNextPage && !week.isFetching} disabled={dirty || editing || busy} /></LearningDetails> : null}
      <Dialog open={drawer} onOpenChange={setDrawer}><DialogContent title="Course contents" side="left" className="course-outline-drawer w-[min(360px,92vw)]">{preview ? previewOutline : outline}</DialogContent></Dialog>
    </> : section === 'pricing' ? pricing.error ? <ErrorState message={pricing.error.message} onRetry={() => void pricing.refetch()} /> : pricing.data?.version !== workspace.version ? <Skeleton className="h-80" /> : <ReviewPricing workspace={pricing.data} data={data} onEditing={setEditing} onInstalments={() => set('section', 'instalments')} change={next => { setPricesComplete(true); change(next) }} /> : section === 'instalments' ? <div className="grid gap-5">{pricing.data?.version === workspace.version ? <DraftStagePayments workspace={workspace} data={data} change={change} /> : <Skeleton className="h-80" />}{workspace.is_public && !workspace.source.archived && instalmentCourseId && data.presentation.course_id === instalmentCourseId ? pricing.data?.version !== workspace.version ? <Skeleton className="h-80" /> : <Card className="grid gap-4 p-5 sm:p-7"><div><h2 className="text-xl font-semibold">Published instalment plan</h2><p className="mt-1 text-sm text-muted">Review or edit the plan that learners can currently use. Draft changes above apply only after publication.</p></div><CourseInstalments key={instalmentCourseId} courseId={instalmentCourseId} courseStages={pricing.data.current.bundles} onDirty={setInstalmentDirty} /></Card> : null}</div> : section === 'team' ? <ReviewTeam workspace={workspace} data={data} change={change} /> : section === 'publish' ? <><PreparationChecklist workspace={workspace} data={data} contentReady={checks.data?.ready} contentIssues={issues} go={value => set('section', value)} />{materialChecks}<div className="course-publish-action"><p>Save your draft, review the checks, then publish when you are ready.</p><Button disabled={workspace.source.archived || dirty || editing || changed || workspace.source_changed || workspace.catalogue_changed || busy || !workspace.saved_at} loading={publish.isPending || checks.isFetching} onClick={() => void requestPublish()}>{workspace.is_public ? 'Publish changes' : 'Publish course'}</Button>{workspace.is_public ? <Button variant="ghost" loading={visibility.isPending} onClick={() => visibility.mutate({ visible: false }, { onSuccess: () => toast.success('Course hidden'), onError: error })}>Hide course</Button> : null}</div></> : section === 'display' ? <ReviewDisplay workspace={workspace} data={data} change={change} /> : <Card className="grid gap-6 p-5 sm:p-7"><h2 className="text-xl font-semibold">Learners and delivery</h2><div className="grid gap-4 sm:grid-cols-2"><div className="rounded-xl bg-surface-2 p-5"><p className="text-muted">LMS learners</p><p className="mt-2 text-3xl font-semibold">{workspace.source.source_learners ?? 'Unavailable'}</p></div><div className="rounded-xl bg-surface-2 p-5"><p className="text-muted">Our platform learners</p><p className="mt-2 text-3xl font-semibold">{workspace.source.platform_learners}</p></div></div><LearnerAccess source={workspace.source} /><LmsCoachingPlanner source={source} /></Card>}
    <LearningDetails title="Draft and listing options"><div className="flex flex-wrap items-center gap-3"><p className="max-w-2xl text-sm text-muted">Draft changes stay private until publication. LMS content is read from its source; your pricing and display settings are saved here.</p><Button variant="ghost" disabled={editing || busy || (!workspace.saved_at && !dirty)} onClick={() => setConfirm('discard')}>Discard draft changes</Button>{!workspace.source.archived ? <Button variant="ghost" disabled={busy || dirty || editing} onClick={() => setConfirm('archive')}>Archive local listing</Button> : null}</div></LearningDetails>
    <ConfirmDialog open={confirm === 'archive'} onOpenChange={open => !open && setConfirm(null)} title="Archive this local listing?" body="Hide it from new learners and move it to Archived references. Existing learners keep access. The original LMS course is retained." confirmLabel="Archive local listing" loading={archive.isPending} onConfirm={() => archive.mutate(true, { onSuccess: () => { setConfirm(null); toast.success('Local listing archived') }, onError: error })} />
    <ConfirmDialog open={confirm === 'discard'} onOpenChange={open => !open && setConfirm(null)} title="Discard your draft changes?" body="Return the review workspace to the current published settings. Existing learner access is preserved." confirmLabel="Discard draft" loading={discard.isPending} onConfirm={() => discard.mutate(draftBase?.version ?? workspace.version, { onSuccess: () => { setDraft(null); setDraftBase(null); setPricesComplete(false); setConfirm(null); toast.success('Draft discarded') }, onError: error })} />
    <ConfirmDialog open={confirm === 'publish-unresolved'} onOpenChange={open => !open && setConfirm(null)} title="Publish with unresolved review items?" body={<div className="grid gap-2"><p>These warnings will remain unresolved. Choose No to go back and fix them, or Yes to publish anyway.</p><ul className="list-disc pl-5">{publishWarnings.map((issue, index) => { const code = issue.split(':', 1)[0]!; return <li key={`${issue}-${index}`}>{code === 'token_pricing_review' ? 'Token prices need review' : ISSUE_LABELS[code] ?? code.replaceAll('_', ' ')}</li> })}</ul></div>} cancelLabel="No, go back" confirmLabel="Yes, publish anyway" tone="primary" loading={publish.isPending} onConfirm={() => publishSaved(true)} />
  </div>
}

export function LmsCourseReviewPage() {
  const { sourceId = '' } = useParams()
  const query = useLmsReview(sourceId)
  if (query.error) return <div className="grid gap-5"><Button asChild variant="ghost"><Link to="/console/courses?tab=lms-content"><ArrowLeft /> Back to courses</Link></Button><ErrorState message={query.error.message} onRetry={() => void query.refetch()} /></div>
  if (!query.data) return <div className="grid gap-5"><Skeleton className="h-28" /><Skeleton className="h-[65vh]" /></div>
  return <CourseWorkspace key={sourceId} workspace={query.data} source={sourceId} />
}
