/**
 * The home page "New and noteworthy" banner: a warm intro on the left and a drawn desk
 * scene on the right (our own artwork, no stock photos). The laptop screen shows the
 * newest real course and the books on the desk are the real categories of the latest
 * courses, so the picture never claims anything the catalogue doesn't have.
 */
import { ArrowRight, BarChart3, BookOpen, Home, Layers, Megaphone, PlayCircle } from 'lucide-react'
import type { ReactNode } from 'react'

import { SectionEyebrow } from '@/components/home/SectionEyebrow'
import { Button } from '@/components/ui/button'
import { CourseThumb } from '@/components/ui/course-thumb'
import { Skeleton } from '@/components/ui/skeleton'
import type { CourseCardData } from '@/features/catalog/api'
import { cn } from '@/lib/cn'
import { duration } from '@/lib/format'
import { Link } from '@/lib/router'

// The desk scene is warm and light in light mode (the laptop stays dark, like a real one)
// and keeps its dark room in dark mode, so it uses fixed shades for both.
const SPINES = ['bg-[#2b333d] text-white/85', 'bg-primary text-on-primary', 'bg-[#1a2027] text-white/80']

function Plant({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 150" aria-hidden className={className}>
      <g className="fill-[#3f6b4a]">
        <path d="M60 92C40 70 18 66 6 74c14 4 30 14 54 18Z" />
        <path d="M60 90C66 60 88 40 112 42 100 56 86 74 60 90Z" />
        <path d="M60 88C48 56 50 28 64 8c6 22 6 50-4 80Z" />
      </g>
      <g className="fill-[#5d8f63]">
        <path d="M60 94C36 88 20 96 14 110c16-6 30-8 46-16Z" />
        <path d="M60 92c18-10 36-8 48 4-16 2-30 2-48-4Z" />
      </g>
      <path d="M38 96h44l-6 50H44Z" className="fill-[#c9b8a4]" />
      <path d="M36 92h48v8H36Z" className="fill-[#d8c9b6]" />
    </svg>
  )
}

function Notebook({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 220 120" aria-hidden className={className}>
      <path d="M8 30 112 14l100 16-6 84-94 4-100-6Z" className="fill-black/15 dark:fill-black/35" />
      <path d="M10 24 110 10v100L14 104Z" className="fill-[#f3ede4]" />
      <path d="M110 10 210 24l-4 80-96 6Z" className="fill-[#faf6f0]" />
      <g className="stroke-[#d9d0c4]" strokeWidth="1">
        {[34, 48, 62, 76, 90].map((y) => (
          <path key={y} d={`M24 ${y - 4} 100 ${y - 10}`} />
        ))}
      </g>
      <g className="fill-none stroke-primary" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
        {[30, 44, 58, 72].map((y) => (
          <path key={y} d={`M26 ${y + 1}l3 3 6-7`} />
        ))}
      </g>
      <g className="fill-primary">
        <rect x="124" y="34" width="34" height="6" rx="2" />
        <rect x="140" y="48" width="40" height="6" rx="2" opacity=".75" />
        <rect x="156" y="62" width="30" height="6" rx="2" opacity=".55" />
        <rect x="168" y="76" width="26" height="6" rx="2" opacity=".75" />
      </g>
      <g className="fill-[#4a5562]">
        {Array.from({ length: 8 }, (_, i) => (
          <rect key={i} x="107" y={18 + i * 11} width="6" height="5" rx="2.5" />
        ))}
      </g>
    </svg>
  )
}

/** The laptop: a tiny LearnHub screen that links to the newest course. */
function Laptop({ course }: { course?: CourseCardData }) {
  const meta = course
    ? [course.lecture_count ? `${course.lecture_count} lessons` : null, course.total_duration_sec ? duration(course.total_duration_sec) : null].filter(Boolean).join(' · ')
    : ''
  const screen = (
    <div className="relative flex aspect-[16/10] overflow-hidden rounded-t-[14px] border-[5px] border-b-0 border-[#2a3038] bg-[#12171c] text-white shadow-[0_30px_60px_-30px_rgba(90,50,20,0.55)] dark:shadow-[0_30px_60px_-30px_rgba(0,0,0,0.9)]">
      <div className="flex w-9 shrink-0 flex-col items-center gap-2.5 border-r border-white/5 py-3 [&_svg]:size-3.5">
        <span className="flex size-6 items-center justify-center rounded-md bg-primary text-on-primary">
          <Home />
        </span>
        <Layers className="text-white/45" />
        <BookOpen className="text-white/45" />
        <BarChart3 className="text-white/45" />
      </div>
      <div className="relative min-w-0 flex-1 p-3 sm:p-4">
        {course ? (
          <>
            <CourseThumb
              src={course.thumbnail_url}
              title={course.title}
              category={course.category}
              className="absolute inset-y-0 right-0 aspect-auto h-full w-[46%] rounded-none object-cover object-[80%_center] opacity-80 [mask-image:linear-gradient(to_right,transparent,black_40%)]"
            />
            <div className="relative flex h-full max-w-[56%] flex-col justify-center gap-1.5">
              <span className="w-fit rounded-full bg-white/10 px-2 py-0.5 text-[9px] font-semibold tracking-wide text-white/75">Newest course</span>
              <p className="line-clamp-3 text-[13px] leading-snug font-semibold sm:text-[15px]">{course.title}</p>
              {meta ? <p className="text-[10px] text-white/55">{meta}</p> : null}
            </div>
            <PlayCircle aria-hidden className="absolute right-3 bottom-3 size-7 fill-primary text-white transition-transform duration-200 group-hover/laptop:scale-110 motion-reduce:transition-none sm:size-8" />
          </>
        ) : (
          <div className="grid h-full content-center gap-2">
            <Skeleton className="h-3 w-16 bg-white/10" />
            <Skeleton className="h-4 w-3/4 bg-white/10" />
            <Skeleton className="h-4 w-1/2 bg-white/10" />
          </div>
        )}
      </div>
    </div>
  )
  return (
    <div className="group/laptop">
      {course ? (
        <Link
          to={`/courses/${course.slug}`}
          aria-label={`Newest course: ${course.title}`}
          className="block rounded-t-[14px] transition-transform duration-200 hover:-translate-y-1 focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-primary/60 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
        >
          {screen}
        </Link>
      ) : (
        screen
      )}
      <div aria-hidden className="relative -mx-[6%] h-3 rounded-b-xl bg-gradient-to-b from-[#9aa3ad] to-[#5d6670] shadow-[0_14px_24px_-10px_rgba(90,50,20,0.45)] dark:shadow-[0_14px_24px_-10px_rgba(0,0,0,0.8)]">
        <span className="absolute top-0 left-1/2 h-1.5 w-1/5 -translate-x-1/2 rounded-b-md bg-[#4b535c]" />
      </div>
    </div>
  )
}

function DeskScene({ courses }: { courses?: CourseCardData[] }) {
  const newest = courses?.[0]
  const shelf = [...new Set((courses ?? []).map((c) => c.category).filter((c): c is string => !!c))].slice(0, 3)
  return (
    <div className="relative h-full min-h-[300px] overflow-hidden bg-[linear-gradient(160deg,#fbefe3_0%,#f5dfca_100%)] dark:bg-none dark:bg-[#262f39] dark:ring-1 dark:ring-white/5 sm:min-h-[360px] lg:min-h-[420px] lg:[border-top-left-radius:42%_100%]">
      {/* lamp glow, desk surface and a soft wall line */}
      <div aria-hidden className="absolute -top-24 right-[-10%] size-[420px] rounded-full bg-[radial-gradient(circle,rgba(242,142,60,0.22),transparent_65%)] dark:bg-[radial-gradient(circle,rgba(242,142,60,0.35),transparent_65%)]" />
      <div aria-hidden className="absolute inset-x-0 bottom-0 h-[34%] bg-gradient-to-b from-[#ecd5bf] to-[#ddc0a4] dark:from-[#2a2420] dark:to-[#17130f]" />
      <div aria-hidden className="absolute inset-x-0 bottom-[34%] h-px bg-[#d6b99c] dark:bg-white/10" />

      <Plant className="absolute bottom-[30%] left-[6%] hidden w-[18%] max-w-[120px] sm:block lg:left-[9%] lg:w-[15%]" />
      <span aria-hidden className="absolute bottom-[29%] left-[24%] hidden h-14 w-11 rounded-b-lg rounded-t-sm bg-[#22272d] shadow-lg sm:block lg:left-[21%]">
        <span className="absolute top-3 -right-3 h-6 w-4 rounded-r-full border-4 border-l-0 border-[#22272d]" />
        <span className="absolute top-4 left-3 flex gap-1">
          <span className="h-4 w-1.5 skew-x-[-20deg] rounded-sm bg-primary" />
          <span className="h-4 w-1.5 skew-x-[-20deg] rounded-sm bg-primary" />
        </span>
      </span>

      <div className="absolute right-[8%] bottom-[22%] w-[min(78%,400px)] lg:right-[21%] lg:w-[min(50%,380px)]">
        <Laptop course={newest} />
      </div>

      {shelf.length ? (
        <ul aria-label="Latest categories" className="absolute right-0 bottom-[30%] hidden w-[18%] max-w-[170px] flex-col-reverse gap-0.5 lg:flex">
          {shelf.map((name, i) => (
            <li
              key={name}
              className={cn('truncate rounded-l-md py-2 pr-2 pl-3 text-[11px] font-semibold shadow-[0_6px_12px_-6px_rgba(90,50,20,0.5)] dark:shadow-[0_6px_12px_-6px_rgba(0,0,0,0.8)]', SPINES[i % SPINES.length])}
              style={{ marginLeft: `${i * 6}px` }}
            >
              {name}
            </li>
          ))}
        </ul>
      ) : null}

      <Notebook className="absolute bottom-[3%] left-[4%] w-[44%] max-w-[240px] -rotate-6 drop-shadow-xl lg:left-[10%]" />
      <span aria-hidden className="absolute right-[28%] bottom-[8%] h-2 w-24 rotate-[-28deg] rounded-full bg-gradient-to-r from-[#1b1f24] via-[#2c333b] to-primary" />
    </div>
  )
}

/** `cta` replaces the default "Explore what's new" link (the home page opens a list instead). */
export function WhatsNewBanner({ courses, cta }: { courses?: CourseCardData[]; cta?: ReactNode }) {
  return (
    <div className="relative isolate grid overflow-hidden rounded-[28px] border border-border bg-[linear-gradient(110deg,#fdf6ef_0%,#fbeee2_55%,#f7e4d2_100%)] shadow-[0_24px_60px_-40px_rgba(120,70,30,0.45)] dark:bg-none dark:bg-surface dark:shadow-[0_24px_60px_-40px_rgba(30,37,45,0.55)] lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)]">
      <div className="relative flex flex-col justify-center gap-5 bg-[radial-gradient(120%_90%_at_0%_0%,var(--primary-soft),transparent_70%)] p-7 sm:p-10 lg:py-14 lg:pr-4 lg:pl-12">
        <SectionEyebrow icon={<Megaphone className="size-3.5 text-primary" aria-hidden />}>New and noteworthy</SectionEyebrow>
        <h2 className="max-w-[14ch] text-[clamp(26px,3.2vw,34px)] leading-[1.2] font-semibold tracking-[-0.02em] text-text">
          Something new is at LearnHub.
        </h2>
        <p className="max-w-md text-[15px] leading-relaxed text-muted sm:text-base">
          The latest courses and programmes, built to help you learn real-world skills and move your career forward.
        </p>
        {cta ?? (
          <Button size="lg" className="w-fit rounded-full" asChild>
            <Link to="/courses?sort=newest">
              Explore what's new <ArrowRight className="size-4" />
            </Link>
          </Button>
        )}
      </div>
      <DeskScene courses={courses} />
    </div>
  )
}
