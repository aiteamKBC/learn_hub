import { ArrowLeft, Check, ChevronDown, LayoutGrid, List, Search, SearchX, SlidersHorizontal, Star, X } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import { DashboardBackdrop } from '@/components/art/dashboard-backdrop'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type CourseFilters, type SearchIn, useCategories, useCourseFeed } from '@/features/catalog/api'
import { DeliveryTabs } from '@/features/catalog/DeliveryTabs'
import { CatalogCourseCard, CatalogCourseCardSkeleton } from '@/features/catalog/CourseCard'
import { CourseRow } from '@/features/catalog/CourseRow'
import { useProgrammes } from '@/features/catalogue/api'
import { useDebounced } from '@/features/org/ui'
import { cn } from '@/lib/cn'

const LEVELS = [
  ['', 'Any level'],
  ['beginner', 'Beginner'],
  ['intermediate', 'Intermediate'],
  ['advanced', 'Advanced'],
  ['all', 'All levels'],
] as const
const PRICES = [
  ['', 'Any price'],
  ['free', 'Free'],
  ['paid', 'Paid'],
] as const
const RATINGS = ['4.5', '4', '3.5', '3'] as const
const SORTS = [
  ['popular', 'Most popular'],
  ['rating', 'Highest rated'],
  ['newest', 'Newest'],
] as const

type Setter = (key: string, value?: string) => void

/** A filter group that opens and closes. It starts open when it holds an active filter. */
function Group({ title, defaultOpen = false, children }: { title: string; defaultOpen?: boolean; children: React.ReactNode }) {
  const [open, setOpen] = useState(defaultOpen)
  const id = useId()
  return (
    <div className="border-t border-border py-3.5 first:border-t-0 first:pt-0 last:pb-0">
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between rounded-md py-1 text-left text-[15px] font-semibold text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary">
        {title}
        <ChevronDown aria-hidden className={cn('size-4 text-muted transition-transform duration-200', open && 'rotate-180')} />
      </button>
      {open ? (
        <fieldset id={id} className="mt-2 grid gap-0.5 animate-reveal">
          <legend className="sr-only">{title}</legend>
          {children}
        </fieldset>
      ) : null}
    </div>
  )
}

function Choice({ name, value, current, label, onPick, extra }: { name: string; value: string; current: string; label: React.ReactNode; onPick: Setter; extra?: React.ReactNode }) {
  const checked = current === value
  return (
    <label className={cn('flex cursor-pointer items-center gap-3 rounded-md px-1.5 py-1.5 text-sm transition-colors hover:bg-surface-2', checked ? 'font-medium text-primary' : 'text-text')}>
      <span className="relative grid size-[18px] shrink-0 place-items-center">
        <input
          type="radio"
          name={name}
          checked={checked}
          onChange={() => onPick(name, value || undefined)}
          className="peer size-[18px] appearance-none rounded-[5px] border-[1.5px] border-border-strong bg-surface transition-colors checked:border-primary checked:bg-primary focus-visible:ring-2 focus-visible:ring-primary/40 focus-visible:ring-offset-1 focus-visible:outline-none"
        />
        <Check aria-hidden strokeWidth={3} className="pointer-events-none absolute size-3 text-on-primary opacity-0 transition-opacity peer-checked:opacity-100" />
      </span>
      <span className="flex-1">{label}</span>
      {extra}
    </label>
  )
}

/** A rating option: no tick box, just an outlined star that fills in once it's picked.
 * The radio stays (visually hidden) so keyboards and screen readers still use it. */
function RatingChoice({ value, current, onPick }: { value: string; current: string; onPick: Setter }) {
  const checked = current === value
  return (
    <label className={cn('flex cursor-pointer items-center gap-2.5 rounded-md px-1.5 py-1.5 text-sm transition-colors hover:bg-surface-2 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary/40', checked ? 'font-medium text-primary' : 'text-text')}>
      <input type="radio" name="rating" checked={checked} onChange={() => onPick('rating', value || undefined)} className="sr-only" />
      {value ? <Star aria-hidden strokeWidth={1.75} className={cn('size-[18px] shrink-0 text-warning transition-colors duration-200', checked ? 'fill-warning' : 'fill-transparent')} /> : null}
      <span>{value ? `${value} & up` : 'Any rating'}</span>
    </label>
  )
}

/** The filters: a sidebar on desktop, a drawer on phones (approved: Option A). */
function Filters({ params, set }: { params: URLSearchParams; set: Setter }) {
  const { data: cats } = useCategories()
  const programmes = useProgrammes(params.get('category') ?? '')
  return (
    <div>
      <Group title="Category" defaultOpen>
        <Choice name="category" value="" current={params.get('category') ?? ''} label="All categories" onPick={set} />
        {cats ? cats.map((c) => <Choice key={c.id} name="category" value={c.slug} current={params.get('category') ?? ''} label={c.name} onPick={set} />) : <Skeleton className="h-40" />}
      </Group>
      <Group title="Programme" defaultOpen={params.has('programme')}>
        <Choice name="programme" value="" current={params.get('programme') ?? ''} label="All programmes" onPick={set} />
        {programmes.data?.items.map((p) => <Choice key={p.id} name="programme" value={p.slug} current={params.get('programme') ?? ''} label={p.title} onPick={set} />)}
      </Group>
      <Group title="Rating" defaultOpen={params.has('rating')}>
        {['', ...RATINGS].map((r) => (
          <RatingChoice key={r} value={r} current={params.get('rating') ?? ''} onPick={set} />
        ))}
      </Group>
      <Group title="Level" defaultOpen={params.has('level')}>
        {LEVELS.map(([v, l]) => (
          <Choice key={v} name="level" value={v} current={params.get('level') ?? ''} label={l} onPick={set} />
        ))}
      </Group>
      <Group title="Price" defaultOpen={params.has('price')}>
        {PRICES.map(([v, l]) => (
          <Choice key={v} name="price" value={v} current={params.get('price') ?? ''} label={l} onPick={set} />
        ))}
      </Group>
    </div>
  )
}

/** The page's own search: course names only. Results update as you type. */
function CourseSearch({ initial, onSearch }: { initial: string; onSearch: (q: string) => void }) {
  const [v, setV] = useState(initial)
  const term = useDebounced(v.trim(), 400)
  const first = useRef(true)
  // follow a search started elsewhere (the header, a removed chip) without fighting the typing
  useEffect(() => {
    if (initial !== term) {
      setV(initial)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when the URL search changes
  }, [initial])
  useEffect(() => {
    if (first.current) return void (first.current = false)
    onSearch(term)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when the debounced text changes
  }, [term])
  return (
    <form role="search" onSubmit={(e) => (e.preventDefault(), onSearch(v.trim()))} className="group relative w-full lg:max-w-xl lg:flex-1">
      <Search aria-hidden className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-muted transition-colors group-focus-within:text-primary" />
      <input
        value={v}
        onChange={(e) => setV(e.target.value)}
        placeholder="Search courses, e.g. “Fire safety”"
        aria-label="Search course names"
        autoComplete="off"
        className="h-11 w-full rounded-full border border-border bg-surface pr-10 pl-11 text-sm text-text transition-[box-shadow,border-color] duration-200 outline-none placeholder:text-subtle focus:border-primary focus:ring-4 focus:ring-primary/15"
      />
      {v ? (
        <button type="button" aria-label="Clear search" onClick={() => (setV(''), onSearch(''))} className="absolute top-1/2 right-3 flex size-6 -translate-y-1/2 items-center justify-center rounded-full text-muted transition-colors hover:bg-surface-2 hover:text-text">
          <X className="size-3.5" />
        </button>
      ) : null}
    </form>
  )
}

/** `embedded`: rendered inside the learner workspace (keeps the sidebar, no page-level
 * backdrop and no Back button). Standalone (the public /courses) keeps both. */
export function CoursesPage({ embedded = false }: { embedded?: boolean } = {}) {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [drawer, setDrawer] = useState(false)
  // "Back to home" returns to the home section that sent you here (each home "All courses"
  // button passes its own section), otherwise to the featured courses section on the home page.
  const returnTo = (location.state as { returnTo?: string } | null)?.returnTo
  const goBack = () => navigate(returnTo ?? '/#courses')
  const view = params.get('view') === 'list' ? 'list' : 'grid'
  const filters: CourseFilters = {
    q: params.get('q') ?? undefined,
    // the page's own search box looks at course names; the header can also send ?in=instructors|topics
    search_in: (['instructors', 'topics'].includes(params.get('in') ?? '') ? params.get('in') : 'courses') as SearchIn,
    category: params.get('category') ?? undefined,
    programme: params.get('programme') ?? undefined,
    level: params.get('level') ?? undefined,
    price: (params.get('price') as CourseFilters['price']) ?? undefined,
    rating: params.get('rating') ? Number(params.get('rating')) : undefined,
    delivery: (['recorded', 'live', 'both'].includes(params.get('delivery') ?? '') ? params.get('delivery') : undefined) as CourseFilters['delivery'],
    sort: params.get('sort') ?? 'popular',
  }
  const feed = useCourseFeed(filters)
  const { data: cats } = useCategories()
  const items = feed.data?.pages.flatMap((p) => p.items) ?? []
  const total = feed.data?.pages[0]?.total

  const set: Setter = (key, value) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    if (key === 'q') next.delete('in') // a new or cleared search here is a course-name search
    // Keep the location state (e.g. returnTo) so Back still works after filtering.
    setParams(next, { replace: true, state: location.state })
  }
  const chips = [
    filters.q && ['q', filters.search_in === 'courses' ? `“${filters.q}”` : `${filters.search_in === 'instructors' ? 'Instructor' : 'Topic'}: “${filters.q}”`],
    filters.category && ['category', cats?.find((c) => c.slug === filters.category)?.name ?? filters.category],
    filters.rating && ['rating', `${filters.rating}+ stars`],
    filters.level && ['level', LEVELS.find(([v]) => v === filters.level)?.[1] ?? filters.level],
    filters.price && ['price', filters.price === 'free' ? 'Free' : 'Paid'],
  ].filter(Boolean) as [string, string][]
  const active = chips.filter(([k]) => k !== 'q').length
  const hasDesktopChips = chips.some(([k]) => k !== 'category')

  // load the next page when the end of the list comes into view
  const sentinel = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = sentinel.current
    if (!el || !feed.hasNextPage) return
    const io = new IntersectionObserver(([e]) => e?.isIntersecting && !feed.isFetchingNextPage && void feed.fetchNextPage(), { rootMargin: '600px' })
    io.observe(el)
    return () => io.disconnect()
  }, [feed])

  return (
    <div className={cn('relative', !embedded && 'isolate')}>
      {/* Standalone only: fixed artwork behind the frosted header. Embedded in the learner
          workspace, the layout already provides the backdrop. */}
      {embedded ? null : <DashboardBackdrop className="animate-fade-in fixed inset-0 -z-10" />}
      <div className={embedded ? 'relative' : 'relative mx-auto max-w-[1600px] px-4 py-8 sm:px-6 lg:px-10 lg:py-10'}>
        {/* One row on very wide screens: back to home | title | course type. Below 2xl the
            pills (with icons) would squeeze the title, so they move under it. */}
        <header className="flex flex-col gap-5 animate-reveal 2xl:flex-row 2xl:items-center 2xl:justify-between">
          <div className="flex min-w-0 items-center gap-4 sm:gap-6">
            {embedded ? null : (
              <>
                <Button variant="secondary" className="h-11 shrink-0 gap-2 rounded-full px-4 shadow-sm sm:px-5" onClick={goBack}>
                  <ArrowLeft /> <span className="hidden sm:inline">Back to home</span><span className="sm:hidden">Home</span>
                </Button>
                <span aria-hidden className="hidden h-14 w-px bg-border sm:block" />
              </>
            )}
            <div className="min-w-0">
              <h1 className="text-[clamp(26px,3vw,34px)] leading-tight font-bold tracking-[-0.03em] text-text">{filters.q ? `Results for “${filters.q}”` : 'Explore courses'}</h1>
              <p className="mt-1 text-sm text-muted sm:text-[15px]">Browse professional, compliance and skills-based learning.</p>
            </div>
          </div>
          <DeliveryTabs separated className="shrink-0" value={filters.delivery ?? ''} onChange={(v) => set('delivery', v || undefined)} />
        </header>

        {/* One toolbar: search, how many courses, sort and layout. */}
        <div className="mt-5 flex flex-col gap-3 rounded-2xl border border-border/70 bg-surface/80 p-2.5 shadow-sm backdrop-blur-sm animate-reveal sm:p-3 lg:flex-row lg:items-center lg:gap-5">
          <CourseSearch initial={filters.search_in === 'courses' ? (filters.q ?? '') : ''} onSearch={(v) => set('q', v || undefined)} />
          <span aria-hidden className="hidden h-8 w-px bg-border lg:block" />
          <div className="flex flex-1 flex-wrap items-center gap-x-3 gap-y-2 px-1 lg:px-0">
            <div className="text-sm font-medium text-text" aria-live="polite">
              {total == null ? <Skeleton className="h-4 w-20" /> : `${total.toLocaleString('en-GB')} ${total === 1 ? 'course' : 'courses'}`}
            </div>
            <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
              <label className="flex items-center gap-2 text-sm text-muted">
                <span className="hidden sm:inline">Sort by</span>
                <NativeSelect value={filters.sort} onChange={(e) => set('sort', e.target.value)} className="h-10 w-[146px] rounded-full px-3 text-[13px] [&>span]:truncate [&>span]:whitespace-nowrap sm:w-44 sm:text-sm" aria-label="Sort by">
                  {SORTS.map(([v, l]) => (
                    <option key={v} value={v}>
                      {l}
                    </option>
                  ))}
                </NativeSelect>
              </label>
              <span aria-hidden className="hidden h-8 w-px bg-border sm:block" />
              <div className="flex rounded-full border border-border bg-surface p-0.5" role="group" aria-label="Layout">
                {(
                  [
                    ['grid', LayoutGrid],
                    ['list', List],
                  ] as const
                ).map(([v, Icon]) => (
                  <Button key={v} variant="ghost" size="icon-sm" aria-pressed={view === v} aria-label={`${v} view`} onClick={() => set('view', v === 'grid' ? undefined : v)} className={cn('size-9 rounded-full', view === v ? 'bg-primary-soft text-primary hover:bg-primary-soft' : 'text-muted')}>
                    <Icon />
                  </Button>
                ))}
              </div>
              <Button variant="secondary" size="sm" className="h-10 gap-1 rounded-full px-3 lg:hidden" onClick={() => setDrawer(true)}>
                <SlidersHorizontal /> Filters {active ? <Badge tone="primary">{active}</Badge> : null}
              </Button>
            </div>
          </div>
        </div>

        <div className="mt-6 lg:grid lg:grid-cols-[260px_minmax(0,1fr)] lg:gap-7">
          <aside className="hidden lg:block" aria-label="Filters">
            <div data-lenis-prevent className="sticky top-24 max-h-[calc(100dvh-7rem)] overflow-y-auto rounded-2xl border border-border/80 bg-surface p-5 shadow-sm">
              <div className="mb-4 flex items-center justify-between border-b border-border pb-4">
                <p className="inline-flex items-center gap-2 text-base font-semibold"><SlidersHorizontal className="size-4" aria-hidden /> Filters</p>
                {active ? (
                  <Button variant="link" size="sm" onClick={() => setParams(filters.q ? { q: filters.q } : {}, { replace: true })}>
                    Clear all
                  </Button>
                ) : null}
              </div>
              <Filters params={params} set={set} />
            </div>
          </aside>

          <div className="min-w-0">
            {chips.length ? (
              <div className={cn('mb-4 flex flex-wrap gap-1.5', !hasDesktopChips && 'lg:hidden')}>
                {chips.map(([k, label]) => (
                  <button key={k} type="button" onClick={() => set(k)} className={cn('inline-flex h-8 items-center gap-1.5 rounded-full border border-primary/30 bg-primary-soft pr-2 pl-3 text-[13px] font-medium text-primary-soft-text transition-colors hover:bg-primary-soft/70', k === 'category' && 'lg:hidden')} aria-label={`Remove filter ${label}`}>
                    {label} <X className="size-3.5" />
                  </button>
                ))}
              </div>
            ) : null}

            <div className={cn('transition-opacity duration-200', feed.isFetching && !feed.isFetchingNextPage && !feed.isLoading && 'opacity-60')}>
              {feed.error ? (
                <ErrorState message={(feed.error as Error).message} onRetry={() => void feed.refetch()} />
              ) : feed.isLoading || feed.isPlaceholderData ? (
                <div className={view === 'grid' ? 'grid grid-cols-[repeat(auto-fill,minmax(min(100%,232px),1fr))] gap-4' : 'grid gap-3'}>
                  {Array.from({ length: 8 }, (_, i) => (view === 'grid' ? <CatalogCourseCardSkeleton key={i} /> : <Skeleton key={i} className="h-36 rounded-lg" />))}
                </div>
              ) : !items.length ? (
                <EmptyState icon={<SearchX />} title="No courses match" body="Try fewer filters or a different search." action={<Button variant="secondary" onClick={() => setParams({}, { replace: true })}>Clear search and filters</Button>} />
              ) : view === 'grid' ? (
                <div className="stagger grid grid-cols-[repeat(auto-fill,minmax(min(100%,232px),1fr))] gap-4">
                  {items.map((c) => (
                    <CatalogCourseCard key={c.id} course={c} />
                  ))}
                </div>
              ) : (
                <div className="stagger grid gap-3">
                  {items.map((c) => (
                    <CourseRow key={c.id} course={c} showWishlist />
                  ))}
                </div>
              )}
              <div ref={sentinel} />
              {feed.isFetchingNextPage ? (
                <div className="mt-4 grid grid-cols-[repeat(auto-fill,minmax(min(100%,232px),1fr))] gap-4">
                  {Array.from({ length: 4 }, (_, i) => (
                    <CatalogCourseCardSkeleton key={i} />
                  ))}
                </div>
              ) : feed.hasNextPage ? (
                <div className="mt-6 text-center">
                  <Button variant="secondary" onClick={() => void feed.fetchNextPage()}>
                    Show more courses
                  </Button>
                </div>
              ) : null}
            </div>
          </div>
        </div>
      </div>

      <Dialog open={drawer} onOpenChange={setDrawer}>
        <DialogContent title="Filters" side="right">
          <div className="p-4">
            <Filters params={params} set={set} />
          </div>
          <div className="sticky bottom-0 flex gap-2 border-t border-border bg-surface p-4">
            <Button variant="secondary" className="flex-1" onClick={() => setParams(filters.q ? { q: filters.q } : {}, { replace: true })}>
              Clear
            </Button>
            <Button className="flex-1" onClick={() => setDrawer(false)}>
              Show {total ?? ''} courses
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
