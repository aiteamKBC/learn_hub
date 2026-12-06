import { useEffect, useId, useState } from 'react'
import type { components } from '@/api/schema'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Field, Input, NativeSelect } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { type ReviewData, type ReviewWorkspace, useCoursePricingOptions } from '@/features/console/lms-review'
import { COUNTRIES } from '@/lib/countries'
import { Link } from '@/lib/router'
import { money } from '@/lib/format'

type Pricing = components['schemas']['ConsoleCourseCashPricing']
type Currency = components['schemas']['ConsoleCoursePriceCurrency']
type Props = { workspace: ReviewWorkspace; data: ReviewData; change: (data: ReviewData) => void }

// Work in integer minor units. Zero- and three-decimal currencies must stay exact.
export function parseCourseMoney(text: string, exponent: number): number | null {
  if (!text.trim()) return null
  if (!/^\d+(\.\d*)?$/.test(text)) return 0
  const [whole, fraction = ''] = text.split('.')
  if (fraction.length > exponent) return 0
  const amount = Number(whole + fraction.padEnd(exponent, '0'))
  return Number.isSafeInteger(amount) && amount <= 1000000000 ? amount : 0
}

function moneyText(value: number | null | undefined, exponent: number) {
  if (value == null) return ''
  const digits = String(value).padStart(exponent + 1, '0')
  return exponent ? `${digits.slice(0, -exponent)}.${digits.slice(-exponent)}` : digits
}

function MoneyInput({ value, exponent, label, onChange }: { value: number | null | undefined; exponent: number; label: string; onChange: (value: number | null) => void }) {
  const [text, setText] = useState(() => moneyText(value, exponent))
  const [focused, setFocused] = useState(false)
  const errorId = useId()
  useEffect(() => { if (!focused) setText(moneyText(value, exponent)) }, [value, exponent, focused])
  const invalid = !!text && parseCourseMoney(text, exponent) === 0
  return <div className="grid gap-2"><Input aria-label={label} inputMode="decimal" value={text} placeholder={exponent ? `0.${'0'.repeat(exponent)}` : '0'} aria-invalid={invalid} aria-describedby={invalid ? errorId : undefined} onFocus={() => setFocused(true)} onBlur={() => setFocused(false)} onChange={event => { setText(event.target.value); onChange(parseCourseMoney(event.target.value, exponent)) }} />{invalid ? <p id={errorId} role="alert" className="text-sm text-danger">Enter a positive price with up to {exponent} decimal places.</p> : null}</div>
}

function CurrencySelect({ value, currencies, onChange, label }: { value: string; currencies: Currency[]; onChange: (value: string) => void; label: string }) {
  return <NativeSelect aria-label={label} value={value} onChange={event => onChange(event.target.value)}>{!currencies.some(c => c.code === value) ? <option value={value}>{value} (not enabled)</option> : null}{currencies.map(c => <option key={c.code} value={c.code} disabled={!c.rate_available}>{c.code} — {c.name}{c.rate_available ? '' : ' (exchange rate needed)'}</option>)}</NativeSelect>
}

function localDate(value: string | null | undefined) {
  if (!value) return ''
  const date = new Date(value)
  if (!Number.isFinite(date.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function CourseCashPricing({ workspace, data, change }: Props) {
  const options = useCoursePricingOptions(workspace.source.id)
  const pricing: Pricing = data.pricing ?? options.data?.initial ?? { currency: 'GBP', amount_minor: data.cash_price_minor ?? null }
  const currencies = options.data?.currencies ?? []
  const exponent = (code: string) => currencies.find(c => c.code === code)?.exponent ?? 2
  const extra = pricing.currency_prices ?? [], regional = pricing.regional_prices ?? []
  const [otherOn, setOtherOn] = useState(!!extra.length)
  const [regionalOn, setRegionalOn] = useState(!!regional.length)
  const available = currencies.filter(c => c.rate_available && c.code !== pricing.currency && !extra.some(p => p.currency === c.code))
  const free = data.cash_price === 'free'
  const setup = data.presentation.setup
  const coached = setup?.coach_included ?? (setup?.coach_required || setup?.team?.some(m => m.role === 'coach'))
  const update = (patch: Partial<Pricing>) => {
    const next = { ...pricing, ...patch }
    change({ ...data, cash_price: 'manual', cash_price_minor: next.currency === 'GBP' && next.amount_minor != null ? next.amount_minor + (next.coaching_extra_minor ?? 0) : null, pricing: next })
  }
  const offer = pricing.offer
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone
  return <Card className="grid gap-6 p-5 sm:p-7">
    <div><h2 className="text-xl font-semibold">Course price</h2><p className="mt-2 text-muted">Enter the price directly. Save a draft to review it; new prices take effect when you publish.</p></div>
    <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" disabled={!options.data} checked={free} onChange={event => event.target.checked ? change({ ...data, cash_price: 'free', cash_price_minor: 0, pricing: null }) : update({})} />Free course</label>
    {options.isPending ? <p role="status">Loading available currencies…</p> : null}
    {options.error ? <ErrorState message={options.error.message} onRetry={() => void options.refetch()} /> : null}
    {!free && options.data ? <>
      <div className="grid gap-5 sm:grid-cols-2"><Field label="Price currency">{() => <CurrencySelect label="Price currency" value={pricing.currency} currencies={currencies} onChange={currency => update({ currency, amount_minor: null, coaching_extra_minor: null, currency_prices: extra.filter(p => p.currency !== currency) })} />}</Field><Field label="Whole course price">{() => <MoneyInput key={pricing.currency} label="Whole course price" value={pricing.amount_minor} exponent={exponent(pricing.currency)} onChange={amount_minor => update({ amount_minor })} />}</Field></div>
      <section className="grid gap-4 border-t border-border pt-5"><h3 className="font-semibold">Coaching price</h3>{coached ? <><label className="flex min-h-11 items-center gap-3"><input type="checkbox" checked={pricing.coaching_extra_minor != null} onChange={event => update({ coaching_extra_minor: event.target.checked ? 0 : null })} />Charge extra for coaching</label>{pricing.coaching_extra_minor != null ? <><Field label={`Additional coaching charge (${pricing.currency})`}>{() => <MoneyInput label={`Additional coaching charge (${pricing.currency})`} value={pricing.coaching_extra_minor} exponent={exponent(pricing.currency)} onChange={coaching_extra_minor => update({ coaching_extra_minor: coaching_extra_minor ?? 0 })} />}</Field><p className="rounded-xl bg-surface-2 p-4">Course {money(pricing.amount_minor ?? 0, pricing.currency, exponent(pricing.currency))} + coaching {money(pricing.coaching_extra_minor, pricing.currency, exponent(pricing.currency))} = <strong>{money((pricing.amount_minor ?? 0) + pricing.coaching_extra_minor, pricing.currency, exponent(pricing.currency))} total</strong></p><p className="text-sm text-muted">Other explicit currency and country prices below are final amounts including coaching. Review them when changing this charge. Token prices are set separately.</p></> : <p className="text-sm text-muted">Coaching is included at no additional cash charge.</p>}</> : <p className="text-sm text-muted">Turn on coaching in Teaching team to choose whether it is included in the course price or carries an additional charge.</p>}</section>
      <p className="text-sm text-muted">Other enabled checkout currencies use the platform exchange rate unless you set a price below. <Link to="/console/pricing" className="text-primary underline">Manage currencies and exchange rates</Link></p>
      <section className="grid gap-4 border-t border-border pt-5">
        <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" checked={otherOn || !!extra.length} onChange={event => { setOtherOn(event.target.checked); if (!event.target.checked) update({ currency_prices: [] }) }} /><span>Set prices in other currencies <span className="ml-1 inline-block whitespace-nowrap text-sm font-normal text-muted">Optional</span></span></label>
        {otherOn || extra.length ? <div className="grid gap-4"><p className="text-sm text-muted">These exact prices stay fixed when exchange rates change.</p>{extra.map((price, index) => <div key={index} className="grid items-end gap-3 rounded-xl bg-surface-2 p-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"><Field label={`Currency ${index + 1}`}>{() => <CurrencySelect label={`Currency ${index + 1}`} currencies={currencies.filter(c => c.code === price.currency || available.some(a => a.code === c.code))} value={price.currency} onChange={currency => update({ currency_prices: extra.map((p, i) => i === index ? { currency, amount_minor: 0 } : p) })} />}</Field><Field label={`Price in ${price.currency}`}>{() => <MoneyInput key={price.currency} label={`Price in ${price.currency}`} value={price.amount_minor} exponent={exponent(price.currency)} onChange={amount_minor => update({ currency_prices: extra.map((p, i) => i === index ? { ...p, amount_minor: amount_minor ?? 0 } : p) })} />}</Field><Button variant="ghost" aria-label={`Remove ${price.currency} price`} onClick={() => update({ currency_prices: extra.filter((_, i) => i !== index) })}>Remove</Button></div>)}<Button className="justify-self-start" variant="secondary" disabled={!available.length} onClick={() => update({ currency_prices: [...extra, { currency: available[0].code, amount_minor: 0 }] })}>Add a currency price</Button></div> : null}
      </section>
      <section className="grid gap-4 border-t border-border pt-5">
        <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" checked={regionalOn || !!regional.length} onChange={event => { setRegionalOn(event.target.checked); if (!event.target.checked) update({ regional_prices: [] }) }} /><span>Set a price for a country <span className="ml-1 inline-block whitespace-nowrap text-sm font-normal text-muted">Optional</span></span></label>
        {regionalOn || regional.length ? <div className="grid gap-4"><p className="text-sm text-muted">Applies to buyers in the selected country paying in that currency. Everyone else sees the ordinary currency price. This does not restrict where the course is available.</p>{!options.data.regional_enabled ? <p role="status" className="rounded-xl bg-surface-2 p-4 text-sm">Country pricing is currently disabled platform-wide. You can prepare these prices, but they apply only after it is enabled in <Link to="/console/pricing" className="text-primary underline">Pricing settings</Link>.</p> : null}{regional.map((price, index) => <div key={index} className="grid gap-4 rounded-xl bg-surface-2 p-4"><div className="grid gap-4 sm:grid-cols-2"><Field label={`Country ${index + 1}`}>{props => <NativeSelect {...props} value={price.country} onChange={event => update({ regional_prices: regional.map((p, i) => i === index ? { ...p, country: event.target.value } : p) })}><option value="">Choose a country</option>{COUNTRIES.filter(c => c.code === price.country || !regional.some(p => p.country === c.code)).map(c => <option key={c.code} value={c.code}>{c.name}</option>)}</NativeSelect>}</Field><Field label={`Country currency ${index + 1}`}>{() => <CurrencySelect label={`Country currency ${index + 1}`} currencies={currencies} value={price.currency} onChange={currency => update({ regional_prices: regional.map((p, i) => i === index ? { ...p, currency, amount_minor: 0 } : p) })} />}</Field></div><Field label={`Country price ${index + 1}`}>{() => <MoneyInput key={price.currency} label={`Country price ${index + 1}`} value={price.amount_minor} exponent={exponent(price.currency)} onChange={amount_minor => update({ regional_prices: regional.map((p, i) => i === index ? { ...p, amount_minor: amount_minor ?? 0 } : p) })} />}</Field><Button className="justify-self-start" variant="ghost" onClick={() => update({ regional_prices: regional.filter((_, i) => i !== index) })}>Remove country price</Button></div>)}<Button className="justify-self-start" variant="secondary" disabled={!currencies.some(c => c.rate_available) || regional.length >= COUNTRIES.length} onClick={() => update({ regional_prices: [...regional, { country: '', currency: pricing.currency, amount_minor: 0 }] })}>Add a country price</Button></div> : null}
      </section>
      <section className="grid gap-4 border-t border-border pt-5">
        <label className="flex min-h-11 items-center gap-3 font-medium"><input type="checkbox" checked={!!offer} onChange={event => update({ offer: event.target.checked ? { percent_off: 10, starts_at: null, ends_at: null, max_redemptions: null } : null })} /><span>Add a limited offer <span className="ml-1 inline-block whitespace-nowrap text-sm font-normal text-muted">Optional</span></span></label>
        {offer ? <div className="grid gap-5 rounded-xl bg-surface-2 p-4 sm:p-5"><p className="text-sm text-muted">This offer applies to cash purchases. Choose an end date, a purchase limit, or both. The ordinary price returns when the first limit is reached. Existing promotion rules choose the best eligible offer at checkout.</p><Field label="Discount (%)">{props => <Input {...props} type="number" min={1} max={95} value={offer.percent_off} onChange={event => update({ offer: { ...offer, percent_off: Number(event.target.value) } })} />}</Field><div className="grid gap-5 sm:grid-cols-2"><Field label="Starts (optional)">{props => <Input {...props} type="datetime-local" value={localDate(offer.starts_at)} onChange={event => update({ offer: { ...offer, starts_at: event.target.value ? new Date(event.target.value).toISOString() : null } })} />}</Field><Field label="Ends (optional)">{props => <Input {...props} type="datetime-local" min={localDate(offer.starts_at) || undefined} value={localDate(offer.ends_at)} onChange={event => update({ offer: { ...offer, ends_at: event.target.value ? new Date(event.target.value).toISOString() : null } })} />}</Field></div>{offer.starts_at && offer.ends_at && Date.parse(offer.ends_at) <= Date.parse(offer.starts_at) && <p role="alert" className="text-sm text-danger">The offer must end after it starts.</p>}<p className="text-sm text-muted">Times use {timezone}. Leave the start blank to begin when published.</p><Field label="Maximum discounted purchases (optional)">{props => <Input {...props} type="number" min={1} max={1000000000} placeholder="No purchase limit" value={offer.max_redemptions ?? ''} onChange={event => update({ offer: { ...offer, max_redemptions: event.target.value ? Number(event.target.value) : null } })} />}</Field><p className="text-sm text-muted">{options.data.offer_redeemed} purchases have used this course offer. The limit is the total number of discounted purchases; editing or republishing does not reset it. Pending checkouts reserve a place until they complete or expire.</p>{!offer.ends_at && !offer.max_redemptions ? <p role="alert" className="text-sm text-danger">Set an end date or a purchase limit before saving the offer.</p> : null}</div> : null}
      </section>
    </> : null}
  </Card>
}
