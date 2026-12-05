import { CheckCircle2, Circle, Users } from 'lucide-react'
import { Avatar } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { type ReviewData, type ReviewWorkspace, useLmsTutors } from '@/features/console/lms-review'
import { Link } from '@/lib/router'
import { shortDate } from '@/lib/format'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (next: ReviewData) => void }
type Setup = Required<NonNullable<ReviewData['presentation']['setup']>>
export const courseSetup = (data: ReviewData): Setup => ({ level: 'all', language: 'en', access_days: null, coach_required: false, ...data.presentation.setup, outcomes: data.presentation.setup?.outcomes ?? [], team: data.presentation.setup?.team ?? [] })

export function CourseDetailsFields({ data, change }: Props) {
  const setup = courseSetup(data)
  const update = (patch: Partial<Setup>) => change({ ...data, presentation: { ...data.presentation, setup: { ...setup, ...patch } } })
  return <section className="grid gap-5 border-t border-border pt-5"><h3 className="font-semibold">Learning outcomes and access</h3>
    <div className="grid gap-5 sm:grid-cols-2"><Field label="Course level">{props => <NativeSelect {...props} value={setup.level} onChange={event => update({ level: event.target.value })}>{[['all', 'All levels'], ['beginner', 'Beginner'], ['intermediate', 'Intermediate'], ['advanced', 'Advanced']].map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect>}</Field><Field label="Language">{props => <NativeSelect {...props} value={setup.language} onChange={event => update({ language: event.target.value })}>{[['en', 'English'], ['ar', 'Arabic'], ['fr', 'French'], ['de', 'German'], ['es', 'Spanish'], ['it', 'Italian'], ['pt', 'Portuguese'], ['nl', 'Dutch'], ['pl', 'Polish'], ['tr', 'Turkish'], ['ur', 'Urdu'], ['hi', 'Hindi'], ['zh', 'Chinese']].map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect>}</Field></div>
    <label className="grid gap-2 font-medium">What learners will be able to do<Textarea aria-label="Learning outcomes" rows={5} placeholder="One learning outcome per line" value={setup.outcomes.join('\n')} onChange={event => update({ outcomes: event.target.value.split('\n').slice(0, 20) })} /><span className="text-sm font-normal text-muted">One outcome per line, up to 20. These appear on the course page.</span></label>
    <Field label="Student access (days)">{props => <Input {...props} type="number" min={1} max={3650} placeholder="Lifetime access" value={setup.access_days ?? ''} onChange={event => update({ access_days: event.target.value ? Number(event.target.value) : null })} />}</Field>
    <p className="text-sm text-muted">A new access period applies to new purchases. Existing learners keep their purchased access.</p>
  </section>
}

export function ReviewTeam({ data, change }: Props) {
  const tutors = useLmsTutors()
  const setup = courseSetup(data)
  const update = (patch: Partial<Setup>) => change({ ...data, presentation: { ...data.presentation, setup: { ...setup, ...patch } } })
  const lead = tutors.data?.find(person => person.id === data.presentation.tutor_id)
  const remaining = tutors.data?.filter(person => person.id !== data.presentation.tutor_id && !setup.team.some(member => member.user_id === person.id)) ?? []
  return <Card className="grid gap-6 p-5 sm:p-7"><div><h2 className="flex items-center gap-2 text-xl font-semibold"><Users />Teaching team</h2><p className="mt-2 text-muted">Use approved instructor profiles so learners see the right name, photo and role.</p></div>
    {tutors.error ? <ErrorState message={tutors.error.message} onRetry={() => void tutors.refetch()} /> : null}
    <Field label="Main instructor">{props => <NativeSelect {...props} disabled={tutors.isPending} value={data.presentation.tutor_id ?? ''} onChange={event => change({ ...data, presentation: { ...data.presentation, tutor_id: event.target.value || null } })}><option value="">Choose the main instructor</option>{tutors.data?.filter(person => !setup.team.some(member => member.user_id === person.id)).map(person => <option key={person.id} value={person.id}>{person.name}{person.headline ? ` · ${person.headline}` : ''}</option>)}</NativeSelect>}</Field>
    {lead ? <div className="flex items-center gap-4 rounded-xl bg-surface-2 p-4"><Avatar name={lead.name} src={lead.avatar_url} size="lg" /><div className="min-w-0 flex-1 break-words"><p className="font-semibold">{lead.name}</p><p className="mt-1 text-sm text-muted">Lead instructor · {lead.headline}</p>{lead.slug ? <Link className="mt-2 inline-block text-sm text-primary" to={`/instructors/${lead.slug}`}>View instructor profile</Link> : null}</div></div> : <p className="text-sm text-muted">Current source lecturer: {data.presentation.lecturer_name || 'Not supplied'}. Choose an account to link their profile.</p>}
    <label className="flex min-h-12 items-center gap-3"><input type="checkbox" checked={setup.coach_required} onChange={event => update({ coach_required: event.target.checked })} />This course needs a coach</label>
    {setup.coach_required && !setup.team.some(member => member.role === 'coach') ? <p role="alert" className="rounded-xl bg-surface-2 p-4">Choose a Coach below before publishing. Assistant instructors have a different role. If coaching is not needed, turn off the requirement above.</p> : null}
    {(['coach', 'co_instructor'] as const).map(role => <section key={role} className="grid gap-4 border-t border-border pt-5"><div><h3 className="text-lg font-semibold">{role === 'coach' ? 'Coaches' : 'Assistant instructors'}</h3><p className="mt-1 text-sm text-muted">{role === 'coach' ? 'Support learners through coaching appointments and guidance.' : 'Support the main instructor with teaching the course.'}</p></div>
      {setup.team.filter(member => member.role === role).map(member => { const person = tutors.data?.find(p => p.id === member.user_id); return <div key={member.user_id} className="grid gap-4 rounded-xl border border-border p-4"><div className="flex flex-wrap items-center gap-3"><Avatar name={person?.name ?? 'Instructor'} src={person?.avatar_url} /><div className="min-w-0 flex-1 break-words"><p className="font-semibold">{person?.name ?? 'Loading profile...'}</p><p className="mt-1 text-sm text-muted">{role === 'coach' ? 'Coach' : 'Assistant instructor'}</p></div><Button variant="ghost" onClick={() => update({ team: setup.team.filter(item => item.user_id !== member.user_id) })}>Remove from draft</Button></div><label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={member.can_edit} onChange={event => update({ team: setup.team.map(item => item.user_id === member.user_id ? { ...item, can_edit: event.target.checked } : item) })} />Can edit course content</label><Button className="justify-self-start" variant="ghost" onClick={() => update({ team: setup.team.map(item => item.user_id === member.user_id ? { ...item, role: role === 'coach' ? 'co_instructor' : 'coach' } : item) })}>{role === 'coach' ? 'Change to assistant instructor' : 'Change to coach'}</Button></div> })}
      <NativeSelect disabled={tutors.isPending || !remaining.length} aria-label={role === 'coach' ? 'Add a coach' : 'Add an assistant instructor'} value="" onChange={event => { if (event.target.value) update({ team: [...setup.team, { user_id: event.target.value, role, can_edit: false }] }) }}><option value="">{role === 'coach' ? 'Add a coach' : 'Add an assistant instructor'}</option>{remaining.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}</NativeSelect>
    </section>)}
    <p className="text-sm text-muted">Roles appear to learners after publication. Content editing is a separate permission. Coaching appointments use the existing availability calendar.</p>
  </Card>
}

export function PreparationChecklist({ workspace, data, contentReady, contentIssues = [], go }: { workspace: ReviewWorkspace; data: ReviewData; contentReady?: boolean; contentIssues?: string[]; go: (section: string) => void }) {
  const p = data.presentation, setup = courseSetup(data)
  const rows = [
    { name: 'Display details', section: 'display', ready: !!(p.title && p.image_url && p.caption && p.overview && setup.outcomes.some(Boolean)), description: 'Title, cover, benefit, overview and learning outcomes' },
    { name: 'Classification', section: 'display', ready: !!(p.category_id && setup.level && setup.language), description: 'Category, programme or standalone, level and language' },
    { name: 'Teaching team', section: 'team', ready: !!p.tutor_id && (!setup.coach_required || setup.team.some(m => m.role === 'coach')), description: 'Main instructor and the required assistants or coach' },
    { name: 'Study and access', section: 'learners', ready: ['live', 'mix', 'recorded'].includes(p.delivery_kind), description: `${p.delivery_kind === 'mix' ? 'Mixed' : p.delivery_kind} · ${setup.access_days ? `${setup.access_days} days’ access` : 'Lifetime access'}${workspace.source.start_date ? ` · ${shortDate(workspace.source.start_date)}` : ''}` },
    { name: 'Pricing', section: 'pricing', ready: data.cash_price === 'free' || (data.cash_price === 'manual' ? (data.pricing?.amount_minor ?? 0) > 0 : !!data.cash_price), description: 'Whole-course price, optional tokens and stages' },
    { name: 'Learning materials', section: 'publish', ready: contentReady === true, description: contentReady === undefined ? 'Run the learning material checks below' : contentReady ? 'Material checks passed' : `${contentIssues.length} issues need review` },
    { name: 'Home placement', section: 'display', ready: !!p.featured, description: p.featured ? `Selected for home · display order ${p.sort_order}` : 'Choose whether this course appears on home' },
  ]
  return <Card className="grid gap-5 p-5 sm:p-7"><div><h2 className="text-xl font-semibold">Review before publication</h2><p className="mt-2 text-muted">{rows.filter(row => row.ready).length} of {rows.length} preparation steps complete. Save the draft, review the learner preview, then publish when ready.</p></div><div className="grid gap-3 md:grid-cols-2">{rows.map(row => <button key={row.name} type="button" className="flex min-w-0 items-start gap-3 rounded-xl border border-border p-4 text-left hover:bg-surface-2" onClick={() => go(row.section)}>{row.ready ? <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-success" /> : <Circle className="mt-0.5 size-5 shrink-0 text-muted" />}<span><strong className="block">{row.name}</strong><span className="mt-1 block text-sm text-muted">{row.description}</span></span></button>)}</div></Card>
}
