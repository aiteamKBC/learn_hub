import { useState } from 'react'
import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import { Input, NativeSelect } from '@/components/ui/input'
import { type ReviewWorkspace, useReviewStructure } from '@/features/console/lms-review'
import { toast } from '@/lib/toast'
import { sectionTitle } from '@/components/learning/CourseWorkspace'

type Operation = components['schemas']['ConsoleReviewStructureIn']
export function LmsStructureEditor({ source, workspace, week, activity, activities, complete, disabled }: { source: string; workspace: ReviewWorkspace; week: string; activity: string; activities: ReviewWorkspace['activities']; complete: boolean; disabled: boolean }) {
  const save = useReviewStructure(source)
  const [title, setTitle] = useState('')
  const [kind, setKind] = useState('reading')
  const [destination, setDestination] = useState('')
  const busy = disabled || save.isPending
  const mutate = (patch: Pick<Operation, 'operation'> & Partial<Omit<Operation, 'expected_version' | 'operation'>>) => save.mutate({ expected_version: workspace.version, target_id: '', week_id: '', title: '', kind: '', ...patch }, { onSuccess: () => { setTitle(''); toast.success('Course structure saved to draft') }, onError: error => toast.error(error.message) })
  const move = (scope: 'week' | 'component', direction: number) => {
    const order = (scope === 'week' ? workspace.weeks : activities).map(item => item.id)
    const index = order.indexOf(scope === 'week' ? week : activity)
    if (index < 0 || index + direction < 0 || index + direction >= order.length) return
    ;[order[index], order[index + direction]] = [order[index + direction]!, order[index]!]
    mutate({ operation: scope === 'week' ? 'order_weeks' : 'order_components', week_id: week, order })
  }
  return <details className="rounded-xl border border-border bg-surface p-4"><summary className="cursor-pointer font-medium">Organise course · add Sections and activities</summary><div className="mt-5 grid gap-5">
    <p className="text-sm text-muted">These additions and ordering changes apply to LearnHub. New LMS activities continue to arrive.</p>
    <label className="grid gap-2 font-medium">New title<Input aria-label="New curriculum title" maxLength={160} value={title} onChange={event => setTitle(event.target.value)} disabled={busy} /></label>
    <div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={busy || !title.trim()} onClick={() => mutate({ operation: 'add_week', title })}>Add section here</Button>{week ? <Button variant="ghost" disabled={busy || !title.trim()} onClick={() => mutate({ operation: 'rename_week', target_id: week, title })}>Rename selected section</Button> : null}</div>
    {week ? <><label className="grid gap-2 font-medium">New activity type<NativeSelect aria-label="New activity type" value={kind} onChange={event => setKind(event.target.value)} disabled={busy}>{[['reading', 'Reading'], ['video', 'Video'], ['podcast', 'Audio'], ['powerpoint', 'Presentation'], ['quiz', 'Quiz']].map(([value, label]) => <option key={value} value={value}>{label}</option>)}</NativeSelect></label><Button className="justify-self-start" disabled={busy || !title.trim()} onClick={() => mutate({ operation: 'add_component', week_id: week, title, kind })}>Add activity to this section</Button><div className="flex flex-wrap gap-2">{[-1, 1].map(direction => <Button key={direction} variant="ghost" disabled={busy || workspace.weeks.findIndex(item => item.id === week) + direction < 0 || workspace.weeks.findIndex(item => item.id === week) + direction >= workspace.weeks.length} onClick={() => move('week', direction)}>Move section {direction < 0 ? 'up' : 'down'}</Button>)}</div></> : null}
    {activity ? <div className="grid gap-4 border-t border-border pt-4"><div className="flex flex-wrap gap-2">{[-1, 1].map(direction => <Button key={direction} variant="ghost" disabled={busy || !complete || activities.findIndex(item => item.id === activity) + direction < 0 || activities.findIndex(item => item.id === activity) + direction >= activities.length} onClick={() => move('component', direction)}>Move activity {direction < 0 ? 'up' : 'down'}</Button>)}</div>{!complete ? <p className="text-sm text-muted">Load the remaining activities before reordering this section.</p> : null}<label className="grid gap-2 font-medium">Move selected activity to section<NativeSelect value={destination} onChange={event => setDestination(event.target.value)} disabled={busy}><option value="">Choose a section</option>{workspace.weeks.filter(item => item.id !== week).map(item => <option key={item.id} value={item.id}>{sectionTitle(item.title)}</option>)}</NativeSelect></label><Button className="justify-self-start" variant="secondary" disabled={busy || !destination} onClick={() => mutate({ operation: 'move_component', target_id: activity, week_id: destination })}>Move activity</Button></div> : null}
  </div></details>
}
