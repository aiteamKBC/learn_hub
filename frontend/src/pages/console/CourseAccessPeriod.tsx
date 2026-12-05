import { Field, Input, NativeSelect } from '@/components/ui/input'
import type { ReviewData } from '@/features/console/lms-review'

type Setup = NonNullable<ReviewData['presentation']['setup']>
const FACTORS = { days: 1, months: 30, years: 365 }
const LIMITS = { days: 3650, months: 120, years: 10 }
export function CourseAccessPeriod({ setup, change }: { setup: Setup; change: (patch: Partial<Setup>) => void }) {
  const duration = setup.access_duration ?? (setup.access_days ? { unit: 'days' as const, count: setup.access_days } : null)
  const set = (unit: keyof typeof FACTORS | 'lifetime', count = duration?.count ?? 1) => change(unit === 'lifetime' ? { access_days: null, access_duration: null } : { access_duration: { unit, count }, access_days: count * FACTORS[unit] })
  return <section className="grid gap-4"><h3 className="font-medium">Student access</h3><div className="grid gap-4 sm:grid-cols-2"><Field label="Access duration unit">{props => <NativeSelect {...props} value={duration?.unit ?? 'lifetime'} onChange={event => set(event.target.value as keyof typeof FACTORS | 'lifetime')}><option value="lifetime">Lifetime access</option><option value="days">Days</option><option value="months">Months</option><option value="years">Years</option></NativeSelect>}</Field>{duration ? <Field label="Access duration amount">{props => <Input {...props} type="number" required min={1} max={LIMITS[duration.unit]} step={1} value={duration.count || ''} onChange={event => set(duration.unit, Number(event.target.value))} />}</Field> : null}</div><p className="text-sm text-muted">Applies to new purchases only. Existing learners keep their purchased access. Months and years follow the calendar; access starts when the purchase is completed.</p></section>
}
