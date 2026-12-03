import { type Bundle, useBundles } from '@/features/corporate/api'
import { BuyBundle } from '@/features/corporate/BasketDialog'
import { useIsOrgAdmin } from '@/features/org/api'
import { useMe } from '@/features/identity/auth'
import { CourseBento } from '@/features/catalog/CourseBento'
import { DeliveryTabs } from '@/features/catalog/DeliveryTabs'
import { ArrowRight, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, Clock, Package, PlayCircle, Star } from 'lucide-react'
import { Fragment, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'

import { Navigate, useLocation } from 'react-router-dom'

import heroEagle from '@/assets/brand/hero-eagle-leadership.png'
import membershipStage from '@/assets/brand/membership-stage.webp'
import { BlurText } from '@/components/art/blur-text'
import { DuneBackdrop, RingsBackdrop } from '@/components/art/section-backdrops'
import { HeroIntro } from '@/components/home/HeroIntro'
import { SectionEyebrow } from '@/components/home/SectionEyebrow'
import { WhatsNewBanner } from '@/components/home/WhatsNewBanner'
import { CategoryCard } from '@/components/catalog/CategoryCard'
import { FeaturedProgrammes } from '@/features/catalogue/FeaturedProgrammes'
import { HomeInformationCourseCard } from '@/features/catalogue/cards'
import { DirectionAwareCover } from '@/components/ui/direction-aware-cover'
import { PackageCard } from '@/components/PackageCard'
import { Button } from '@/components/ui/button'
import { Avatar } from '@/components/ui/avatar'
import { CountUp } from '@/components/ui/count-up'
import { CourseThumb } from '@/components/ui/course-thumb'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Menu, MenuContent, MenuItem, MenuTrigger } from '@/components/ui/menu'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { StarBorder } from '@/components/ui/star-border'
import { useCashPackages, useSubscriptionPlans } from '@/features/b2c/api'
import { type CourseCardData, useCatalogStats, useCategories, useCourses, usePlans } from '@/features/catalog/api'
import { usePublicSettings } from '@/features/platform/api'
import { cn } from '@/lib/cn'
import { duration, money } from '@/lib/format'
import { reducedMotion } from '@/lib/motion'
import { scrollToAnchor } from '@/lib/smooth-scroll'
import { Link } from '@/lib/router'

/** Evidrise-style full-bleed hero. Custom LearnHub artwork supplied by the user. */
const HERO_SRC = heroEagle
const TRANSPARENT_PIXEL = 'data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs='

function Hero() {
  const [ready, setReady] = useState(false)
  const [videoOpen, setVideoOpen] = useState(false)
  const { data: stats } = useCatalogStats()
  // Enrolment total (sum of per-course student_count), labelled accurately — not a
  // unique-learner count. Hidden if the figure is unavailable.
  const enrolmentsLine = stats?.enrollments ? `${stats.enrollments.toLocaleString('en-GB')} enrolments · ` : ''
  useEffect(() => {
    const t = window.setTimeout(() => setReady(true), 80)
    return () => window.clearTimeout(t)
  }, [])
  return (
    <section id="hero" aria-label="LearnHub" className="relative -mt-[calc(4rem+1px)] w-full overflow-hidden bg-[#1f262e] lg:h-[calc(100svh+1px)] lg:min-h-[600px]">
      {/* Desktop (lg+): full-bleed artwork with the copy overlaid to the left. */}
      <picture>
        {/* A media source prevents phones from downloading the 2 MB desktop artwork. */}
        <source media="(min-width: 1024px)" srcSet={HERO_SRC} />
        <img
          src={TRANSPARENT_PIXEL}
          width={1717}
          height={916}
          alt=""
          fetchPriority="high"
          decoding="async"
          // Soften the outer edges into the charcoal background so the artwork blends in rather
          // than reading as a boxed rectangle; the subject (centre-right) stays fully crisp.
          style={{
            WebkitMaskImage: 'radial-gradient(135% 130% at 60% 45%, #000 72%, transparent 100%)',
            maskImage: 'radial-gradient(135% 130% at 60% 45%, #000 72%, transparent 100%)',
          }}
          className={cn('absolute inset-0 hidden h-full w-full object-cover object-center transition-opacity duration-[650ms] ease-out lg:block', ready ? 'opacity-100' : 'opacity-0')}
        />
      </picture>
      {/* Light charcoal veil only for text contrast: the artwork's own left is already a smooth
          dark gradient matching the reference, so the veil stays gentle and clears early — just
          enough for the white copy to read, without turning the left into a separate dark panel. */}
      <div aria-hidden className="pointer-events-none absolute inset-0 hidden bg-[linear-gradient(90deg,rgba(31,38,46,0.52)_0%,rgba(31,38,46,0.32)_28%,rgba(31,38,46,0.08)_56%,transparent_72%)] lg:block" />
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 hidden h-1/3 bg-[linear-gradient(to_top,rgba(31,38,46,0.72),transparent)] lg:block" />

      <div className="absolute inset-0 z-10 hidden flex-col justify-center px-10 py-12 lg:flex lg:px-42 lg:py-16">
        <div className="stagger w-full max-w-[620px]">
          <SectionEyebrow className="font-medium text-white">LearnHub</SectionEyebrow>
          <h1 className="mt-4 text-[clamp(44px,5.4vw,60px)] leading-[1.1] font-bold tracking-tight text-white">
            <BlurText text="Learn without limits," className="block" />
            <BlurText text="built for real work." delay={0.35} className="block font-semibold text-primary" />
          </h1>
          <p className="mt-5 max-w-[440px] text-[15px] leading-relaxed text-white/80">High-quality courses from industry experts, with certificates your whole team can keep up with. Buy what you need, or subscribe for everything.</p>
          <div className="mt-8 flex flex-wrap items-center gap-2.5">
            <StarBorder>
              <Button size="lg" className="min-w-[9.5rem] rounded-full" asChild>
                <Link to="/courses">View courses</Link>
              </Button>
            </StarBorder>
            <Button size="lg" className="min-w-[9.5rem] rounded-full border border-white/30 bg-white/10 text-white hover:bg-white/20" onClick={() => setVideoOpen(true)}>
              <PlayCircle className="size-4 text-primary" /> Watch video
            </Button>
          </div>
          <p className="mt-5 font-mono text-[9.5px] tracking-[0.2em] text-white/55 uppercase">{enrolmentsLine}CPD certificates · Compliance training for teams</p>
        </div>
      </div>

      {/* Mobile + tablet (below lg): the SAME charcoal eagle-leadership scene as the desktop
          hero, fitted to the phone. The copy sits above the artwork, which is shown whole
          (never cropped) at full width so nothing is lost. The wrapper background equals the
          artwork's own dark charcoal (#1f262e, same as the desktop section) and a short top
          mask-fade melts the image's top edge into it, so the copy area and the illustration
          read as one continuous scene with no visible box or seam. Top padding clears the
          fixed header so the eyebrow is never tucked under it. */}
      <div className="relative flex flex-col bg-[#1f262e] lg:hidden">
        <div className="flex flex-col items-center px-5 pt-20 text-center sm:px-6 sm:pt-24">
          <div className="stagger flex w-full max-w-md flex-col items-center">
            <SectionEyebrow className="font-medium text-white">LearnHub</SectionEyebrow>
            <h1 className="mt-4 text-[clamp(30px,7.5vw,44px)] leading-[1.12] font-bold tracking-tight text-white">
              <BlurText text="Learn without limits," className="block" />
              <BlurText text="built for real work." delay={0.35} className="block font-semibold text-primary" />
            </h1>
            <p className="mt-4 max-w-sm text-[13.5px] leading-relaxed text-white/80">High-quality courses from industry experts, with certificates your whole team can keep up with. Buy what you need, or subscribe for everything.</p>
            <div className="mt-7 flex w-full max-w-xs flex-col gap-3">
              <Button size="lg" className="w-full rounded-full" asChild>
                <Link to="/courses">View courses</Link>
              </Button>
              <Button size="lg" className="w-full rounded-full border border-white/30 bg-white/10 text-white hover:bg-white/20" onClick={() => setVideoOpen(true)}>
                <PlayCircle className="size-4 text-primary" /> Watch video
              </Button>
            </div>
            {/* Same supporting stat line the desktop hero shows, so mobile loses no content. */}
            <p className="mt-6 font-mono text-[10px] tracking-[0.2em] text-white/55 uppercase">{enrolmentsLine}CPD certificates · Compliance training for teams</p>
          </div>
        </div>
        {/* The desktop eagle-leadership artwork (HERO_SRC), shown whole at phone width — the
            landscape image keeps its natural aspect, so the eagle and laptop are never cut off.
            A short top mask-fade blends the image's dark top edge into the matching wrapper. */}
        <div className="relative mt-3 w-full overflow-hidden [mask-image:linear-gradient(to_bottom,transparent_0,#000_40px)] [-webkit-mask-image:linear-gradient(to_bottom,transparent_0,#000_40px)]">
          <img src={HERO_SRC} width={1672} height={941} alt="" fetchPriority="high" decoding="async" className="block w-full" />
        </div>
      </div>

      {/* Shared intro clip, opened by either "Watch video" button. */}
      <Dialog open={videoOpen} onOpenChange={setVideoOpen}>
        <DialogContent title="Watch the LearnHub intro" description="A short look at how LearnHub works." className="max-w-3xl">
          <div className="relative overflow-hidden rounded-lg bg-black">
            <video src="https://ik.imagekit.io/bmjbddbgyi/evidrise-reveal-v6.mp4?tr=orig-true" controls autoPlay playsInline className="aspect-video w-full" preload="metadata">
              Your browser cannot play this video.
            </video>
            {/* 40% charcoal shade over the clip. */}
            <div aria-hidden className="pointer-events-none absolute inset-0 bg-[rgba(31,38,46,0.4)]" />
          </div>
        </DialogContent>
      </Dialog>

      <a href="#categories" aria-label="Scroll to categories" className="absolute bottom-6 left-1/2 z-10 hidden -translate-x-1/2 flex-col items-center gap-2 text-white/70 transition-colors hover:text-white lg:flex">
        <span className="h-9 w-px bg-white/40" aria-hidden />
        <span className="font-mono text-[9px] tracking-[0.3em] uppercase">Scroll</span>
      </a>
    </section>
  )
}

type Category = NonNullable<ReturnType<typeof useCategories>['data']>[number]

/**
 * Horizontal category carousel: a scroll-snap track (three cards on desktop, two on tablet,
 * one-plus-a-peek on phones) that you swipe, or step through with the side arrows and the
 * page dots. Motion is user-triggered only and drops to an instant jump under reduced motion.
 */
function CategoryCarousel({ items }: { items: Category[] }) {
  const track = useRef<HTMLDivElement>(null)
  const touchStart = useRef<{ x: number; y: number; page: number } | null>(null)
  const [page, setPage] = useState(0)
  const [stops, setStops] = useState([0])
  const pages = stops.length

  useEffect(() => {
    const el = track.current
    if (!el) return
    const measure = () => {
      const max = el.scrollWidth - el.clientWidth
      const left = el.getBoundingClientRect().left
      const nextStops = max <= 1
        ? [0]
        : Array.from(el.children, (child) => {
            const x = (child as HTMLElement).getBoundingClientRect().left - left + el.scrollLeft
            return Math.round(Math.min(max, Math.max(0, x)))
          }).filter((x, i, all) => i === 0 || Math.abs(x - all[i - 1]!) > 2)
      setStops((current) => current.length === nextStops.length && current.every((x, i) => x === nextStops[i]) ? current : nextStops)
      let nearest = 0
      for (let i = 1; i < nextStops.length; i += 1) {
        if (Math.abs(nextStops[i]! - el.scrollLeft) < Math.abs(nextStops[nearest]! - el.scrollLeft)) nearest = i
      }
      setPage(nearest)
    }
    measure()
    el.addEventListener('scroll', measure, { passive: true })
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => {
      el.removeEventListener('scroll', measure)
      ro.disconnect()
    }
  }, [items])

  const goTo = (i: number) => {
    const el = track.current
    if (!el) return
    const next = Math.min(pages - 1, Math.max(0, i))
    el.scrollTo({ left: stops[next] ?? 0, behavior: reducedMotion() ? 'auto' : 'smooth' })
  }

  const onTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    const touch = e.touches[0]
    if (touch) touchStart.current = { x: touch.clientX, y: touch.clientY, page }
  }

  const onTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    const start = touchStart.current
    const touch = e.changedTouches[0]
    touchStart.current = null
    if (!start || !touch) return
    const dx = start.x - touch.clientX
    const dy = start.y - touch.clientY
    if (Math.abs(dx) >= 36 && Math.abs(dx) > Math.abs(dy)) goTo(start.page + (dx > 0 ? 1 : -1))
  }

  return (
    <div className="mt-10">
      {/* Arrows live in this row so top-1/2 centres them on the cards, not the dots below. */}
      <div className="relative sm:px-16">
        <button
          type="button"
          onClick={() => goTo(page - 1)}
          disabled={page === 0}
          aria-label="Previous categories"
          className="absolute top-1/2 left-0 z-10 hidden size-10 -translate-y-1/2 items-center justify-center rounded-full border border-border bg-surface text-text shadow-md transition-all duration-200 hover:border-primary/40 hover:text-primary disabled:pointer-events-none disabled:opacity-40 sm:flex"
        >
          <ChevronLeft className="size-5" />
        </button>
        <button
          type="button"
          onClick={() => goTo(page + 1)}
          disabled={page >= pages - 1}
          aria-label="Next categories"
          className="absolute top-1/2 right-0 z-10 hidden size-10 -translate-y-1/2 items-center justify-center rounded-full border border-border bg-surface text-text shadow-md transition-all duration-200 hover:border-primary/40 hover:text-primary disabled:pointer-events-none disabled:opacity-40 sm:flex"
        >
          <ChevronRight className="size-5" />
        </button>

        <div
          ref={track}
          role="group"
          aria-roledescription="carousel"
          aria-label="Course categories"
          tabIndex={0}
          data-lenis-prevent
          data-lenis-prevent-touch
          onTouchStart={onTouchStart}
          onTouchEnd={onTouchEnd}
          className="flex touch-pan-x snap-x snap-mandatory gap-4 overflow-x-auto overscroll-x-contain pb-1 [-ms-overflow-style:none] [scrollbar-width:none] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring [&::-webkit-scrollbar]:hidden"
        >
          {items.map((c) => (
            <div key={c.id} className="shrink-0 basis-[82%] snap-start sm:basis-[calc((100%-1rem)/2)] lg:basis-[calc((100%-2rem)/3)]">
              <CategoryCard c={c} />
            </div>
          ))}
        </div>
      </div>

      {pages > 1 ? (
        <div className="mt-6 flex justify-center gap-1">
          {Array.from({ length: pages }, (_, i) => (
            <button
              key={i}
              type="button"
              onClick={() => goTo(i)}
              aria-label={`Go to page ${i + 1} of ${pages}`}
              aria-current={i === page}
              className="group grid place-items-center p-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <span className={cn('h-2 rounded-full transition-all duration-300 ease-out', i === page ? 'w-6 bg-primary' : 'w-2 bg-primary/25 group-hover:bg-primary/50')} />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}

/**
 * Drifting row (Categories, Courses): one straight row of cards drifting in a seamless loop,
 * like a logo strip, with side arrows and one dot per item to step through it. Hovering or
 * keyboard-focusing the row pauses the drift; the card under the pointer (or with focus)
 * lifts slightly while the others dim. The list is repeated until one copy is wider than the
 * widest screen, then doubled so the loop wraps seamlessly. The drift runs on
 * requestAnimationFrame (not a CSS animation) so an arrow or dot can glide the row to an
 * exact card; it stops while the row is off screen. Only the first pass of real items is in
 * the tab order and read by screen readers, so every item is one link and one tab stop.
 * `reverse` drifts left to right; `secondsPerCard` sets the pace. Callers keep a still
 * layout for reduced motion.
 */
function DriftRow<T>({
  items,
  keyOf,
  nameOf,
  render,
  label,
  slotClassName,
  arrowInset = ['left-0', 'right-0'],
  secondsPerCard = 6,
  reverse = false,
}: {
  items: T[]
  keyOf: (item: T) => string | number
  nameOf: (item: T) => string
  render: (item: T) => ReactNode
  label: string // e.g. "categories": used for the group and arrow labels
  slotClassName: string // width of one card slot, including its right gap
  arrowInset?: [string, string]
  secondsPerCard?: number
  reverse?: boolean
}) {
  const repeats = Math.max(1, Math.ceil(10 / Math.max(1, items.length)))
  const pass = Array.from({ length: repeats }, () => items).flat()
  const seconds = Math.max(30, pass.length * secondsPerCard) // one full pass per this many seconds
  const direction = reverse ? -1 : 1
  const n = items.length
  const row = useRef<HTMLDivElement>(null)
  const offset = useRef(0) // px drifted, always within [0, one pass)
  const glide = useRef(0) // px still to travel from an arrow or dot press
  const paused = useRef({ hover: false, focus: false, offscreen: false })
  const [active, setActive] = useState(0)

  /** Width of one card slot (card + gap), read from the first slot. */
  const slotWidth = () => (row.current?.firstElementChild as HTMLElement | null)?.offsetWidth ?? 0

  useEffect(() => {
    const el = row.current
    if (!el) return
    let frame = 0
    let last = performance.now()
    let shown = -1
    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000)
      last = now
      const slot = slotWidth()
      const passWidth = slot * pass.length
      if (passWidth > 0) {
        const p = paused.current
        let advance = p.hover || p.focus || p.offscreen ? 0 : (direction * passWidth * dt) / seconds
        if (glide.current !== 0) {
          // ease out: cover a share of the remaining distance each frame, snap when close
          const move = Math.abs(glide.current) < 0.5 ? glide.current : glide.current * Math.min(1, dt * 9)
          glide.current -= move
          advance += move
        }
        offset.current = (((offset.current + advance) % passWidth) + passWidth) % passWidth
        el.style.transform = `translate3d(${-offset.current}px,0,0)`
        const index = Math.round(offset.current / slot) % n
        if (index !== shown) {
          shown = index
          setActive(index)
        }
      }
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    const io = new IntersectionObserver(([entry]) => {
      paused.current.offscreen = !entry?.isIntersecting
    })
    io.observe(el)
    return () => {
      cancelAnimationFrame(frame)
      io.disconnect()
    }
  }, [n, pass.length, seconds, direction])

  /** Glide so the card at slot `target` (counted from the current drift) sits at the left edge. */
  const glideToSlot = (target: number) => {
    const slot = slotWidth()
    if (slot) glide.current = target * slot - (offset.current + glide.current)
  }
  const step = (dir: 1 | -1) => {
    const slot = slotWidth()
    if (!slot) return
    const at = (offset.current + glide.current) / slot
    glideToSlot(dir > 0 ? Math.floor(at + 0.05) + 1 : Math.ceil(at - 0.05) - 1)
  }
  const goTo = (k: number) => {
    const slot = slotWidth()
    if (!slot) return
    const at = Math.round((offset.current + glide.current) / slot)
    let diff = (((k - at) % n) + n) % n
    if (diff > n / 2) diff -= n // take the shorter way round
    glideToSlot(at + diff)
  }

  const arrow = 'absolute top-1/2 z-10 flex size-9 -translate-y-1/2 items-center justify-center rounded-full border border-border bg-surface text-text shadow-md transition-all duration-200 hover:border-primary/40 hover:text-primary active:scale-95 sm:size-10'
  return (
    <div>
      <div
        className="relative"
        onPointerEnter={() => (paused.current.hover = true)}
        onPointerLeave={() => (paused.current.hover = false)}
        // keyboard focus pauses the drift; a mouse click on an arrow does not
        onFocus={(e) => (paused.current.focus = (e.target as HTMLElement).matches(':focus-visible'))}
        onBlur={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) paused.current.focus = false
        }}
      >
        <button type="button" onClick={() => step(-1)} aria-label={`Previous ${label}`} className={cn(arrow, arrowInset[0])}>
          <ChevronLeft className="size-5" />
        </button>
        <button type="button" onClick={() => step(1)} aria-label={`Next ${label}`} className={cn(arrow, arrowInset[1])}>
          <ChevronRight className="size-5" />
        </button>
        <div
          role="group"
          aria-label={label.charAt(0).toUpperCase() + label.slice(1)}
          className="group/marquee overflow-hidden py-3 [mask-image:linear-gradient(to_right,transparent,black_6%,black_94%,transparent)]"
        >
          <div ref={row} className="flex w-max items-stretch will-change-transform">
            {[0, 1].map((copy) =>
              pass.map((item, i) => {
                const real = copy === 0 && i < items.length
                return (
                  <div
                    key={`${copy}-${i}`}
                    aria-hidden={real ? undefined : true}
                    inert={!real}
                    className={cn(
                      'flex shrink-0 pr-4 transition-[opacity,transform] duration-300 ease-out group-hover/marquee:opacity-60 group-has-[:focus-visible]/marquee:opacity-60 hover:!opacity-100 hover:-translate-y-1.5 has-[:focus-visible]:!opacity-100 has-[:focus-visible]:-translate-y-1.5 [&>*]:w-full',
                      slotClassName,
                    )}
                  >
                    {render(item)}
                  </div>
                )
              }),
            )}
          </div>
        </div>
      </div>

      {n > 1 ? (
        <div className="mt-5 flex flex-wrap justify-center gap-1">
          {items.map((item, i) => (
            <button
              key={keyOf(item)}
              type="button"
              onClick={() => goTo(i)}
              aria-label={`Show ${nameOf(item)}`}
              aria-current={i === active}
              className="group grid place-items-center p-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
            >
              <span className={cn('h-2 rounded-full transition-all duration-300 ease-out', i === active ? 'w-6 bg-primary' : 'w-2 bg-primary/25 group-hover:bg-primary/50')} />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}

/** Categories drift right to left, as before. */
function CategoryMarquee({ items }: { items: Category[] }) {
  return (
    <div className="mt-10">
      <DriftRow items={items} keyOf={(c) => c.id} nameOf={(c) => c.name} render={(c) => <CategoryCard c={c} />} label="course categories" slotClassName="w-64 sm:w-80" />
    </div>
  )
}

/** Evidrise-style "Browse by category": editorial header + large cards + decorative rings. */
function CategorySection() {
  const { data, error, isLoading, refetch } = useCategories()
  const [still] = useState(reducedMotion) // reduced motion: the swipe carousel, no drifting rows
  return (
    <section id="categories" className="relative scroll-mt-20 overflow-hidden bg-[#f3eae5] dark:bg-surface-2">
      <RingsBackdrop />
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-16">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-none">
            <SectionEyebrow>Browse by category</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-text">
              Every discipline, one way of learning.
            </h2>
            <p className="mt-4 text-muted">Find the right track for where you want to go: real skills, assessed and certified.</p>
          </div>
          <Button variant="secondary" size="lg" asChild className="shrink-0 rounded-full border-primary/40">
            <Link to="/courses" state={{ returnTo: '/#categories' }}>
              All courses <ArrowRight className="size-4 text-primary" />
            </Link>
          </Button>
        </div>

        {error && !data ? (
          <div className="mt-10 rounded-2xl border border-border bg-surface/80">
            <ErrorState message={error.message} onRetry={() => void refetch()} />
          </div>
        ) : isLoading || !data ? (
          <div className="mt-10 flex gap-4 overflow-hidden">
            {Array.from({ length: 3 }, (_, i) => (
              <Skeleton key={i} className="h-40 shrink-0 basis-[82%] rounded-2xl sm:basis-[calc((100%-1rem)/2)] lg:basis-[calc((100%-2rem)/3)]" />
            ))}
          </div>
        ) : still ? (
          <CategoryCarousel items={data} />
        ) : (
          <CategoryMarquee items={data} />
        )}
      </div>
    </section>
  )
}

const MEMBERSHIP_FEATURES = {
  // The explorer starter-courses line is derived from the real catalogue (see Membership
  // below), so this fixed list omits it — it would otherwise drift from the seed.
  explorer: ['Weekly learning digest', 'Community reading room', 'Progress tracking'],
  practitioner: ['Every course and programme', 'Graded capstone projects', 'Verified certificates', 'Live critique sessions', 'Downloadable evidence packs'],
  teams: ['Everything in Practitioner', 'Seat management and SSO', 'Team progress analytics', 'Private cohort pathways', 'Dedicated success lead'],
}

/** Membership prices and trials use the same personal plans as Subscription. */
function useIsCompanyMember() {
  return !!useMe().data?.memberships.length
}

function CompanyBundleCard({ b, index, company }: { b: Bundle; index: number; company: boolean }) {
  const buyer = useIsOrgAdmin()
  const normal = b.courses.reduce((n, c) => n + (c.normal_price_minor ?? 0), 0) / Math.max(1, b.courses.length)
  const save = normal > b.seat_price_minor ? Math.round((1 - b.seat_price_minor / normal) * 100) : 0
  return (
    <article className="flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm">
      <div className="relative aspect-[16/9] overflow-hidden bg-surface-2">
        <img src={FEATURED_PHOTOS[(index + 2) % FEATURED_PHOTOS.length]} alt="" loading="lazy" decoding="async" className="h-full w-full object-cover object-center" />
        {save ? <span className="absolute top-3 left-3 rounded-full bg-primary/90 px-2.5 py-1 font-mono text-[10px] tracking-[0.1em] text-on-primary uppercase shadow-sm">Save {save}%</span> : null}
      </div>
      <div className="flex flex-1 flex-col p-5">
        <h3 className="text-base leading-[1.35] font-semibold tracking-[-0.01em] text-text">{b.title}</h3>
        {b.description ? <p className="mt-1.5 line-clamp-2 text-sm leading-relaxed text-muted">{b.description}</p> : null}
        <p className="mt-4 text-xs font-medium tracking-wide text-muted uppercase">{b.courses.length} courses in this bundle</p>
        <ul className="mt-2 grid gap-2 text-sm">
          {b.courses.slice(0, 4).map((c) => (
            <li key={c.course_id}>
              <Link to={`/courses/${c.slug}`} className="flex items-center gap-2 text-text transition-colors duration-150 hover:text-primary">
                <CheckCircle2 className="size-4 shrink-0 text-primary" /> <span className="truncate underline-offset-2 hover:underline">{c.title}</span>
              </Link>
            </li>
          ))}
          {b.courses.length > 4 ? <li className="text-xs text-muted">and {b.courses.length - 4} more</li> : null}
        </ul>
        <div className="mt-auto flex items-baseline gap-2 pt-4">
          <span className="text-2xl font-bold tracking-tight text-text tabular">{money(b.seat_price_minor, 'GBP', 2)}</span>
          <span className="text-sm text-muted">per seat</span>
        </div>
        {buyer ? (
          <BuyBundle bundle={b} label="Choose courses and seats" className="mt-4 h-10 w-full rounded-full" />
        ) : (
          <p className="mt-4 text-xs text-muted">{company ? 'Your company admin can buy this bundle for the team.' : 'For company teams: seats split between the courses.'}</p>
        )}
      </div>
    </article>
  )
}

function CompanyOffers({ bundles, company }: { bundles: Bundle[]; company: boolean }) {
  // The 3D cover-flow is the default; reduced motion (or one bundle) keeps the calmer grid.
  if (reducedMotion() || bundles.length < 3) {
    return (
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {bundles.map((b, i) => (
          <CompanyBundleCard key={b.id} b={b} index={i} company={company} />
        ))}
      </div>
    )
  }
  return (
    <Coverflow
      label="Course bundles"
      itemNoun="bundle"
      interactive
      fill
      sides={1}
      maxWidth="max-w-5xl"
      cardWidth="w-[calc(100vw-32px)] max-w-[336px] sm:w-[396px] sm:max-w-none"
      stageHeight="h-[510px] sm:h-[520px]"
      slides={bundles.map((b, i) => ({ key: b.id, label: b.title, content: <CompanyBundleCard b={b} index={i} company={company} /> }))}
    />
  )
}

function CompanyBundlesSection() {
  const { data } = useBundles()
  const company = useIsCompanyMember()
  if (!data?.length) return null // nothing on sale: no empty promise on the home page
  return (
      <section id="sales" className="relative scroll-mt-20 overflow-hidden bg-[#1e252d]">
        <DuneBackdrop />
        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-none">
              <SectionEyebrow className="text-white">Offers</SectionEyebrow>
              <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-white">
                Course bundles, priced like a decision.
              </h2>
              <p className="mt-4 text-white/70">Courses that belong together, one lower seat price. Split the seats between them however your team needs.</p>
            </div>
          </div>
          <div className="mt-10">
            <CompanyOffers bundles={data} company={company} />
          </div>
        </div>
      </section>
  )
}

function Membership() {
  const company = useIsCompanyMember()
  const { data, isLoading } = usePlans()
  const { data: free } = useCourses({ price: 'free', limit: 1 }, true, false)
  const personalPlans = useSubscriptionPlans()
  const team = data?.find((p) => p.audience === 'team')
  const [yearly, setYearly] = useState(true)
  const personal = personalPlans.data?.find((p) => p.interval === (yearly ? 'year' : 'month'))
  // Real starter-course count, derived from the live catalogue so it never drifts from
  // the actual free courses on the site.
  const starterLine = free?.total ? `${free.total === 1 ? '1 starter course' : `${free.total} starter courses`}` : 'Starter courses included'

  const practitioner = personal
    ? yearly
      ? { price: money(personal.amount_minor, personal.currency), unit: '/year', note: personal.trial_days ? `Includes a ${personal.trial_days}-day trial.` : 'billed annually · no trial' }
      : { price: money(personal.amount_minor, personal.currency), unit: '/month', note: personal.trial_days ? `Includes a ${personal.trial_days}-day trial.` : 'billed monthly · no trial' }
    : null
  // Real team price when the plan is in the data; a genuine "contact sales" state otherwise
  // (never an empty box). While plans are still loading we leave price undefined so the card
  // shows its skeleton rather than flashing "Custom" before the real figure arrives.
  const teams = team
    ? { price: money(team.amount_minor, team.currency, team.exponent), unit: '/seat · year', note: 'From 5 seats' }
    : { price: isLoading ? undefined : 'Custom', unit: '', note: isLoading ? '' : 'Billed per seat · from 5 seats' }

  const tiers = [
    { name: 'Explorer', tagline: 'For getting your bearings.', price: 'Free', unit: '', note: '', features: [starterLine, ...MEMBERSHIP_FEATURES.explorer], cta: 'Start free', to: '/signup', featured: false, badge: '' },
    { name: 'Practitioner', tagline: 'For the work you are doing now.', price: practitioner?.price ?? (personalPlans.isLoading ? undefined : 'Unavailable'), unit: practitioner?.unit, note: practitioner?.note, features: MEMBERSHIP_FEATURES.practitioner, cta: 'View subscriptions', to: '/subscription', featured: true, badge: 'Most chosen' },
    { name: 'Teams', tagline: 'For groups building together.', price: teams?.price, unit: teams?.unit, note: teams?.note, features: MEMBERSHIP_FEATURES.teams, cta: 'Talk to us', to: '/plans', featured: false, badge: '' },
  ]

  if (company) return null
  return (
    // Rounded panel like Why LearnHub, inset on the page colour of Tutors (above).
    <div className="bg-[#f3eae5] px-3 py-3 dark:bg-surface sm:px-6 sm:py-4">
    <section id="membership" className="relative isolate scroll-mt-20 overflow-hidden rounded-[28px] bg-[#f3e6d8] shadow-[0_24px_60px_-36px_rgba(120,70,30,0.45)]">
      {/* Cream podium stage (custom artwork). Below xl it simply covers the section. From xl the
          photo is drawn at full width (3:1) inside a 1600px stage, and the three cards are sized
          and placed in container units (cqw) so each one stands on its own podium: the small
          ones sit at 24.7% and 75.3% of the photo, the large one at 50%. */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="relative mx-auto size-full max-w-[1600px] @container">
          <img src={membershipStage} alt="" width={2172} height={724} loading="lazy" decoding="async" className="absolute inset-0 size-full object-cover object-[center_88%] xl:top-auto xl:h-auto" />
          {/* xl: the photo's top edge (33.3cqw above the bottom) melts into the section colour;
              past 1600px its sides do too */}
          <div className="absolute inset-x-0 hidden bg-gradient-to-b from-[#f3e6d8] to-transparent xl:block" style={{ bottom: 'calc(100cqw / 3 - 8cqw)', height: '8cqw' }} />
          <div className="absolute inset-y-0 left-0 hidden w-32 bg-gradient-to-r from-[#f3e6d8] to-transparent min-[1600px]:block" />
          <div className="absolute inset-y-0 right-0 hidden w-32 bg-gradient-to-l from-[#f3e6d8] to-transparent min-[1600px]:block" />
        </div>
      </div>
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#1e252d]/90 via-[#1e252d]/55 via-35% to-transparent to-60%" />
      <div aria-hidden className="pointer-events-none absolute inset-0 hidden bg-background/55 dark:block" />
      <div className="relative mx-auto max-w-[1600px] @container">
        <div className="mx-auto flex max-w-7xl flex-wrap items-end justify-between gap-x-8 gap-y-6 px-4 pt-12 sm:px-6 sm:pt-16 lg:pt-20 xl:max-w-none xl:px-[15.2%]">
          <div className="max-w-xl">
            <SectionEyebrow className="text-white">Plans &amp; membership</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-white">
              One membership, every <span className="text-primary">course.</span>
            </h2>
            <p className="mt-4 text-white/75">Start free. Move up when you want the graded work, the critique sessions and the certificate.</p>
            {/* Mobile: a compact dropdown with a chevron. Desktop keeps the sliding toggle. */}
            <Menu>
              <MenuTrigger asChild>
                <Button variant="secondary" className="mt-6 shrink-0 rounded-full capitalize md:hidden">
                  {yearly ? 'Yearly' : 'Monthly'} <ChevronDown className="size-4" />
                </Button>
              </MenuTrigger>
              <MenuContent className="min-w-[8rem]">
                <MenuItem onSelect={() => setYearly(false)}>Monthly</MenuItem>
                <MenuItem onSelect={() => setYearly(true)}>Yearly</MenuItem>
              </MenuContent>
            </Menu>
          </div>
          <div role="group" aria-label="Billing period" className="relative hidden shrink-0 rounded-full border border-border bg-surface/90 p-1 text-sm shadow-sm backdrop-blur-sm md:inline-flex">
            {/* Sliding highlight: moves between the two slots, honouring reduced motion via the global setting. */}
            <span aria-hidden className={cn('pointer-events-none absolute top-1 bottom-1 left-1 w-24 rounded-full bg-primary shadow-[0_6px_16px_-6px_rgba(0,0,0,0.5)] transition-transform duration-300 ease-out motion-reduce:transition-none', yearly && 'translate-x-full')} />
            {[
              { k: false, label: 'monthly' },
              { k: true, label: 'yearly' },
            ].map((o) => (
              <button
                key={o.label}
                type="button"
                onClick={() => setYearly(o.k)}
                aria-pressed={yearly === o.k}
                className={cn('relative z-10 w-24 rounded-full px-4 py-1.5 text-center font-medium capitalize transition-colors duration-200', yearly === o.k ? 'text-on-primary' : 'text-muted hover:text-text')}
              >
                {o.label}
              </button>
            ))}
          </div>
        </div>

        {/* xl columns: 14.5% | 28% | 14.5% with 4.05% gaps keeps the card centres on the podiums
            at 24.7%, 50% and 75.3%. The side cards are as wide as their small podiums (about 14%
            of the photo), so they read as standing on them and stay quiet; the featured card is
            much wider and taller, so it is clearly the one on show. Cards stretch to one height,
            so the side cards match and share a bottom line on their podium tops (bottom padding,
            17% of the photo's height). The featured card stands 1.2cqw higher on the tall podium
            and rises above the others. */}
        <div className="mx-auto mt-10 grid max-w-7xl items-stretch md:mt-14 gap-5 px-4 pb-16 sm:px-6 sm:pb-20 md:grid-cols-3 md:gap-4 lg:pb-24 xl:mt-16 xl:max-w-none xl:grid-cols-[14.5%_28%_14.5%] xl:justify-center xl:gap-x-[4.05%] xl:px-0 xl:pb-[5.7cqw]">
          {tiers.map((t) => (
            <article
              key={t.name}
              className={cn(
                'relative flex flex-col rounded-2xl bg-surface p-5 text-text transition-all duration-300 ease-out hover:-translate-y-0.5 motion-reduce:transition-none motion-reduce:hover:translate-y-0',
                t.featured
                  ? 'border-2 border-primary shadow-[0_26px_50px_-20px_rgba(234,120,40,0.45)] md:-mt-7 md:mb-4 xl:-mt-[3.2cqw] xl:mb-[1.2cqw] xl:p-6'
                  : 'border border-border shadow-[0_18px_40px_-18px_rgba(60,35,15,0.45)] xl:p-4',
              )}
            >
              {/* the badge sits on the top border, so it never crowds the plan name */}
              {t.badge ? <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-primary px-3 py-1 font-mono text-[10px] tracking-[0.1em] whitespace-nowrap text-on-primary uppercase shadow-sm">{t.badge}</span> : null}
              <h3 className="text-base leading-[1.35] font-semibold tracking-[-0.01em]">{t.name}</h3>
              <p className="mt-1 text-sm text-muted">{t.tagline}</p>
              {/* a div, not a p: while loading it holds a block skeleton */}
              <div className={cn('mt-4 text-3xl font-bold tracking-tight tabular md:text-2xl', t.featured ? 'xl:text-4xl' : 'xl:text-2xl')}>
                {t.price ?? (isLoading ? <Skeleton className="h-9 w-24" /> : '—')}
                {t.unit ? <span className="ml-1.5 text-sm font-normal text-muted">{t.unit}</span> : null}
              </div>
              {t.note ? <p className="mt-1 text-[12.5px] text-subtle">{t.note}</p> : null}
              <ul className={cn('mt-4 grid flex-1 content-start gap-2 text-sm', !t.featured && 'xl:text-[13px]')}>
                {t.features.map((f) => (
                  <li key={f} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" /> {f}
                  </li>
                ))}
              </ul>
              <Button className={cn('mt-5 w-full rounded-full', !t.featured && 'border border-border bg-transparent text-text hover:bg-surface-2')} variant={t.featured ? 'primary' : 'secondary'} asChild>
                <Link to={t.to}>
                  {t.cta} <ArrowRight className="size-4" />
                </Link>
              </Button>
            </article>
          ))}
        </div>
      </div>
    </section>
    </div>
  )
}

/** Initials for an avatar, e.g. "Dr. Amira Haddad" -> "AH". */
function initials(name: string) {
  return name
    .replace(/^(Dr|Prof|Mr|Mrs|Ms)\.?\s+/i, '')
    .split(/\s+/)
    .map((p) => p[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()
}

type Faculty = { name: string; specialty: string; courses: number; learners: number; photo: string }

function InstructorCard({ p }: { p: Faculty }) {
  return (
    <article data-card className="group">
      <div className="aspect-[4/5] w-full overflow-hidden rounded-2xl bg-surface-2 shadow-sm dark:ring-1 dark:ring-border">
        {p.photo ? <img src={p.photo} alt={p.name} loading="lazy" decoding="async" className="h-full w-full object-cover object-top transition-transform duration-500 ease-out group-hover:scale-[1.03]" /> : <div className="flex h-full items-center justify-center bg-primary-soft text-5xl font-semibold text-primary-soft-text" aria-label={p.name}>{initials(p.name)}</div>}
      </div>
      <h3 className="mt-4 text-center text-[16px] leading-[1.35] font-semibold tracking-[-0.01em] text-text">{p.name}</h3>
      <p className="mt-1 text-center text-[12.5px] text-muted">{p.specialty}</p>
      <p className="mt-2 text-center font-mono text-[10px] tracking-[0.14em] text-subtle uppercase">
        {p.courses} {p.courses === 1 ? 'course' : 'courses'} · {p.learners.toLocaleString()} learners
      </p>
    </article>
  )
}

/** Reduced-motion / fallback view: the original staggered 3-column arrangement. */
function InstructorGrid({ people }: { people: Faculty[] }) {
  const col1 = [people[0], people[3]].filter(Boolean)
  const centre = [people[2]].filter(Boolean)
  const col3 = [people[1], people[4]].filter(Boolean)
  return (
    <div className="grid gap-5 lg:grid-cols-3 lg:gap-7">
      <div className="flex flex-col gap-6">
        {col1.map((p) => (
          <InstructorCard key={p.name} p={p} />
        ))}
      </div>
      <div className="flex flex-col justify-center gap-6">
        {centre.map((p) => (
          <InstructorCard key={p.name} p={p} />
        ))}
      </div>
      <div className="flex flex-col gap-6">
        {col3.map((p) => (
          <InstructorCard key={p.name} p={p} />
        ))}
      </div>
    </div>
  )
}

type Slide = { key: string; label: string; content: ReactNode }

/**
 * Generic 3D cover-flow carousel. The active slide faces front and centre;
 * neighbours recede and rotate away in 3D. Navigate with the arrows, the dots,
 * arrow keys, a swipe, or by tapping a side slide. When `interactive` is set the
 * off-centre slides are made `inert` (so their own links/buttons stay out of the
 * tab order and can't be clicked by mistake) and a full-card tap target simply
 * brings them forward; the centred slide is live and fully usable. Callers fall
 * back to a plain grid under reduced motion.
 */
function Coverflow({
  slides,
  label,
  itemNoun,
  cardWidth,
  stageHeight,
  maxWidth = 'max-w-5xl',
  interactive = false,
  fill = false,
  sides = 2,
}: {
  slides: Slide[]
  label: string
  itemNoun: string
  cardWidth: string
  stageHeight: string
  maxWidth?: string
  interactive?: boolean
  fill?: boolean
  /** Cards shown each side of the centre: 2 shows five in all, 1 shows three. */
  sides?: number
}) {
  // `sides` slides each side of the centre need at least 2 x sides + 1. With fewer, the
  // list repeats on a virtual ring so both sides stay full; dots and labels still count
  // the real slides only.
  const real = slides.length
  const need = 2 * sides + 1
  const copies = real >= 2 && real < need ? Math.ceil(need / real) : 1
  const ring = Array.from({ length: copies }, (_, c) => slides.map((s) => ({ ...s, key: c ? `${s.key}~${c}` : s.key }))).flat()
  const count = ring.length
  const [active, setActive] = useState(0)
  const current = real ? active % real : 0
  // a dot jumps to the nearest copy of that slide, so the ring turns the short way round
  const showReal = (i: number) =>
    setActive((a) => {
      const dist = (v: number) => Math.min(Math.abs(v - a), count - Math.abs(v - a))
      return Array.from({ length: copies }, (_, c) => i + c * real).reduce((best, v) => (dist(v) < dist(best) ? v : best))
    })
  const stageRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const drag = useRef<{ x: number; moved: boolean } | null>(null)
  const suppressClick = useRef(false)

  // Track the stage width so card spacing scales with the available room (no fixed px breakpoints).
  useEffect(() => {
    const el = stageRef.current
    if (!el) return
    setWidth(el.clientWidth)
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const go = (dir: number) => setActive((a) => (a + dir + count) % count)
  const gap = Math.max(Math.min(width * 0.25, 240), 100)
  // On phones the wide cards overlap and their captions collide, so show the centred card
  // only (neighbours fade out). Arrows and dots still move through every item.
  const maxVisible = width && width < 560 ? 0 : sides

  const onPointerDown = (e: React.PointerEvent) => {
    drag.current = { x: e.clientX, moved: false }
  }
  const onPointerMove = (e: React.PointerEvent) => {
    if (drag.current && Math.abs(e.clientX - drag.current.x) > 8) drag.current.moved = true
  }
  const onPointerUp = (e: React.PointerEvent) => {
    const d = drag.current
    drag.current = null
    if (!d) return
    const dx = e.clientX - d.x
    if (d.moved && Math.abs(dx) > 45) {
      suppressClick.current = true
      go(dx < 0 ? 1 : -1)
    } else {
      suppressClick.current = false
    }
  }
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1) } else if (e.key === 'ArrowRight') { e.preventDefault(); go(1) } else if (e.key === 'Home') { e.preventDefault(); showReal(0) } else if (e.key === 'End') { e.preventDefault(); showReal(real - 1) }
  }
  const bringForward = (i: number) => {
    if (suppressClick.current) { suppressClick.current = false; return }
    setActive(i)
  }

  return (
    <div className={cn('mx-auto', maxWidth)}>
      <div
        role="group"
        aria-roledescription="carousel"
        aria-label={label}
        tabIndex={0}
        onKeyDown={onKeyDown}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={() => (drag.current = null)}
        className="relative touch-pan-y overflow-hidden rounded-3xl outline-none select-none focus-visible:ring-2 focus-visible:ring-primary/50"
      >
        <div ref={stageRef} className={cn('relative [perspective:1400px]', stageHeight)}>
          <div className="absolute inset-0 [transform-style:preserve-3d]">
            {ring.map((s, i) => {
              let offset = i - active
              if (offset > count / 2) offset -= count
              if (offset < -count / 2) offset += count
              const abs = Math.abs(offset)
              const sign = Math.sign(offset)
              const hidden = abs > maxVisible
              const isActive = offset === 0
              return (
                <div
                  key={s.key}
                  aria-hidden={!isActive}
                  onClick={!interactive && !isActive ? () => bringForward(i) : undefined}
                  style={{
                    transform: `translateX(calc(-50% + ${offset * gap}px)) translateZ(${-abs * 170}px) rotateY(${-sign * 36}deg) scale(${Math.max(1 - abs * 0.12, 0.72)})`,
                    opacity: hidden ? 0 : 1 - abs * 0.22,
                    zIndex: 100 - abs,
                    pointerEvents: hidden ? 'none' : 'auto',
                  }}
                  className={cn(
                    'absolute top-0 left-1/2 transition-[transform,opacity] duration-500 ease-out will-change-transform motion-reduce:transition-none',
                    cardWidth,
                    fill && 'h-full',
                    isActive ? 'cursor-default' : 'cursor-pointer',
                  )}
                >
                  <div
                    inert={interactive && !isActive ? true : undefined}
                    className={cn('rounded-[20px] transition-shadow duration-500', fill && 'h-full', isActive && 'shadow-[0_28px_60px_-28px_rgba(31,38,46,0.55)]')}
                  >
                    {s.content}
                  </div>
                  {interactive && !isActive ? (
                    <button type="button" aria-label={`Show ${s.label}`} onClick={() => bringForward(i)} className="absolute inset-0 rounded-[20px]" />
                  ) : null}
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Controls: arrows + position dots. */}
      <div className="mt-6 flex items-center justify-center gap-4">
        <button type="button" onClick={() => go(-1)} aria-label={`Previous ${itemNoun}`} className="flex size-10 items-center justify-center rounded-full border border-border bg-surface text-text shadow-sm transition-all duration-200 hover:border-primary/40 hover:text-primary active:scale-95 motion-reduce:transition-none">
          <ChevronLeft className="size-5" />
        </button>
        <div className="flex items-center gap-2">
          {slides.map((s, i) => (
            <button
              key={s.key}
              type="button"
              onClick={() => showReal(i)}
              aria-label={`Show ${s.label}`}
              aria-current={i === current}
              className={cn('h-2 rounded-full transition-all duration-300 motion-reduce:transition-none', i === current ? 'w-6 bg-primary' : 'w-2 bg-border hover:bg-primary/40')}
            />
          ))}
        </div>
        <button type="button" onClick={() => go(1)} aria-label={`Next ${itemNoun}`} className="flex size-10 items-center justify-center rounded-full border border-border bg-surface text-text shadow-sm transition-all duration-200 hover:border-primary/40 hover:text-primary active:scale-95 motion-reduce:transition-none">
          <ChevronRight className="size-5" />
        </button>
      </div>
      <p aria-live="polite" className="sr-only">
        {slides[current]?.label}, {itemNoun} {current + 1} of {real}
      </p>
    </div>
  )
}

// LOCAL PREVIEW (temporary): sample tutors from an uncommitted, dev-only file, shown only
// while the catalogue has none. Absent file or production build: empty, nothing changes.
const previewTutors: Faculty[] = import.meta.env.DEV
  ? Object.values(import.meta.glob<Faculty[]>('../features/catalog/previewTutors.local.ts', { eager: true, import: 'PREVIEW_TUTORS' }))[0] ?? []
  : []

/** Lecturer names and matched portraits come from the published catalogue. */
function Instructors() {
  const { data, isLoading } = useCourses({ limit: 50 })
  const realPeople: Faculty[] = (() => {
    const map = new Map<string, { name: string; courses: number; learners: number; cats: Record<string, number>; photo: string }>()
    for (const c of data?.items ?? []) {
      for (const [index, name] of c.instructors.entries()) {
        const e = map.get(name) ?? { name, courses: 0, learners: 0, cats: {}, photo: '' }
        e.photo ||= c.instructor_avatars?.[index] ?? ''
        e.courses += 1
        e.learners += c.student_count ?? 0
        if (c.category) e.cats[c.category] = (e.cats[c.category] ?? 0) + 1
        map.set(name, e)
      }
    }
    return [...map.values()]
      .sort((a, b) => b.learners - a.learners || b.courses - a.courses)
      .slice(0, 5)
      .map(p => ({
        name: p.name,
        specialty: Object.entries(p.cats).sort((a, b) => b[1] - a[1])[0]?.[0] ?? 'Course instructor',
        courses: p.courses,
        learners: p.learners,
        photo: p.photo,
      }))
  })()
  const people = realPeople.length ? realPeople : previewTutors

  if (isLoading) {
    return (
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="aspect-[4/5] rounded-2xl" />
        ))}
      </div>
    )
  }

  if (people.length === 0) return null
  // The 3D cover-flow is the default; reduced motion keeps the calmer grid.
  if (reducedMotion()) return <InstructorGrid people={people} />
  return (
    <Coverflow
      label="Tutors"
      itemNoun="tutor"
      maxWidth="max-w-5xl"
      cardWidth="w-[264px] sm:w-[300px]"
      stageHeight="h-[452px] sm:h-[484px]"
      slides={people.map((p) => ({ key: p.name, label: p.name, content: <InstructorCard p={p} /> }))}
    />
  )
}

type CashPkg = NonNullable<ReturnType<typeof useCashPackages>['data']>[number]

/** A single real cash bundle — same content in the grid and the cover-flow. Price, saving
 * and the included courses all come from the live packages API. */
function BundleCard({ pkg }: { pkg: CashPkg }) {
  return <PackageCard pkg={pkg} />
}

// LOCAL PREVIEW (temporary): sample bundles from an uncommitted, dev-only file so the
// carousel can be seen while the database has none. If the file is absent (any other
// machine, or once it is deleted) the glob is empty and nothing changes; production
// builds drop it entirely. Real bundles from the API always take priority.
const previewBundles: CashPkg[] = import.meta.env.DEV
  ? Object.values(import.meta.glob<CashPkg[]>('../features/b2c/previewBundles.local.ts', { eager: true, import: 'PREVIEW_BUNDLES' }))[0] ?? []
  : []

function Offers() {
  const { data, isLoading, isError } = useCashPackages()
  const packages = data?.length ? data : previewBundles

  if (isLoading) {
    return (
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 3 }, (_, i) => (
          <Skeleton key={i} className="h-[420px] rounded-2xl" />
        ))}
      </div>
    )
  }
  if (isError || !packages.length) {
    return (
      <div className="rounded-2xl border border-border bg-surface/80">
        <EmptyState
          icon={<Package />}
          title={isError ? 'Bundles are unavailable just now' : 'No bundles just now'}
          body={isError ? 'We could not load bundles — browse the full catalogue instead.' : "Course bundles will appear here when they're available."}
          action={
            <Button variant="secondary" asChild>
              <Link to="/courses">Browse all courses</Link>
            </Button>
          }
        />
      </div>
    )
  }

  // The 3D cover-flow is the default; reduced motion keeps the calmer grid.
  if (reducedMotion()) {
    return (
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {packages.map((pkg) => (
          <BundleCard key={pkg.id} pkg={pkg} />
        ))}
      </div>
    )
  }
  return (
    <Coverflow
      label="Course bundles"
      itemNoun="bundle"
      interactive
      fill
      sides={1}
      maxWidth="max-w-5xl"
      cardWidth="w-[calc(100vw-32px)] max-w-[336px] sm:w-[396px] sm:max-w-none"
      stageHeight="h-[540px]"
      slides={packages.map((pkg) => ({ key: pkg.id, label: pkg.name, content: <BundleCard pkg={pkg} /> }))}
    />
  )
}

/** "Why LearnHub": value prop + real catalogue stats from the live API. */
function WhyLearnHub() {
  const { data: stats, isLoading, isError } = useCatalogStats()
  const asOf = new Date().toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })
  const tiles = [
    { n: stats?.enrollments ?? 0, format: (v: number) => Math.round(v).toLocaleString('en-GB'), label: 'Enrolments', note: 'Across published courses' },
    { n: stats?.courses ?? 0, format: (v: number) => Math.round(v).toLocaleString('en-GB'), label: 'Courses', note: 'Published and growing' },
    { n: stats?.instructors ?? 0, format: (v: number) => Math.round(v).toLocaleString('en-GB'), label: 'Tutors', note: 'Practitioners who teach here' },
    { n: stats?.rating_avg ?? 0, format: (v: number) => stats?.rating_count ? `${v.toFixed(1)}/5` : 'Not rated yet', label: 'Average rating', note: stats?.rating_count ? `Across ${stats.rating_count.toLocaleString('en-GB')} reviews` : 'From learner reviews' },
  ]
  return (
    // A rounded charcoal-to-peach panel inset on the page colour of its neighbours (New, Tutors).
    <div className="scroll-mt-20 bg-[#f3eae5] px-3 py-3 dark:bg-surface sm:px-6 sm:py-4">
    <section className="relative isolate overflow-hidden rounded-[28px] bg-[#1e252d] shadow-[0_24px_60px_-36px_rgba(30,37,45,0.6)]">
      {/* Charcoal on the left carries the white heading; it warms to peach behind the figures
          card, with a soft sweep and two arch outlines in the right corner. On phones the
          heading sits on top, still on the charcoal side. */}
      <DuneBackdrop />
      <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-2 lg:gap-14 lg:py-16">
        <div>
          <SectionEyebrow className="text-white">Why LearnHub</SectionEyebrow>
          <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-white">
            Taught by people who do the work.
          </h2>
          <p className="mt-4 max-w-md text-white/75">Every instructor still works in the field they teach. Courses are short, practical and assessed, built to change how your team works, not just what they know.</p>
          <div className="mt-6 flex flex-wrap items-center gap-2.5">
            <Button asChild size="lg" className="rounded-full">
              <Link to="/courses">
                Browse the catalogue <ArrowRight className="size-4" />
              </Link>
            </Button>
            <Button variant="secondary" asChild size="lg" className="rounded-full">
              <a href="/#instructors">Meet the tutors</a>
            </Button>
          </div>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-surface p-6 shadow-[0_18px_40px_-18px_rgba(40,25,15,0.55)] sm:p-8">
          <div className="flex items-center justify-between font-mono text-[10px] tracking-[0.14em] text-subtle uppercase">
            <span className="flex items-center gap-2 text-primary">
              <span className="size-1.5 rounded-full bg-primary" /> Live catalogue data
            </span>
            <span>{asOf}</span>
          </div>
          {isError ? (
            <p className="mt-6 text-sm text-muted">Live figures are unavailable just now — browse the catalogue to see the real content.</p>
          ) : (
            <div className="mt-6 grid grid-cols-2 gap-6">
              {tiles.map((s) => (
                <div key={s.label} className="border-t border-border pt-4">
                  {stats && !isLoading ? (
                    <CountUp value={s.n} format={s.format} className="block text-[clamp(26px,4vw,36px)] font-bold tracking-tight text-text tabular" />
                  ) : (
                    <Skeleton className="h-9 w-24" />
                  )}
                  <p className="mt-1 text-sm font-semibold text-text">{s.label}</p>
                  <p className="mt-0.5 text-[12.5px] leading-relaxed text-muted">{s.note}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
    </div>
  )
}

/** Warm editorial cover photos (used per the user's explicit sign-off; see docs/NEEDS-USER.md). */
const FEATURED_PHOTOS = [
  'https://readdy.ai/api/search-image?query=Minimal%20warm%20editorial%20photograph%20of%20a%20light%20conference%20table%20with%20an%20open%20laptop%20and%20printed%20strategy%20documents%2C%20soft%20morning%20daylight%2C%20cream%20walls%2C%20muted%20terracotta%20accents%2C%20shallow%20depth%20of%20field%2C%20premium%20business%20editorial%20photography%2C%20calm%20uncluttered%20composition&width=1200&height=750&seq=evidrise-course-01&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Warm%20minimal%20photograph%20of%20a%20researcher%20desk%20with%20a%20notebook%20of%20hand%20drawn%20diagrams%20and%20a%20matte%20laptop%2C%20soft%20window%20light%2C%20cream%20and%20sand%20palette%2C%20subtle%20orange%20detail%2C%20shallow%20depth%20of%20field%2C%20premium%20editorial%20photography%2C%20uncluttered&width=1200&height=750&seq=evidrise-course-02&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Minimal%20warm%20photograph%20of%20a%20product%20planning%20wall%20with%20sticky%20notes%20in%20amber%20and%20cream%20tones%2C%20soft%20natural%20light%2C%20muted%20neutral%20background%2C%20editorial%20business%20photography%2C%20calm%20uncluttered%20composition&width=1200&height=750&seq=evidrise-course-03&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Warm%20minimal%20photograph%20of%20printed%20charts%20and%20a%20fine%20pen%20on%20a%20linen%20desk%20surface%2C%20soft%20directional%20daylight%2C%20cream%20and%20warm%20grey%20palette%2C%20shallow%20depth%20of%20field%2C%20premium%20editorial%20style%2C%20uncluttered&width=1200&height=750&seq=evidrise-course-04&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Minimal%20warm%20photograph%20of%20two%20stacked%20laptops%20and%20a%20notebook%20of%20equations%20on%20a%20light%20oak%20desk%2C%20soft%20diffused%20daylight%2C%20cream%20background%2C%20subtle%20orange%20object%20accent%2C%20premium%20editorial%20photography%2C%20calm%20composition&width=1200&height=750&seq=evidrise-course-05&orientation=landscape',
  'https://static.readdy.ai/image/d84279027d7bca7939cd7344401a26dd/58dd6d7a3c9f7b545b0e503080399fdc.png',
]

/** Rich Evidrise-style course card: cover, category tag, instructor, rating, price + CTA. */
function FeaturedCourseCard({ course }: { course: CourseCardData }) {
  const price = course.price
  const instructor = course.instructors[0]
  // Prefer the course's own thumbnail; fall back to the local generated cover (never an
  // external stock photo) and if the thumbnail fails to load, swap to the same cover.
  const [broken, setBroken] = useState(false)
  if (course.catalogue_only) return <HomeInformationCourseCard course={course} />
  return (
    <Link to={`/courses/${course.slug}`} className="group flex flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition-all duration-300 ease-out hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-lg motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <DirectionAwareCover
        className="aspect-[16/10] bg-surface-2"
        overlay={
          <>
            <span className="inline-flex items-center gap-1.5 text-[17px] font-semibold tracking-tight">
              View course <ArrowRight className="size-4" />
            </span>
            <span className="mt-1 flex items-center gap-3 text-[13px] text-white/85">
              <span className="flex items-center gap-1">
                <PlayCircle className="size-3.5" /> {course.lecture_count} lessons
              </span>
              <span className="flex items-center gap-1">
                <Clock className="size-3.5" /> {duration(course.total_duration_sec)}
              </span>
            </span>
          </>
        }
      >
        {course.thumbnail_url && !broken ? (
          <img src={course.thumbnail_url} alt="" loading="lazy" decoding="async" onError={() => setBroken(true)} className="h-full w-full object-cover object-center transition-transform duration-500 ease-out group-hover:scale-[1.03]" />
        ) : (
          <CourseThumb src={null} title={course.title} category={course.category} className="!aspect-[16/10] h-full rounded-none transition-transform duration-500 ease-out group-hover:scale-[1.03]" />
        )}
      </DirectionAwareCover>
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] tracking-[0.14em] uppercase">
          {course.category ? <span className="rounded-full bg-primary-soft px-2.5 py-1 text-primary-soft-text">{course.category}</span> : null}
          {course.level && course.level !== 'all' ? <span className="text-subtle">{course.level}</span> : null}
        </div>
        <h3 className="line-clamp-2 min-h-[2.6em] text-[16px] leading-snug font-semibold tracking-[-0.01em] text-text group-hover:text-primary">{course.title}</h3>
        {instructor ? (
          <div className="flex items-center gap-2.5">
            <Avatar name={instructor} src={course.instructor_avatars?.[0]} size="sm" />
            <span className="min-w-0 truncate text-[12.5px] text-muted">{course.instructors.join(', ')}</span>
          </div>
        ) : null}
        {course.recording_year ? <p className="text-xs text-muted">{course.recording_year} recording</p> : null}
        <div className="mt-auto flex flex-wrap items-center gap-2.5 pt-2 text-[12px] text-muted">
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
        <div className="mt-2 flex items-center justify-between border-t border-border pt-3">
          <span className="text-[19px] font-semibold tracking-tight text-text tabular">{!price ? '' : price.free ? 'Free' : money(price.sale_minor ?? price.list_minor ?? 0, price.currency, price.exponent)}</span>
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-primary group-hover:gap-2.5">
            View course <ArrowRight className="size-4" />
          </span>
        </div>
      </div>
    </Link>
  )
}

/**
 * How the featured courses are laid out:
 * - 'drift': a full-width row drifting slowly left to right (the opposite way to Categories);
 *   it needs at least four courses, so a filter that returns fewer shows still cards instead.
 * - 'bento': the expanding bento grid on desktop (CourseBento).
 * - 'grid': plain cards.
 * Reduced motion always gets the plain cards.
 */
// Plain cards for now (the user paused the effects until they pick another one).
const COURSES_LAYOUT = 'grid' as 'drift' | 'bento' | 'grid'
const DRIFT_MIN_COURSES = 4

/** Featured courses with category tab filter — Evidrise-style, real data. */
function FeaturedCourses() {
  const { data: cats } = useCategories()
  const [active, setActive] = useState('')
  const company = useIsCompanyMember()
  const [delivery, setDelivery] = useState<'' | 'recorded' | 'live' | 'both'>('')
  const { data, error, isLoading, isPlaceholderData, refetch } = useCourses({ category: active || undefined, delivery: delivery || undefined, sort: 'popular', limit: active ? 6 : 60 })
  const pool = data?.items ?? []
  const featured: CourseCardData[] = []
  if (!active && pool.some((course) => course.catalogue_only)) {
    for (const category of cats ?? []) featured.push(...pool.filter((course) => course.category === category.name).slice(0, 2))
  }
  for (const course of pool) if (featured.length < 6 && !featured.some((selected) => selected.id === course.id)) featured.push(course)
  const tabs = [{ slug: '', name: 'All' }, ...(cats ?? []).map((c) => ({ slug: c.slug, name: c.name }))]
  const [still] = useState(reducedMotion)
  const ready = !error && !isLoading && !isPlaceholderData
  const drift = COURSES_LAYOUT === 'drift' && !still && ready && featured.length >= DRIFT_MIN_COURSES
  const bento = COURSES_LAYOUT === 'bento' && !still && ready && featured.length > 0
  return (
    <section id="courses" className="relative scroll-mt-20 overflow-hidden bg-[#f3eae5] dark:bg-surface-2">
      <RingsBackdrop />
      <div className={cn('relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20', drift && 'pb-0 sm:pb-0 lg:pb-0')}>
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-none">
            <SectionEyebrow>Featured courses</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-text">
              Courses built around skills, not <span className="text-primary">hype.</span>
            </h2>
            <p className="mt-4 text-muted">Each course is short enough to finish alongside your work, and demanding enough to change how you do it.</p>
          </div>
          <div className="flex w-full shrink-0 flex-nowrap items-center gap-1.5 sm:w-auto sm:gap-2.5">
            <Button asChild size="lg" className="h-10 gap-1.5 rounded-full px-3 text-[13px] sm:h-12 sm:gap-2 sm:px-6 sm:text-[15px]">
              <Link to="/courses" state={{ returnTo: '/#courses' }}>
                All courses <ArrowRight className="size-3.5 sm:size-4" />
              </Link>
            </Button>
            {company ? null : (
              <Button variant="secondary" asChild size="lg" className="h-10 rounded-full px-3 text-[13px] sm:h-12 sm:px-6 sm:text-[15px]">
                <a href="#membership">See membership</a>
              </Button>
            )}
            <Menu>
              <MenuTrigger asChild>
                <Button variant="secondary" className="h-10 w-[72px] justify-between gap-1 rounded-full px-2.5 text-[13px] md:hidden" title={tabs.find((t) => t.slug === active)?.name ?? 'All'}>
                  <span className="truncate">{tabs.find((t) => t.slug === active)?.name ?? 'All'}</span> <ChevronDown className="size-3.5" />
                </Button>
              </MenuTrigger>
              <MenuContent align="end" className="max-h-72 min-w-44 overflow-y-auto">
                {tabs.map((t) => (
                  <MenuItem key={t.slug} onSelect={() => setActive(t.slug)} className={cn(active === t.slug && 'font-medium text-primary')}>
                    {t.name}
                  </MenuItem>
                ))}
              </MenuContent>
            </Menu>
          </div>
        </div>

        {/* Course type and category filters share one row; the category bar wraps below on narrow screens. */}
        <div className="mt-8 flex flex-wrap items-center gap-3">
        <DeliveryTabs className="flex w-fit" value={delivery} onChange={setDelivery} />
        {/* Desktop keeps the full pill tablist; phones use the dropdown in the action row. */}
        <div
          className="hidden max-w-full flex-nowrap items-center gap-1 overflow-x-auto rounded-full border border-border bg-white/85 p-1 shadow-sm backdrop-blur-sm [-ms-overflow-style:none] [scrollbar-width:none] md:inline-flex dark:bg-white/10 [&::-webkit-scrollbar]:hidden"
          role="tablist"
          aria-label="Filter courses by category"
        >
          {tabs.map((t) => (
            <button
              key={t.slug}
              type="button"
              role="tab"
              aria-selected={active === t.slug}
              onClick={() => setActive(t.slug)}
              className={cn(
                'shrink-0 rounded-full px-4 py-1.5 text-[13px] font-medium whitespace-nowrap transition-colors duration-200',
                active === t.slug ? 'bg-primary text-on-primary shadow-sm' : 'text-muted hover:text-text',
              )}
            >
              {t.name}
            </button>
          ))}
        </div>
        </div>

        {/* Desktop: the expanding bento (COURSES_LAYOUT = 'bento').
            Keyed by the filters so each new result set starts from its resting course. */}
        {bento ? (
          <div className="mt-8 hidden animate-reveal lg:block">
            <CourseBento key={`${active}|${delivery}`} courses={featured} />
          </div>
        ) : null}
        {drift ? null : (
          <div className={cn('mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3', data && 'stagger', bento && 'lg:hidden')}>
            {error && !data ? (
              <div className="col-span-full rounded-2xl border border-border bg-surface/80">
                <ErrorState message={error.message} onRetry={() => void refetch()} />
              </div>
            ) : isLoading || isPlaceholderData || !data ? (
              Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-[380px] rounded-2xl" />)
            ) : data.items.length ? (
              featured.slice(0, 6).map((c) => <FeaturedCourseCard key={c.id} course={c} />)
            ) : (
              <p className="col-span-full py-12 text-center text-muted">No courses in this track yet.</p>
            )}
          </div>
        )}
      </div>

      {/* Full screen width (outside the 7xl column), slower than Categories and drifting the
          other way. Keyed by the filters so a new result set starts from its first course. */}
      {drift ? (
        <div className="relative mt-8 animate-reveal pb-12 sm:pb-16 lg:pb-20">
          <DriftRow
            key={`${active}|${delivery}`}
            items={featured.slice(0, 6)}
            keyOf={(c) => c.id}
            nameOf={(c) => c.title}
            render={(c) => <FeaturedCourseCard course={c} />}
            label="featured courses"
            slotClassName="w-72 sm:w-[340px]"
            // phones: no side arrows (they would sit on the card text); the dots still step through
            arrowInset={['hidden sm:flex sm:left-6', 'hidden sm:flex sm:right-6']}
            secondsPerCard={9}
            reverse
          />
        </div>
      ) : null}
    </section>
  )
}

/** "New and noteworthy": the banner alone; its button opens the newest courses in a
 * scrollable window, loaded only when opened. */
function NewSection({ courses }: { courses?: CourseCardData[] }) {
  const [open, setOpen] = useState(false)
  const latest = useCourses({ sort: 'newest', limit: 9 }, open)
  return (
    <section id="new" className="relative scroll-mt-20 overflow-hidden bg-[#f3eae5] dark:bg-surface">
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-14 lg:py-14">
        <WhatsNewBanner
          courses={courses}
          cta={
            <Button size="lg" className="w-fit rounded-full" onClick={() => setOpen(true)} aria-haspopup="dialog">
              Explore what's new <ArrowRight className="size-4" />
            </Button>
          }
        />
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="New and noteworthy" description="The latest courses, newest first." className="max-w-5xl">
          {latest.error ? (
            <ErrorState message={(latest.error as Error).message} onRetry={() => void latest.refetch()} />
          ) : !latest.data ? (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-[380px] rounded-2xl" />)}
            </div>
          ) : latest.data.items.length === 0 ? (
            <EmptyState icon={<Star />} title="Nothing new yet" body="New courses will appear here as soon as they're published." />
          ) : (
            <div className="animate-reveal grid gap-5 stagger sm:grid-cols-2 lg:grid-cols-3">
              {latest.data.items.map((c) => <FeaturedCourseCard key={c.id} course={c} />)}
            </div>
          )}
          <div className="mt-6 flex justify-center border-t border-border pt-5">
            <Button variant="secondary" className="rounded-full" asChild>
              <Link to="/courses?sort=newest">
                See all new courses <ArrowRight className="size-4" />
              </Link>
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </section>
  )
}

export function HomePage() {
  const company = useIsCompanyMember()
  const fresh = useCourses({ sort: 'newest', limit: 3 })
  const { hash } = useLocation()

  // Arriving at /#section from another page: jump straight to it, and keep re-aiming as
  // more content loads so we don't park on the wrong one. A layout effect makes the first
  // jump before the browser paints, so the hero never flashes on the way to the section.
  useLayoutEffect(() => {
    if (!hash) return
    return scrollToAnchor(hash.slice(1), true)
  }, [hash])

  const { settings, isLoading: settingsLoading } = usePublicSettings()
  const order = settings['home.section_order'].split(',')
  const hidden = new Set(settings['home.hidden_sections'].split(',').filter(Boolean))
  const defaultOrder = ['hero', 'categories', 'courses', 'sales', 'new', 'why', 'instructors', 'membership']
  const safeOrder = order.length === defaultOrder.length && new Set(order).size === defaultOrder.length && order.every((id) => defaultOrder.includes(id)) ? order : defaultOrder
  const sectionBlocks: Record<string, ReactNode> = {
    hero: (
      <Hero />
    ),
    categories: (
      <><CategorySection /><FeaturedProgrammes /></>
    ),
    courses: (
      <FeaturedCourses />
    ),
    sales: company ? <CompanyBundlesSection /> : (
      // Rounded panel like Why LearnHub; the margin blends from Courses (above) into New (below).
      <div className="bg-[#f3eae5] px-3 py-3 dark:bg-gradient-to-b dark:from-surface-2 dark:to-surface sm:px-6 sm:py-4">
      <section id="sales" className="relative isolate scroll-mt-20 overflow-hidden rounded-[28px] bg-[#1e252d] shadow-[0_24px_60px_-36px_rgba(30,37,45,0.6)]">
        <DuneBackdrop />
        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-none">
              <SectionEyebrow className="text-white">Offers</SectionEyebrow>
              <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-white">
                Course bundles, priced like a decision.
              </h2>
              <p className="mt-4 text-white/70">Two courses that belong together, one lower price. The offer stays open while the current intake is enrolling.</p>
            </div>
            <Button variant="secondary" size="lg" asChild className="w-[calc(100vw-32px)] max-w-[336px] shrink-0 self-center rounded-full sm:w-[396px] sm:max-w-none lg:w-auto lg:self-auto">
              <Link to="/plans">
                Team &amp; volume pricing <ArrowRight className="size-4 text-primary" />
              </Link>
            </Button>
          </div>
          {/* Bundle titles (shared PackageCard) take the home card-heading rhythm here only. */}
          <div className="mt-10 [&_h3]:leading-[1.35] [&_h3]:tracking-[-0.01em]">
            <Offers />
          </div>
        </div>
      </section>
      </div>
    ),
    new: (
      <NewSection courses={fresh.data?.items} />
    ),
    why: (
      <WhyLearnHub />
    ),
    instructors: (
      <section id="instructors" className="scroll-mt-20 bg-[#f3eae5] dark:bg-surface">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-16">
          <div className="mx-auto max-w-2xl text-center">
            <SectionEyebrow>Tutors</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-text">
              Taught by people who ship it.
            </h2>
            <p className="mx-auto mt-4 max-w-md text-muted">No career trainers. Every course is led by a practitioner still working in the field, reviewed by a second pair of eyes.</p>
          </div>
          <div className="mt-12">
            <Instructors />
          </div>
        </div>
      </section>
    ),
    membership: (
      <Membership />
    ),
  }
  if (settingsLoading) return null
  if (settings['home.default_landing'] !== 'home') return <Navigate to={`/${settings['home.default_landing']}`} replace />
  return (
    <>
      <HeroIntro />
      {/* Sections below the hero take the dark-mode contrast tune (index.css); `contents`
          keeps the wrapper out of the layout. The hero keeps its own locked look. */}
      {safeOrder.filter((id) => id === 'hero' || !hidden.has(id)).map((id) =>
        id === 'hero' ? <Fragment key={id}>{sectionBlocks[id]}</Fragment> : <div key={id} className="home-dark-tune contents">{sectionBlocks[id]}</div>,
      )}
    </>
  )
}
