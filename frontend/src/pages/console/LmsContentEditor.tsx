import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type ReviewWorkspace, useReviewEditor, useSaveReviewContent } from '@/features/console/lms-review'
import { RichText } from '@/pages/studio/builder/curriculum/RichText'
import { toast } from '@/lib/toast'

function EditorForm({ source, workspace, component, close, weekFrozen }: { source: string; workspace: ReviewWorkspace; component: string; close: () => void; weekFrozen: boolean }) {
  const query = useReviewEditor(source, component, true)
  const save = useSaveReviewContent(source)
  const [version] = useState(workspace.version)
  const [original, setOriginal] = useState<typeof query.data>(undefined)
  useEffect(() => { if (query.data && !original) setOriginal(query.data) }, [query.data, original])
  const [title, setTitle] = useState<string | null>(null)
  const [body, setBody] = useState<string | null>(null)
  const [choice, setMode] = useState<'protect' | 'freeze' | null>(null)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data || !original) return <Skeleton className="h-64" />
  const mode = weekFrozen ? 'protect' : choice ?? (original.mode === 'freeze' ? 'freeze' : 'protect')
  return <form className="grid gap-5 rounded-xl border border-border p-5" onSubmit={event => { event.preventDefault(); save.mutate({ expected_version: version, scope: 'component', target_id: component, mode, source_fingerprint: original.source_fingerprint, title: title ?? original.title, body: body ?? original.body }, { onSuccess: () => { close(); toast.success('Activity changes saved to your draft') }, onError: error => toast.error(error.message) }) }}>
    <h3 className="text-lg font-semibold">Edit this activity here</h3>
    <Field label="Activity title">{props => <Input {...props} value={title ?? original.title} maxLength={160} onChange={event => setTitle(event.target.value)} />}</Field>
    <Field label="Instructions and reading text">{props => <RichText id={props.id} label="Instructions and reading text" value={body ?? original.body} onChange={setBody} />}</Field>
    {weekFrozen ? <p className="rounded-xl bg-surface-2 p-4">This week is frozen. Your edits apply to that version. Restore the week to follow LMS updates.</p> : <Field label="When the LMS changes">{props => <NativeSelect {...props} value={mode} onChange={event => setMode(event.target.value as typeof mode)}><option value="protect">Keep my edited fields; update the rest</option><option value="freeze">Freeze this activity’s text and assessment</option></NativeSelect>}</Field>}
    <p className="text-sm text-muted">Files remain linked to the LMS. A file removed there may become unavailable here. Quiz grading rules and activity types are retained.</p>
    <div className="flex flex-wrap gap-3"><Button type="submit" loading={save.isPending}>Save activity to draft</Button><Button variant="ghost" onClick={close}>Cancel</Button></div>
  </form>
}

export function LmsContentEditor({ source, workspace, component, disabled, onEditing }: { source: string; workspace: ReviewWorkspace; component: string; disabled: boolean; onEditing: (editing: boolean) => void }) {
  const [open, setOpen] = useState(false)
  useEffect(() => { onEditing(open); return () => onEditing(false) }, [open, onEditing])
  const save = useSaveReviewContent(source)
  const rule = workspace.content_rules.find(item => item.scope === 'component' && item.target_id === component)
  const week = workspace.activities.find(item => item.id === component)?.week_id
  const weekFrozen = workspace.content_rules.some(item => item.scope === 'week' && item.target_id === week && item.mode === 'freeze')
  return <div className="grid gap-4">{open ? <EditorForm key={component} source={source} workspace={workspace} component={component} weekFrozen={weekFrozen} close={() => setOpen(false)} /> : <div className="flex flex-wrap items-center gap-3"><Button variant="secondary" disabled={disabled} onClick={() => setOpen(true)}>Edit activity</Button><span className="text-sm text-muted">{weekFrozen ? 'Frozen with this week' : rule?.mode === 'freeze' ? 'Frozen locally' : rule?.mode === 'protect' ? 'Edited fields protected' : 'Following LMS updates'}</span>{rule ? <Button variant="ghost" disabled={disabled} loading={save.isPending} onClick={() => save.mutate({ expected_version: workspace.version, scope: 'component', target_id: component, mode: 'follow', source_fingerprint: '' }, { onSuccess: () => toast.success('Draft will follow the LMS again'), onError: error => toast.error(error.message) })}>{weekFrozen ? 'Use frozen week version' : 'Restore LMS version'}</Button> : null}</div>}{disabled ? <p className="text-sm text-muted">Save your course draft before editing an activity.</p> : null}</div>
}

export function WeekSyncPolicy({ source, workspace, week, disabled }: { source: string; workspace: ReviewWorkspace; week: string; disabled: boolean }) {
  const save = useSaveReviewContent(source)
  const frozen = workspace.content_rules.some(item => item.scope === 'week' && item.target_id === week && item.mode === 'freeze')
  return <div className="mt-3 rounded-lg bg-surface-2 p-3"><p className="text-sm text-muted">{frozen ? 'Week structure and content frozen here.' : 'Week follows LMS updates.'}</p><Button className="mt-2 w-full" size="sm" variant="ghost" disabled={disabled} loading={save.isPending} onClick={() => save.mutate({ expected_version: workspace.version, scope: 'week', target_id: week, mode: frozen ? 'follow' : 'freeze', source_fingerprint: '' }, { onSuccess: () => toast.success(frozen ? 'Week will follow the LMS after publication' : 'Frozen week saved to draft'), onError: error => toast.error(error.message) })}>{frozen ? 'Restore LMS week' : 'Freeze week in draft'}</Button></div>
}
