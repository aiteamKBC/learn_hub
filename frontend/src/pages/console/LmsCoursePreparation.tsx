import { CheckCircle2, Circle, Users } from 'lucide-react'
import { Avatar } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { type ReviewData, type ReviewWorkspace, useLmsTutors } from '@/features/console/lms-review'
import { Link } from '@/lib/router'
import { shortDate } from '@/lib/format'
import { CourseAccessPeriod } from './CourseAccessPeriod'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (next: ReviewData) => void }
type Setup = Required<NonNullable<ReviewData['presentation']['setup']>>
export const courseSetup = (data: ReviewData): Setup => ({ level: 'all', language: 'en', access_days: null, access_duration: null, coach_required: false, coach_included: null, ...data.presentation.setup, outcomes: data.presentation.setup?.outcomes ?? [], team: data.presentation.setup?.team ?? [] })

export function CourseDetailsFields({ data, change }: Props) {
  const setup = courseSetup(data)
  const update = (patch: Partial<Setup>) => change({ ...data, presentation: { ...data.presentation, setup: { ...setup, ...patch } } })
  return <section className="grid gap-5 border-t border-border pt-5"><h3 className="font-semibold">Learning outcomes and access</h3>
    <div className="grid gap-5 sm:grid-cols-2"><Field label="Course level">{props => <NativeSelect {...props} value={setup.level} onChange={event => update({ level: event.target.value })}>{[['all', 'All levels'], ['beginner', 'Beginner'], ['intermediate', 'Intermediate'], ['advanced', 'Advanced']].map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect>}</Field><Field label="Language">{props => <NativeSelect {...props} value={setup.language} onChange={event => update({ language: event.target.value })}>{[['en', 'English'], ['ar', 'Arabic'], ['fr', 'French'], ['de', 'German'], ['es', 'Spanish'], ['it', 'Italian'], ['pt', 'Portuguese'], ['nl', 'Dutch'], ['pl', 'Polish'], ['tr', 'Turkish'], ['ur', 'Urdu'], ['hi', 'Hindi'], ['zh', 'Chinese']].map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect>}</Field></div>
    <label className="grid gap-2 font-medium">What learners will be able to do<Textarea aria-label="Learning outcomes" rows={5} placeholder="One learning outcome per line" value={setup.outcomes.join('\n')} onChange={event => update({ outcomes: event.target.value.split('\n').slice(0, 20) })} /><span className="text-sm font-normal text-muted">One outcome per line, up to 20. These appear on the course page.</span></label>
    <CourseAccessPeriod setup={setup} change={update} />
  </section>
}

export function ReviewTeam({ data, change }: Props) {
  const tutors = useLmsTutors(), setup = courseSetup(data)
  const update = (patch: Partial<Setup>) => change({ ...data, presentation: { ...data.presentation, setup: { ...setup, ...patch } } })
  const included = setup.coach_included ?? (setup.coach_required || setup.team.length > 0)
  const lead = tutors.data?.find(person => person.id === data.presentation.tutor_id)
  const remaining = tutors.data?.filter(person => person.id !== data.presentation.tutor_id && !setup.team.some(member => member.user_id === person.id)) ?? []
  return <Card className="grid gap-6 p-5 sm:p-7"><div><h2 className="flex items-center gap-2 text-xl font-semibold"><Users />Teaching team</h2><p className="mt-2 text-muted">The main instructor teaches the course. A Coach provides bookable support alongside the instructor.</p></div>
    {tutors.error ? <ErrorState message={tutors.error.message} onRetry={() => void tutors.refetch()} /> : null}
    <Field label="Main instructor">{props => <NativeSelect {...props} disabled={tutors.isPending} value={data.presentation.tutor_id ?? ''} onChange={event => change({ ...data, presentation: { ...data.presentation, tutor_id: event.target.value || null } })}><option value="">Choose the main instructor</option>{tutors.data?.filter(person => !setup.team.some(member => member.user_id === person.id)).map(person => <option key={person.id} value={person.id}>{person.name}{person.headline ? ` ? ${person.headline}` : ''}</option>)}</NativeSelect>}</Field>
    {lead ? <div className="flex items-center gap-4 rounded-xl bg-surface-2 p-4"><Avatar name={lead.name} src={lead.avatar_url} size="lg" /><div className="min-w-0 flex-1 break-words"><p className="font-semibold">{lead.name}</p><p className="mt-1 text-sm text-muted">Main instructor ? {lead.headline}</p>{lead.slug ? <Link className="mt-2 inline-block text-sm text-primary" to={`/instructors/${lead.slug}`}>View instructor profile</Link> : null}</div></div> : <p className="text-sm text-muted">LMS instructor: {data.presentation.lecturer_name || 'Not supplied'}</p>}
    <label className="flex min-h-12 items-center gap-3"><input type="checkbox" checked={included} onChange={event => change({ ...data, pricing: !event.target.checked && data.pricing ? { ...data.pricing, coaching_extra_minor: null } : data.pricing, presentation: { ...data.presentation, setup: { ...setup, coach_included: event.target.checked, coach_required: event.target.checked } } })} />Offer a Coach with this course</label>
    <p className="text-sm text-muted">Learners can buy the course with or without coaching, and add coaching later. Set an optional extra charge in Pricing. A paid purchase is required before the booking link appears.</p>
    {included && !setup.team.length ? <p role="alert" className="rounded-xl bg-surface-2 p-4">Choose a Coach and add their LMS booking link before publishing.</p> : null}
    <section className="grid gap-4 border-t border-border pt-5"><h3 className="text-lg font-semibold">Coaches</h3>
      {setup.team.map(member => { const person = tutors.data?.find(item => item.id === member.user_id); const edit = (patch: Partial<typeof member>) => update({ team: setup.team.map(item => item.user_id === member.user_id ? { ...item, ...patch, role: 'coach' } : item) }); return <div key={member.user_id} className="grid gap-4 rounded-xl border border-border p-4"><div className="flex flex-wrap items-center gap-3"><Avatar name={person?.name ?? 'Coach'} src={person?.avatar_url} /><div className="min-w-0 flex-1 break-words"><p className="font-semibold">{person?.name ?? 'Loading coach?'}</p><p className="text-sm text-muted">Coach</p></div><Button variant="ghost" onClick={() => update({ team: setup.team.filter(item => item.user_id !== member.user_id) })}>Remove from draft</Button></div>
        <Field label={`Booking link for ${person?.name ?? 'coach'}`}>{props => <Input {...props} type="url" placeholder="https://outlook.office.com/book/?" value={member.booking_url ?? ''} maxLength={2048} onChange={event => edit({ booking_url: event.target.value })} />}</Field>
        {member.source_email ? <p className="break-all text-sm text-muted">LMS coach email: {member.source_email}</p> : null}
        <p className="text-sm text-muted">Use the booking page, not a meeting join link. Learners choose an available appointment there.</p>
        <label className="flex min-h-11 items-center gap-3"><input type="checkbox" disabled={!included} checked={member.show_to_learners ?? true} onChange={event => edit({ show_to_learners: event.target.checked })} />Show coach on the course page</label>
        <label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={member.can_edit} onChange={event => edit({ can_edit: event.target.checked })} />Can edit course content</label>
      </div> })}
      <NativeSelect disabled={tutors.isPending || !remaining.length} aria-label="Add a coach" value="" onChange={event => { if (event.target.value) update({ team: [...setup.team, { user_id: event.target.value, role: 'coach', can_edit: false, show_to_learners: true, booking_url: '', source_email: '' }] }) }}><option value="">Add a coach</option>{remaining.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}</NativeSelect>
    </section>
    <p className="text-sm text-muted">Showing the Coach publicly and granting content editing permission are separate choices. Purchased coaching opens the Coach's booking page without automatically creating a meeting.</p>
  </Card>
}

export function PreparationChecklist({ workspace, data, contentReady, contentIssues = [], go }: { workspace: ReviewWorkspace; data: ReviewData; contentReady?: boolean; contentIssues?: string[]; go: (section: string) => void }) {
  const p = data.presentation, setup = courseSetup(data)
  const rows = [
    { name: 'Display details', section: 'display', ready: !!(p.title && p.image_url && p.caption && p.overview && setup.outcomes.some(Boolean)), description: 'Title, cover, benefit, overview and learning outcomes' },
    { name: 'Classification', section: 'display', ready: !!(p.category_id && setup.level && setup.language), description: 'Category, programme or standalone, level and language' },
    { name: 'Teaching team', section: 'team', ready: !!p.tutor_id && (!setup.coach_required || setup.team.some(m => (m.role === 'coach' || m.role === 'co_instructor') && !!m.booking_url)), description: 'Main instructor and the Coach booking link, when coaching is offered' },
    { name: 'Study and access', section: 'learners', ready: ['live', 'mix', 'recorded'].includes(p.delivery_kind), description: `${p.delivery_kind === 'mix' ? 'Mixed' : p.delivery_kind} · ${setup.access_days ? `${setup.access_days} days’ access` : 'Lifetime access'}${workspace.source.start_date ? ` · ${shortDate(workspace.source.start_date)}` : ''}` },
    { name: 'Pricing', section: 'pricing', ready: data.cash_price === 'free' || (data.cash_price === 'manual' ? (data.pricing?.amount_minor ?? 0) > 0 : !!data.cash_price), description: 'Whole-course price, optional tokens and stages' },
    { name: 'Learning materials', section: 'publish', ready: contentReady === true, description: contentReady === undefined ? 'Run the learning material checks below' : contentReady ? 'Material checks passed' : `${contentIssues.length} issues need review` },
    { name: 'Home placement', section: 'display', ready: !!p.featured, description: p.featured ? `Selected for home · display order ${p.sort_order}` : 'Choose whether this course appears on home' },
  ]
  return <Card className="grid gap-5 p-5 sm:p-7"><div><h2 className="text-xl font-semibold">Review before publication</h2><p className="mt-2 text-muted">{rows.filter(row => row.ready).length} of {rows.length} preparation steps complete. Save the draft, review the learner preview, then publish when ready.</p></div><div className="grid gap-3 md:grid-cols-2">{rows.map(row => <button key={row.name} type="button" className="flex min-w-0 items-start gap-3 rounded-xl border border-border p-4 text-left hover:bg-surface-2" onClick={() => go(row.section)}>{row.ready ? <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-success" /> : <Circle className="mt-0.5 size-5 shrink-0 text-muted" />}<span><strong className="block">{row.name}</strong><span className="mt-1 block text-sm text-muted">{row.description}</span></span></button>)}</div></Card>
}
