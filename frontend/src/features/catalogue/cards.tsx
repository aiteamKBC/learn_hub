import { ArrowRight, BookOpen, Clock } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { CourseThumb } from '@/components/ui/course-thumb'
import { DirectionAwareCover } from '@/components/ui/direction-aware-cover'
import type { CourseCardData } from '@/features/catalog/api'
import { Link } from '@/lib/router'

import type { ProgrammeCardData } from './api'

/** `showImage={false}` drops the cover (the home page shows text-only programme cards). */
export function ProgrammeCard({ programme: p, showImage = true }: { programme: ProgrammeCardData; showImage?: boolean }) {
  return <Link to={`/programmes/${p.slug}`} className="group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition duration-300 hover:-translate-y-1 hover:border-primary/40 hover:shadow-md motion-reduce:transform-none">
    {showImage ? <CourseThumb src={p.image_url} title={p.title} category={p.category} className="!aspect-[16/10] rounded-none" /> : null}
    <div className="flex flex-1 flex-col gap-3 p-5 sm:p-6">
      <p className="text-[11px] font-semibold tracking-widest text-primary uppercase">{p.category}</p>
      <h3 className="text-xl leading-snug font-semibold tracking-tight group-hover:text-primary">{p.title}</h3>
      <p className="text-sm leading-relaxed text-muted">{p.caption}</p>
      <div className="mt-auto flex flex-wrap gap-2 pt-2">{p.academic_level ? <Badge tone="primary">{p.academic_level}</Badge> : null}{p.study_duration ? <Badge>{p.study_duration}</Badge> : null}</div>
      <p className="flex items-center gap-2 text-xs text-muted"><BookOpen className="size-3.5" /> {p.course_count} {p.course_count === 1 ? 'course' : 'courses'} <span className="ml-auto flex items-center gap-1 font-semibold text-primary">Explore programme <ArrowRight className="size-4" /></span></p>
    </div>
  </Link>
}

export function InformationCourseCard({ course: c, row = false }: { course: CourseCardData; row?: boolean }) {
  return <Link to={`/courses/${c.slug}`} className={'group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition duration-300 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md motion-reduce:transform-none' + (row ? ' sm:flex-row' : '')}>
    <CourseThumb src={c.thumbnail_url} title={c.title} category={c.category} className={'!aspect-[16/10] rounded-none' + (row ? ' sm:w-56 sm:shrink-0' : '')} />
    <div className="flex flex-1 flex-col gap-3 p-5">
      {c.category ? <p className="text-[11px] font-semibold tracking-widest text-primary uppercase">{c.category}</p> : null}
      <h3 className="text-lg leading-snug font-semibold tracking-tight group-hover:text-primary">{c.title}</h3>
      {c.subtitle ? <p className="text-sm leading-relaxed text-muted">{c.subtitle}</p> : null}
      {c.provider ? <p className="text-xs text-muted">{c.provider}</p> : null}
      <div className="mt-auto flex flex-wrap items-center gap-2 pt-2 text-xs text-muted">{c.study_duration ? <span className="flex items-center gap-1"><Clock className="size-3.5" />{c.study_duration}</span> : null}{c.academic_level ? <Badge>{c.academic_level}</Badge> : null}</div>
      <div className="flex items-center justify-between gap-3 border-t border-border pt-3 text-xs"><span className="text-muted">Course information</span><span className="flex items-center gap-1 font-semibold text-primary">View course <ArrowRight className="size-4" /></span></div>
    </div>
  </Link>
}

/**
 * The home page's featured-course card for catalogue courses: cover with the direction-aware
 * "View course" layer, then category, title, a two-line summary, and a footer with the
 * provider and small pills for length and level. On hover the outline warms to the brand
 * orange with a soft glow. Other pages keep InformationCourseCard.
 */
export function HomeInformationCourseCard({ course: c }: { course: CourseCardData }) {
  // Short levels ("Level 4") sit as a pill; a long label would crowd the footer row.
  const level = c.academic_level && c.academic_level.length <= 14 ? c.academic_level : null
  return <Link to={`/courses/${c.slug}`} className="group flex h-full min-w-0 flex-col overflow-hidden rounded-[20px] border border-border/70 bg-surface shadow-[0_14px_36px_-22px_rgba(60,35,15,0.35)] transition-[transform,border-color,box-shadow] duration-300 ease-out hover:-translate-y-0.5 hover:border-primary/70 hover:shadow-[0_18px_44px_-18px_rgba(234,120,40,0.55)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary motion-reduce:transform-none">
    <DirectionAwareCover
      overlay={<span className="inline-flex items-center gap-2 text-xl font-semibold tracking-tight">View course <ArrowRight className="size-5" /></span>}
    >
      <CourseThumb src={c.thumbnail_url} title={c.title} category={c.category} className="!aspect-[16/10] rounded-none" />
    </DirectionAwareCover>
    <div className="flex flex-1 flex-col px-5 pt-5 pb-4 sm:px-6">
      {c.category ? <p className="text-[12px] font-semibold tracking-wide text-primary uppercase">{c.category}</p> : null}
      <h3 className="mt-2 text-[18px] leading-[1.35] font-semibold tracking-[-0.01em] text-text">{c.title}</h3>
      {c.subtitle ? <p className="mt-2 line-clamp-2 text-[15px] leading-relaxed text-muted">{c.subtitle}</p> : null}
      <div className="mt-auto flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-t border-border/70 pt-4 text-[13px]">
        <span className="min-w-0 truncate text-text/80">{c.provider ?? ''}</span>
        <span className="flex shrink-0 items-center gap-1.5">
          {c.study_duration ? <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-2 px-3 py-1 text-text/80"><Clock className="size-3.5" aria-hidden />{c.study_duration}</span> : null}
          {level ? <span className="rounded-full bg-surface-2 px-3 py-1 text-text/80">{level}</span> : null}
        </span>
      </div>
    </div>
  </Link>
}
