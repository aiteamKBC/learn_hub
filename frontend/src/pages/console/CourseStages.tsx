import { useEffect, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input } from '@/components/ui/input'
import { activityType, sectionTitle } from '@/components/learning/CourseWorkspace'
import type { ReviewData, ReviewWorkspace } from '@/features/console/lms-review'

type Bundle = ReviewData['bundles'][number]
type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void; onEditing?: (value: boolean) => void; onInstalments?: () => void }

function StageComposer({ workspace, data, bundle, save, close, onEditing }: { workspace: ReviewWorkspace; data: ReviewData; bundle?: Bundle; save: (bundle: Bundle) => void; close: () => void; onEditing?: Props['onEditing'] }) {
  const [title, setTitle] = useState(bundle?.title ?? '')
  const [selected, setSelected] = useState(bundle?.component_ids ?? [])
  const [price, setPrice] = useState(bundle?.token_price ? String(bundle.token_price) : '')
  const [enabled, setEnabled] = useState(bundle?.enabled ?? false)
  const [search, setSearch] = useState('')
  const [selectedOnly, setSelectedOnly] = useState(false)
  const [openWeeks, setOpenWeeks] = useState<Record<string, boolean>>({})
  const [limits, setLimits] = useState<Record<string, number>>({})
  const eligible = workspace.activities.filter(a => !a.hidden && !a.removed)
  const missing = selected.filter(id => !eligible.some(a => a.id === id))
  const prices = new Map(data.components.map(c => [c.component_id, c.token_price]))
  const completePrices = selected.length > 0 && selected.every(id => prices.get(id) != null)
  const sum = selected.reduce((n, id) => n + (prices.get(id) ?? 0), 0)
  const dirty = JSON.stringify([title, selected, price, enabled]) !== JSON.stringify([bundle?.title ?? '', bundle?.component_ids ?? [], bundle?.token_price ? String(bundle.token_price) : '', bundle?.enabled ?? false])
  useEffect(() => { onEditing?.(dirty); return () => onEditing?.(false) }, [dirty, onEditing])
  const dismiss = () => { if (!dirty || window.confirm('Discard these unsaved stage edits?')) close() }
  const toggle = (ids: string[]) => setSelected(previous => ids.every(id => previous.includes(id)) ? previous.filter(id => !ids.includes(id)) : [...new Set([...previous, ...ids])])
  const validPrice = Number.isSafeInteger(Number(price)) && Number(price) >= 1 && Number(price) <= 1000000000
  const valid = title.trim().length > 0 && selected.length >= 2 && (validPrice || (!enabled && price === '')) && !missing.length
  return <Dialog open onOpenChange={open => { if (!open) dismiss() }}><DialogContent title={bundle ? 'Edit content stage' : 'Create a content stage'} description="Select whole sections or individual activities across sections. Your changes stay in the course draft until publication." className="max-w-3xl p-4 sm:p-6">
    <div className="grid gap-5">
      <Field label="Stage title">{props => <Input {...props} maxLength={120} value={title} placeholder="For example, Foundations and first practice" onChange={event => setTitle(event.target.value)} />}</Field>
      <p className="rounded-xl bg-surface-2 p-4">{selected.length} activities selected. Choose at least two. A stage can span sections or include part of a section.</p>
      {missing.length ? <div role="alert" className="grid gap-3 text-sm text-danger"><p>{missing.length} selected activities are hidden, removed or unavailable.</p><Button variant="secondary" onClick={() => setSelected(selected.filter(id => eligible.some(a => a.id === id)))}>Remove unavailable activities</Button></div> : null}
      <Field label="Find content for this stage">{props => <Input {...props} value={search} placeholder="Search sections or activity titles" onChange={event => setSearch(event.target.value)} />}</Field>
      <label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={selectedOnly} onChange={event => setSelectedOnly(event.target.checked)} />Show selected activities only</label>
      <div className="grid gap-3">{workspace.weeks.map((week, index) => {
        const all = eligible.filter(a => a.week_id === week.id)
        const sectionMatches = sectionTitle(week.title).toLowerCase().includes(search.toLowerCase())
        const shown = all.filter(a => (sectionMatches || a.title.toLowerCase().includes(search.toLowerCase())) && (!selectedOnly || selected.includes(a.id)))
        if (!shown.length) return null
        const open = openWeeks[week.id] ?? (index === 0 || !!search || selectedOnly)
        const limit = limits[week.id] ?? 100
        const selectedCount = all.filter(a => selected.includes(a.id)).length
        const allSelected = selectedCount === all.length
        const partlySelected = selectedCount > 0 && !allSelected
        return <details key={week.id} open={open} onToggle={event => { const value = event.currentTarget.open; setOpenWeeks(previous => previous[week.id] === value ? previous : { ...previous, [week.id]: value }) }} className="rounded-xl border border-border p-4"><summary className="flex cursor-pointer list-none items-start gap-2 font-semibold [&::-webkit-details-marker]:hidden"><ChevronDown aria-hidden className={`mt-1 size-4 shrink-0 transition-transform ${open ? '' : '-rotate-90'}`} /><label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3" onClick={event => event.stopPropagation()}><input type="checkbox" className="shrink-0" aria-label={`Include all activities in ${sectionTitle(week.title)}`} aria-checked={partlySelected ? 'mixed' : allSelected} checked={allSelected} ref={input => { if (input) input.indeterminate = partlySelected }} onChange={() => toggle(all.map(activity => activity.id))} /><span className="min-w-0 break-words">{sectionTitle(week.title)} <span className="inline-block whitespace-nowrap text-sm font-normal text-muted">{selectedCount} / {all.length} selected</span></span></label></summary>{open ? <div className="mt-4 grid gap-3"><Button className="justify-self-start" variant="ghost" onClick={() => toggle(shown.map(a => a.id))}>{shown.every(a => selected.includes(a.id)) ? 'Deselect matching activities' : 'Select all matching activities'}</Button>{shown.slice(0, limit).map(a => {
          const other = data.bundles.find(b => b !== bundle && b.component_ids.includes(a.id))
          return <label key={a.id} className="flex min-h-12 items-start gap-3 rounded-lg bg-surface-2 p-3"><input className="mt-1 shrink-0" type="checkbox" aria-label={`Include ${a.title}`} checked={selected.includes(a.id)} onChange={() => toggle([a.id])} /><span className="min-w-0 break-words"><strong className="block font-medium">{a.title}</strong><span className="mt-1 block text-sm text-muted">{activityType(a.kind).label} · {prices.get(a.id) == null ? 'No activity token price' : `${prices.get(a.id)} tokens`}</span>{other ? <span className="mt-1 block text-sm text-muted">Also in {other.title}. Instalment stages must have separate content.</span> : null}</span></label>
        })}{shown.length > limit ? <Button variant="secondary" onClick={() => setLimits({ ...limits, [week.id]: limit + 100 })}>Show more stage activities</Button> : null}</div> : null}</details>
      })}</div>
      {!eligible.some(a => (a.title.toLowerCase().includes(search.toLowerCase()) || sectionTitle(workspace.weeks.find(week => week.id === a.week_id)?.title ?? '').toLowerCase().includes(search.toLowerCase())) && (!selectedOnly || selected.includes(a.id))) ? <p className="text-sm text-muted">No activities match this filter.</p> : null}
      <div className="grid gap-4 border-t border-border pt-5"><Field label="Stage token price (optional while sales are off)">{props => <Input {...props} type="number" min={1} max={1000000000} value={price} placeholder="Enter the stage price" onChange={event => setPrice(event.target.value)} />}</Field><Button className="justify-self-start" variant="secondary" disabled={!completePrices || sum > 1000000000} onClick={() => setPrice(String(sum))}>Use sum of activity prices{completePrices ? ` (${sum} tokens)` : ''}</Button><label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={enabled} onChange={event => setEnabled(event.target.checked)} />Offer this stage separately for tokens when published</label><p className="text-sm text-muted">Turn separate token sales off if this stage is only for organising content or preparing an instalment plan. Instalment amounts and release dates are configured separately after publication.</p></div>
      <div className="flex flex-wrap justify-end gap-3"><Button variant="ghost" onClick={dismiss}>Cancel stage edits</Button><Button disabled={!valid} onClick={() => { save({ offer_id: bundle?.offer_id ?? null, version: bundle?.version ?? 0, title: title.trim(), component_ids: workspace.activities.filter(a => selected.includes(a.id)).map(a => a.id), token_price: Number(price), enabled }); close() }}>{bundle ? 'Update stage in draft' : 'Add stage to draft'}</Button></div>
    </div>
  </DialogContent></Dialog>
}

export function CourseStages({ workspace, data, change, onEditing, onInstalments }: Props) {
  const [edit, setEdit] = useState<number | 'new' | null>(null)
  const move = (index: number, step: number) => { const bundles = [...data.bundles]; [bundles[index], bundles[index + step]] = [bundles[index + step]!, bundles[index]!]; change({ ...data, bundles }) }
  const visible = workspace.activities.filter(a => !a.hidden && !a.removed)
  const counts = new Map<string, number>()
  for (const bundle of data.bundles) for (const id of bundle.component_ids) counts.set(id, (counts.get(id) ?? 0) + 1)
  const unassigned = visible.filter(a => !counts.has(a.id)).length
  const overlapping = visible.filter(a => (counts.get(a.id) ?? 0) > 1).length
  return <Card className="grid gap-5 p-5 sm:p-7">
    <div><h2 className="text-xl font-semibold">Content stages</h2><p className="mt-2 text-muted">Build stages from the amount of content you want to group together. Choose individual activities across sections, then use the published stages to prepare instalments.</p></div>
    <div className="flex flex-wrap gap-3"><Button variant="secondary" onClick={() => setEdit('new')}>Create a stage</Button>{onInstalments ? <Button variant="ghost" onClick={onInstalments}>Set up stage instalments</Button> : null}</div>
    <p className="text-sm text-muted">{data.bundles.length} stages · {unassigned} visible activities unassigned{overlapping ? ` · ${overlapping} activities appear in multiple stages` : ''}. An instalment plan requires every visible activity in exactly one stage.</p>
    {!data.bundles.length ? <p className="rounded-xl bg-surface-2 p-4 text-muted">No stages yet. Create a stage, give it a name and choose its content.</p> : <ol className="grid gap-4">{data.bundles.map((bundle, index) => <li key={bundle.offer_id ?? index} className="grid gap-4 rounded-xl border border-border p-4"><div><p className="text-sm text-muted">Stage {index + 1}</p><h3 className="mt-1 break-words text-lg font-semibold">{bundle.title}</h3><p className="mt-2 text-sm text-muted">{bundle.component_ids.length} activities · {bundle.token_price ? `${bundle.token_price} tokens` : 'No token price set'} · {bundle.enabled ? 'Separate token sales on publication' : 'Separate token sales off'}</p></div><div className="flex flex-wrap gap-2"><Button variant="secondary" aria-label={`Edit stage ${bundle.title}`} onClick={() => setEdit(index)}>Edit content and price</Button><Button variant="ghost" aria-label={`Move ${bundle.title} up`} disabled={index === 0} onClick={() => move(index, -1)}>Move up</Button><Button variant="ghost" aria-label={`Move ${bundle.title} down`} disabled={index === data.bundles.length - 1} onClick={() => move(index, 1)}>Move down</Button><Button variant="ghost" aria-label={`Remove stage ${bundle.title}`} onClick={() => change({ ...data, bundles: data.bundles.filter((_, i) => i !== index) })}>Remove from draft</Button></div></li>)}</ol>}
    {edit !== null ? <StageComposer key={edit} workspace={workspace} data={data} bundle={typeof edit === 'number' ? data.bundles[edit] : undefined} close={() => setEdit(null)} onEditing={onEditing} save={bundle => change({ ...data, bundles: edit === 'new' ? [...data.bundles, bundle] : data.bundles.map((b, index) => index === edit ? bundle : b) })} /> : null}
  </Card>
}
