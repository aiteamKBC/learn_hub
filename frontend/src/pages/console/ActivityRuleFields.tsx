import { activityType } from '@/components/learning/CourseWorkspace'
import { Button } from '@/components/ui/button'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { activityRateError, type Rate } from '@/features/console/lms-tariffs'

type Props = {
  kind: string
  units: string[]
  count?: number
  rule?: Rate
  change: (rule?: Rate) => void
}

export function ActivityRuleFields({ kind, units, count, rule, change }: Props) {
  const label = kind === 'pdf' ? 'PDF reading' : kind === 'article' ? 'Article / reading text' : activityType(kind).label
  const error = rule ? activityRateError(rule) : null
  return <div className="grid items-end gap-3 py-4 sm:grid-cols-2 lg:grid-cols-5">
    <label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={!!rule} onChange={e => change(e.target.checked ? {
      unit: units[0] as Rate['unit'], rate: '', charging: 'blocks', block_size: kind === 'quiz' ? 10 : 1,
    } : undefined)} />{label}{count != null && ` (${count})`}</label>
    {rule && <>
      <Field label={`Unit for ${label}`}>{p => <NativeSelect {...p} value={rule.unit} onChange={e => change({ ...rule, unit: e.target.value as Rate['unit'], block_size: kind === 'quiz' && e.target.value === 'question' ? 10 : rule.block_size })}>{units.map(unit => <option key={unit} value={unit}>{unit}</option>)}</NativeSelect>}</Field>
      <Field label={kind === 'quiz' && rule.unit === 'question' ? 'Questions per group' : 'Units per block'}>{p => <Input {...p} type="number" required min={1} max={100000} value={rule.block_size || ''} onChange={e => change({ ...rule, block_size: Number(e.target.value) })} />}</Field>
      <Field label={kind === 'quiz' && rule.unit === 'question' ? `Tokens per ${rule.block_size} questions` : rule.block_size === 1 ? `Tokens per ${rule.unit}` : 'Tokens per block'}>{p => <Input {...p} type="number" required min={0.0001} max={999999999.9999} step="0.0001" value={rule.rate} onChange={e => change({ ...rule, rate: e.target.value.startsWith('.') ? `0${e.target.value}` : e.target.value })} />}</Field>
      <Field label="Rounding">{p => <NativeSelect {...p} value={rule.charging} onChange={e => change({ ...rule, charging: e.target.value as Rate['charging'] })}><option value="blocks">Charge each started block</option><option value="proportional">Proportional to quantity</option></NativeSelect>}</Field>
      {kind === 'quiz' && rule.unit === 'question' && rule.block_size === 1 && <div className="grid gap-2 sm:col-span-2 lg:col-span-5"><p className="text-sm text-muted">This saved rate prices one question at a time. Choose a price for a group of 10 before applying new quiz prices.</p><Button className="justify-self-start" variant="secondary" onClick={() => change({ ...rule, block_size: 10, rate: '' })}>Use 10-question groups</Button></div>}
      {error && (rule.rate !== '' || !rule.block_size) && <p role="alert" className="text-sm text-danger sm:col-span-2 lg:col-span-5">{error}</p>}
    </>}
  </div>
}
