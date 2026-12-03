import { ArrowRight, Clock, PlayCircle, Star } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { defaultCourseCover } from '@/components/ui/course-thumb'
import type { CourseCardData } from '@/features/catalog/api'
import { cn } from '@/lib/cn'
import { duration, money } from '@/lib/format'
import { Link } from '@/lib/router'

/**
 * Expanding bento for the home page's featured courses (desktop only; smaller screens keep the
 * card grid). Courses sit in a grid of up to three columns. Hovering or keyboard-focusing a
 * course grows its column and its row while the others give way, and its details (rating,
 * lessons, length, price) unfold under the cover. The motion is deliberately calm: a gentle
 * ease-out with no overshoot, a modest size change, and a short hover intent so sweeping the
 * pointer across the grid does not set every tile moving. It works for any count the filters
 * return (1 to 6), and settles back on the resting course when the pointer leaves. Built on
 * CSS grid track transitions, so no animation library is needed. Reduced motion swaps instantly.
 */
const HOVER_INTENT_MS = 140 // the pointer must rest this long on a course before it opens
const LEAVE_MS = 250 // and the grid waits this long after the pointer leaves before resetting

export function CourseBento({ courses }: { courses: CourseCardData[] }) {
  const items = courses.slice(0, 6)
  const cols = Math.min(3, items.length)
  const rows = Math.ceil(items.length / cols)
  const rest = Math.min(items.length - 1, Math.floor(cols / 2)) // middle of the first row, like the reference
  const [picked, setPicked] = useState(rest)
  const open = Math.min(picked, items.length - 1) // a filter can shrink the list under the pointer
  const openCol = open % cols
  const openRow = Math.floor(open / cols)
  const template = (count: number, at: number, grow: string) => Array.from({ length: count }, (_, i) => (i === at ? grow : '1fr')).join(' ')

  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  /** Open course `i` after `wait` ms; any newer request (or leaving the tile) cancels it. */
  const openSoon = (i: number, wait: number) => {
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setPicked(i), wait)
  }
  const openNow = (i: number) => {
    window.clearTimeout(timer.current)
    setPicked(i)
  }

  return (
    <div
      className="grid gap-4 transition-[grid-template-columns,grid-template-rows] duration-[900ms] ease-[cubic-bezier(0.25,1,0.5,1)] motion-reduce:transition-none"
      style={{
        gridTemplateColumns: template(cols, openCol, cols > 1 ? '1.6fr' : '1fr'),
        gridTemplateRows: template(rows, openRow, rows > 1 ? '1.45fr' : '1fr'),
        height: rows > 1 ? 640 : 440,
      }}
      onMouseLeave={() => openSoon(rest, LEAVE_MS)}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) openNow(rest)
      }}
    >
      {items.map((course, i) => {
        const isOpen = i === open
        const price = course.price
        const fallback = defaultCourseCover(course.category, course.title)
        return (
          <Link
            key={course.id}
            to={`/courses/${course.slug}`}
            onMouseEnter={() => openSoon(i, HOVER_INTENT_MS)}
            onFocus={() => openNow(i)}
            className={cn(
              'group flex min-h-0 min-w-0 flex-col overflow-hidden rounded-2xl border bg-surface shadow-sm transition-[border-color,box-shadow] duration-300',
              isOpen ? 'border-primary/50 shadow-[0_24px_50px_-24px_rgba(30,37,45,0.55)]' : 'border-border',
            )}
          >
            <div className="relative min-h-0 flex-1 overflow-hidden bg-surface-2">
              <img
                src={course.thumbnail_url || fallback}
                alt=""
                loading="lazy"
                decoding="async"
                onError={(e) => {
                  if (!e.currentTarget.src.endsWith(fallback)) e.currentTarget.src = fallback
                }}
                className={cn(
                  // covers often carry their title at the top-left, so crop from there
                  'absolute inset-0 size-full origin-top-left object-cover object-[left_top] transition-[transform,filter] duration-[900ms] ease-[cubic-bezier(0.25,1,0.5,1)] motion-reduce:transition-none',
                  isOpen ? 'scale-[1.015] brightness-100' : 'scale-100 brightness-[0.95]',
                )}
              />
              {course.category ? (
                // top-right, open course only: the cover's own title and level sit on the left,
                // and a narrow closed tile has no room for a long category name
                <span
                  aria-hidden={!isOpen}
                  className={cn(
                    'absolute top-3 right-3 max-w-[calc(100%-1.5rem)] truncate rounded-full bg-surface/90 px-2.5 py-1 font-mono text-[10px] tracking-[0.14em] text-primary-soft-text uppercase shadow-sm backdrop-blur-sm transition-opacity duration-300',
                    isOpen ? 'opacity-100' : 'opacity-0',
                  )}
                >
                  {course.category}
                </span>
              ) : null}
            </div>

            <div className="px-4 pt-3 pb-4">
              <h3 className={cn('font-semibold tracking-[-0.01em] text-text transition-colors group-hover:text-primary', isOpen ? 'line-clamp-2 text-[17px] leading-snug' : 'line-clamp-1 text-[14px]')}>{course.title}</h3>
              {/* details unfold only on the open course (0fr -> 1fr row); still read by screen readers */}
              <div className={cn('grid transition-[grid-template-rows] duration-700 ease-[cubic-bezier(0.25,1,0.5,1)] motion-reduce:transition-none', isOpen ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]')}>
                <div className="min-h-0 overflow-hidden">
                  <div className={cn('transition-opacity duration-500', isOpen ? 'opacity-100 delay-200' : 'opacity-0')}>
                    {course.instructors.length ? <p className="mt-1 truncate text-[12.5px] text-muted">{course.instructors.join(', ')}</p> : null}
                    {course.catalogue_only ? null : (
                      <div className="mt-2.5 flex flex-wrap items-center gap-2.5 text-[12px] text-muted">
                        {course.rating_avg ? (
                          <span className="flex items-center gap-1">
                            <Star className="size-3.5 fill-warning text-warning" />
                            <span className="font-semibold text-text">{course.rating_avg.toFixed(1)}</span>
                            {course.rating_count ? <span className="text-subtle">({course.rating_count.toLocaleString()})</span> : null}
                          </span>
                        ) : (
                          <span className="font-semibold text-text">New</span>
                        )}
                        <span className="h-3 w-px bg-border" aria-hidden />
                        <span className="flex items-center gap-1">
                          <PlayCircle className="size-3.5" /> {course.lecture_count} lessons
                        </span>
                        <span className="h-3 w-px bg-border" aria-hidden />
                        <span className="flex items-center gap-1">
                          <Clock className="size-3.5" /> {duration(course.total_duration_sec)}
                        </span>
                      </div>
                    )}
                    <div className="mt-3 flex items-center justify-between border-t border-border pt-3">
                      <span className="text-[18px] font-semibold tracking-tight text-text tabular">
                        {course.catalogue_only ? <span className="text-[12.5px] font-normal text-muted">Course information</span> : !price ? '' : price.free ? 'Free' : money(price.sale_minor ?? price.list_minor ?? 0, price.currency, price.exponent)}
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-primary">
                        View course <ArrowRight className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" />
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </Link>
        )
      })}
    </div>
  )
}
