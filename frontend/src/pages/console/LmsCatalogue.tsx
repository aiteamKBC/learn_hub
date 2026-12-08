import { BookOpen, CalendarClock, CalendarDays, ChevronRight, Eye, EyeOff, Film, ImageOff, ImagePlus, RefreshCw, ShieldCheck, Users, Video } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { type CatalogueRow, useLmsCatalogue, useLmsFacets } from '@/features/console/lms-review'
import { useLmsArchive, useLmsPublication, useLmsSync } from '@/features/console/lms-sources'
import { useDebounced } from '@/features/org/ui'
import { shortDate } from '@/lib/format'
import { ApiError } from '@/api/client'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'
import './LmsCourseLayout.css'
import { coverImage } from '@/features/catalogue/coverImage'

const STATUS: Record<string, string> = { review: 'Needs review', live: 'Live', mix: 'Live & recorded', future: 'Upcoming live', recorded: 'Recorded' }
const STATUS_COLOUR: Record<string, string> = {
  future: 'border-sky-300 bg-sky-50 text-sky-800 dark:border-sky-700 dark:bg-sky-950 dark:text-sky-200',
  live: 'border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-700 dark:bg-emerald-950 dark:text-emerald-200',
  mix: 'border-orange-300 bg-orange-50 text-orange-800 dark:border-orange-700 dark:bg-orange-950 dark:text-orange-200',
  recorded: 'border-violet-300 bg-violet-50 text-violet-800 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-200',
}

const DELIVERY_FILTERS = [
  { value: '', countKey: 'all', label: 'All courses', icon: BookOpen },
  { value: 'future', countKey: 'future', label: 'Upcoming live', icon: CalendarClock },
  { value: 'mix', countKey: 'mix', label: 'Live & recorded', icon: Video },
  { value: 'recorded', countKey: 'recorded', label: 'Recorded', icon: Film },
] as const

function CourseCover({ url, title }: { url: string; title: string }) {
  const [failedUrl, setFailedUrl] = useState('')
  const failed = url === failedUrl
  return <div className="lms-course-cover">
    {url && !failed ? <img {...coverImage(url)} alt={`${title} cover`} width={1586} height={992} className="lms-course-cover-image" loading="lazy" decoding="async" onError={() => setFailedUrl(url)} /> : <div className="flex aspect-[8/5] flex-col items-center justify-center gap-3 bg-surface-2 p-6 text-center text-muted"><ImageOff className="size-8" /><span>{url && failed ? 'Course image unavailable' : 'No course image'}</span></div>}
  </div>
}

type Visibility = 'shown' | 'preview' | 'hidden'

function CatalogueCard({ row, back }: { row: CatalogueRow; back: string }) {
  const publication = useLmsPublication(row.id)
  const archive = useLmsArchive(row.id)
  const path = `/console/courses/lms/${row.id}?back=${encodeURIComponent(back)}`
  const title = row.title || row.source_title
  const verified = row.bunny_collection_count > 0 && row.bunny_video_count > 0
  // The switch answers at once: it moves while the request runs and keeps the result
  // until the refreshed list arrives, so it never flicks back.
  const saved: Visibility = row.is_public ? 'shown' : row.catalogue_preview ? 'preview' : 'hidden'
  const [settled, setSettled] = useState<Visibility | null>(null)
  useEffect(() => setSettled(null), [saved])
  const asked = publication.isPending ? publication.variables : undefined
  const state: Visibility = asked ? (asked.visible ? (asked.preview ? 'preview' : 'shown') : 'hidden') : settled ?? saved
  const preview = () => publication.mutate({ visible: true, preview: true }, { onSuccess: () => { setSettled('preview'); toast.success('Course shown as a preview') }, onError: error => toast.error(error.message) })
  // Shown publishes in full when the course passes its checks. Otherwise the admin can
  // still show it as a preview: listed on Browse courses, but not open for enrolment.
  const toggle = (on: boolean) => on
    ? publication.mutate({ visible: true }, { onSuccess: () => { setSettled('shown'); toast.success('Course shown') }, onError: error => toast.error(error.message, error instanceof ApiError && error.code === 'course_busy' ? undefined : { description: 'You can still show it as a preview. Learners will see it on Browse courses, marked "Not open for enrolment", until you finish Review & publish.', action: { label: 'Show as preview', onClick: preview } }) })
    : publication.mutate({ visible: false }, { onSuccess: () => { setSettled('hidden'); toast.success('Course hidden') }, onError: error => toast.error(error.message) })
  return <Card className="lms-course-card overflow-hidden transition-colors hover:border-primary/40 focus-within:border-primary/50">
    <div className="lms-course-card-layout">
      <div className="min-w-0 p-4 [overflow-wrap:anywhere] sm:p-6">
        <div className="flex flex-wrap items-center gap-2.5"><h2 className="mr-1 text-xl font-semibold leading-snug"><Link className="hover:text-primary hover:underline" to={path}>{title}</Link></h2><Badge tone="info" className="border border-info/30 px-2.5 py-1 text-[13px]">LMS</Badge><Badge className={`border px-2.5 py-1 text-[13px] ${STATUS_COLOUR[row.activity_status] ?? 'border-border'}`}>{row.archived || !row.source_present ? 'Archived' : STATUS[row.activity_status]}</Badge></div>
        {row.description ? <p className="mt-3 line-clamp-2 leading-relaxed text-muted">{row.description}</p> : null}
        <dl className="lms-course-metadata mt-4 text-base"><div className="lms-course-programme"><dt className="text-sm text-muted">Programme</dt><dd className="font-medium">{row.source_programme || 'Unassigned'}</dd></div>{row.source_cohort ? <div><dt className="text-sm text-muted">Cohort</dt><dd>{row.source_cohort}</dd></div> : null}{row.source_group ? <div><dt className="text-sm text-muted">Group</dt><dd>{row.source_group}</dd></div> : null}{row.assigned_tutor_name || row.tutor ? <div><dt className="text-sm text-muted">Instructor</dt><dd>{row.assigned_tutor_name || row.tutor}</dd></div> : null}</dl>
        <div className="mt-4 flex flex-wrap items-center gap-2"><Badge className="border border-border px-3 py-1.5 text-sm"><strong>{row.week_count}</strong> weeks</Badge><Badge className="border border-border px-3 py-1.5 text-sm"><strong>{row.component_count}</strong> activities</Badge><Badge className="border border-violet-300 bg-violet-50 px-3 py-1.5 text-sm text-violet-800 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-200"><Users />{row.source_learners == null ? 'LMS count unavailable' : `${row.source_learners} LMS learners`}</Badge><Badge tone="primary" className="border border-primary/25 px-3 py-1.5 text-sm"><Users />{row.platform_learners} LearnHub learners</Badge></div>
        <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">{row.start_date || row.end_date ? <p className="flex items-center gap-2"><CalendarDays className="size-4" />{row.start_date ? shortDate(row.start_date) : 'Start not set'} – {row.end_date ? shortDate(row.end_date) : 'End not set'}</p> : null}{verified ? <span className="flex items-center gap-1.5 text-success"><ShieldCheck className="size-4" />Bunny verified · {row.bunny_video_count} videos</span> : row.activity_status === 'future' ? <span>Recordings are optional before teaching starts</span> : null}</div>
      </div>
      <CourseCover url={row.image_url} title={title} />
    </div>
    <div className="flex flex-wrap items-center gap-3 border-t border-border bg-surface-2/40 px-4 py-3 sm:px-6">{row.archived && row.source_present ? <Button variant="secondary" loading={archive.isPending} onClick={() => archive.mutate(false, { onSuccess: () => toast.success('Listing restored as hidden'), onError: error => toast.error(error.message) })}>Restore local listing</Button> : null}<Button asChild><Link to={path}><BookOpen /> Open course <ChevronRight /></Link></Button><Button asChild variant="secondary"><Link to={`${path}&section=display`}>Pricing and display</Link></Button><Button asChild size="icon" variant="ghost"><Link to={`${path}&section=display`} aria-label={`Edit course image for ${title}`}><ImagePlus /></Link></Button><span className="ml-auto flex items-center gap-2 text-sm text-muted">{state === 'hidden' ? <EyeOff className="size-4" /> : <Eye className="size-4" />}<span aria-live="polite">{publication.isPending ? (state === 'hidden' ? 'Hiding…' : 'Showing…') : { shown: 'Shown', preview: 'Preview', hidden: 'Hidden' }[state]}</span><Switch aria-label={`Show ${title}`} checked={state !== 'hidden'} disabled={publication.isPending || row.archived || !row.source_present} onCheckedChange={toggle} /></span></div>
  </Card>
}

export function LmsCatalogue() {
  const [params, setParams] = useSearchParams()
  const read = (key: string) => params.get(key) ?? ''
  const [search, setSearch] = useState(() => read('q'))
  const q = useDebounced(search, 300)
  const filters = { q, programme: read('programme'), cohort: read('cohort'), group: read('group'), course: read('source-course'), tutor: read('tutor'), activity: read('activity'), visibility: read('visibility') }
  const query = useLmsCatalogue(filters)
  const facets = useLmsFacets()
  const sync = useLmsSync()
  const set = (key: string, value: string) => setParams(previous => {
    const next = new URLSearchParams(previous)
    if (value) next.set(key, value); else next.delete(key)
    if (key === 'programme') { next.delete('cohort'); next.delete('group') }
    if (key === 'cohort') next.delete('group')
    return next
  }, { replace: true })
  const backParams = new URLSearchParams(params)
  if (q) backParams.set('q', q)
  const back = `/console/courses?${backParams}`
  const lastRefresh = query.data?.pages[0]?.last_success_at
  const previousRefresh = useRef<string | null | undefined>(undefined)
  useEffect(() => {
    if (previousRefresh.current && lastRefresh !== previousRefresh.current) void facets.refetch()
    previousRefresh.current = lastRefresh
  }, [lastRefresh, facets.refetch])
  useEffect(() => { setSearch(params.get('q') ?? '') }, [params])
  const rows = query.data?.pages.flatMap(page => page.items) ?? []
  return <div className="grid gap-5 text-base [&_input]:text-base [&_[role=combobox]]:text-base [&_label]:text-base">
    <Card className="p-5 sm:p-6">
      <div className="mb-5 flex flex-wrap items-center gap-3"><h2 className="mr-auto text-lg font-semibold">LMS course catalogue</h2><span className="text-sm text-muted">{query.data?.pages[0]?.total ?? '…'} courses</span><Button variant="ghost" loading={sync.isPending || query.data?.pages[0]?.synchronising} onClick={() => sync.mutate({ full: true, module_ids: [], background: true }, { onSuccess: () => { toast.success('LMS refresh requested'); void facets.refetch(); void query.refetch() }, onError: error => toast.error(error.message) })}><RefreshCw /> Refresh from LMS</Button></div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Field label="Search courses">{props => <Input {...props} value={search} onChange={event => { setSearch(event.target.value); set('q', event.target.value) }} placeholder="Course, tutor or group" />}</Field>
        <Field label="Programme">{props => <NativeSelect {...props} value={filters.programme} onChange={event => set('programme', event.target.value)}><option value="">All programmes</option>{facets.data?.programmes.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}</NativeSelect>}</Field>
        <Field label="Cohort">{props => <NativeSelect {...props} value={filters.cohort} onChange={event => set('cohort', event.target.value)}><option value="">All cohorts</option>{facets.data?.cohorts.filter(option => !filters.programme || option.programme_id === filters.programme).map(option => <option key={option.id} value={option.id}>{option.label}</option>)}</NativeSelect>}</Field>
        <Field label="Group">{props => <NativeSelect {...props} value={filters.group} onChange={event => set('group', event.target.value)}><option value="">All groups</option>{facets.data?.groups.filter(option => (!filters.programme || option.programme_id === filters.programme) && (!filters.cohort || option.cohort_id === filters.cohort)).map(option => <option key={option.id} value={option.id}>{option.label}</option>)}</NativeSelect>}</Field>
      </div>
      <details className="mt-4"><summary className="cursor-pointer py-2 font-medium text-primary">More filters</summary><div className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><Field label="Course title">{props => <NativeSelect {...props} value={filters.course} onChange={event => set('source-course', event.target.value)}><option value="">All courses</option>{facets.data?.courses.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}</NativeSelect>}</Field><Field label="Tutor">{props => <NativeSelect {...props} value={filters.tutor} onChange={event => set('tutor', event.target.value)}><option value="">All tutors</option>{facets.data?.tutors.map(tutor => <option key={tutor}>{tutor}</option>)}</NativeSelect>}</Field><Field label="Visibility">{props => <NativeSelect {...props} value={filters.visibility} onChange={event => set('visibility', event.target.value)}><option value="">Shown and hidden</option><option value="shown">Shown to learners</option><option value="hidden">Hidden from learners</option><option value="archived">Archived references</option></NativeSelect>}</Field></div></details>
      {facets.error ? <ErrorState message={facets.error.message} onRetry={() => void facets.refetch()} /> : null}
    </Card>
    <nav aria-label="Course delivery categories" className="grid grid-cols-2 gap-3 lg:grid-cols-4">{DELIVERY_FILTERS.map(({ value, countKey, label, icon: Icon }) => {
      const count = query.data?.pages[0]?.counts?.[countKey]
      const active = filters.activity === value
      return <button type="button" key={countKey} aria-pressed={active} aria-label={`${label}${count == null ? '' : `, ${count} courses`}`} onClick={() => set('activity', value)} className={`flex min-h-24 items-start gap-3 rounded-2xl border p-4 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary ${active ? 'border-primary bg-primary-soft text-primary' : 'border-border bg-surface hover:border-primary/40'}`}><span className={`mt-0.5 rounded-xl p-2 ${active ? 'bg-surface/70' : 'bg-surface-2 text-muted'}`}><Icon className="size-5" /></span><span className="min-w-0"><span className="block text-sm font-medium sm:text-base">{label}</span><span className="mt-1 block text-3xl font-semibold tabular-nums">{count == null ? <span className="inline-block h-8 w-12 animate-pulse rounded bg-surface-2" aria-label="Loading count" /> : count.toLocaleString('en-GB')}</span></span></button>
    })}</nav>
    <div className="flex flex-wrap items-center justify-between gap-3"><p className="max-w-3xl text-sm text-muted">Upcoming courses can appear before recordings are available. Finished courses require verified Bunny recordings.</p>{Object.values(filters).some(Boolean) ? <Button variant="ghost" onClick={() => { setSearch(''); setParams({ tab: 'lms-content' }, { replace: true }) }}>Reset filters</Button> : null}</div>
    {query.data?.pages[0]?.qualification_error ? <p role="alert" className="rounded-xl bg-warning-soft p-4">Bunny verification could not finish. The last verified set is retained. Refresh to retry.</p> : null}
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isPending ? <><Skeleton className="h-64" /><Skeleton className="h-64" /></> : rows.length ? <div className="grid gap-4">{rows.map(row => <CatalogueCard key={row.id} row={row} back={back} />)}</div> : <EmptyState icon={<BookOpen />} title={filters.activity === 'recorded' ? 'No recorded courses match' : 'No courses match these filters'} body={filters.activity === 'recorded' ? 'A course moves here when its LMS end date arrives and its Bunny recordings are verified.' : 'Try a different programme, group or course name.'} />}
    {query.hasNextPage ? <Button variant="secondary" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>Load more courses</Button> : null}
    {query.data?.pages[0]?.refresh_failed ? <p role="status" className="text-sm text-muted">The last LMS refresh could not complete. Saved settings and learner records are retained.</p> : null}
    <p className="text-sm text-muted">{lastRefresh ? `Last LMS refresh: ${new Date(lastRefresh).toLocaleString('en-GB')}. ` : ''}Teaching dates use the LMS time zone: Europe/London.</p>
  </div>
}
