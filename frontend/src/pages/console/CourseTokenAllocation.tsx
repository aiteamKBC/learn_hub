import { useRef, useState } from 'react'
import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { sectionTitle, activityType } from '@/components/learning/CourseWorkspace'
import { type ReviewData, type ReviewWorkspace, useTokenAllocation } from '@/features/console/lms-review'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void }
type Allocation = components['schemas']['ConsoleTokenAllocationOut']
const BASIS: Record<string, string> = { reviewed: 'Reviewed study time', duration: 'Source duration', reading: 'Estimated at 180 words/min', questions: 'Estimated at 2 min/question', estimate: 'Suggested study time' }

export function CourseTokenAllocation({ workspace, data, change }: Props) {
  const request = useTokenAllocation(workspace.source.id)
  const [total, setTotal] = useState(data.full_course_tokens ? String(data.full_course_tokens) : '')
  const [wholeCourse, setWholeCourse] = useState(true)
  const [preview, setPreview] = useState<Allocation | null>(null)
  const [adjustments, setAdjustments] = useState<Record<string, number>>({})
  const [recalculate, setRecalculate] = useState(false)
  const [openWeeks, setOpenWeeks] = useState<Record<string, boolean>>({})
  const [limits, setLimits] = useState<Record<string, number>>({})
  const generation = useRef(0)
  const close = () => { generation.current++; setPreview(null); setAdjustments({}); setRecalculate(false); request.reset() }
  const number = Number(total)
  const valid = Number.isSafeInteger(number) && number > 0 && number <= 1000000000
  const activitiesById = new Map(workspace.activities.map(a => [a.id, a]))
  const oldPrices = new Map(data.components.map(c => [c.component_id, c.token_price]))
  const byWeek = new Map<string, Allocation['items']>()
  for (const line of preview?.items ?? []) { const week = activitiesById.get(line.component_id)?.week_id; if (week) { if (!byWeek.has(week)) byWeek.set(week, []); byWeek.get(week)!.push(line) } }
  const calculate = () => { const version = ++generation.current; request.mutate({ expected_version: workspace.version, base_signature: workspace.base_signature, source_fingerprint: workspace.source_fingerprint, total_tokens: number, components: data.components.map(c => ({ ...c, estimated_minutes: adjustments[c.component_id] ?? c.estimated_minutes })) }, { onSuccess: value => { if (version === generation.current) { setPreview(value); setRecalculate(false) } } }) }
  const apply = () => {
    if (!preview || recalculate) return
    const prices = new Map(preview.items.map(p => [p.component_id, p.token_price]))
    change({ ...data, full_course_tokens: wholeCourse ? preview.total_tokens : data.full_course_tokens, components: data.components.map(c => prices.has(c.component_id) ? { ...c, token_price: prices.get(c.component_id)!, estimated_minutes: adjustments[c.component_id] ?? c.estimated_minutes } : c) })
    close()
  }
  return <Card className="grid gap-5 p-5 sm:p-7">
    <div><h2 className="text-xl font-semibold">Distribute course tokens</h2><p className="mt-2 text-muted">Enter a total and preview a split by study time. Longer activities receive more tokens. Hidden and removed activities are excluded.</p></div>
    <Field label="Total tokens to distribute">{props => <Input {...props} type="number" min={1} max={1000000000} value={total} placeholder="For example, 1000" onChange={event => { setTotal(event.target.value); setAdjustments({}); request.reset() }} />}</Field>
    <label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={wholeCourse} onChange={event => setWholeCourse(event.target.checked)} />Also use this total as the whole-course token price</label>
    <Button className="justify-self-start" variant="secondary" loading={request.isPending} disabled={!valid || request.isPending} onClick={calculate}>Preview token distribution</Button>
    {!preview && request.error ? <ErrorState message={request.error.message} /> : null}
    <Dialog open={!!preview} onOpenChange={open => { if (!open) close() }}><DialogContent title="Review token distribution" description="Review study times and prices before applying them to your draft." className="max-w-3xl p-4 sm:p-6">
      {preview ? <div className="grid gap-5">
        <div className="grid gap-3 rounded-xl bg-surface-2 p-4 sm:grid-cols-3"><p><strong className="block text-xl">{preview.total_tokens.toLocaleString()}</strong>Tokens in total</p><p><strong className="block text-xl">{(preview.total_seconds / 3600).toFixed(1)} hours</strong>Estimated study time</p><p><strong className="block text-xl">{preview.items.length}</strong>Visible activities</p></div>
        <p className="text-sm text-muted">The total stays exactly {preview.total_tokens.toLocaleString()} tokens, with at least one per activity. {preview.estimated_count ? `${preview.estimated_count} activities use suggested times. Review those estimates below.` : 'Source durations and reviewed study times are used.'} Only study times you edit are saved as overrides.</p>
        <div className="divide-y divide-border">{workspace.weeks.map((week, index) => {
          const lines = byWeek.get(week.id) ?? []
          if (!lines.length) return null
          const open = openWeeks[week.id] ?? index === 0
          const limit = limits[week.id] ?? 100
          return <details key={week.id} open={open} onToggle={event => { const value = event.currentTarget.open; setOpenWeeks(previous => previous[week.id] === value ? previous : { ...previous, [week.id]: value }) }} className="py-3"><summary className="cursor-pointer font-semibold">{sectionTitle(week.title)} <span className="text-sm font-normal text-muted">{lines.reduce((sum, p) => sum + p.token_price, 0)} tokens</span></summary>{open ? <div className="mt-4 grid gap-4">{lines.slice(0, limit).map(line => {
            const activity = activitiesById.get(line.component_id)!
            const old = oldPrices.get(line.component_id)
            return <div key={line.component_id} className="grid gap-3 rounded-xl border border-border p-4 sm:grid-cols-[minmax(0,1fr)_120px_110px]"><div className="min-w-0"><p className="break-words font-medium">{activity.title}</p><p className="mt-1 text-sm text-muted">{activityType(activity.kind).label} · {BASIS[line.basis] ?? 'Suggested study time'}</p></div><Field label="Study minutes">{props => <Input {...props} aria-label={`Study minutes for ${activity.title}`} type="number" min={1} max={10080} value={adjustments[line.component_id] ?? line.minutes} onChange={event => { setAdjustments({ ...adjustments, [line.component_id]: Number(event.target.value) }); setRecalculate(true) }} />}</Field><div className="self-center"><p className="font-semibold">{line.token_price} tokens</p><p className="mt-1 text-sm text-muted">Previously {old ?? 'course only'}</p></div></div>
          })}{lines.length > limit ? <Button variant="secondary" onClick={() => setLimits({ ...limits, [week.id]: limit + 100 })}>Show more activity prices</Button> : null}</div> : null}</details>
        })}</div>
        {request.error ? <ErrorState message={request.error.message} /> : null}
        <p className="rounded-xl bg-surface-2 p-4 text-sm">Applying replaces the visible activity token prices in this draft{wholeCourse ? ' and sets the whole-course token price' : ''}. Cash prices and stage prices stay as reviewed. Save the draft and publish when ready.</p>
        <div className="flex flex-wrap justify-end gap-3"><Button variant="ghost" onClick={close}>Cancel</Button>{recalculate ? <Button variant="secondary" loading={request.isPending} onClick={calculate}>Recalculate distribution</Button> : null}<Button disabled={recalculate || request.isPending} onClick={apply}>Apply distribution to draft</Button></div>
      </div> : null}
    </DialogContent></Dialog>
  </Card>
}
