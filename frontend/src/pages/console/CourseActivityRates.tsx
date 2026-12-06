import { useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { sectionTitle } from '@/components/learning/CourseWorkspace'
import { activityRateError, activityRuleKey, reviewedQuantityError, useActivityRates, type Rate, type RatePreview, type TokenPolicy } from '@/features/console/lms-tariffs'
import type { ReviewData, ReviewWorkspace } from '@/features/console/lms-review'
import { ActivityRuleFields } from './ActivityRuleFields'
import { TokenCashEquivalent } from './TokenCashEquivalent'
import { CourseTokenOffer } from './CourseTokenOffer'

type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void }
const empty: TokenPolicy = { rules: {}, overrides: {}, use_activity_total: false, review_hash: '', review_reason: '' }

export function CourseActivityRates({ workspace, data, change }: Props) {
  const api = useActivityRates(workspace.source.id)
  const policy = data.token_policy ?? empty
  const rules = policy.rules ?? {}
  const overrides = policy.overrides ?? {}
  const [result, setResult] = useState<RatePreview | null>(null)
  const [reviewKey, setReviewKey] = useState('')
  const [week, setWeek] = useState('')
  const [missingOnly, setMissingOnly] = useState(false)
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState('')
  const [progress, setProgress] = useState('')
  const [fileErrors, setFileErrors] = useState<{ id: string; title: string; message: string }[]>([])
  const generation = useRef(0)
  const stopReading = useRef(false)
  useEffect(() => () => { generation.current++; stopReading.current = true }, [])
  const quantities = policy.quantities ?? {}
  const invalidQuantities = workspace.activities.some(item => quantities[item.id] != null && reviewedQuantityError(rules[activityRuleKey(item, rules)]?.unit ?? 'activity', quantities[item.id]))
  const key = JSON.stringify([rules, overrides, quantities])
  const fresh = result && key === reviewKey
  const kinds = [...new Set([...Object.keys(workspace.counts), ...workspace.activities.map(item => item.pricing_kind).filter((kind): kind is string => !!kind)])].sort()
  const counts = Object.fromEntries(kinds.map(kind => [kind, workspace.activities.filter(item => kind === 'pdf' ? item.pricing_kind === kind : activityRuleKey(item, rules) === kind).length]))
  const units = (kind: string) => api.defaults.data?.units[kind] ?? ['activity']
  const update = (value: TokenPolicy) => change({ ...data, token_policy: value })
  function updateRules(next: Record<string, Rate>) {
    const changedUnits = new Set(workspace.activities
      .filter(item => rules[activityRuleKey(item, rules)]?.unit !== next[activityRuleKey(item, next)]?.unit)
      .map(item => item.id))
    const keep = (entries: Record<string, number>) =>
      Object.fromEntries(Object.entries(entries).filter(([id]) => !changedUnits.has(id)))
    update({ ...policy, rules: next, quantities: keep(quantities), overrides: keep(overrides), review_hash: '' })
  }
  function setRule(kind: string, value?: Rate) {
    const next = { ...rules }
    if (value) next[kind] = value
    else delete next[kind]
    updateRules(next)
  }
  async function calculate(readFiles = false) {
    const call = ++generation.current
    let value: RatePreview
    setMessage('Calculating activity prices…')
    try { value = await api.preview.mutateAsync(policy) } catch { setMessage('Activity prices could not be calculated. Review the error below.'); return }
    if (call !== generation.current) return
    setResult(value)
    setFileErrors(previous => previous.filter(file => value.items.some(item => item.id === file.id && item.basis === 'missing')))
    setMessage(`${value.items.length - value.missing} activities priced. ${value.missing} need a measurement or a reviewed price. Apply the calculated prices to update this draft.`)
    setReviewKey(key)
    setWeek(previous => value.sections[previous] ? previous : value.items[0]?.week_id ?? '')
    const missing = value.items.filter(item => item.basis === 'missing' && item.can_measure)
    if (readFiles && missing.length) await measureFiles(missing)
  }
  function apply() {
    if (!fresh || !result) return
    const prices = new Map(result.items.map(item => [item.id, item.token_price]))
    const visible = new Set(workspace.activities.filter(item => !item.hidden && !item.removed).map(item => item.id))
    const components = data.components.map(component => {
      if (!visible.has(component.component_id)) return { ...component, token_price: null }
      if (prices.has(component.component_id)) return { ...component, token_price: prices.get(component.component_id) }
      return component
    })
    change({ ...data, components, token_policy: { ...policy, review_hash: result.missing ? '' : result.review_hash },
      full_course_tokens: policy.use_activity_total && !result.missing ? components.reduce((sum, c) => sum + (c.token_price ?? 0), 0) : data.full_course_tokens })
    setMessage(result.missing
      ? `Calculated prices applied to this draft. ${result.missing} activities still need review. The whole-course total can be updated after all measurements are resolved.`
      : 'Prices applied to this draft. Save the draft, then review and publish.')
  }
  async function measureFiles(items: RatePreview['items']) {
    const call = generation.current
    stopReading.current = false
    setMessage('')
    const failures: typeof fileErrors = []
    setFileErrors([])
    for (const [index, item] of items.entries()) {
      if (stopReading.current || call !== generation.current) break
      setProgress(`Reading file counts · ${index + 1} of ${items.length} · ${item.title}`)
      try { await api.measure.mutateAsync(item.id) } catch (error) {
        failures.push({ id: item.id, title: item.title, message: error instanceof Error ? error.message : 'The source file could not be read.' })
        setFileErrors([...failures])
      }
    }
    if (call !== generation.current) return
    setProgress('')
    setFileErrors(failures)
    await calculate(false)
    setMessage(failures.length
      ? `${failures.length} files could not be measured. Review the file errors below, then enter a verified quantity or price.`
      : 'File reading finished. Review and apply the calculated prices.')
  }
  const missingFiles = result?.items.filter(item => item.basis === 'missing' && item.can_measure) ?? []
  const lines = (result?.items ?? []).filter(item => item.week_id === week && (!missingOnly || item.basis === 'missing'))
  const errors = [api.defaults.error, api.saveDefaults.error, api.preview.error].filter(Boolean)
  return <>
    <Card className="grid gap-5 p-5 sm:p-7">
      <div><h2 className="text-xl font-semibold">Activity pricing rules</h2><p className="mt-2 text-muted">Choose content types and set a rate per block. For example, 61 seconds uses two started minutes. Proportional pricing charges for the exact duration and rounds up the final token price.</p></div>
      <div className="divide-y divide-border">{kinds.map(kind => <ActivityRuleFields key={kind} kind={kind} count={counts[kind]} units={units(kind)} rule={rules[kind]} change={value => setRule(kind, value)} />)}</div>
      {kinds.includes('pdf') && <p className="text-sm text-muted">An enabled PDF rate applies to reading activities linked to PDFs. Remaining reading activities use the Reading rate. Each activity is priced once.</p>}
      <details><summary className="cursor-pointer font-medium">Platform default rates</summary>
        <div className="mt-3 grid gap-3 sm:max-w-md">
          <Button variant="secondary" disabled={!Object.keys(api.defaults.data?.rules ?? {}).length} onClick={() => updateRules({ ...rules, ...Object.fromEntries(Object.entries(api.defaults.data?.rules ?? {}).filter(([k]) => kinds.includes(k))) })}>Use defaults for this course</Button>
          <Field label="Reason for changing platform defaults">{p => <Input {...p} value={reason} onChange={e => setReason(e.target.value)} />}</Field>
          <Button variant="secondary" disabled={reason.trim().length < 3 || Object.values(rules).some(rule => activityRateError(rule))} loading={api.saveDefaults.isPending} onClick={() => api.saveDefaults.mutate({ rules: { ...api.defaults.data?.rules, ...rules }, reason: reason.trim() }, { onSuccess: () => { setReason(''); setMessage('Platform default rates saved.') } })}>Save selected rates as defaults</Button>
        </div>
      </details>
      <label className="flex items-center gap-3"><input type="checkbox" checked={!!policy.use_activity_total} onChange={e => update({ ...policy, use_activity_total: e.target.checked, review_hash: '' })} />Use the sum of individual prices as the regular whole-course price</label>
      <div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={!!progress || invalidQuantities || !Object.keys(rules).length || Object.values(rules).some(rule => activityRateError(rule))} loading={api.preview.isPending} onClick={() => void calculate()}>Preview activity prices</Button>
        {missingFiles.length > 0 && <Button variant="secondary" disabled={!!progress || !fresh} onClick={() => void measureFiles(missingFiles)}>Read missing file counts ({missingFiles.length})</Button>}</div>
      {missingFiles.length > 0 && !progress && <p className="text-sm text-muted">{missingFiles.length} activities have source files available to measure. Read them to obtain their page or slide counts. Other missing measurements need a verified quantity or price.</p>}
      {progress && <div className="flex items-center gap-2"><p role="status">{progress}</p><Button variant="ghost" onClick={() => { stopReading.current = true }}>Stop after this file</Button></div>}
      {result && <div className="grid gap-4 rounded-xl border border-border p-4">
        <TokenCashEquivalent tokens={result.total} />
        <p><strong>{result.total.toLocaleString()} tokens</strong> {result.missing ? 'subtotal for measured activities' : `across ${result.items.length} selected activities`} · {result.missing} need review</p>
        <p className="text-sm text-muted">The activity list below updates when you apply these prices to the draft. Each activity price rounds up to a whole token.</p>
        {!!result.missing && <p role="status">Apply the available prices now, then review the missing activities before publishing. The whole-course total updates when every selected activity has a price.</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Review section">{p => <NativeSelect {...p} value={week} onChange={e => setWeek(e.target.value)}>{workspace.weeks.filter(w => result.sections[w.id]).map(w => <option key={w.id} value={w.id}>{sectionTitle(w.title)} · {result.sections[w.id].total} tokens</option>)}</NativeSelect>}</Field>
          <label className="flex items-center gap-3"><input type="checkbox" checked={missingOnly} onChange={e => setMissingOnly(e.target.checked)} />Show only missing measurements</label>
        </div>
        <div className="max-h-96 divide-y divide-border overflow-y-auto">{lines.map(item => {
          const quantityError = quantities[item.id] == null ? null : reviewedQuantityError(item.unit, quantities[item.id])
          return <div key={item.id} className="grid items-center gap-2 py-3 sm:grid-cols-[minmax(0,1fr)_9rem_9rem]">
            <div><p className="break-words font-medium">{item.title}</p><p className="text-sm text-muted">{item.basis === 'missing' ? 'Needs review' : item.basis === 'reviewed' ? 'Reviewed price' : `${item.basis === 'reviewed_quantity' ? 'Reviewed' : 'Measured'} · ${item.quantity?.toLocaleString(undefined, { maximumFractionDigits: 4 })} ${item.unit}(s) · ${rules[item.kind]?.rate} tokens per ${rules[item.kind]?.block_size} ${item.unit}(s)`}{item.token_price != null && ` · ${item.token_price} tokens`}</p>{item.measurement_source && <p className="text-sm text-muted">{item.measurement_source}</p>}{item.missing_reason && <p className="text-sm text-warning">{item.missing_reason}</p>}</div>
            <Field label="Reviewed quantity">{p => <Input {...p} aria-label={`Reviewed quantity for ${item.title}`} type="number" aria-invalid={!!quantityError} min={item.unit === 'minute' || item.unit === 'hour' ? 0.0001 : 1} max={1000000000} step={item.unit === 'minute' || item.unit === 'hour' ? '0.0001' : '1'} placeholder={item.unit} value={quantities[item.id] ?? ''} onChange={e => {
              const next = { ...quantities }
              if (!e.target.value) delete next[item.id]
              else next[item.id] = Number(e.target.value)
              update({ ...policy, quantities: next, review_hash: '' })
            }} />}</Field>
            <Field label="Reviewed price">{p => <Input {...p} aria-label={`Reviewed price for ${item.title}`} type="number" min={0} step={1} placeholder="Auto" value={overrides[item.id] ?? ''} onChange={e => {
              const next = { ...overrides }
              if (e.target.value === '') delete next[item.id]
              else next[item.id] = Number(e.target.value)
              update({ ...policy, overrides: next, review_hash: '' })
            }} />}</Field>
            {quantityError && <p role="alert" className="text-sm text-danger sm:col-span-3">{quantityError}</p>}
          </div>})}</div>
        {!fresh && <p role="status">Preview again to review the updated rules.</p>}
        <Button className="justify-self-start" disabled={!fresh || !!progress || api.preview.isPending} onClick={apply}>Apply reviewed prices to draft</Button>
      </div>}
      {(Object.keys(overrides).length > 0 || Object.keys(quantities).length > 0) && <Field label="Reason for manual activity pricing">{p => <Input {...p} value={policy.review_reason} onChange={e => update({ ...policy, review_reason: e.target.value })} />}</Field>}
      {message && <p role="status">{message}</p>}
      {fileErrors.length > 0 && <div role="alert" className="grid gap-2 rounded-xl border border-border p-4"><p className="font-medium">Files needing review</p>{fileErrors.map(file => <p key={file.id} className="text-sm"><strong>{file.title}</strong> · {file.message}</p>)}</div>}
      {errors.map(e => <p role="alert" key={e!.message}>{e!.message}</p>)}
    </Card>
    <CourseTokenOffer source={workspace.source} regular={data.full_course_tokens} policy={policy} change={update} audience={api.audience} />
  </>
}
