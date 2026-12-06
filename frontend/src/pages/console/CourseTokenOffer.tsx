import { TokenCashEquivalent } from './TokenCashEquivalent'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect, Textarea } from '@/components/ui/input'
import type { ReviewWorkspace } from '@/features/console/lms-review'
import type { TokenOffer, TokenPolicy, useActivityRates } from '@/features/console/lms-tariffs'

type Props = {
  source: ReviewWorkspace['source']
  regular: number | null | undefined
  policy: TokenPolicy
  change: (value: TokenPolicy) => void
  audience: ReturnType<typeof useActivityRates>['audience']
}

function localTime(value?: string | null) {
  if (!value) return ''
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

export function CourseTokenOffer({ source, regular, policy, change, audience }: Props) {
  const offer = policy.offer
  const [endMode, setEndMode] = useState(offer?.days ? 'days' : offer?.ends_at ? 'date' : 'open')
  const [reviewed, setReviewed] = useState('')
  const key = JSON.stringify(offer)
  const update = (changes: Partial<TokenOffer>) => {
    if (offer) change({ ...policy, offer: { ...offer, ...changes } })
  }
  const pendingTotal = policy.use_activity_total && !policy.review_hash
  const final = !pendingTotal && regular && offer?.value ? (offer.mode === 'price' ? offer.value : Math.ceil(regular * (100 - offer.value) / 100)) : null
  return <Card className="grid gap-5 p-5 sm:p-7">
    <h2 className="text-xl font-semibold">Whole-course token offer</h2>
    <label className="flex items-center gap-3"><input type="checkbox" checked={!!offer} onChange={event => {
      change({ ...policy, offer: event.target.checked ? { mode: 'percent', value: 50 } : null })
      setEndMode('open')
    }} />Offer a discount on the full course</label>
    {offer && <>
      {pendingTotal && <p role="status">The whole-course total is awaiting reviewed activity prices. Calculate and apply all selected activity prices to preview this offer.</p>}
      <TokenCashEquivalent tokens={final} />
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Discount type">{p => <NativeSelect {...p} value={offer.mode} onChange={e => update({ mode: e.target.value as TokenOffer['mode'] })}><option value="percent">Percentage off</option><option value="price">Fixed offer price in tokens</option></NativeSelect>}</Field>
        <Field label={offer.mode === 'price' ? 'Offer price in tokens' : 'Percentage off'}>{p => <Input {...p} type="number" min={1} max={offer.mode === 'percent' ? 99 : 1000000000} value={offer.value || ''} onChange={e => update({ value: Number(e.target.value) })} />}</Field>
      </div>
      {pendingTotal ? null : regular && final !== null && final > 0 && final < regular
        ? <p className="rounded-xl bg-surface-2 p-4"><s>{regular.toLocaleString()}</s> <strong>{final.toLocaleString()} tokens</strong> · {Math.floor((regular - final) * 10000 / regular) / 100}% off the full course</p>
        : <p role="status">Set a regular whole-course token price and a lower offer price.</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Starts at (local time)">{p => <Input {...p} type="datetime-local" value={localTime(offer.starts_at)} onChange={e => update({ starts_at: e.target.value ? new Date(e.target.value).toISOString() : null })} />}</Field>
        <Field label="Offer ends">{p => <NativeSelect {...p} value={endMode} onChange={e => { setEndMode(e.target.value); update({ ends_at: e.target.value === 'date' ? new Date((offer.starts_at ? Date.parse(offer.starts_at) : Date.now()) + 86400000).toISOString() : null, days: e.target.value === 'days' ? 7 : null }) }}><option value="open">No time limit</option><option value="date">On a date</option><option value="days">After a number of days</option></NativeSelect>}</Field>
        {endMode === 'date' && <Field label="Ends at (local time)">{p => <Input {...p} type="datetime-local" required min={localTime(offer.starts_at) || undefined} value={localTime(offer.ends_at)} onChange={e => { update({ ends_at: e.target.value ? new Date(e.target.value).toISOString() : null }) }} />}</Field>}
        {endMode === 'days' && <Field label="Days from offer start">{p => <Input {...p} type="number" min={1} max={3650} value={offer.days ?? ''} onChange={e => update({ days: e.target.value ? Number(e.target.value) : null })} />}</Field>}
        <Field label="First successful buyers (optional)">{p => <Input {...p} type="number" min={1} value={offer.first_buyers ?? ''} placeholder="Unlimited" onChange={e => update({ first_buyers: e.target.value ? Number(e.target.value) : null })} />}</Field>
        <Field label="Eligible learners">{p => <NativeSelect {...p} value={offer.audience ?? ''} onChange={e => update({ audience: (e.target.value || null) as TokenOffer['audience'], audience_percent: e.target.value ? 10 : null, roster: [] })}><option value="">All learners</option>{source.source_cohort_id && <option value="cohort">Cohort · {source.source_cohort || source.source_cohort_id}</option>}{source.source_group_id && <option value="group">Group · {source.source_group || source.source_group_id}</option>}</NativeSelect>}</Field>
      </div>
      {offer.audience && <>
        <Field label="First percentage of this audience">{p => <Input {...p} type="number" min={1} max={100} value={offer.audience_percent ?? ''} onChange={e => update({ audience_percent: e.target.value ? Number(e.target.value) : null })} />}</Field>
        <Field label="Reviewed LMS roster (optional)">{p => <Textarea {...p} rows={3} value={(offer.roster ?? []).join('\n')} placeholder="One LearnHub email per line" onChange={e => update({ roster: e.target.value.split('\n') })} />}</Field>
        <p className="text-sm text-muted">Use the verified roster for this cohort or group, or leave it blank to use linked learners. Publishing freezes membership. The percentage rounds down to whole places.</p>
      </>}
      <div><Button variant="secondary" loading={audience.isPending} onClick={() => audience.mutate(policy, { onSuccess: () => setReviewed(key) })}>Check offer limit</Button>
        {reviewed === key && audience.data && <p role="status" className="mt-2">{offer.audience ? `${audience.data.members} eligible learners · ` : ''}{audience.data.limit ?? 'Unlimited'} {audience.data.limit === 1 ? 'place' : 'places'} · {audience.data.used} redeemed</p>}
        {audience.error && <p role="alert">{audience.error.message}</p>}
      </div>
      <p className="text-sm text-muted">A blank start begins at publication. The offer ends when its first limit is reached. To end it early, clear the discount and publish the draft.</p>
    </>}
  </Card>
}
