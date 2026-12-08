import { useEffect, useState } from 'react'
import { ArrowLeft, Check, ChevronDown, LockKeyhole, Plus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input } from '@/components/ui/input'
import { activityType, sectionTitle } from '@/components/learning/CourseWorkspace'
import type { ReviewData, ReviewWorkspace } from '@/features/console/lms-review'

type Bundle = ReviewData['bundles'][number]
type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void; onEditing?: (value: boolean) => void; onInstalments?: () => void }

function StageEditor({ workspace, data, bundle, index, save, finish, addAnother, onEditing }: { workspace: ReviewWorkspace; data: ReviewData; bundle?: Bundle; index: number; save: (bundle: Bundle) => void; finish: () => void; addAnother: () => void; onEditing?: Props['onEditing'] }) {
  const [title, setTitle] = useState(bundle?.title ?? '')
  const [selected, setSelected] = useState(bundle?.component_ids ?? [])
  const [search, setSearch] = useState('')
  const [openWeeks, setOpenWeeks] = useState<Record<string, boolean>>({})
  const [limits, setLimits] = useState<Record<string, number>>({})
  const eligible = workspace.activities.filter(a => !a.hidden && !a.removed)
  const assigned = new Map<string, string>()
  data.bundles.forEach((stage, stageIndex) => {
    if (bundle && stageIndex === index) return
    for (const id of stage.component_ids) assigned.set(id, stage.title || `Stage ${stageIndex + 1}`)
  })
  const available = eligible.filter(activity => !assigned.has(activity.id))
  const currentIds = new Set(available.map(activity => activity.id))
  const safeSelection = selected.filter(id => currentIds.has(id))
  const dirty = JSON.stringify([title, selected]) !== JSON.stringify([bundle?.title ?? '', bundle?.component_ids ?? []])
  useEffect(() => { onEditing?.(dirty); return () => onEditing?.(false) }, [dirty, onEditing])
  const toggle = (ids: string[]) => setSelected(previous => ids.every(id => previous.includes(id)) ? previous.filter(id => !ids.includes(id)) : [...new Set([...previous.filter(id => currentIds.has(id)), ...ids.filter(id => currentIds.has(id))])])
  const valid = title.trim().length > 0 && safeSelection.length >= 2 && safeSelection.length === selected.length
  const stageBundle = (): Bundle => ({ offer_id: bundle?.offer_id ?? null, version: bundle?.version ?? 0, title: title.trim(), component_ids: workspace.activities.filter(a => safeSelection.includes(a.id)).map(a => a.id), token_price: 0, enabled: false })
  const selectedActivities = workspace.activities.filter(activity => safeSelection.includes(activity.id))
  return <div className="grid gap-5">
    <Button className="justify-self-start" variant="ghost" onClick={finish}><ArrowLeft /> Back to stages</Button>
    <div><p className="text-sm text-muted">Course stages · Stage {index + 1}</p><h2 className="mt-1 text-2xl font-semibold">{bundle ? 'Edit stage' : 'Create a stage'}</h2><p className="mt-2 text-muted">Choose this stage’s sections and activities. Content already assigned to another stage is marked and unavailable.</p></div>
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <Card className="grid content-start gap-5 p-5 sm:p-7">
        <Field label="Stage name">{props => <Input {...props} maxLength={120} value={title} placeholder="For example, Foundations" onChange={event => setTitle(event.target.value)} />}</Field>
        <Field label="Find a section or activity">{props => <Input {...props} value={search} placeholder="Search sections and activities" onChange={event => setSearch(event.target.value)} />}</Field>
        <div className="grid gap-3">{workspace.weeks.map((week, weekIndex) => {
          const all = eligible.filter(activity => activity.week_id === week.id)
          const availableInSection = all.filter(activity => currentIds.has(activity.id))
          const sectionMatches = sectionTitle(week.title).toLowerCase().includes(search.toLowerCase())
          const shown = all.filter(activity => sectionMatches || activity.title.toLowerCase().includes(search.toLowerCase()))
          if (!shown.length) return null
          const selectedCount = all.filter(activity => safeSelection.includes(activity.id)).length
          const allSelected = availableInSection.length > 0 && selectedCount === availableInSection.length
          const partlySelected = selectedCount > 0 && !allSelected
          const open = openWeeks[week.id] ?? (weekIndex === 0 || !!search)
          const limit = limits[week.id] ?? 100
          return <details key={week.id} open={open} onToggle={event => { const value = event.currentTarget.open; setOpenWeeks(previous => previous[week.id] === value ? previous : { ...previous, [week.id]: value }) }} className="rounded-xl border border-border p-4">
            <summary className="flex cursor-pointer list-none items-start gap-2 font-semibold [&::-webkit-details-marker]:hidden"><ChevronDown aria-hidden className={`mt-1 size-4 shrink-0 transition-transform ${open ? '' : '-rotate-90'}`} /><label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3" onClick={event => event.stopPropagation()}><input type="checkbox" aria-label={`Include all available activities in ${sectionTitle(week.title)}`} checked={allSelected} aria-checked={partlySelected ? 'mixed' : allSelected} ref={input => { if (input) input.indeterminate = partlySelected }} disabled={!availableInSection.length} onChange={() => toggle(availableInSection.map(activity => activity.id))} /><span className="min-w-0 break-words">{sectionTitle(week.title)} <span className="text-sm font-normal text-muted">{selectedCount} selected · {availableInSection.length} available</span></span></label></summary>
            {open && <div className="mt-4 grid gap-2"><Button className="justify-self-start" variant="ghost" disabled={!availableInSection.length} onClick={() => toggle(availableInSection.map(activity => activity.id))}>{allSelected ? 'Remove section from this stage' : 'Add available section activities'}</Button>{shown.slice(0, limit).map(activity => {
              const assignedStage = assigned.get(activity.id)
              const checked = safeSelection.includes(activity.id)
              return <label key={activity.id} className={`flex min-h-12 items-start gap-3 rounded-lg p-3 ${assignedStage ? 'bg-surface-2 opacity-70' : 'bg-surface-2'}`}><input type="checkbox" className="mt-1 shrink-0" aria-label={`Include ${activity.title}`} checked={checked} disabled={!!assignedStage} onChange={() => toggle([activity.id])} /><span className="min-w-0 break-words"><strong className="block font-medium">{activity.title}</strong><span className="mt-1 block text-sm text-muted">{assignedStage ? <><LockKeyhole className="mr-1 inline size-3" />Already in {assignedStage}</> : checked ? <><Check className="mr-1 inline size-3" />In this stage</> : activityType(activity.kind).label}</span></span></label>
            })}{shown.length > limit && <Button variant="secondary" onClick={() => setLimits(previous => ({ ...previous, [week.id]: limit + 100 }))}>Show {Math.min(100, shown.length - limit)} more</Button>}</div>}
          </details>
        })}</div>
      </Card>
      <Card className="h-fit p-5 xl:sticky xl:top-5"><h3 className="text-lg font-semibold">Stage contents</h3><p className="mt-1 text-sm text-muted">{safeSelection.length} activities across {new Set(selectedActivities.map(activity => activity.week_id)).size} sections</p>{selectedActivities.length ? <ul className="mt-4 grid max-h-[50vh] gap-2 overflow-auto">{selectedActivities.map(activity => <li key={activity.id} className="rounded-lg bg-surface-2 p-3"><strong className="block break-words text-sm">{activity.title}</strong><span className="text-xs text-muted">{sectionTitle(workspace.weeks.find(week => week.id === activity.week_id)?.title ?? '')}</span></li>)}</ul> : <p className="mt-4 rounded-lg bg-surface-2 p-3 text-sm text-muted">Choose a section to see its activities here.</p>}</Card>
    </div>
    <div className="sticky bottom-0 z-10 flex flex-wrap justify-end gap-3 border-t border-border bg-surface/95 p-4 backdrop-blur"><Button variant="ghost" onClick={finish}>Finish later</Button><Button variant="secondary" disabled={!valid} onClick={() => { save(stageBundle()); if (!bundle) addAnother() }}>{bundle ? 'Save stage' : 'Save stage & add another'}</Button><Button disabled={!valid} onClick={() => { save(stageBundle()); finish() }}>Save stage and finish</Button></div>
  </div>
}

export function CourseStages({ workspace, data, change, onEditing, onInstalments }: Props) {
  const [edit, setEdit] = useState<number | 'new' | null>(null)
  const move = (index: number, step: number) => { const bundles = [...data.bundles]; [bundles[index], bundles[index + step]!] = [bundles[index + step]!, bundles[index]!]; change({ ...data, bundles }) }
  const visible = workspace.activities.filter(activity => !activity.hidden && !activity.removed)
  const assignments = new Map<string, string[]>()
  data.bundles.forEach((stage, index) => stage.component_ids.forEach(id => assignments.set(id, [...(assignments.get(id) ?? []), stage.title || `Stage ${index + 1}`])))
  const unassigned = visible.filter(activity => !assignments.has(activity.id)).length
  const overlapping = [...assignments.values()].filter(stages => stages.length > 1).length
  const saveStage = (index: number | 'new', stage: Bundle) => change({ ...data, bundles: index === 'new' ? [...data.bundles, stage] : data.bundles.map((existing, i) => i === index ? stage : existing) })
  const addAnother = () => setEdit('new')
  return <Card className="grid gap-5 p-5 sm:p-7">
    {edit !== null ? <StageEditor key={edit} workspace={workspace} data={data} bundle={typeof edit === 'number' ? data.bundles[edit] : undefined} index={typeof edit === 'number' ? edit : data.bundles.length} save={stage => saveStage(edit, stage)} finish={() => setEdit(null)} addAnother={addAnother} onEditing={onEditing} /> : <>
      <div><h2 className="text-xl font-semibold">Course stages</h2><p className="mt-2 text-muted">Group the course sections into learning stages. Each activity can belong to one stage.</p></div>
      <div className="flex flex-wrap gap-3"><Button variant="secondary" onClick={() => setEdit('new')}><Plus /> Create first stage</Button>{onInstalments && <Button variant="ghost" onClick={onInstalments}>Set up cash instalments</Button>}</div>
      <p className="text-sm text-muted">{data.bundles.length} stages · {unassigned} activities not yet assigned{overlapping ? ` · ${overlapping} duplicate assignments to fix` : ''}</p>
      {!data.bundles.length ? <p className="rounded-xl bg-surface-2 p-4 text-muted">Create stages to organize course content. You can save the course draft once after finishing all stages.</p> : <ol className="grid gap-4">{data.bundles.map((stage, index) => {
        const stageActivities = workspace.activities.filter(activity => stage.component_ids.includes(activity.id))
        const sections = [...new Set(stageActivities.map(activity => activity.week_id))].map(id => sectionTitle(workspace.weeks.find(week => week.id === id)?.title ?? id))
        return <li key={stage.offer_id ?? index} className="grid gap-4 rounded-xl border border-border p-4"><div><p className="text-sm text-muted">Stage {index + 1}</p><h3 className="mt-1 break-words text-lg font-semibold">{stage.title}</h3><p className="mt-2 text-sm text-muted">{stageActivities.length} activities · {sections.length} sections</p><p className="mt-2 text-sm">{sections.join(' · ') || 'No sections selected'}</p></div><div className="flex flex-wrap gap-2"><Button variant="secondary" onClick={() => setEdit(index)}>Edit stage contents</Button><Button variant="ghost" disabled={index === 0} onClick={() => move(index, -1)}>Move up</Button><Button variant="ghost" disabled={index === data.bundles.length - 1} onClick={() => move(index, 1)}>Move down</Button><Button variant="ghost" onClick={() => change({ ...data, bundles: data.bundles.filter((_, i) => i !== index) })}>Remove stage</Button></div></li>
      })}</ol>}
      {!!data.bundles.length && <Button className="justify-self-start" onClick={() => setEdit('new')}><Plus /> Add next stage</Button>}
    </>}
  </Card>
}
