import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { activityRateError, useLmsRateDefaults, type Rate } from '@/features/console/lms-tariffs'
import { ActivityRuleFields } from '../ActivityRuleFields'

export function ActivityRatesTab() {
  const { defaults, saveDefaults } = useLmsRateDefaults()
  const [draft, setDraft] = useState<Record<string, Rate> | null>(null)
  const [reason, setReason] = useState('')
  if (defaults.error) return <ErrorState message={defaults.error.message} onRetry={() => void defaults.refetch()} />
  if (!defaults.data) return <p>Loading activity rates…</p>
  const rules = draft ?? defaults.data.rules
  const kinds = [...new Set([...Object.keys(defaults.data.units), 'assignment', 'reflection', 'external_link', ...Object.keys(rules)])]
  return <Card className="grid gap-4 p-5 sm:p-7">
    <div><h2 className="text-xl font-semibold">Default LMS activity rates</h2>
      <p className="mt-2 text-muted">Course editors can load these rates into a pricing draft and review them before publishing.</p></div>
    <div className="divide-y divide-border">{kinds.map(kind => <ActivityRuleFields key={kind} kind={kind} units={defaults.data!.units[kind] ?? ['activity']} rule={rules[kind]} change={value => {
      const next = { ...rules }
      if (value) next[kind] = value
      else delete next[kind]
      setDraft(next)
    }} />)}</div>
    <Field label="Reason for changing default rates">{p => <Input {...p} value={reason} onChange={e => setReason(e.target.value)} />}</Field>
    <Button className="justify-self-start" disabled={!draft || reason.trim().length < 3 || Object.values(rules).some(rule => activityRateError(rule))} loading={saveDefaults.isPending} onClick={() => saveDefaults.mutate({ rules, reason: reason.trim() }, { onSuccess: () => { setDraft(null); setReason('') } })}>Save default rates</Button>
    {saveDefaults.isSuccess && !draft && <p role="status">Default rates saved.</p>}
    {saveDefaults.error && <p role="alert">{saveDefaults.error.message}</p>}
  </Card>
}
