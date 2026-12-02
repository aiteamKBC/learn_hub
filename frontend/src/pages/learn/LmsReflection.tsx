import { ArrowLeft, ArrowRight, CheckCircle2, ClipboardCheck, Save, Send, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useBlocker } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/switch'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { normaliseReflection, useLmsReflection, useLmsReflectionSave, useLmsReflectionSubmit, type ReflectionAnswers, type ReflectionPage } from '@/features/learning/lms-reflection'
import { toast } from '@/lib/toast'
import { LmsWorkUpload } from './LmsWork'

const STEPS = ['Learning', 'KSBs', 'Apply', 'Evidence', 'Benefit', 'Learning time', 'Review']
const STATUS: Record<string, string> = { draft: 'Draft', submitted: 'Awaiting review', accepted: 'Accepted', returned: 'Returned for revision', partial: 'Changes required' }

function Check({ label, checked, disabled, onChange }: { label: string; checked: boolean; disabled: boolean; onChange: (value: boolean) => void }) {
  return <label className="flex items-start gap-3 text-sm"><Checkbox checked={checked} disabled={disabled} onCheckedChange={value => onChange(value === true)} /><span>{label}</span></label>
}

function ReflectionForm({ access, component, page }: { access: string; component: string; page: ReflectionPage }) {
  const [document, setDocument] = useState(page.document)
  const [answers, setAnswers] = useState(() => normaliseReflection(page.document.answers.reflection, page.calendar.today))
  const [saved, setSaved] = useState(() => JSON.stringify(normaliseReflection(page.document.answers.reflection, page.calendar.today)))
  const [step, setStep] = useState(0)
  const save = useLmsReflectionSave(access, component)
  const submit = useLmsReflectionSubmit(access, component)
  const disabled = ['submitted', 'accepted'].includes(document.status)
  const pending = save.isPending || submit.isPending
  const dirty = !disabled && JSON.stringify(answers) !== saved
  const blocker = useBlocker(dirty && !pending)
  useEffect(() => {
    if (!dirty) return
    const beforeUnload = (event: BeforeUnloadEvent) => { event.preventDefault() }
    window.addEventListener('beforeunload', beforeUnload)
    return () => window.removeEventListener('beforeunload', beforeUnload)
  }, [dirty])
  const change = (values: Partial<ReflectionAnswers>) => setAnswers(previous => ({ ...previous, ...values }))
  const saveNow = async () => {
    const current = await save.mutateAsync({ expected_version: document.version, source_revision: page.source_revision, answers })
    setDocument(current); setSaved(JSON.stringify(answers)); return current
  }
  const submitNow = async () => {
    try {
      const current = dirty || !document.id ? await saveNow() : document
      const result = await submit.mutateAsync(current.version)
      setDocument(result); setSaved(JSON.stringify(answers)); toast.success('Reflection submitted for review')
    } catch (error) { toast.error((error as Error).message) }
  }
  const claimCodes = new Set(answers.claims.map(claim => claim.code))
  const wordCount = answers.learningReflection.trim().split(/\s+/).filter(Boolean).length
  return <Card className="grid min-w-0 gap-5 p-4 sm:p-6"><header className="flex flex-wrap items-center justify-between gap-3"><h2 className="flex items-center gap-2 font-semibold"><ClipboardCheck className="size-5 text-primary" />Activity reflection</h2><Badge>{STATUS[document.status] ?? document.status}</Badge></header>
    {page.document.source_changed && !disabled ? <p className="rounded-xl bg-warning/10 p-3 text-sm">The source instructions changed. Review the current brief before saving or submitting.</p> : null}
    {document.feedback ? <section className="rounded-xl bg-primary-soft p-4"><h3 className="font-semibold">Reviewer feedback</h3><p className="mt-2 whitespace-pre-wrap text-sm">{document.feedback}</p></section> : null}
    {disabled ? <p className="text-sm text-muted">{document.status === 'accepted' ? 'Your reflection has been accepted.' : 'Your reflection is saved and awaiting review.'}</p> : null}
    <nav aria-label="Reflection steps" className="grid grid-cols-2 gap-2 sm:grid-cols-4">{STEPS.map((label, index) => <button key={label} className={`flex min-w-0 items-center gap-2 rounded-xl border p-3 text-left text-xs font-medium ${step === index ? 'border-primary bg-primary-soft text-primary' : 'border-border text-muted'}`} onClick={() => setStep(index)}><span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-surface-2">{index + 1}</span>{label}</button>)}</nav>
    <fieldset disabled={disabled || pending} className="grid min-w-0 gap-4">
      {step === 0 ? <Field label="Learning reflection">{props => <div><Textarea {...props} rows={9} maxLength={50000} value={answers.learningReflection} onChange={event => change({ learningReflection: event.target.value })} /><p className="mt-2 text-xs text-muted">{wordCount} words · at least 100 words</p></div>}</Field> : null}
      {step === 1 ? <><Field label="Add a programme KSB">{props => <NativeSelect {...props} value="" onChange={event => { const code = event.target.value; if (code && !claimCodes.has(code)) change({ claims: [...answers.claims, { code, explanation: '', before: null, after: null }] }) }}><option value="">Choose a programme KSB</option>{page.ksbs.filter(item => !claimCodes.has(item.code)).map(item => <option key={item.code} value={item.code}>{item.code} · {item.title}</option>)}</NativeSelect>}</Field>{!page.ksbs.length ? <p className="text-sm text-muted">No KSBs are mapped to this activity or available from its programme.</p> : null}{answers.claims.map(claim => <section key={claim.code} className="grid gap-3 rounded-xl border border-border p-4"><header className="flex items-start justify-between gap-3"><div><h3 className="font-semibold">{claim.code}</h3><p className="mt-1 text-sm text-muted">{page.ksbs.find(item => item.code === claim.code)?.description}</p></div>{!disabled ? <Button variant="ghost" size="sm" aria-label={`Remove ${claim.code}`} onClick={() => change({ claims: answers.claims.filter(item => item.code !== claim.code) })}><Trash2 /></Button> : null}</header><Field label={`${claim.code}: explain your learning`}>{props => <Textarea {...props} rows={4} maxLength={20000} value={claim.explanation} onChange={event => change({ claims: answers.claims.map(item => item.code === claim.code ? { ...item, explanation: event.target.value } : item) })} />}</Field><div className="grid gap-3 sm:grid-cols-2">{(['before', 'after'] as const).map(key => <Field key={key} label={`${claim.code}: confidence ${key}`}>{props => <NativeSelect {...props} value={claim[key] ?? ''} onChange={event => change({ claims: answers.claims.map(item => item.code === claim.code ? { ...item, [key]: event.target.value ? Number(event.target.value) : null } : item) })}><option value="">Choose a rating</option>{[1, 2, 3, 4, 5].map(value => <option key={value} value={value}>{value} / 5</option>)}</NativeSelect>}</Field>)}</div></section>)}</> : null}
      {step === 2 ? <><p className="whitespace-pre-wrap text-sm font-medium">{page.prompt}</p><Field label="Workplace application">{props => <NativeSelect {...props} value={answers.applicationType} onChange={event => change({ applicationType: event.target.value as ReflectionAnswers['applicationType'] })}><option value="">Choose your situation</option><option value="already">I have already applied this learning</option><option value="plan">I plan to apply this learning</option><option value="unsure">I need support to apply this learning</option></NativeSelect>}</Field><Field label="Application or support needed">{props => <Textarea {...props} rows={6} maxLength={20000} value={answers.applicationText} onChange={event => change({ applicationText: event.target.value })} />}</Field></> : null}
      {step === 3 ? <><p className="text-sm text-muted">{page.evidence_required ? 'Upload evidence for this activity.' : 'Evidence is optional. Share only files you have permission to use.'}</p><LmsWorkUpload access={access} component={component} files={page.files} purpose="evidence" disabled={disabled} onSelect={file => { if (!answers.evidence.includes(file.id)) change({ evidence: [...answers.evidence, file.id] }) }} />{answers.evidence.map(identity => <div key={identity} className="flex min-w-0 items-center justify-between gap-3 rounded-lg bg-surface-2 p-3 text-sm"><span className="break-all">{page.files.find(file => file.id === identity)?.filename ?? 'Private evidence file'}</span>{!disabled ? <Button size="sm" variant="ghost" onClick={() => change({ evidence: answers.evidence.filter(item => item !== identity) })}>Remove reference</Button> : null}</div>)}<Check label="I have permission to share this evidence with my reviewer." checked={answers.evidenceConsent} disabled={disabled} onChange={evidenceConsent => change({ evidenceConsent })} /></> : null}
      {step === 4 ? <><div className="grid gap-3 sm:grid-cols-2">{page.benefits.map(benefit => <Check key={benefit} label={benefit} checked={answers.selectedBenefits.includes(benefit)} disabled={disabled} onChange={checked => change({ selectedBenefits: checked ? [...answers.selectedBenefits, benefit] : answers.selectedBenefits.filter(item => item !== benefit) })} />)}</div><Field label="Explain the employer benefit">{props => <Textarea {...props} rows={6} maxLength={20000} value={answers.benefitExplanation} onChange={event => change({ benefitExplanation: event.target.value })} />}</Field></> : null}
      {step === 5 ? <><p className="text-sm text-muted">Record your learning time. This declaration does not change verified attendance or award official OTJ credit.</p>{page.expected_hours > 0 ? <p className="text-sm">Planned learning time: {page.expected_hours} hours</p> : null}<div className="grid gap-3 sm:grid-cols-2"><Field label="Date completed">{props => <Input {...props} type="date" value={answers.dateCompleted} onChange={event => change({ dateCompleted: event.target.value })} />}</Field><Field label="Actual learning time (hours)">{props => <Input {...props} type="number" min={0} max={3000} step="0.01" value={answers.actualTimeHours ?? ''} onChange={event => change({ actualTimeHours: event.target.value === '' ? null : Number(event.target.value) })} />}</Field></div><Field label="Completed during paid working hours">{props => <NativeSelect {...props} value={answers.paidHours} onChange={event => change({ paidHours: event.target.value as ReflectionAnswers['paidHours'] })}><option value="">Choose an answer</option><option value="yes">Yes</option><option value="no">No</option></NativeSelect>}</Field><Check label="I confirm that this learning time and OTJH declaration are accurate." checked={answers.otjhConfirmed} disabled={disabled} onChange={otjhConfirmed => change({ otjhConfirmed })} /></> : null}
      {step === 6 ? <><Check label="I confirm this reflection is my own work and the information is accurate." checked={answers.signedDeclaration} disabled={disabled} onChange={signedDeclaration => change({ signedDeclaration })} /><section className="grid gap-3"><h3 className="font-semibold">Submission requirements</h3>{!document.checks.length || dirty ? <p className="text-sm text-muted">Save your draft to refresh the seven submission checks.</p> : null}{document.checks.map(check => <div key={check.key} className={`flex items-start gap-2 rounded-xl border p-3 text-sm ${check.passed ? 'border-success/30 bg-success/5' : 'border-border'}`}><CheckCircle2 className={`size-4 shrink-0 ${check.passed ? 'text-success' : 'text-muted'}`} />{check.label}</div>)}</section></> : null}
    </fieldset>
    <footer className="flex flex-wrap items-center justify-between gap-3"><div className="flex gap-2"><Button variant="ghost" disabled={step === 0} onClick={() => setStep(step - 1)}><ArrowLeft />Previous</Button>{step < 6 ? <Button variant="secondary" onClick={() => setStep(step + 1)}>Next<ArrowRight /></Button> : null}</div>{!disabled ? <div className="flex flex-wrap gap-2"><Button variant="secondary" loading={save.isPending} disabled={pending} onClick={() => void saveNow().then(() => toast.success('Reflection draft saved')).catch(error => toast.error(error.message))}><Save />Save reflection draft</Button>{step === 6 ? <Button loading={submit.isPending} disabled={pending} onClick={() => void submitNow()}><Send />Submit reflection</Button> : null}</div> : null}</footer>
    {document.history.length ? <details className="rounded-xl border border-border p-4"><summary className="cursor-pointer text-sm font-medium">Reflection history</summary>{document.history.map(item => <div key={item.version} className="mt-3 border-t border-border pt-3 text-sm"><p>{STATUS[item.status] ?? item.status} · {new Date(item.changed_at).toLocaleString('en-GB')}</p>{item.feedback ? <p className="mt-2 whitespace-pre-wrap text-muted">{item.feedback}</p> : null}</div>)}</details> : null}
    <Dialog open={blocker.state === 'blocked'} onOpenChange={open => { if (!open && blocker.state === 'blocked') blocker.reset() }}><DialogContent title="Unsaved reflection answers" description="Save your reflection draft before leaving, or discard the changes from this page."><div className="flex flex-wrap justify-end gap-2"><Button variant="secondary" onClick={() => { if (blocker.state === 'blocked') blocker.reset() }}>Keep editing</Button><Button variant="ghost" onClick={() => { if (blocker.state === 'blocked') blocker.proceed() }}>Discard changes and leave</Button></div></DialogContent></Dialog>
  </Card>
}

export function LmsReflection({ access, component }: { access: string; component: string }) {
  const query = useLmsReflection(access, component)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  return query.data ? <ReflectionForm key={access + component} access={access} component={component} page={query.data} /> : <Skeleton className="h-80" />
}
