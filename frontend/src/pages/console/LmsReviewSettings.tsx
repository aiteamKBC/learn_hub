import { sectionTitle } from '@/components/learning/CourseWorkspace'
import { CourseDetailsFields } from './LmsCoursePreparation'
import { CourseCashPricing } from './CourseCashPricing'
import { useLmsTutors, type ReviewData, type ReviewWorkspace } from '@/features/console/lms-review'
import { useConsoleCategories, useConsoleCourse, useConsoleCourses } from '@/features/console/courses'
import { useConsoleProgrammes } from '@/features/catalogue/api'
import { RichText } from '@/pages/studio/builder/curriculum/RichText'
import { CoverField } from '@/features/catalogue/CoverField'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { Checkbox } from '@/components/ui/switch'
import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/misc'
import { duration } from '@/lib/format'
import { useState } from 'react'
import { ChevronDown } from 'lucide-react'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void }

export function ReviewDisplay({ workspace, data, change }: Props) {
  const [search, setSearch] = useState('')
  const tutors = useLmsTutors()
  const categories = useConsoleCategories()
  const programmes = useConsoleProgrammes()
  const courses = useConsoleCourses({ tab: 'all', q: search })
  const course = useConsoleCourse(data.presentation.course_id ?? '')
  const p = data.presentation
  const update = (patch: Partial<ReviewData['presentation']>) => change({ ...data, presentation: { ...p, ...patch } })
  return <div className="lms-review-display">
    <Card className="grid gap-6 p-5 sm:p-7"><div><h2 className="text-xl font-semibold">What learners see</h2><p className="mt-2 text-muted">Review the title, image and where this course appears.</p></div>
      <Field label="Assigned instructor / tutor">{props => <NativeSelect {...props} value={p.tutor_id ?? ''} onChange={event => update({ tutor_id: event.target.value || null })}><option value="">Use the source lecturer information</option>{tutors.data?.map(item => <option key={item.id} value={item.id}>{item.name}{item.headline ? ` / ${item.headline}` : ''}</option>)}</NativeSelect>}</Field>
      <p className="text-sm text-muted">Choose an approved instructor account. Its public name, photo and profile are used when this course is published.</p>
      <Field label="Course title">{props => <Input {...props} value={p.title} maxLength={160} onChange={event => update({ title: event.target.value })} />}</Field>
      <Field label="Short caption">{props => <Textarea {...props} value={p.caption} maxLength={240} onChange={event => update({ caption: event.target.value })} />}</Field>
      <Field label="Course overview">{props => <RichText id={props.id} label="Course overview" value={p.overview} onChange={overview => update({ overview })} />}</Field>
      <CourseDetailsFields workspace={workspace} data={data} change={change} />
      <div className="grid gap-4 sm:grid-cols-2"><Field label="Category on our platform">{props => <NativeSelect {...props} value={p.category_id ?? ''} onChange={event => update({ category_id: event.target.value || null })}><option value="">Choose a category</option>{categories.data?.filter(item => item.is_active).map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</NativeSelect>}</Field><Field label="Programme on our platform">{props => <NativeSelect {...props} value={p.programme_id ?? ''} onChange={event => update({ programme_id: event.target.value || null })}><option value="">Standalone course</option>{programmes.data?.items.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</NativeSelect>}</Field></div>
      <label className="flex min-h-12 items-center gap-3 rounded-xl bg-primary-soft p-4"><Checkbox checked={p.featured} onCheckedChange={value => update({ featured: value === true })} /><span className="font-medium">Feature this course on the home page</span></label>
      <Field label="Display order (lower numbers first)">{props => <Input {...props} type="number" min={0} max={100000} value={p.sort_order} onChange={event => update({ sort_order: Number(event.target.value) })} />}</Field>
      <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Course mapping and lecturer</summary><div className="mt-5 grid gap-4"><Field label="Find a catalogue course">{props => <Input {...props} value={search} onChange={event => setSearch(event.target.value)} placeholder="Search course titles" />}</Field><Field label="Catalogue course">{props => <NativeSelect {...props} value={p.course_id ?? ''} onChange={event => update({ course_id: event.target.value || null })}><option value="">Choose a course</option>{p.course_id ? <option value={p.course_id}>{course.data?.title ?? 'Current course mapping'}</option> : null}{courses.data?.pages.flatMap(page => page.items).filter(item => item.id !== p.course_id).map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</NativeSelect>}</Field>{courses.hasNextPage ? <Button variant="ghost" onClick={() => void courses.fetchNextPage()}>Load more courses</Button> : null}<Field label="Lecturer">{props => <Input {...props} value={p.lecturer_name} maxLength={160} onChange={event => update({ lecturer_name: event.target.value })} />}</Field><Field label="Group or edition label">{props => <Input {...props} value={p.group_label} maxLength={160} onChange={event => update({ group_label: event.target.value })} />}</Field></div></details>
      {categories.error || programmes.error || tutors.error ? <ErrorState message={(categories.error || programmes.error || tutors.error)!.message} /> : null}
    </Card>
    <Card className="grid content-start gap-4 p-5"><CoverField previewUrl={p.image_url === workspace.current.presentation.image_url ? workspace.source.image_url : undefined} value={p.image_url} onChange={image_url => update({ image_url })} /><div className="border-t border-border pt-5"><h3 className="text-lg font-semibold">{p.title || 'Course title'}</h3><p className="mt-2 leading-relaxed text-muted">{p.caption}</p><p className="mt-4 text-sm text-muted">{p.featured ? 'Home page and course catalogue' : 'Course catalogue'} · Hidden until published</p></div></Card>
  </div>
}

export function ReviewPricing({ workspace, data, change }: Props) {
  const [stageWeek, setStageWeek] = useState('')
  const [pricingWeek, setPricingWeek] = useState('')
  const prices = new Map(data.components.map(item => [item.component_id, item]))
  const setPrice = (id: string, value: string) => change({ ...data, components: data.components.map(item => item.component_id === id ? { ...item, token_price: value === '' ? null : Number(value) } : item) })
  return <div className="grid gap-5">
    <CourseCashPricing workspace={workspace} data={data} change={change} />
    <Card className="grid gap-5 p-5 sm:p-7"><h2 className="text-xl font-semibold">Other purchase options</h2><Field label="Whole course token price (optional)">{props => <Input {...props} type="number" min={0} max={1000000000} value={data.full_course_tokens ?? ''} placeholder="Not offered for tokens" onChange={event => change({ ...data, full_course_tokens: event.target.value === '' ? null : Number(event.target.value) })} />}</Field><Field label="Delivery offered to our learners">{props => <NativeSelect {...props} value={data.presentation.delivery_kind} onChange={event => change({ ...data, presentation: { ...data.presentation, delivery_kind: event.target.value } })}><option value="review">Needs review</option><option value="live">Live sessions</option><option value="mix">Live sessions and recordings</option><option value="recorded">Recordings only</option></NativeSelect>}</Field><p className="text-sm text-muted">Individual activity and stage prices below are optional. Existing purchases keep their access.</p></Card>
    <Card className="p-5 sm:p-7"><h2 className="text-xl font-semibold">Activity token prices</h2><p className="mt-2 text-muted">Open a section to review its activity prices. Leave a price blank to include the activity only with course or stage access. These prices do not change the whole course price.</p><div className="mt-6 divide-y divide-border">{workspace.weeks.map(week => {
      const open = pricingWeek === week.id
      const activities = workspace.activities.filter(item => item.week_id === week.id)
      return <section key={week.id} className="py-2">
        <h3><button type="button" className="flex min-h-12 w-full items-center justify-between gap-3 rounded-xl px-3 py-3 text-left font-semibold hover:bg-surface-2" aria-expanded={open} aria-controls={`pricing-week-${week.id}`} onClick={() => setPricingWeek(open ? '' : week.id)}><span className="min-w-0">{sectionTitle(week.title)}<span className="mt-1 block text-sm font-normal text-muted">{activities.length} activities</span></span><ChevronDown className={`size-5 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} /></button></h3>
        <div id={`pricing-week-${week.id}`} hidden={!open} className="divide-y divide-border">{open ? activities.map(item => <div key={item.id} className="grid items-center gap-3 py-4 sm:grid-cols-[minmax(0,1fr)_180px]"><div className="min-w-0"><p className="font-medium">{item.title}</p><p className="mt-1 text-sm capitalize text-muted">{item.kind.replaceAll('_', ' ')} · {item.duration_seconds ? duration(item.duration_seconds) : prices.get(item.id)?.estimated_minutes ? `${prices.get(item.id)!.estimated_minutes}m estimate` : 'Duration not set'}</p></div><Input aria-label={`Token price for ${item.title}`} disabled={item.hidden || item.removed} type="number" min={1} max={1000000000} placeholder="Course only" value={prices.get(item.id)?.token_price ?? ''} onChange={event => setPrice(item.id, event.target.value)} /></div>) : null}</div>
      </section>
    })}</div></Card>
    <Card className="grid gap-4 p-5 sm:p-7"><h2 className="text-xl font-semibold">Sell a section as a stage</h2><p className="text-muted">Offer a group of activities together. Set its title and token price below.</p><div className="flex flex-wrap gap-3"><NativeSelect aria-label="Section for a new stage" value={stageWeek} className="w-full sm:max-w-md" onChange={event => setStageWeek(event.target.value)}><option value="">Choose a section</option>{workspace.weeks.filter(week => workspace.activities.filter(item => item.week_id === week.id).length >= 2).map(week => <option key={week.id} value={week.id}>{sectionTitle(week.title)}</option>)}</NativeSelect><Button variant="secondary" disabled={!stageWeek} onClick={() => { const week = workspace.weeks.find(item => item.id === stageWeek); if (week) { change({ ...data, bundles: [...data.bundles, { offer_id: null, version: 0, title: week.title, component_ids: workspace.activities.filter(item => item.week_id === stageWeek && !item.hidden && !item.removed).map(item => item.id), token_price: 1, enabled: false }] }); setStageWeek('') } }}>Add stage to draft</Button></div></Card>
    {data.bundles.length ? <Card className="p-5 sm:p-7"><h2 className="mb-5 text-xl font-semibold">Course stages</h2><div className="grid gap-5">{data.bundles.map((bundle, index) => <div key={bundle.offer_id ?? index} className="grid gap-3 rounded-xl border border-border p-4"><Field label="Stage title">{props => <Input {...props} value={bundle.title} onChange={event => change({ ...data, bundles: data.bundles.map((item, i) => i === index ? { ...item, title: event.target.value } : item) })} />}</Field><p>{bundle.component_ids.length} activities</p><Field label="Stage token price">{props => <Input {...props} type="number" min={1} value={bundle.token_price} onChange={event => change({ ...data, bundles: data.bundles.map((item, i) => i === index ? { ...item, token_price: Number(event.target.value) } : item) })} />}</Field><label className="flex items-center gap-3"><Checkbox checked={bundle.enabled} onCheckedChange={value => change({ ...data, bundles: data.bundles.map((item, i) => i === index ? { ...item, enabled: value === true } : item) })} />Offer this stage</label><Button variant="ghost" onClick={() => change({ ...data, bundles: data.bundles.filter((_, i) => i !== index) })}>Remove from draft</Button></div>)}</div></Card> : null}
  </div>
}
