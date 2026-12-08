import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { ErrorState } from '@/components/ui/misc'
import { type ReviewData, type ReviewWorkspace, useLmsDefaults } from '@/features/console/lms-review'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void }
const LABELS: Record<string, string> = { title: 'Course title', caption: 'Short caption', overview: 'Course overview', image_url: 'Course cover', lecturer_name: 'LMS lecturer name', lecturer_image_url: 'Instructor photo', group_label: 'Delivery group', tutor_id: 'Linked main instructor', cash_price: 'Course cash price', 'setup.outcomes': 'Learning outcomes', 'setup.language': 'Language', 'setup.level': 'Experience level', 'setup.access_days': 'Student access', 'setup.team': 'LMS coach and coaching inclusion', 'setup.coach_included': 'Include coaching', 'setup.coach_required': 'Require a coach' }

export function LmsSourceDefaults({ workspace, data, change }: Props) {
  const source = useLmsDefaults(workspace.source.id)
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState<string[]>([])
  const apply = () => {
    if (!source.data) return
    const next = structuredClone(data), suggestion = source.data.data
    const chosen = selected.includes('setup.team') || selected.includes('setup.coach_included') ? [...new Set([...selected, 'setup.coach_included', 'setup.coach_required'])] : selected
    for (const field of chosen) {
      if (field === 'cash_price') { next.cash_price = suggestion.cash_price; next.cash_price_minor = suggestion.cash_price_minor; next.pricing = suggestion.pricing }
      else if (field.startsWith('setup.')) {
        const key = field.slice(6), setup = next.presentation.setup ?? { level: 'all', language: 'en', outcomes: [], access_days: null, coach_required: false, coach_included: null, team: [] }
        if (key === 'team') {
          const coaches = suggestion.presentation.setup?.team?.filter(member => member.role === 'coach' && member.user_id !== next.presentation.tutor_id) ?? []
          next.presentation.setup = { ...setup, team: [...(setup.team ?? []).filter(member => member.role !== 'coach' && !coaches.some(coach => coach.user_id === member.user_id)), ...coaches] }
        } else next.presentation.setup = { ...setup, [key]: (suggestion.presentation.setup as Record<string, unknown>)?.[key] }
      }
      else { Object.assign(next.presentation, { [field]: suggestion.presentation[field as keyof typeof suggestion.presentation] }) }
    }
    if (selected.includes('tutor_id') && next.presentation.setup) next.presentation.setup.team = (next.presentation.setup.team ?? []).filter(member => member.user_id !== next.presentation.tutor_id)
    change(next); setOpen(false)
  }
  const fields = source.data?.fields.filter(field => field !== 'setup.coach_required' && !(field === 'setup.coach_included' && source.data.fields.includes('setup.team'))) ?? []
  const preview = (field: string) => {
    if (!source.data) return ''
    if (field === 'tutor_id') return source.data.staff.find(p => p.role === 'instructor')?.name ?? ''
    if (field === 'setup.team' || field === 'setup.coach_included') return source.data.staff.find(p => p.role === 'coach')?.name ?? 'Coaching included'
    if (field === 'cash_price') return source.data.data.cash_price === 'free' ? 'Free course' : `Source price in ${source.data.data.pricing?.currency}. Replaces the cash price setup; review currency prices and offers in Pricing.`
    const p = source.data.data.presentation
    const value = field.startsWith('setup.') ? (p.setup as Record<string, unknown>)?.[field.slice(6)] : p[field as keyof typeof p]
    return (Array.isArray(value) ? value.join(' · ') : typeof value === 'string' || typeof value === 'number' ? String(value) : '').replace(/<[^>]*>/g, ' ').slice(0, 180)
  }
  return <Card className="grid gap-4 p-5 sm:p-6">
    <div><h2 className="text-lg font-semibold">Defaults from the LMS</h2><p className="mt-2 text-sm text-muted">Source details start as a private draft. Your saved edits and published course are preserved. Review source suggestions to replace selected fields.</p></div>
    {source.error ? <ErrorState message={source.error.message} onRetry={() => void source.refetch()} /> : null}
    {source.data ? <><div className="grid gap-2 text-sm">{source.data.staff.map(person => <p key={person.role}><strong>{person.role === 'coach' ? 'LMS coach' : 'LMS instructor'}:</strong> {person.name}{person.matched_user_id ? ' · Linked profile available' : ' · Link an approved profile in Teaching team'}</p>)}{source.data.programme_level ? <p><strong>LMS programme level:</strong> {source.data.programme_level}. This is separate from the course experience level below.</p> : null}{source.data.missing.length ? <p className="text-muted">Not provided or not yet linked in the LMS: {source.data.missing.map(field => LABELS[field] ?? field).join(', ')}. You can complete these in your draft.</p> : null}</div><Button className="justify-self-start" variant="secondary" onClick={() => { setSelected([]); setOpen(true) }}>Review LMS suggestions</Button></> : source.isPending ? <p role="status" className="text-sm text-muted">Reading LMS defaults…</p> : null}
    <Dialog open={open} onOpenChange={setOpen}><DialogContent title="Choose LMS defaults for this draft" description="Select only the fields you want to replace. Nothing is published or priced until you save and publish the reviewed course.">
      <div className="grid gap-4"><p className="text-sm text-muted">Your other draft values stay as entered. Teaching-team suggestions replace the coach selection, with its source profile; you can adjust visibility afterwards.</p>{fields.map(field => <label key={field} className="flex min-h-11 items-start gap-3 rounded-xl bg-surface-2 p-3"><input className="mt-1 shrink-0" type="checkbox" checked={selected.includes(field)} onChange={event => setSelected(event.target.checked ? [...selected, field] : selected.filter(k => k !== field))} /><span className="min-w-0 break-words"><strong className="block font-medium">{LABELS[field] ?? field}</strong><span className="mt-1 block text-sm text-muted">{preview(field)}</span></span></label>)}<div className="flex flex-wrap justify-end gap-3"><Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button><Button disabled={!selected.length} onClick={apply}>Apply selected defaults to draft</Button></div></div>
    </DialogContent></Dialog>
  </Card>
}
