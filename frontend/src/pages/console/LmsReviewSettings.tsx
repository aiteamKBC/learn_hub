import { sectionTitle } from '@/components/learning/CourseWorkspace'
import { CourseDetailsFields } from './LmsCoursePreparation'
import { CourseCashPricing } from './CourseCashPricing'
import { TokenCashEquivalent } from './TokenCashEquivalent'
import { activityRuleKey } from '@/features/console/lms-tariffs'
import { CourseActivityRates } from './CourseActivityRates'
import { CourseTokenAllocation } from './CourseTokenAllocation'
import { CourseStages } from './CourseStages'
import { LmsSourceDefaults } from './LmsSourceDefaults'
import { CoursePlacementFields } from './CoursePlacementFields'
import { useLmsTutors, type ReviewData, type ReviewWorkspace } from '@/features/console/lms-review'
import { useConsoleCourse, useConsoleCourses } from '@/features/console/courses'
import { RichText } from '@/pages/studio/builder/curriculum/RichText'
import { CoverField } from '@/features/catalogue/CoverField'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { Checkbox } from '@/components/ui/switch'
import { Button } from '@/components/ui/button'
import { ErrorState } from '@/components/ui/misc'
import { duration } from '@/lib/format'
import { Link } from '@/lib/router'
import { useState } from 'react'
import { ChevronDown } from 'lucide-react'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void; onEditing?: (value: boolean) => void; onInstalments?: () => void }

export function ReviewDisplay({ workspace, data, change }: Props) {
  const [search, setSearch] = useState(() => data.presentation.title || workspace.source.source_title)
  const tutors = useLmsTutors()
  const courses = useConsoleCourses({ tab: 'all', q: search })
  const course = useConsoleCourse(data.presentation.course_id ?? '')
  const p = data.presentation
  const update = (patch: Partial<ReviewData['presentation']>) => change({ ...data, presentation: { ...p, ...patch } })
  return <div className="grid gap-5"><LmsSourceDefaults workspace={workspace} data={data} change={change} /><div className="lms-review-display">
    <Card className="grid gap-6 p-5 sm:p-7"><div><h2 className="text-xl font-semibold">What learners see</h2><p className="mt-2 text-muted">Review the title, image and where this course appears.</p></div>
      <Field label="Assigned instructor / tutor">{props => <NativeSelect {...props} value={p.tutor_id ?? ''} onChange={event => update({ tutor_id: event.target.value || null })}><option value="">Use the source lecturer information</option>{tutors.data?.map(item => <option key={item.id} value={item.id}>{item.name}{item.headline ? ` / ${item.headline}` : ''}</option>)}</NativeSelect>}</Field>
      <p className="text-sm text-muted">Choose an approved instructor account. Its public name, photo and profile are used when this course is published.</p>
      <Field label="Course title">{props => <Input {...props} value={p.title} maxLength={160} onChange={event => update({ title: event.target.value })} />}</Field>
      <Field label="Short caption">{props => <Textarea {...props} value={p.caption} maxLength={240} onChange={event => update({ caption: event.target.value })} />}</Field>
      <Field label="Course overview">{props => <RichText id={props.id} label="Course overview" value={p.overview} onChange={overview => update({ overview })} />}</Field>
      <CourseDetailsFields workspace={workspace} data={data} change={change} />
      <CoursePlacementFields value={p} change={update} />
      <label className="flex min-h-12 items-center gap-3 rounded-xl bg-primary-soft p-4"><Checkbox checked={p.featured} onCheckedChange={value => update({ featured: value === true })} /><span className="font-medium">Feature this course on the home page</span></label>
      <Field label="Display order (lower numbers first)">{props => <Input {...props} type="number" min={0} max={100000} value={p.sort_order} onChange={event => update({ sort_order: Number(event.target.value) })} />}</Field>
      <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Course mapping and lecturer</summary><div className="mt-5 grid gap-4"><Field label="Find a catalogue course">{props => <Input {...props} value={search} onChange={event => setSearch(event.target.value)} placeholder="Search course titles" />}</Field><Field label="Catalogue course">{props => <NativeSelect {...props} value={p.course_id ?? ''} onChange={event => update({ course_id: event.target.value || null })}><option value="">Choose a course</option>{p.course_id ? <option value={p.course_id}>{course.data?.title ?? 'Current course mapping'}</option> : null}{courses.data?.pages.flatMap(page => page.items).filter(item => item.id !== p.course_id).map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</NativeSelect>}</Field>{courses.hasNextPage ? <Button variant="ghost" onClick={() => void courses.fetchNextPage()}>Load more courses</Button> : null}<Field label="Lecturer">{props => <Input {...props} value={p.lecturer_name} maxLength={160} onChange={event => update({ lecturer_name: event.target.value })} />}</Field><Field label="Group or edition label">{props => <Input {...props} value={p.group_label} maxLength={160} onChange={event => update({ group_label: event.target.value })} />}</Field></div></details>
      {tutors.error ? <ErrorState message={tutors.error.message} /> : null}
    </Card>
    <Card className="grid content-start gap-4 p-5"><CoverField previewUrl={p.image_url === workspace.current.presentation.image_url ? workspace.source.image_url : undefined} value={p.image_url} onChange={image_url => update({ image_url })} /><div className="border-t border-border pt-5"><h3 className="text-lg font-semibold">{p.title || 'Course title'}</h3><p className="mt-2 leading-relaxed text-muted">{p.caption}</p><p className="mt-4 text-sm text-muted">{p.featured ? 'Home page and course catalogue' : 'Course catalogue'} · Hidden until published</p></div></Card>
  </div></div>
}

export function ReviewPricing({ workspace, data, change, onEditing, onInstalments }: Props) {
  const [pricingWeek, setPricingWeek] = useState('')
  const pendingTotal = data.token_policy?.use_activity_total && !data.token_policy.review_hash
  const prices = new Map(data.components.map(item => [item.component_id, item]))
  const setPrice = (id: string, value: string) => change({ ...data, components: data.components.map(item => item.component_id === id ? { ...item, token_price: value === '' ? null : Number(value) } : item) })
  const setReviewedPrice = (id: string, value: string) => {
    const policy = data.token_policy
    if (!policy) return
    const overrides = { ...policy.overrides }
    let price: number | null = null
    if (value === '') delete overrides[id]
    else {
      const parsed = Number(value)
      if (!Number.isSafeInteger(parsed) || parsed < 0 || parsed > 1_000_000_000) return
      overrides[id] = parsed
      price = parsed
    }
    change({ ...data, components: data.components.map(item => item.component_id === id ? { ...item, token_price: price } : item), token_policy: { ...policy, overrides, review_reason: policy.review_reason || 'Admin reviewed activity token price.', review_hash: '' } })
  }
  const unresolvedPrices = workspace.activities.filter(item => {
    const key = activityRuleKey(item, data.token_policy?.rules ?? {})
    return !!data.token_policy?.rules?.[key] && data.token_policy.overrides?.[item.id] === undefined && prices.get(item.id)?.token_price == null && !item.hidden && !item.removed
  }).length
  const activitySubtotal = data.components.reduce((sum, item) => sum + (data.token_policy?.overrides?.[item.component_id] ?? item.token_price ?? 0), 0)
  return <div className="grid gap-5">
    <CourseCashPricing workspace={workspace} data={data} change={change} />
    <Card className="grid gap-5 p-5 sm:p-7"><h2 className="text-xl font-semibold">Other purchase options</h2><Field label="Whole course token price (optional)">{props => <Input {...props} type="number" min={0} max={1000000000} disabled={!!data.token_policy?.use_activity_total} value={pendingTotal ? '' : data.full_course_tokens ?? ''} placeholder={pendingTotal ? 'Awaiting calculated activity total' : 'Not offered for tokens'} onChange={event => change({ ...data, full_course_tokens: event.target.value === '' ? null : Number(event.target.value) })} />}</Field><TokenCashEquivalent tokens={pendingTotal ? null : data.full_course_tokens} />{pendingTotal && <p role="status" className="text-sm text-muted">Calculate and apply all activity prices to set the whole-course token total.</p>}<p className="text-sm text-muted">Manage token value and packs separately from this course. <Link className="text-primary underline underline-offset-4" to="/console/token-pricing" target="_blank" rel="noopener noreferrer">Open token pricing in a new tab</Link></p><Field label="Delivery offered to our learners">{props => <NativeSelect {...props} value={data.presentation.delivery_kind} onChange={event => change({ ...data, presentation: { ...data.presentation, delivery_kind: event.target.value } })}><option value="review">Needs review</option><option value="live">Live sessions</option><option value="mix">Live sessions and recordings</option><option value="recorded">Recordings only</option></NativeSelect>}</Field><p className="text-sm text-muted">Individual activity and stage prices below are optional. Existing purchases keep their access.</p></Card>
    <CourseActivityRates workspace={workspace} data={data} change={change} />
    {!Object.keys(data.token_policy?.rules ?? {}).length && <CourseTokenAllocation workspace={workspace} data={data} change={change} />}
    <Card className="p-5 sm:p-7"><h2 className="text-xl font-semibold">Activity token prices</h2><p className="mt-2 text-muted">Open a section to review its activity prices. Leave a price blank to include the activity only with course or stage access. Apply reviewed prices above to update this draft list. Activities with a pricing rule are adjusted in the rule preview.</p>{Object.keys(data.token_policy?.rules ?? {}).length ? <p className="mt-3 rounded-xl bg-surface-2 p-4 text-sm">Priced activity subtotal: <strong>{activitySubtotal.toLocaleString()} tokens</strong>{unresolvedPrices ? ` · ${unresolvedPrices} activities still need review; the whole-course total is not changed until all are priced.` : ' · All measured prices are available.'}</p> : null}<div className="mt-6 divide-y divide-border">{workspace.weeks.map(week => {
      const open = pricingWeek === week.id
      const activities = workspace.activities.filter(item => item.week_id === week.id)
      return <section key={week.id} className="py-2">
        <h3><button type="button" className="flex min-h-12 w-full items-center justify-between gap-3 rounded-xl px-3 py-3 text-left font-semibold hover:bg-surface-2" aria-expanded={open} aria-controls={`pricing-week-${week.id}`} onClick={() => setPricingWeek(open ? '' : week.id)}><span className="min-w-0">{sectionTitle(week.title)}<span className="mt-1 block text-sm font-normal text-muted">{activities.length} activities</span></span><ChevronDown className={`size-5 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} /></button></h3>
        <div id={`pricing-week-${week.id}`} hidden={!open} className="divide-y divide-border">{open ? activities.map(item => {
          const rule = data.token_policy?.rules?.[activityRuleKey(item, data.token_policy?.rules ?? {})]
          const override = data.token_policy?.overrides?.[item.id]
          const needsReview = !!rule && prices.get(item.id)?.token_price == null && override === undefined
          const editableOverride = !!rule && (needsReview || override !== undefined)
          return <div key={item.id} className="grid items-center gap-3 py-4 sm:grid-cols-[minmax(0,1fr)_180px]"><div className="min-w-0"><p className="font-medium">{item.title}</p><p className="mt-1 text-sm capitalize text-muted">{item.kind.replaceAll('_', ' ')} · {item.duration_seconds ? duration(item.duration_seconds) : prices.get(item.id)?.estimated_minutes ? `${prices.get(item.id)!.estimated_minutes}m estimate` : 'Duration not set'}</p>{editableOverride ? <p className="mt-1 text-sm text-warning">{override === undefined ? 'Needs review: enter a whole-number manual price, or leave blank to include it only with course or stage access.' : 'Manual override: this price replaces the automatic rule. Clear it to return to Needs review.'}</p> : null}</div>{editableOverride ? <Input aria-label={`Manual token price override for ${item.title}`} type="number" min={0} max={1000000000} step={1} placeholder="Needs review" value={override ?? ''} onChange={event => setReviewedPrice(item.id, event.target.value)} /> : <Input aria-label={`Token price for ${item.title}`} disabled={item.hidden || item.removed || !!rule} type="number" min={0} max={1000000000} placeholder={rule ? "Needs review" : "Course only"} value={prices.get(item.id)?.token_price ?? ''} onChange={event => setPrice(item.id, event.target.value)} />}</div>
        }) : null}</div>
      </section>
    })}</div></Card>
    <CourseStages workspace={workspace} data={data} change={change} onEditing={onEditing} onInstalments={onInstalments} />
  </div>
}
