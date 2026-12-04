import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { type ReviewWorkspace, useReviewEditor, useSaveReviewContent, useReviewActivity } from '@/features/console/lms-review'
import { RichText } from '@/pages/studio/builder/curriculum/RichText'
import { toast } from '@/lib/toast'
import type { components } from '@/api/schema'
import { LmsQuizEditor } from './LmsQuizEditor'

function EditorForm({ source, workspace, component, close, weekFrozen, onDirty }: { source: string; workspace: ReviewWorkspace; component: string; close: () => void; weekFrozen: boolean; onDirty: (dirty: boolean) => void }) {
  const query = useReviewEditor(source, component, true)
  const save = useSaveReviewContent(source)
  const [version] = useState(workspace.version)
  const [original, setOriginal] = useState<typeof query.data>(undefined)
  useEffect(() => { if (query.data && !original) setOriginal(query.data) }, [query.data, original])
  const [title, setTitle] = useState<string | null>(null)
  const [body, setBody] = useState<string | null>(null)
  const [questions, setQuestions] = useState<components['schemas']['ConsoleReviewEditorQuestion'][] | null>(null)
  const [settings, setSettings] = useState<Record<string, unknown>>({})
  const [topics, setTopics] = useState<components['schemas']['ConsoleReviewTopic'][] | null>(null)
  const [reset, setReset] = useState<string[]>([])
  const [choice, setMode] = useState<'protect' | 'freeze' | null>(null)
  const dirty = !!original && (
    (title !== null && title !== original.title) || (body !== null && body !== original.body) || reset.length > 0 ||
    Object.entries(settings).some(([key, value]) => JSON.stringify(value) !== JSON.stringify(original.settings?.[key])) ||
    (questions !== null && JSON.stringify(questions) !== JSON.stringify(original.questions ?? [])) ||
    (topics !== null && JSON.stringify(topics) !== JSON.stringify(original.topics)) ||
    (choice !== null && choice !== (weekFrozen || original.mode !== 'freeze' ? 'protect' : 'freeze'))
  )
  useEffect(() => { onDirty(dirty); return () => onDirty(false) }, [dirty, onDirty])
  if (query.error) return <div className="grid gap-4"><ErrorState message={query.error.message} onRetry={() => void query.refetch()} /><Button variant="secondary" className="justify-self-start" onClick={close}>Cancel</Button></div>
  if (!query.data || !original) return <div className="grid gap-4"><Skeleton className="h-64" /><Button variant="ghost" className="justify-self-start" onClick={close}>Cancel</Button></div>
  const effective = { ...original.settings, ...settings }
  const mode = weekFrozen ? 'protect' : choice ?? (original.mode === 'freeze' ? 'freeze' : 'protect')
  const setField = (key: string, value: unknown) => { setSettings(previous => ({ ...previous, [key]: value })); setReset(previous => previous.filter(item => item !== key)) }
  return <form className="grid gap-5 rounded-xl border border-border p-5 [&_[contenteditable]]:text-base" onSubmit={event => { event.preventDefault(); if (!dirty) return; save.mutate({ expected_version: version, scope: 'component', target_id: component, mode, source_fingerprint: original.source_fingerprint, title: title ?? original.title, body, settings: Object.keys(settings).length ? settings : null, reset_fields: reset, question_edits: questions, topic_edits: topics }, { onSuccess: () => { close(); toast.success('Activity changes saved to your draft') }, onError: error => toast.error(error.message) }) }}>
    <h3 className="text-lg font-semibold">Edit this activity here</h3>
    <p className="text-sm text-muted">{original.origin === 'local' ? 'Created in LearnHub.' : 'Only the fields you change are protected from LMS updates.'}</p>
    <Field label="Activity title">{props => <Input {...props} value={title ?? original.title} maxLength={160} onChange={event => setTitle(event.target.value)} />}</Field>
    {original.fields.map(field => <Field key={field.key} label={field.label}>{props => <RichText id={props.id} label={field.label} value={typeof effective[field.key] === 'string' ? effective[field.key] as string : ''} onChange={value => setField(field.key, value)} />}</Field>)}
    {original.topics.length ? <section className="grid gap-5"><h4 className="text-lg font-semibold">Assignment topics</h4>{(topics ?? original.topics).map((topic, index) => <div key={topic.id} className="grid gap-4 rounded-xl border border-border p-4"><Field label={`Topic ${index + 1} name`}>{props => <Input {...props} value={topic.name} onChange={event => setTopics((topics ?? original.topics).map(item => item.id === topic.id ? { ...item, name: event.target.value } : item))} />}</Field>{(['question', 'instructions'] as const).map(field => <RichText key={field} id={`topic-${topic.id}-${field}`} label={field === 'question' ? 'Assignment question' : 'Topic instructions'} value={topic[field]} onChange={value => setTopics((topics ?? original.topics).map(item => item.id === topic.id ? { ...item, [field]: value } : item))} />)}</div>)}</section> : null}
    <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Existing combined text</summary><p className="my-3 text-sm text-muted">Use this only to replace the complete displayed text, including an earlier combined edit.</p><label className="mb-4 flex min-h-11 items-center gap-3"><input type="checkbox" checked={reset.includes('__body')} onChange={event => { setReset(previous => event.target.checked ? [...previous, '__body'] : previous.filter(key => key !== '__body')); setBody(null) }} />Use the separate fields instead of an earlier combined edit</label><RichText id="combined-activity-text" label="Combined activity text" value={body ?? original.body} onChange={setBody} /></details>
    <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Duration and completion</summary><div className="mt-4 grid gap-4 sm:grid-cols-2">{[['durationMinutes', 'Duration (minutes)'], ['requiredProgressPercentage', 'Required viewing (%)'], ...(original.source_kind === 'quiz' ? [['passMarkPercentage', 'Pass mark (%)'], ['attemptsAllowed', 'Attempts allowed (0 = unlimited)']] : [])].map(([key, label]) => <Field key={key} label={label!}>{props => <Input {...props} type="number" min={0} value={typeof effective[key!] === 'number' ? String(effective[key!]) : ''} onChange={event => setField(key!, Number(event.target.value))} />}</Field>)}<label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={Boolean(effective.completionConfirmationRequired)} onChange={event => setField('completionConfirmationRequired', event.target.checked)} />Learner confirms completion</label></div><p className="mt-3 text-sm text-muted">Learning hours and tutor evidence rules remain governed by the course policy.</p></details>
    {original.source_kind === 'quiz' ? <LmsQuizEditor questions={questions ?? original.questions ?? []} change={setQuestions} images={original.assets.filter(asset => asset.kind === 'image')} /> : null}
    {original.changes.length ? <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer font-medium">Compare LMS and local changes ({original.changes.length})</summary><div className="mt-4 grid gap-4">{original.changes.map(item => <div key={item.key} className="grid gap-2 rounded-xl bg-surface-2 p-4"><strong>{item.label}{item.source_changed ? ' ? LMS changed since your edit' : ''}</strong><p className="break-words text-sm"><span className="font-medium">Source / original: </span>{String(item.source ?? '').replace(/<[^>]*>/g, ' ') || '(empty)'}</p><p className="break-words text-sm"><span className="font-medium">Here: </span>{String(item.local ?? '').replace(/<[^>]*>/g, ' ') || '(empty)'}</p><Button type="button" variant="ghost" className="justify-self-start" disabled={reset.includes(item.key)} onClick={() => { setReset(previous => [...previous, item.key]); if (item.key === '__quiz') setQuestions(null); if (item.key === '__topics') setTopics(null); if (item.key === '__body') setBody(null); setSettings(previous => Object.fromEntries(Object.entries(previous).filter(([key]) => key !== item.key))) }}>{reset.includes(item.key) ? 'Will follow source after saving' : 'Use source for this field'}</Button></div>)}</div></details> : null}
    {weekFrozen ? <p className="rounded-xl bg-surface-2 p-4">This section is frozen. Your edits apply to that version. Restore the section to follow LMS updates.</p> : original.origin !== 'local' ? <Field label="When the LMS changes">{props => <NativeSelect {...props} value={mode} onChange={event => setMode(event.target.value as typeof mode)}><option value="protect">Keep my edited fields; update the rest</option><option value="freeze">Freeze the text and assessment for this activity</option></NativeSelect>}</Field> : null}
    <p className="text-sm text-muted">Freezing protects text and assessment definitions. LMS file bytes stay at their source and can change or become unavailable. Upload your own replacement under Activity files to keep a separate local resource.</p>
    <div className="flex flex-wrap gap-3"><span role="status" className="mr-auto self-center text-sm text-muted">{dirty ? 'Unsaved activity changes' : 'No changes to save'}</span><Button type="submit" disabled={!dirty} loading={save.isPending}>Save activity to draft</Button><Button variant="ghost" onClick={close}>Cancel</Button></div>
  </form>
}

export function LmsContentEditor({ source, workspace, component, disabled, onEditing, initiallyOpen = false }: { source: string; workspace: ReviewWorkspace; component: string; disabled: boolean; onEditing: (editing: boolean) => void; initiallyOpen?: boolean }) {
  const [open, setOpen] = useState(initiallyOpen)
  const save = useSaveReviewContent(source)
  const activity = useReviewActivity(source, component)
  const rule = workspace.content_rules.find(item => item.scope === 'component' && item.target_id === component)
  const week = workspace.activities.find(item => item.id === component)?.week_id
  const weekFrozen = workspace.content_rules.some(item => item.scope === 'week' && item.target_id === week && item.mode === 'freeze')
  const flags = workspace.activities.find(item => item.id === component) ?? activity.data
  const local = workspace.activities.some(item => item.id === component && item.origin === 'local')
  const visibility = (patch: { hidden?: boolean; removed?: boolean }) => save.mutate({ expected_version: workspace.version, scope: 'component', target_id: component, mode: 'protect', source_fingerprint: '', ...patch }, { onSuccess: () => toast.success('Activity visibility saved to your draft'), onError: error => toast.error(error.message) })
  return <div className="grid gap-4">{open ? <EditorForm key={component} source={source} workspace={workspace} component={component} weekFrozen={weekFrozen} onDirty={onEditing} close={() => setOpen(false)} /> : <div className="flex flex-wrap items-center gap-3"><Button variant="secondary" disabled={disabled || flags?.removed} onClick={() => setOpen(true)}>Edit component</Button><Button variant="ghost" disabled={disabled || save.isPending || flags?.removed} onClick={() => visibility({ hidden: !flags?.hidden })}>{flags?.hidden ? 'Show here' : 'Hide here'}</Button><Button variant="ghost" disabled={disabled || save.isPending} onClick={() => visibility({ removed: !flags?.removed })}>{flags?.removed ? 'Restore component' : 'Remove here'}</Button><span className="text-sm text-muted">{local ? 'Created in LearnHub' : weekFrozen ? 'Frozen with this section' : rule?.mode === 'freeze' ? 'Frozen locally' : rule?.mode === 'protect' ? 'Edited fields protected' : 'Following LMS updates'}</span>{rule ? <Button variant="ghost" disabled={disabled} loading={save.isPending} onClick={() => save.mutate({ expected_version: workspace.version, scope: 'component', target_id: component, mode: 'follow', source_fingerprint: '' }, { onSuccess: () => toast.success('Draft will follow the LMS again'), onError: error => toast.error(error.message) })}>{local ? 'Reset local activity edits' : weekFrozen ? 'Use frozen section version' : 'Restore LMS version'}</Button> : null}</div>}{disabled ? <p className="text-sm text-muted">Save your course draft before editing an activity.</p> : null}</div>
}

export function WeekSyncPolicy({ source, workspace, week, disabled }: { source: string; workspace: ReviewWorkspace; week: string; disabled: boolean }) {
  const save = useSaveReviewContent(source)
  const frozen = workspace.content_rules.some(item => item.scope === 'week' && item.target_id === week && item.mode === 'freeze')
  return <div className="mt-3 rounded-lg bg-surface-2 p-3"><p className="text-sm text-muted">{frozen ? 'Section structure and content frozen here.' : 'Section follows LMS updates.'}</p><Button className="mt-2 w-full" size="sm" variant="ghost" disabled={disabled} loading={save.isPending} onClick={() => save.mutate({ expected_version: workspace.version, scope: 'week', target_id: week, mode: frozen ? 'follow' : 'freeze', source_fingerprint: '' }, { onSuccess: () => toast.success(frozen ? 'Section will follow the LMS after publication' : 'Frozen section saved to draft'), onError: error => toast.error(error.message) })}>{frozen ? 'Restore LMS section' : 'Freeze section in draft'}</Button></div>
}
