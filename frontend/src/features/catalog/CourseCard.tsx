import { Clock, Layers, PlayCircle, Radio, Star } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { CourseThumb } from '@/components/ui/course-thumb'
import { Rating } from '@/components/ui/misc'
import { cn } from '@/lib/cn'
import { Skeleton } from '@/components/ui/skeleton'
import { duration, money } from '@/lib/format'
import { WishlistHeart } from '@/features/commerce/WishlistHeart'
import { InformationCourseCard } from '@/features/catalogue/cards'

import type { CourseCardData } from './api'
import { Link } from '@/lib/router'

export function Price({ price, className }: { price: CourseCardData['price']; className?: string }) {
  if (!price) return null
  if (price.free) return <span className={className}>Free</span>
  const list = price.list_minor ?? 0
  const now = price.sale_minor ?? list
  return (
    <span className={className}>
      <span className="font-semibold text-text tabular">{money(now, price.currency, price.exponent)}</span>
      {price.sale_minor != null ? <span className="ml-1.5 text-[13px] text-subtle line-through tabular">{money(list, price.currency, price.exponent)}</span> : null}
    </span>
  )
}

/** Name the clicked card's cover and title so they morph into the course page. */
function nameForMorph(e: React.MouseEvent<HTMLAnchorElement>) {
  const card = e.currentTarget
  card.querySelector<HTMLElement>('[data-morph=cover]')?.style.setProperty('view-transition-name', 'course-cover')
  card.querySelector<HTMLElement>('[data-morph=title]')?.style.setProperty('view-transition-name', 'course-title')
}

export function CourseCard({ course }: { course: CourseCardData }) {
  if (course.catalogue_only) return <InformationCourseCard course={course} />
  return (
    <div className="relative flex flex-col">
      <Link
        to={`/courses/${course.slug}`}
        onClick={nameForMorph}
        className="group flex flex-1 flex-col rounded-lg border border-border bg-surface p-2.5 shadow-sm transition-all hover:-translate-y-0.5 hover:border-border-strong hover:shadow"
      >
        <div className="relative" data-morph="cover">
          <CourseThumb src={course.thumbnail_url} title={course.title} category={course.category} />
          {course.student_count > 50 ? <Badge tone="warning" className="absolute top-2 left-2 bg-warning-soft/95 shadow-sm">Bestseller</Badge> : null}
        </div>
        <div className="flex flex-1 flex-col px-1 pt-3 pb-1">
          <h3 data-morph="title" className="line-clamp-2 text-[15px] leading-snug font-semibold tracking-tight text-text group-hover:text-primary">{course.title}</h3>
          <p className="mt-1 truncate text-[13px] text-muted">{course.instructors.join(', ')}</p>
          {course.recording_year ? <p className="mt-1 text-xs text-muted">{course.recording_year} recording</p> : null}
          <div className="mt-2">
            <Rating value={course.rating_avg} count={course.rating_count} />
          </div>
          <p className="mt-2 flex items-center gap-3 text-xs text-muted">
            <span className="inline-flex items-center gap-1">
              <Clock className="size-3.5" /> {duration(course.total_duration_sec)}
            </span>
            <span className="inline-flex items-center gap-1">
              <PlayCircle className="size-3.5" /> {course.lecture_count} lectures
            </span>
          </p>
          <div className="mt-auto flex items-end justify-between pt-3">
            <Price price={course.price} />
            {course.level && course.level !== 'all' ? <Badge tone="outline" className="capitalize">{course.level}</Badge> : null}
          </div>
        </div>
      </Link>
      <WishlistHeart courseId={course.id} slug={course.slug} title={course.title} className="absolute top-4 right-4 z-10" size="icon-sm" />
    </div>
  )
}

/** One badge on the cover, from real data only: a bestseller, otherwise a live course. */
function coverBadge(course: CourseCardData) {
  if (course.student_count > 50) return { label: 'Bestseller', live: false }
  if (course.delivery?.includes('live')) return { label: 'Live', live: true }
  return null
}

/** The catalogue card on "Explore courses": cover with a badge and wishlist heart, then
 * title, tutor, rating, length, and the price on its own tinted strip. */
export function CatalogCourseCard({ course }: { course: CourseCardData }) {
  const badge = coverBadge(course)
  const level = course.level && course.level !== 'all' ? course.level : null
  return (
    <div className="relative flex flex-col">
      <Link
        to={`/courses/${course.slug}`}
        onClick={nameForMorph}
        className="group flex flex-1 flex-col rounded-xl border border-border/80 bg-surface p-2 shadow-sm transition-[transform,box-shadow,border-color] duration-200 hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      >
        <div className="relative overflow-hidden rounded-lg" data-morph="cover">
          <CourseThumb src={course.thumbnail_url} title={course.title} category={course.category} className="rounded-lg" />
          {badge ? (
            <span className="absolute top-2.5 left-2.5 inline-flex items-center gap-1 rounded-md border border-primary/30 bg-surface/95 px-2 py-0.5 text-xs font-semibold text-primary shadow-sm">
              {badge.live ? <Radio className="size-3.5" aria-hidden /> : null}
              {badge.label}
            </span>
          ) : null}
        </div>
        <div className="flex flex-1 flex-col px-2 pt-3 pb-1">
          <h3 data-morph="title" className="line-clamp-2 text-[15px] leading-snug font-semibold tracking-tight text-text transition-colors group-hover:text-primary">{course.title}</h3>
          <p className="mt-0.5 truncate text-[13px] text-muted">{course.instructors.join(', ')}</p>
          <p className="mt-1.5 inline-flex items-center gap-1 text-[13px]" aria-label={course.rating_avg ? `Rated ${course.rating_avg.toFixed(1)} out of 5 from ${course.rating_count} reviews` : 'New course, not rated yet'}>
            {course.rating_avg ? (
              <>
                <Star className="size-3.5 fill-warning text-warning" aria-hidden />
                <span className="font-semibold text-text tabular">{course.rating_avg.toFixed(1)}</span>
                <span className="text-muted tabular">({course.rating_count.toLocaleString('en-GB')})</span>
              </>
            ) : (
              <span className="font-semibold text-warning">New</span>
            )}
          </p>
          <p className="mt-1.5 flex items-center gap-2.5 text-xs text-muted">
            <span className="inline-flex items-center gap-1">
              <Clock className="size-3.5" aria-hidden /> {duration(course.total_duration_sec)}
            </span>
            <span aria-hidden className="h-3 w-px bg-border-strong" />
            <span className="inline-flex items-center gap-1">
              <Layers className="size-3.5" aria-hidden /> {course.lecture_count} {course.lecture_count === 1 ? 'lesson' : 'lessons'}
            </span>
          </p>
          <div className="mt-auto pt-3">
            <div className="flex min-h-9 items-center justify-between gap-2 rounded-lg bg-primary-soft/55 px-3 py-1.5">
              <Price price={course.price} className="text-[15px] font-bold text-text" />
              {level ? <span className="rounded-full border border-primary/35 bg-surface/80 px-2.5 py-0.5 text-[11px] font-medium text-primary capitalize">{level}</span> : null}
            </div>
          </div>
        </div>
      </Link>
      <WishlistHeart courseId={course.id} slug={course.slug} title={course.title} className="absolute top-3.5 right-3.5 z-10" size="icon-sm" />
    </div>
  )
}

export function CatalogCourseCardSkeleton() {
  return (
    <div className="rounded-xl border border-border bg-surface p-2">
      <Skeleton className="aspect-video w-full rounded-lg" />
      <div className="space-y-2 px-2 pt-3 pb-1">
        <Skeleton className="h-4 w-11/12" />
        <Skeleton className="h-3 w-1/2" />
        <Skeleton className="h-3 w-2/5" />
        <Skeleton className="mt-3 h-9 w-full rounded-lg" />
      </div>
    </div>
  )
}

export function CourseCardSkeleton() {
  return (
    <div className="rounded-lg border border-border bg-surface p-2.5">
      <Skeleton className="aspect-video w-full" />
      <div className="space-y-2 px-1 pt-3 pb-1">
        <Skeleton className="h-4 w-11/12" />
        <Skeleton className="h-3 w-1/2" />
        <Skeleton className="h-3 w-2/5" />
        <Skeleton className="mt-4 h-5 w-16" />
      </div>
    </div>
  )
}

export function CourseGrid({ courses, loading, count = 8 }: { courses?: CourseCardData[]; loading?: boolean; count?: number }) {
  return (
    <div className={cn('grid grid-cols-1 gap-4 min-[480px]:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4', !loading && courses && 'stagger')}>
      {loading || !courses ? Array.from({ length: count }, (_, i) => <CourseCardSkeleton key={i} />) : courses.map((c) => <CourseCard key={c.id} course={c} />)}
    </div>
  )
}
