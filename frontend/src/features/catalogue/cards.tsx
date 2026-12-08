import { ArrowRight, BookOpen, Clock } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { CourseThumb } from '@/components/ui/course-thumb'
import type { CourseCardData } from '@/features/catalog/api'
import { useCourseBase } from '@/lib/course-links'
import { Link } from '@/lib/router'

import type { ProgrammeCardData } from './api'

/** Whether a learner can enrol on the course now, shown over the card's cover.
 *  Information-only courses are not open; a course with a price (or free) is. */
export function EnrolmentBadge({ course: c, className = '' }: { course: CourseCardData; className?: string }) {
  const open = !c.catalogue_only && c.price != null
  if (!c.catalogue_only && !open) return null
  return <Badge dot tone={open ? 'success' : 'neutral'} className={'bg-surface/95 shadow-sm backdrop-blur-sm ' + className}>{open ? 'Open for enrolment' : 'Not open for enrolment'}</Badge>
}

export function ProgrammeCard({ programme: p }: { programme: ProgrammeCardData }) {
  return <Link to={`/programmes/${p.slug}`} className="group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition duration-300 hover:-translate-y-1 hover:border-primary/40 hover:shadow-md motion-reduce:transform-none">
    <CourseThumb src={p.image_url} title={p.title} category={p.category} className="!aspect-[16/10] rounded-none" />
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
  const base = useCourseBase()
  return <Link to={`${base}/${c.slug}`} className={'group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition duration-300 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md motion-reduce:transform-none' + (row ? ' sm:flex-row' : '')}>
    <div className={'relative' + (row ? ' sm:w-56 sm:shrink-0' : '')}>
      <CourseThumb src={c.thumbnail_url} title={c.title} category={c.category} className="!aspect-[16/10] rounded-none" />
      <EnrolmentBadge course={c} className="absolute top-3 right-3" />
    </div>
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
