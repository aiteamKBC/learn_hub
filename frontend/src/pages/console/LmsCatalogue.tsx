import { BookOpen, ChevronRight, Eye, EyeOff, RefreshCw, Users } from 'lucide-react'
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
import { cn } from '@/lib/cn'
import { shortDate } from '@/lib/format'
import { Link, useNavigate } from '@/lib/router'
import { toast } from '@/lib/toast'

const STATUS: Record<string, string> = { review: 'Needs review', live: 'Live', mix: 'Mix', future: 'Future live', recorded: 'Recorded' }

function CatalogueCard({ row, stats, back }: { row: CatalogueRow; stats: 'lms' | 'platform'; back: string }) {
  const publication = useLmsPublication(row.id)
  const archive = useLmsArchive(row.id)
  const navigate = useNavigate()
  const path = `/console/courses/lms/${row.id}?back=${encodeURIComponent(back)}`
  return <Card className="overflow-hidden">
    <div className="grid min-w-0 md:grid-cols-[minmax(0,1fr)_260px]">
      <div className="min-w-0 p-5 sm:p-6">
        <div className="mb-3 flex flex-wrap items-center gap-2"><Badge>LMS</Badge><Badge>{row.archived || !row.source_present ? 'Archived' : STATUS[row.activity_status]}</Badge><span className="ml-auto flex items-center gap-2 text-sm text-muted">{row.is_public ? 'Shown' : 'Hidden'}<Switch aria-label={`Show ${row.title || row.source_title}`} checked={row.is_public} disabled={publication.isPending || row.archived || !row.source_present} onCheckedChange={on => on ? navigate(`${path}&section=display`) : publication.mutate({ visible: false }, { onSuccess: () => toast.success('Course hidden'), onError: error => toast.error(error.message) })} /></span></div>
        <h2 className="text-xl font-semibold leading-snug"><Link className="hover:text-primary hover:underline" to={path}>{row.title || row.source_title}</Link></h2>
        {row.description ? <p className="mt-3 line-clamp-2 leading-relaxed text-muted">{row.description}</p> : null}
        <dl className="mt-5 flex flex-wrap gap-x-6 gap-y-3 text-base"><div><dt className="text-sm text-muted">Programme</dt><dd className="font-medium">{row.source_programme || 'Unassigned'}</dd></div>{row.source_cohort ? <div><dt className="text-sm text-muted">Cohort</dt><dd>{row.source_cohort}</dd></div> : null}{row.source_group ? <div><dt className="text-sm text-muted">Group</dt><dd>{row.source_group}</dd></div> : null}{row.tutor ? <div><dt className="text-sm text-muted">Tutor</dt><dd>{row.tutor}</dd></div> : null}</dl>
        <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-muted"><span>{row.week_count} weeks</span><span>{row.component_count} activities</span><span className="flex items-center gap-2"><Users className="size-4" />{stats === 'lms' ? row.source_learners == null ? 'LMS learner count unavailable' : `${row.source_learners} LMS learners` : `${row.platform_learners} platform learners`}</span></div>
        {row.start_date || row.end_date ? <p className="mt-3 text-sm text-muted">{row.start_date ? shortDate(row.start_date) : 'Start not set'} – {row.end_date ? shortDate(row.end_date) : 'End not set'}</p> : null}
      </div>
      {row.image_url ? <img src={row.image_url} alt={`${row.title || row.source_title} cover`} className="order-first aspect-video h-full max-h-72 w-full bg-surface-2 object-contain md:order-none md:aspect-auto" loading="lazy" /> : <div className="hidden items-center justify-center gap-3 bg-surface-2 text-muted md:flex"><BookOpen className="size-8" /><span>No course image</span></div>}
    </div>
    <div className="flex flex-wrap items-center gap-3 border-t border-border bg-surface-2/40 px-5 py-3 sm:px-6">{row.archived && row.source_present ? <Button variant="secondary" loading={archive.isPending} onClick={() => archive.mutate(false, { onSuccess: () => toast.success('Listing restored as hidden'), onError: error => toast.error(error.message) })}>Restore local listing</Button> : null}<Button asChild variant="secondary"><Link to={path}><BookOpen /> Open course <ChevronRight /></Link></Button><Button asChild variant="ghost"><Link to={`${path}&section=display`}>{row.is_public ? <Eye /> : <EyeOff />} Price and display</Link></Button></div>
  </Card>
}

export function LmsCatalogue() {
  const [params, setParams] = useSearchParams()
  const read = (key: string) => params.get(key) ?? ''
  const [search, setSearch] = useState(() => read('q'))
  const q = useDebounced(search, 300)
  const [stats, setStats] = useState<'lms' | 'platform'>('lms')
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
      <details className="mt-4"><summary className="cursor-pointer py-2 font-medium text-primary">More filters</summary><div className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><Field label="Course title">{props => <NativeSelect {...props} value={filters.course} onChange={event => set('source-course', event.target.value)}><option value="">All courses</option>{facets.data?.courses.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}</NativeSelect>}</Field><Field label="Tutor">{props => <NativeSelect {...props} value={filters.tutor} onChange={event => set('tutor', event.target.value)}><option value="">All tutors</option>{facets.data?.tutors.map(tutor => <option key={tutor}>{tutor}</option>)}</NativeSelect>}</Field><Field label="Teaching and recordings">{props => <NativeSelect {...props} value={filters.activity} onChange={event => set('activity', event.target.value)}><option value="">All activity</option><option value="active">Active teaching</option>{Object.entries(STATUS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</NativeSelect>}</Field><Field label="Visibility">{props => <NativeSelect {...props} value={filters.visibility} onChange={event => set('visibility', event.target.value)}><option value="">Shown and hidden</option><option value="shown">Shown to learners</option><option value="hidden">Hidden from learners</option><option value="archived">Archived references</option></NativeSelect>}</Field></div></details>
      {facets.error ? <ErrorState message={facets.error.message} onRetry={() => void facets.refetch()} /> : null}
    </Card>
    <div className="flex flex-wrap items-center justify-between gap-3"><div className="flex rounded-xl border border-border bg-surface p-1" role="group" aria-label="Learner statistics">{(['lms', 'platform'] as const).map(mode => <button type="button" key={mode} className={cn('min-h-11 rounded-lg px-4 font-medium', stats === mode ? 'bg-primary-soft text-primary' : 'text-muted hover:bg-surface-2')} aria-pressed={stats === mode} onClick={() => setStats(mode)}>{mode === 'lms' ? 'LMS learners' : 'Our learners'}</button>)}</div>{Object.values(filters).some(Boolean) ? <Button variant="ghost" onClick={() => { setSearch(''); setParams({ tab: 'lms-content' }, { replace: true }) }}>Reset filters</Button> : null}</div>
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : query.isPending ? <><Skeleton className="h-64" /><Skeleton className="h-64" /></> : rows.length ? <div className="grid gap-4">{rows.map(row => <CatalogueCard key={row.id} row={row} stats={stats} back={back} />)}</div> : <EmptyState icon={<BookOpen />} title="No courses match these filters" body="Try a different programme, group or course name." />}
    {query.hasNextPage ? <Button variant="secondary" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>Load more courses</Button> : null}
    {query.data?.pages[0]?.refresh_failed ? <p role="status" className="text-sm text-muted">The last LMS refresh could not complete. Saved settings and learner records are retained.</p> : null}
    <p className="text-sm text-muted">{lastRefresh ? `Last LMS refresh: ${new Date(lastRefresh).toLocaleString('en-GB')}. ` : ''}Teaching dates use the LMS time zone: Europe/London.</p>
  </div>
}
