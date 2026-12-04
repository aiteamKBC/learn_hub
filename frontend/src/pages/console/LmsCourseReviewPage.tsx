import { ArrowLeft, BookOpen, Eye, EyeOff, Save } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { ApiError } from '@/api/client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input, NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type ReviewData, type ReviewWorkspace, useDiscardLmsReview, useLmsReview, usePublishLmsReview, useSaveLmsReview, useReviewReadiness, useLmsReviewWeek, useLmsReviewPrices } from '@/features/console/lms-review'
import { useLmsArchive, useLmsPublication } from '@/features/console/lms-sources'
import { ConfirmDialog } from '@/features/console/ui'
import { cn } from '@/lib/cn'
import { duration } from '@/lib/format'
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

const SECTIONS = { content: 'Course content', pricing: 'Pricing', display: 'Display', learners: 'Learners' } as const
type Section = keyof typeof SECTIONS

function CourseWorkspace({ workspace, source }: { workspace: ReviewWorkspace; source: string }) {
  const [params, setParams] = useSearchParams()
  const section = ((params.get('section') ?? '') in SECTIONS ? params.get('section') : 'content') as Section
  const [draft, setDraft] = useState<ReviewData | null>(null)
  const [draftBase, setDraftBase] = useState<{ version: number; signature: string; fingerprint: string } | null>(null)
  const [pricesComplete, setPricesComplete] = useState(false)
  const [search, setSearch] = useState('')
  const [kind, setKind] = useState('')
  const [preview, setPreview] = useState(false)
  const [editing, setEditing] = useState(false)
  const [confirm, setConfirm] = useState<'discard' | 'archive' | null>(null)
  const save = useSaveLmsReview(source)
  const publish = usePublishLmsReview(source)
  const discard = useDiscardLmsReview(source)
  const visibility = useLmsPublication(source)
  const archive = useLmsArchive(source)
  const checks = useReviewReadiness(source, workspace.version)
  const failedChecks = publish.error instanceof ApiError && publish.error.details && typeof publish.error.details === 'object' && 'issues' in publish.error.details && Array.isArray(publish.error.details.issues) ? publish.error.details.issues.filter((item): item is string => typeof item === 'string') : null
  const issues = failedChecks ?? checks.data?.issues ?? []
  useEffect(() => { publish.reset() }, [workspace.version, publish.reset])
  const pricing = useLmsReviewPrices(source, section === 'pricing')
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
  useUnsavedChanges(dirty || editing)
  const set = (key: string, value: string) => setParams(previous => { const next = new URLSearchParams(previous); next.set(key, value); return next }, { replace: true })
  const back = params.get('back')
  const backPath = back?.startsWith('/console/courses?') ? back : '/console/courses?tab=lms-content'
  const selectedId = params.get('activity') ?? ''
  const selected = activities.find(item => item.id === selectedId)
  const visibleActivities = activities.filter(item => (!preview || (!item.hidden && !item.removed)) && (!kind || item.kind === kind) && item.title.toLocaleLowerCase().includes(search.toLocaleLowerCase()))
  const busy = save.isPending || publish.isPending || discard.isPending
  const changed = workspace.stale || concurrentDraft
  const change = (next: ReviewData) => { if (!draftBase) setDraftBase({ version: workspace.version, signature: workspace.base_signature, fingerprint: workspace.source_fingerprint }); setDraft(next) }
  const error = (failure: Error) => toast.error(failure.message)
  const persist = () => save.mutate({ expected_version: draftBase?.version ?? workspace.version, base_signature: draftBase?.signature ?? workspace.base_signature, source_fingerprint: draftBase?.fingerprint ?? workspace.source_fingerprint, partial_prices: !pricesComplete, data }, { onSuccess: () => { setDraft(null); setDraftBase(null); setPricesComplete(false); toast.success('Draft saved. Public course unchanged.') }, onError: error })
  const publishSaved = () => publish.mutate({ expected_version: workspace.version, reason: 'Reviewed course content, prices and placement.' }, { onSuccess: () => { setDraft(null); setDraftBase(null); setPricesComplete(false); toast.success('Course published') }, onError: error })
  const selectedPrice = data.components.find(item => item.component_id === selectedId) ?? week.data?.pages.flatMap(page => page.prices).find(item => item.component_id === selectedId)
  const changePrice = (patch: { token_price?: number | null; estimated_minutes?: number | null }) => { if (selectedPrice) change({ ...data, components: [...data.components.filter(item => item.component_id !== selectedId), { ...selectedPrice, ...patch }] }) }
  return <div className="lms-review-workspace grid gap-4 text-base leading-relaxed [&_input]:min-w-0 [&_input]:text-base [&_textarea]:text-base [&_[role=combobox]]:min-w-0 [&_[role=combobox]]:text-base [&_label]:text-base">
    <div><Button asChild variant="ghost"><Link to={backPath}><ArrowLeft /> Back to courses</Link></Button></div>
    <PageHeader title={data.presentation.title || workspace.source.source_title} description={`${workspace.weeks.length} weeks / ${workspace.activity_count} activities`} actions={<><Button variant="secondary" disabled={busy || changed || editing} loading={save.isPending} onClick={persist}><Save /> Save draft</Button><Button disabled={workspace.source.archived || dirty || editing || changed || workspace.source_changed || workspace.catalogue_changed || busy || !workspace.saved_at} loading={publish.isPending} onClick={publishSaved}>{workspace.is_public ? 'Publish changes' : 'Publish course'}</Button></>} />
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-surface px-5 py-4"><Badge>LMS content</Badge><span className="flex items-center gap-2 font-medium">{workspace.is_public ? <Eye className="size-4 text-primary" /> : <EyeOff className="size-4" />}{workspace.is_public ? 'Shown to learners' : 'Hidden from learners'}</span><span role="status" className="text-sm text-muted">{dirty ? 'Unsaved changes' : workspace.saved_at ? 'Draft saved' : 'Review and save your draft'}</span>{workspace.is_public ? <Button className="ml-auto" variant="ghost" loading={visibility.isPending} onClick={() => visibility.mutate({ visible: false }, { onSuccess: () => toast.success('Course hidden'), onError: error })}>Hide course</Button> : null}</div>
    {workspace.source.archived ? <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-5"><p>This listing is archived here. Existing learners keep access.</p><Button variant="secondary" loading={archive.isPending} onClick={() => archive.mutate(false, { onSuccess: () => toast.success('Restored as a hidden listing'), onError: error })}>Restore local listing</Button></div> : null}
    {changed || workspace.source_changed || workspace.catalogue_changed ? <p role="alert" className="rounded-xl border border-warning/30 bg-warning-soft p-5">{workspace.stale || workspace.catalogue_changed ? 'The course settings or prices changed.' : 'The LMS activity list changed.'} Review the latest course, then save the draft before publishing.{workspace.stale ? ' Discard the old draft to start from the current published settings.' : ''}</p> : null}
    {concurrentDraft ? <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-warning/30 bg-warning-soft p-5"><p>Another admin saved this draft. Your unsaved edits have not replaced their changes.</p><Button variant="secondary" onClick={() => { if (window.confirm('Discard your unsaved edits and show the latest saved draft?')) { setDraft(null); setDraftBase(null) } }}>Use latest saved draft</Button></div> : null}
    <details className="rounded-xl border border-border bg-surface p-4" open={issues.length > 0 || undefined}><summary className="cursor-pointer font-medium">Learning material checks{issues.length ? ` ? ${issues.length} to review` : checks.data?.ready ? ' ? Passed' : ''}</summary><div className="mt-4 grid gap-3"><Button className="justify-self-start" variant="secondary" disabled={dirty || editing || busy} loading={checks.isFetching} onClick={() => void checks.refetch()}>Check learning material</Button>{checks.error ? <ErrorState message={checks.error.message} onRetry={() => void checks.refetch()} /> : null}{issues.map((issue, index) => { const [code, ...identity] = issue.split(':'); const id = identity.join(':'); const activity = activities.find(item => item.id === id); return <div key={`${issue}-${index}`} className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-surface-2 p-4"><div><p>{ISSUE_LABELS[code!] ?? 'This activity needs review before publication.'}</p>{activity ? <p className="mt-1 text-sm text-muted">{activity.title}</p> : null}</div>{activity ? <Button variant="ghost" onClick={() => { if (!editing) { setParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'content'); next.set('activity', id); return next }, { replace: true }) } }}>Open activity</Button> : code === 'coaching_availability_required' ? <Button variant="ghost" onClick={() => set('section', 'learners')}>Coaching availability</Button> : null}</div> })}</div></details>
    <nav aria-label="Course management" className="flex flex-wrap gap-1 border-b border-border">{Object.entries(SECTIONS).map(([key, label]) => <button type="button" key={key} aria-current={section === key ? 'page' : undefined} onClick={() => editing ? toast.error('Save or cancel the activity editor first') : set('section', key)} className={cn('min-h-12 border-b-2 px-4 py-3 font-medium', section === key ? 'border-primary text-primary' : 'border-transparent text-muted hover:text-text')}>{label}</button>)}</nav>
    {section === 'content' ? <>
      {!preview ? <LmsStructureEditor source={source} workspace={workspace} week={weekId} activity={selectedId} activities={activities} complete={!week.hasNextPage && !week.isFetching} disabled={dirty || editing || busy} /> : null}
      <div className="flex flex-wrap items-center justify-between gap-3"><p className="text-muted">Choose a week, then open an activity.</p><Button variant={preview ? 'primary' : 'secondary'} disabled={editing} onClick={() => editing ? toast.error('Save or cancel the activity editor first') : setPreview(!preview)}><Eye />{preview ? 'Back to admin view' : 'Preview as learner'}</Button></div>
      <div className="lms-review-layout">
        <Card className="lms-review-weeks min-w-0 p-4">
          <h2 className="mb-3 text-lg font-semibold">Weeks</h2>
          <div className="lms-review-week-list space-y-2">{workspace.weeks.map(item => <div key={item.id} className="border-t border-border pt-2">
            <button type="button" className={cn('min-h-12 w-full rounded-xl p-3 text-left font-medium', weekId === item.id ? 'bg-primary-soft text-primary' : 'hover:bg-surface-2')} onClick={() => editing ? toast.error('Save or cancel your activity edits first') : setParams(previous => { const next = new URLSearchParams(previous); next.set('week', item.id); next.delete('activity'); return next }, { replace: true })}>{item.title}{item.origin === 'local' ? ' / LearnHub' : ''}<span className="mt-1 block text-sm font-normal text-muted">{item.component_count} activities</span></button>
            {weekId === item.id ? <div className="mt-3 grid gap-3">
              <Input aria-label="Find an activity" placeholder="Find in this week" value={search} onChange={event => setSearch(event.target.value)} />
              <NativeSelect aria-label="Activity type" value={kind} onChange={event => setKind(event.target.value)}><option value="">All activity types</option>{Object.keys(workspace.counts).map(type => <option key={type} value={type}>{type.replaceAll('_', ' ')}</option>)}</NativeSelect>
              {week.error ? <ErrorState message={week.error.message} onRetry={() => void week.refetch()} /> : week.isPending ? <Skeleton className="h-32" /> : <nav aria-label={item.title} className="grid gap-1">{visibleActivities.map(activity => <button type="button" key={activity.id} aria-current={selectedId === activity.id ? 'page' : undefined} className={cn('min-h-12 rounded-xl p-3 text-left', selectedId === activity.id ? 'bg-primary-soft text-primary' : 'hover:bg-surface-2', (activity.hidden || activity.removed) && 'text-muted')} onClick={() => editing ? toast.error('Save or cancel your activity edits first') : set('activity', activity.id)}><span className="block font-medium">{activity.title}{activity.origin === 'local' ? ' / LearnHub' : ''}</span><span className="mt-1 block text-sm capitalize text-muted">{activity.kind.replaceAll('_', ' ')}{activity.duration_seconds ? ` / ${duration(activity.duration_seconds)}` : ''}{activity.removed ? ' / Removed here' : activity.hidden ? ' / Hidden here' : ''}</span></button>)}</nav>}
              {week.hasNextPage ? <Button variant="ghost" loading={week.isFetchingNextPage} onClick={() => void week.fetchNextPage()}>More activities</Button> : null}
              {!preview && item.origin !== 'local' ? <WeekSyncPolicy source={source} workspace={workspace} week={item.id} disabled={dirty || editing || busy} /> : null}
            </div> : null}
          </div>)}</div>
        </Card>
        <Card className="min-w-0 p-5 sm:p-7">{selectedId ? <>
          {!preview ? <details className="mb-5 rounded-xl border border-border bg-surface-2/40 p-4"><summary className="cursor-pointer font-medium">Activity price and duration</summary><div className="mt-4 grid gap-4 sm:grid-cols-2"><label className="grid gap-2 font-medium">Activity token price<Input aria-label="Selected activity token price" disabled={editing || !selectedPrice || selected?.hidden || selected?.removed} type="number" min={1} placeholder="Included with course only" value={selectedPrice?.token_price ?? ''} onChange={event => changePrice({ token_price: event.target.value === '' ? null : Number(event.target.value) })} /></label><label className="grid gap-2 font-medium">Estimated duration (minutes)<Input disabled={editing || !selectedPrice} type="number" min={1} value={selectedPrice?.estimated_minutes ?? ''} onChange={event => changePrice({ estimated_minutes: event.target.value === '' ? null : Number(event.target.value) })} /></label></div></details> : <p className="mb-6 rounded-xl bg-primary-soft p-4">Learner preview. Answers and viewing progress are not saved.</p>}
          <div className="grid gap-6">{!preview ? <LmsContentEditor key={`editor-${selectedId}`} source={source} workspace={{ ...workspace, activities }} component={selectedId} disabled={dirty || busy || week.isFetching} onEditing={setEditing} /> : null}{!preview ? <LmsMaterialsEditor source={source} component={selectedId} version={workspace.version} disabled={dirty || editing || busy} /> : null}<LmsComponentPreview key={`preview-${selectedId}-${preview}`} source={source} component={selectedId} activity={selected} learnerPreview={preview} /></div>
        </> : <EmptyState icon={<BookOpen />} title={weekId ? 'Choose an activity' : 'Choose a week'} body={weekId ? 'Open an activity to read its material. Other files and quizzes stay unloaded.' : 'Each week opens only when you select it.'} />}</Card>
      </div>
    </> : section === 'pricing' ? pricing.error ? <ErrorState message={pricing.error.message} onRetry={() => void pricing.refetch()} /> : pricing.data?.version !== workspace.version ? <Skeleton className="h-80" /> : <ReviewPricing workspace={pricing.data} data={data} change={next => { setPricesComplete(true); change(next) }} /> : section === 'display' ? <ReviewDisplay workspace={workspace} data={data} change={change} /> : <Card className="grid gap-6 p-5 sm:p-7"><h2 className="text-xl font-semibold">Learners and delivery</h2><div className="grid gap-4 sm:grid-cols-2"><div className="rounded-xl bg-surface-2 p-5"><p className="text-muted">LMS learners</p><p className="mt-2 text-3xl font-semibold">{workspace.source.source_learners ?? 'Unavailable'}</p></div><div className="rounded-xl bg-surface-2 p-5"><p className="text-muted">Our platform learners</p><p className="mt-2 text-3xl font-semibold">{workspace.source.platform_learners}</p></div></div><LearnerAccess source={workspace.source} /><LmsCoachingPlanner source={source} /></Card>}
    <div className="flex flex-wrap justify-between gap-3 border-t border-border pt-5"><p className="max-w-2xl text-sm text-muted">Draft changes stay private until publication. LMS content is read from its source; your pricing and display settings are saved here.</p><Button variant="ghost" disabled={editing || busy || (!workspace.saved_at && !dirty)} onClick={() => setConfirm('discard')}>Discard draft changes</Button>{!workspace.source.archived ? <Button variant="ghost" disabled={busy || dirty || editing} onClick={() => setConfirm('archive')}>Archive local listing</Button> : null}</div>
    <ConfirmDialog open={confirm === 'archive'} onOpenChange={open => !open && setConfirm(null)} title="Archive this local listing?" body="Hide it from new learners and move it to Archived references. Existing learners keep access. The original LMS course is retained." confirmLabel="Archive local listing" loading={archive.isPending} onConfirm={() => archive.mutate(true, { onSuccess: () => { setConfirm(null); toast.success('Local listing archived') }, onError: error })} />
    <ConfirmDialog open={confirm === 'discard'} onOpenChange={open => !open && setConfirm(null)} title="Discard your draft changes?" body="Return the review workspace to the current published settings. Existing learner access is preserved." confirmLabel="Discard draft" loading={discard.isPending} onConfirm={() => discard.mutate(draftBase?.version ?? workspace.version, { onSuccess: () => { setDraft(null); setDraftBase(null); setPricesComplete(false); setConfirm(null); toast.success('Draft discarded') }, onError: error })} />
  </div>
}

export function LmsCourseReviewPage() {
  const { sourceId = '' } = useParams()
  const query = useLmsReview(sourceId)
  if (query.error) return <div className="grid gap-5"><Button asChild variant="ghost"><Link to="/console/courses?tab=lms-content"><ArrowLeft /> Back to courses</Link></Button><ErrorState message={query.error.message} onRetry={() => void query.refetch()} /></div>
  if (!query.data) return <div className="grid gap-5"><Skeleton className="h-28" /><Skeleton className="h-[65vh]" /></div>
  return <CourseWorkspace key={sourceId} workspace={query.data} source={sourceId} />
}
