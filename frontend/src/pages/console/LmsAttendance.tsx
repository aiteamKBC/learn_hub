import { CalendarCheck2, ClipboardCheck } from 'lucide-react'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { Checkbox } from '@/components/ui/switch'
import { useLmsAttendance, useLmsVerifyAttendance, type AttendanceRow } from '@/features/console/lms-attendance'
import { toast } from '@/lib/toast'

const STATUS: Record<string, string> = { present: 'Present', absent: 'Absent', unconfirmed: 'Unconfirmed' }
const date = (row: AttendanceRow) => new Date(row.start_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: row.timezone })

function AttendanceEditor({ source, access, row, onSaved, onDirty }: { source: string; access: string; row: AttendanceRow; onSaved: () => void; onDirty: (value: boolean) => void }) {
  const verify = useLmsVerifyAttendance(source, access)
  const [status, setStatus] = useState<'present' | 'absent'>(row.status === 'absent' ? 'absent' : 'present')
  const [minutes, setMinutes] = useState(row.attended_seconds == null ? '' : String(row.attended_seconds / 60))
  const [override, setOverride] = useState(row.completion_override)
  const [reason, setReason] = useState(row.reason)
  const [evidence, setEvidence] = useState(row.evidence_reference)
  const changed = (action: () => void) => { action(); onDirty(true) }
  return <Card className="grid min-w-0 content-start gap-4 p-4"><header><h3 className="font-semibold">Verify session {row.session_number}</h3><p className="mt-1 text-sm text-muted">{date(row)} · {row.timezone}</p></header>
    {row.stale ? <p className="rounded-lg bg-warning/10 p-3 text-sm">The schedule changed. The previous record is retained. Check the current session before recording a new decision.</p> : null}
    <Field label="Attendance status">{props => <NativeSelect {...props} disabled={!row.can_record || verify.isPending} value={status} onChange={event => changed(() => { const next = event.target.value as typeof status; setStatus(next); if (next === 'absent') { setMinutes('0'); setOverride(false) } })}><option value="present">Present</option><option value="absent">Absent</option></NativeSelect>}</Field>
    <Field label="Measured attendance (minutes, optional)">{props => <Input {...props} type="number" min={0} step="0.1" value={minutes} disabled={!row.can_record || verify.isPending || status === 'absent'} onChange={event => changed(() => setMinutes(event.target.value))} placeholder="Leave blank if no measured duration is available" />}</Field>
    <Field label="Verification reason">{props => <Textarea {...props} rows={4} maxLength={2000} disabled={!row.can_record || verify.isPending} value={reason} onChange={event => changed(() => setReason(event.target.value))} placeholder="Explain which actual attendance evidence you checked" />}</Field>
    <Field label="Register or evidence reference (optional)">{props => <Input {...props} maxLength={1000} disabled={!row.can_record || verify.isPending} value={evidence} onChange={event => changed(() => setEvidence(event.target.value))} />}</Field><p className="text-xs text-muted">The reason and evidence reference are visible to administrators.</p>
    <label className="flex items-start gap-3 text-sm"><Checkbox checked={override} disabled={!row.can_record || verify.isPending || status === 'absent'} onCheckedChange={value => changed(() => setOverride(value === true))} /><span>Also confirm lecture completion and override its remaining reflection requirements.</span></label>
    {!row.can_record ? <p className="text-sm text-muted">Verification is available for ended, uniquely linked Live or Mix sessions within active learner access. Your own attendance needs another administrator.</p> : <Button loading={verify.isPending} disabled={reason.trim().length < 12 || minutes !== '' && (!Number.isFinite(Number(minutes)) || Number(minutes) < 0)} onClick={() => verify.mutate({ occurrence: row.occurrence_id, body: { expected_version: row.version, expected_fingerprint: row.fingerprint, status, attended_seconds: minutes === '' ? null : Math.round(Number(minutes) * 60), completion_override: override, reason, evidence_reference: evidence } }, { onSuccess: () => { onDirty(false); toast.success('Attendance verification saved'); onSaved() }, onError: error => toast.error(error.message) })}><ClipboardCheck />Save verified attendance</Button>}
    {row.history.length ? <details className="rounded-xl border border-border p-3"><summary className="cursor-pointer text-sm font-medium">Verification history</summary>{row.history.map(item => <p key={item.version} className="mt-3 border-t border-border pt-3 text-xs text-muted">Version {item.version} · {new Date(item.changed_at).toLocaleString('en-GB')} · {String(item.snapshot.status ?? '')}<br />{String(item.snapshot.reason ?? '')}</p>)}</details> : null}
  </Card>
}

export function LmsAttendance({ source, access }: { source: string; access: string }) {
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState('')
  const [dirty, setDirty] = useState(false)
  const [discard, setDiscard] = useState(false)
  const [pending, setPending] = useState<string | null>(null)
  const [limit, setLimit] = useState(30)
  const query = useLmsAttendance(source, access, open)
  const row = query.data?.items.find(item => item.occurrence_id === selected)
  const close = () => { if (dirty) { setPending(null); setDiscard(true) } else setOpen(false) }
  return <><Button size="sm" variant="ghost" onClick={() => setOpen(true)}><CalendarCheck2 />Attendance</Button><Dialog open={open} onOpenChange={value => { if (!value) close() }}><DialogContent className="max-w-5xl" title="Verify learner attendance" description="Check actual attendance evidence. This records your decision here without changing the LMS or a meeting.">
    {query.error ? <ErrorState message={query.error.message} onRetry={() => void query.refetch()} /> : !query.data ? <Skeleton className="h-80" /> : !query.data.items.length ? <EmptyState icon={<CalendarCheck2 />} title="No sessions in this delivery" body="Check the learner delivery dates and current course schedule." /> : <div className="grid min-w-0 gap-4"><p className="font-medium">{query.data.learner_name || 'Learner'} · {query.data.delivery_kind}</p><div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]"><section className="grid max-h-80 min-w-0 content-start gap-2 overflow-y-auto pr-1 lg:max-h-[65vh]">{query.data.items.slice(0, limit).map(item => <button key={item.occurrence_id} data-occurrence-id={item.occurrence_id} onClick={() => { if (dirty) { setPending(item.occurrence_id); setDiscard(true) } else setSelected(item.occurrence_id) }} className={`grid min-w-0 gap-2 rounded-xl border p-3 text-left text-sm ${selected === item.occurrence_id ? 'border-primary bg-primary-soft' : 'border-border'}`}><span className="font-medium">Session {item.session_number} · {date(item)}</span><span className="flex flex-wrap items-center gap-2"><Badge>{STATUS[item.status] ?? item.status}</Badge>{item.stale ? <span className="text-xs text-warning">Schedule changed</span> : null}</span></button>)}{query.data.items.length > limit ? <Button variant="secondary" onClick={() => setLimit(value => value + 30)}>More sessions</Button> : null}</section>{row ? <AttendanceEditor key={row.occurrence_id + ':' + row.version} source={source} access={access} row={row} onDirty={setDirty} onSaved={() => void query.refetch()} /> : <p className="rounded-xl bg-surface-2 p-4 text-sm text-muted">Select a session to review its record.</p>}</div></div>}
  </DialogContent></Dialog><Dialog open={discard} onOpenChange={setDiscard}><DialogContent title="Unsaved attendance verification" description="Save this decision before leaving, or discard the changes."><div className="flex flex-wrap justify-end gap-2"><Button variant="secondary" onClick={() => setDiscard(false)}>Keep editing</Button><Button variant="ghost" onClick={() => { setDirty(false); setDiscard(false); if (pending === null) setOpen(false); else setSelected(pending) }}>Discard changes</Button></div></DialogContent></Dialog></>
}
