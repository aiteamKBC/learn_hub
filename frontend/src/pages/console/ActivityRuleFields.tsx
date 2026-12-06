import { activityType } from '@/components/learning/CourseWorkspace'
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
  const label = activityType(kind).label
  const error = rule ? activityRateError(rule) : null
  return <div className="grid items-end gap-3 py-4 sm:grid-cols-2 lg:grid-cols-5">
    <label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={!!rule} onChange={e => change(e.target.checked ? {
      unit: units[0] as Rate['unit'], rate: '', charging: 'blocks', block_size: 1,
    } : undefined)} />{label}{count != null && ` (${count})`}</label>
    {rule && <>
      <Field label={`Unit for ${label}`}>{p => <NativeSelect {...p} value={rule.unit} onChange={e => change({ ...rule, unit: e.target.value as Rate['unit'] })}>{units.map(unit => <option key={unit} value={unit}>{unit}</option>)}</NativeSelect>}</Field>
      <Field label="Units per block">{p => <Input {...p} type="number" required min={1} max={100000} value={rule.block_size || ''} onChange={e => change({ ...rule, block_size: Number(e.target.value) })} />}</Field>
      <Field label={rule.block_size === 1 ? `Tokens per ${rule.unit}` : 'Tokens per block'}>{p => <Input {...p} type="number" required min={0.0001} max={999999999.9999} step="0.0001" value={rule.rate} onChange={e => change({ ...rule, rate: e.target.value.startsWith('.') ? `0${e.target.value}` : e.target.value })} />}</Field>
      <Field label="Rounding">{p => <NativeSelect {...p} value={rule.charging} onChange={e => change({ ...rule, charging: e.target.value as Rate['charging'] })}><option value="blocks">Charge each started block</option><option value="proportional">Proportional to quantity</option></NativeSelect>}</Field>
      {error && (rule.rate !== '' || !rule.block_size) && <p role="alert" className="text-sm text-danger sm:col-span-2 lg:col-span-5">{error}</p>}
    </>}
  </div>
}
