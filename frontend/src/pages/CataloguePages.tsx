import { ArrowLeft, ArrowRight, BookOpen, Check, Clock, GraduationCap } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'

import { DashboardBackdrop } from '@/components/art/dashboard-backdrop'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { NativeSelect } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useCategories, useCourse, useCourses } from '@/features/catalog/api'
import { CourseCard } from '@/features/catalog/CourseCard'
import { useCategoryPage, useProgramme, useProgrammes } from '@/features/catalogue/api'
import { ProgrammeCard } from '@/features/catalogue/cards'
import { Link, useNavigate } from '@/lib/router'

export function CatalogueFrame({ children }: { children: ReactNode }) {
  return <div className="relative isolate min-h-[70vh] overflow-hidden"><DashboardBackdrop /><div className="relative mx-auto max-w-7xl px-4 py-8 sm:px-6 sm:py-12 lg:py-16">{children}</div></div>
}

function RichCopy({ value }: { value: string }) {
  return <div className="max-w-none text-sm leading-7 text-muted [&_a]:text-primary [&_h2]:my-4 [&_h2]:text-xl [&_h2]:font-semibold [&_h2]:text-text [&_li]:ml-5 [&_li]:list-disc [&_p]:mb-3" dangerouslySetInnerHTML={{ __html: value }} />
}

function Intro({ eyebrow, title, caption, image, children }: { eyebrow: string; title: string; caption?: string; image?: string; children?: ReactNode }) {
  return <div className="mb-10 grid items-center gap-7 lg:grid-cols-[1.05fr_1fr] lg:gap-12">
    <div><p className="mb-4 text-xs font-semibold tracking-[.18em] text-primary uppercase">{eyebrow}</p><h1 className="max-w-3xl text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-5xl">{title}</h1>{caption ? <p className="mt-5 max-w-2xl text-base leading-7 text-muted">{caption}</p> : null}{children}</div>
    {image ? <img src={image} alt="" className="aspect-[16/10] w-full rounded-2xl border border-border object-cover shadow-sm" fetchPriority="high" /> : null}
  </div>
}

export function ProgrammesPage() {
  const [params, setParams] = useSearchParams()
  const category = params.get('category') ?? ''
  const rows = useProgrammes(category)
  const categories = useCategories()
  const navigate = useNavigate()
  return <CatalogueFrame>
    {/* Back to the programmes section on the home page, which is where "All programmes" lives. */}
    <Button variant="secondary" className="mb-7 h-11 gap-2 rounded-full px-4 shadow-sm sm:px-5" onClick={() => navigate('/#programmes')}>
      <ArrowLeft /> <span className="hidden sm:inline">Back to home</span><span className="sm:hidden">Home</span>
    </Button>
    <Intro eyebrow="Your learning routes" title="Programmes built around your ambitions." caption="Explore a connected programme, or choose an individual course that supports your next step." />
    <label className="mb-6 block max-w-xs text-sm font-medium">Learning area<NativeSelect className="mt-2" value={category} onChange={(e) => setParams(e.target.value ? { category: e.target.value } : {})}><option value="">All areas</option>{categories.data?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}</NativeSelect></label>
    {rows.isLoading ? <Skeleton className="h-72" /> : rows.isError ? <ErrorState message={rows.error.message} onRetry={() => void rows.refetch()} /> : !rows.data?.items.length ? <EmptyState icon={<GraduationCap />} title="No programmes in this area yet" /> : <div className="stagger grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{rows.data.items.map((p) => <ProgrammeCard key={p.id} programme={p} />)}</div>}
  </CatalogueFrame>
}

export function CategoryPage() {
  const { slug = '' } = useParams()
  const result = useCategoryPage(slug)
  const courses = useCourses({ category: slug, limit: 60 })
  if (result.isLoading) return <CatalogueFrame><Skeleton className="h-80" /></CatalogueFrame>
  if (result.isError || !result.data) return <CatalogueFrame><ErrorState message={result.error?.message} onRetry={() => void result.refetch()} /></CatalogueFrame>
  const category = result.data
  return <CatalogueFrame>
    <Link to="/" className="mb-7 inline-flex items-center gap-2 text-sm text-muted hover:text-primary"><ArrowLeft className="size-4" /> All learning areas</Link>
    <Intro eyebrow="Explore your learning area" title={category.name} caption={category.description ?? ''} image={category.image_url} />
    {category.overview ? <div className="mb-10 max-w-3xl"><RichCopy value={category.overview} /></div> : null}
    <h2 className="mb-5 text-2xl font-semibold tracking-tight">Explore programmes</h2>
    {category.programmes.length ? <div className="stagger mb-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{category.programmes.map((p) => <ProgrammeCard key={p.id} programme={p} />)}</div> : <Card className="mb-10"><EmptyState icon={<GraduationCap />} title="Programmes will appear here when available" /></Card>}
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><h2 className="text-2xl font-semibold tracking-tight">Courses & modules</h2><Button asChild variant="secondary"><Link to={`/courses?category=${encodeURIComponent(slug)}`}>Browse this area <ArrowRight /></Link></Button></div>
    {courses.isLoading ? <Skeleton className="h-64" /> : courses.isError ? <ErrorState message={courses.error.message} onRetry={() => void courses.refetch()} /> : !courses.data?.items.length ? <EmptyState icon={<BookOpen />} title="No courses in this area yet" /> : <div className="stagger grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{courses.data.items.map((c) => <CourseCard key={c.id} course={c} />)}</div>}
  </CatalogueFrame>
}

export function ProgrammePage() {
  const { slug = '' } = useParams()
  const result = useProgramme(slug)
  const [pathway, setPathway] = useState('')
  if (result.isLoading) return <CatalogueFrame><Skeleton className="h-80" /></CatalogueFrame>
  if (result.isError || !result.data) return <CatalogueFrame><ErrorState message={result.error?.message} onRetry={() => void result.refetch()} /></CatalogueFrame>
  const p = result.data
  const modules = p.modules.filter((m) => !pathway || m.pathways.includes(pathway))
  return <CatalogueFrame>
    <Link to={`/categories/${p.category_slug}`} className="mb-7 inline-flex items-center gap-2 text-sm text-muted hover:text-primary"><ArrowLeft className="size-4" /> {p.category}</Link>
    <Intro eyebrow={p.category} title={p.title} caption={p.caption} image={p.image_url}><div className="mt-5 flex flex-wrap gap-2">{p.academic_level ? <Badge tone="primary">{p.academic_level}</Badge> : null}{p.study_duration ? <Badge>{p.study_duration}</Badge> : null}</div>{p.provider ? <p className="mt-4 text-sm text-muted">Programme provider · {p.provider}</p> : null}</Intro>
    <div className="mb-10 grid gap-7 lg:grid-cols-[1fr_300px]"><div><h2 className="mb-4 text-2xl font-semibold tracking-tight">About the programme</h2><RichCopy value={p.description} /></div><Card className="self-start p-5"><h2 className="font-semibold">Your learning route</h2>{p.study_format ? <p className="mt-3 text-sm text-muted">Study format · {p.study_format}</p> : null}{p.qualification ? <p className="mt-3 text-sm text-muted">{p.qualification}</p> : null}<p className="mt-3 text-sm leading-6 text-muted">Explore the courses below individually. Programme information does not enrol you on its courses.</p></Card></div>
    <h2 className="mb-4 text-2xl font-semibold tracking-tight">Courses in this programme</h2>
    {p.curriculum_note ? <Card className="mb-6 p-5"><RichCopy value={p.curriculum_note} /></Card> : null}
    {p.pathways.length ? <><div className="mb-4 flex flex-wrap gap-2" aria-label="Programme pathways"><Button variant={pathway ? 'secondary' : 'primary'} onClick={() => setPathway('')}>All courses</Button>{p.pathways.map((route) => <Button key={route.name} variant={pathway === route.name ? 'primary' : 'secondary'} onClick={() => setPathway(route.name)}>{route.name}</Button>)}</div>{pathway ? <p className="mb-6 text-sm leading-7 text-muted">{p.pathways.find((route) => route.name === pathway)?.description}</p> : null}</> : null}
    <div className="stagger grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{modules.map((m) => {
      const content = <><img src={m.image_url || p.image_url} alt="" loading="lazy" className="aspect-[16/10] w-full object-cover" /><div className="flex flex-1 flex-col gap-3 p-5"><h3 className="text-lg leading-snug font-semibold">{m.display_title}</h3>{m.display_title !== m.title ? <p className="text-xs text-muted">Course · {m.title}</p> : null}<p className="text-sm leading-relaxed text-muted">{m.caption}</p>{m.pathways.length ? <div className="flex flex-wrap gap-1">{m.pathways.map((name) => <Badge key={name}>{name}</Badge>)}</div> : null}<p className="mt-auto flex items-center justify-between gap-2 pt-2 text-xs text-muted">{m.study_duration}<span className="flex items-center gap-1 font-semibold text-primary">{m.listed ? 'View course' : 'Course information coming soon'}{m.listed ? <ArrowRight className="size-4" /> : null}</span></p></div></>
      return m.listed ? <Link key={m.id} to={`/courses/${m.slug}`} className="flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition hover:-translate-y-0.5 hover:border-primary/40">{content}</Link> : <Card key={m.id} className="flex min-w-0 flex-col overflow-hidden">{content}</Card>
    })}</div>
    <Button className="mt-8" asChild variant="secondary"><Link to={`/courses?programme=${encodeURIComponent(p.slug)}`}>Browse programme courses <ArrowRight /></Link></Button>
  </CatalogueFrame>
}

type CourseDetail = NonNullable<ReturnType<typeof useCourse>['data']>
export function InformationCoursePage({ course: c }: { course: CourseDetail }) {
  return <CatalogueFrame>
    <Link to="/courses" className="mb-7 inline-flex items-center gap-2 text-sm text-muted hover:text-primary"><ArrowLeft className="size-4" /> All courses</Link>
    <Intro eyebrow={c.category ?? 'Professional learning'} title={c.title} caption={c.subtitle} image={c.thumbnail_url}><div className="mt-5 flex flex-wrap gap-2">{c.academic_level ? <Badge tone="primary">{c.academic_level}</Badge> : null}{c.study_duration ? <Badge>{c.study_duration}</Badge> : null}</div>{c.provider ? <p className="mt-4 text-sm text-muted">Course provider · {c.provider}</p> : null}</Intro>
    <div className="grid items-start gap-8 lg:grid-cols-[1fr_300px]"><div className="space-y-8"><section><h2 className="mb-4 text-2xl font-semibold tracking-tight">About this course</h2><RichCopy value={c.description} /></section>{c.outcomes.length ? <section><h2 className="mb-4 text-2xl font-semibold tracking-tight">What you’ll learn</h2><ul className="space-y-3">{c.outcomes.map((text) => <li key={text} className="flex gap-3 text-sm leading-7 text-muted"><Check className="mt-1 size-4 shrink-0 text-primary" />{text}</li>)}</ul></section> : null}{c.outline.length ? <section><h2 className="mb-4 text-2xl font-semibold tracking-tight">Inside the course</h2><div className="divide-y divide-border rounded-2xl border border-border bg-surface px-5">{c.outline.map((part, i) => <details key={`${i}-${part.title}`} className="py-4" open={i === 0}><summary className="cursor-pointer text-base font-semibold">{part.title}</summary><p className="mt-3 text-sm leading-7 text-muted">{part.description}</p></details>)}</div></section> : null}{c.target_audience.length ? <section><h2 className="mb-4 text-2xl font-semibold tracking-tight">Who it’s for</h2>{c.target_audience.map((text) => <p key={text} className="text-sm leading-7 text-muted">{text}</p>)}</section> : null}{c.programmes.length ? <section><h2 className="mb-4 text-2xl font-semibold tracking-tight">Part of these programmes</h2><div className="grid gap-3">{c.programmes.map((p) => <Link key={p.slug} to={`/programmes/${p.slug}`} className="flex items-center justify-between gap-3 rounded-xl border border-border bg-surface p-4 text-sm font-medium hover:text-primary">{p.title}<ArrowRight className="size-4 shrink-0" /></Link>)}</div></section> : null}</div><Card className="p-6 lg:sticky lg:top-24"><Badge tone="primary">Course information</Badge><h2 className="mt-4 text-xl font-semibold">Explore your next step.</h2>{c.study_duration ? <p className="mt-4 flex items-center gap-2 text-sm text-muted"><Clock className="size-4" />{c.study_duration}</p> : null}{c.study_format ? <p className="mt-3 text-sm text-muted">Study format · {c.study_format}</p> : null}<p className="mt-4 text-sm leading-7 text-muted">Learning access and enrolment are not available yet. You can explore the course outline and related programmes.</p><Button className="mt-4 w-full" disabled>Not open for enrolment</Button></Card></div>
  </CatalogueFrame>
}
