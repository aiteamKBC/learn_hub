import { ArrowLeft, Coins, Crown, Mail, MapPin, Package, Phone, ShieldCheck } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { toast } from '@/lib/toast'

import { BackLink } from '@/components/ui/back-link'
import { Button } from '@/components/ui/button'
import { Card, CardBody } from '@/components/ui/card'
import { Input, NativeSelect } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/misc'
import {
  usePackCheckout,
  usePackageCheckout,
  useSubscriptionCheckout,
  useSubscriptionQuote,
  useTopUpCheckout,
} from '@/features/b2c/api'
import { useMe, useUpdateMe } from '@/features/identity/auth'
import { useCurrencies } from '@/features/commerce/api'
import { count, money } from '@/lib/format'
import { COUNTRIES } from '@/lib/countries'

// ------------------------------------------------------------------ types

export type ReviewItem =
  | { kind: 'pack'; packId: string; name: string; tokenAmount: number; amountMinor: number; currency: string; successPath: string; cancelPath: string }
  | { kind: 'topup'; amountMinor: number; currency: string; estTokens: number | null; successPath: string; cancelPath: string }
  | { kind: 'package'; packageId: string; name: string; courseCount: number; amountMinor: number; currency: string; successPath: string; cancelPath: string }
  | { kind: 'subscription'; planId: string; name: string; interval: string; amountMinor: number; currency: string; successPath: string; cancelPath: string }

// ------------------------------------------------------------------ page

export function CheckoutReviewPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const item = location.state as ReviewItem | null

  // If someone lands here without state (e.g. a direct link), send them back.
  useEffect(() => {
    if (!item) navigate('/plans', { replace: true })
  }, [item, navigate])

  if (!item) return null

  return (
    <>
      <PageHeader
        title="Review your purchase"
        description="Check the details and confirm to proceed to payment."
        back={
          <BackLink to={item.cancelPath} match="/">
            Back
          </BackLink>
        }
      />
      <div className="mx-auto max-w-2xl space-y-5">
        <ItemSummary item={item} />
        <BuyerForm item={item} />
      </div>
    </>
  )
}

// ------------------------------------------------------------------ item summary card

function ItemSummary({ item }: { item: ReviewItem }) {
  const { data: currencies } = useCurrencies()
  const exponent = currencies?.find(c => c.code === item.currency)?.exponent ?? new Intl.NumberFormat('en-GB', { style: 'currency', currency: item.currency }).resolvedOptions().maximumFractionDigits
  const icon =
    item.kind === 'pack' || item.kind === 'topup' ? <Coins className="size-5" /> :
    item.kind === 'package' ? <Package className="size-5" /> :
    <Crown className="size-5" />

  const title =
    item.kind === 'pack' ? item.name :
    item.kind === 'topup' ? 'Custom top-up' :
    item.kind === 'package' ? item.name :
    item.name

  const subtitle =
    item.kind === 'pack' ? `${count(item.tokenAmount)} tokens` :
    item.kind === 'topup' ? (item.estTokens ? `≈ ${count(item.estTokens)} tokens` : 'Custom amount') :
    item.kind === 'package' ? `${item.courseCount} ${item.courseCount === 1 ? 'course' : 'courses'}` :
    `${item.interval === 'year' ? 'Yearly' : 'Monthly'} plan`

  return (
    <Card>
      <CardBody className="flex items-center gap-4">
        <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-primary text-on-primary">
          {icon}
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-bold">{title}</p>
          <p className="text-sm text-muted">{subtitle}</p>
        </div>
        <p className="text-xl font-bold tabular-nums">{money(item.amountMinor, item.currency, exponent)}</p>
      </CardBody>
    </Card>
  )
}

// ------------------------------------------------------------------ buyer form + confirm

function BuyerForm({ item }: { item: ReviewItem }) {
  const attemptId = useRef(crypto.randomUUID())
  const { data: me } = useMe()
  const { data: currencies } = useCurrencies()
  const exponent = currencies?.find(c => c.code === item.currency)?.exponent ?? new Intl.NumberFormat('en-GB', { style: 'currency', currency: item.currency }).resolvedOptions().maximumFractionDigits
  const updateMe = useUpdateMe()

  const packCheckout = usePackCheckout()
  const topUpCheckout = useTopUpCheckout()
  const packageCheckout = usePackageCheckout()
  const subCheckout = useSubscriptionCheckout()
  const [code, setCode] = useState('')
  const [appliedCode, setAppliedCode] = useState('')
  const subQuote = useSubscriptionQuote(item.kind === 'subscription' ? item.planId : undefined, appliedCode)

  // Pre-fill from profile; keyed on me.id so it only runs once per user load
  const [init, setInit] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [countryCode, setCountryCode] = useState('')
  const [linkedin, setLinkedin] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (me && init !== me.id) {
    setInit(me.id)
    setEmail(me.email)
    setPhone(me.phone || '')
    setCountryCode(me.country || '')
  }

  const emailValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
  const phoneValid = phone.trim().length >= 6
  const countryValid = countryCode.length === 2
  const askLinkedin = !!me && !me.linkedin_url
  const linkedinValid = !linkedin.trim() || /(^|\.|\/)linkedin\.com\/in\/[^/?#\s]{3,}/i.test(linkedin.trim())
  const canSubmit = emailValid && phoneValid && countryValid && linkedinValid && !submitting &&
    (item.kind !== 'subscription' || (!!subQuote.data && !subQuote.isFetching && !subQuote.error))

  /** Remember pre-checkout balance so the result page can detect when tokens land. */
  const rememberBalance = () => {
    try {
      sessionStorage.setItem('b2c-token-baseline', '0')
    } catch { /* private mode */ }
  }

  const confirm = async () => {
    if (!canSubmit || submitting) return
    setSubmitting(true)

    try {
      // 1. Save phone + country to profile (fire and forget — these are for CRM, not gating)
      await updateMe.mutateAsync({ phone: phone.trim(), country: countryCode, ...(askLinkedin && linkedin.trim() ? { linkedin_url: linkedin.trim() } : {}) })
    } catch {
      // Profile save is best-effort; don't block checkout
    }

    // 2. Call the appropriate checkout endpoint
    const customerEmail = email !== me?.email ? email : undefined

    const onSuccess = (r: { url: string }) => window.location.assign(r.url)
    const onError = (e: unknown) => {
      setSubmitting(false)
      toast.error((e as Error).message)
    }

    try {
      if (item.kind === 'pack') {
        rememberBalance()
        const r = await packCheckout.mutateAsync({
          packId: item.packId,
          successPath: item.successPath,
          cancelPath: item.cancelPath,
          customerEmail,
          attemptId: attemptId.current,
        })
        onSuccess(r)
      } else if (item.kind === 'topup') {
        rememberBalance()
        const r = await topUpCheckout.mutateAsync({
          amountMinor: item.amountMinor,
          currency: item.currency,
          successPath: item.successPath,
          cancelPath: item.cancelPath,
          customerEmail,
          attemptId: attemptId.current,
        })
        onSuccess(r)
      } else if (item.kind === 'package') {
        const r = await packageCheckout.mutateAsync({
          packageId: item.packageId,
          successPath: item.successPath,
          cancelPath: item.cancelPath,
          customerEmail,
        })
        onSuccess(r)
      } else if (item.kind === 'subscription') {
        const r = await subCheckout.mutateAsync({
          planId: item.planId,
          successPath: item.successPath,
          cancelPath: item.cancelPath,
          customerEmail,
          promoCode: appliedCode,
        })
        onSuccess(r)
      }
    } catch (e) {
      onError(e)
    }
  }

  return (
    <Card>
      <CardBody className="space-y-5">
        <h3 className="flex items-center gap-2 font-semibold">
          <ShieldCheck className="size-4 text-primary" /> Your details
        </h3>

        <label className="block">
          <span className="flex items-center gap-1.5 text-sm font-medium">
            <Mail className="size-3.5" /> Email
          </span>
          <Input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="mt-1"
            aria-label="Email address"
          />
          {email && !emailValid ? <p className="mt-1 text-xs text-danger">Enter a valid email address.</p> : null}
          <p className="mt-1 text-xs text-muted">Your payment receipt will be sent to this email.</p>
        </label>

        <label className="block">
          <span className="flex items-center gap-1.5 text-sm font-medium">
            <Phone className="size-3.5" /> Phone number
          </span>
          <Input
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+20 1xx xxx xxxx"
            className="mt-1"
            aria-label="Phone number"
          />
          {phone && !phoneValid ? <p className="mt-1 text-xs text-danger">Enter at least 6 digits.</p> : null}
        </label>

        <label className="block">
          <span className="flex items-center gap-1.5 text-sm font-medium">
            <MapPin className="size-3.5" /> Country
          </span>
          <NativeSelect
            value={countryCode}
            onChange={(e) => setCountryCode(e.target.value)}
            className="mt-1"
            aria-label="Country"
          >
            <option value="">Select your country</option>
            {COUNTRIES.map((c) => (
              <option key={c.code} value={c.code}>{c.name}</option>
            ))}
          </NativeSelect>
        </label>

        {askLinkedin ? (
          <label className="block">
            <span className="flex items-center gap-1.5 text-sm font-medium">
              <LinkedInIcon className="size-3.5" /> LinkedIn profile <span className="font-normal text-muted">(optional)</span>
            </span>
            <Input
              type="url"
              inputMode="url"
              value={linkedin}
              onChange={(e) => setLinkedin(e.target.value)}
              placeholder="linkedin.com/in/your-name"
              className="mt-1"
              aria-label="LinkedIn profile (optional)"
              aria-invalid={!linkedinValid || undefined}
            />
            {!linkedinValid ? <p className="mt-1 text-xs text-danger">Enter a LinkedIn profile link, like linkedin.com/in/your-name.</p> : <p className="mt-1 text-xs text-muted">Lets you add your certificate to LinkedIn later.</p>}
          </label>
        ) : null}

        {item.kind === 'subscription' ? (
          <div className="space-y-2 border-t border-border pt-4">
            <label htmlFor="subscription-promo" className="block text-sm font-medium">Subscription promo code</label>
            <div className="flex gap-2">
              <Input id="subscription-promo" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} maxLength={40} placeholder="Enter a code" />
              {appliedCode ? <Button variant="secondary" onClick={() => { setCode(''); setAppliedCode('') }}>Remove</Button>
                : <Button variant="secondary" disabled={!code.trim()} onClick={() => setAppliedCode(code.trim())}>Apply</Button>}
            </div>
            {subQuote.error ? <p role="alert" className="text-sm text-danger">{(subQuote.error as Error).message}</p> : null}
            {subQuote.data ? (
              <div className="space-y-1 text-sm" aria-live="polite">
                <p>Plan price: {money(subQuote.data.amount_minor, subQuote.data.currency)}</p>
                {subQuote.data.discount_minor > 0 ? <p className="text-success">{subQuote.data.promotion_name}: save {money(subQuote.data.discount_minor, subQuote.data.currency)} on the first payment</p> : null}
                <p className="font-semibold">First payment: {money(subQuote.data.first_payment_minor, subQuote.data.currency)}{subQuote.data.trial_days > 0 ? ` after the ${subQuote.data.trial_days}-day trial` : ''}</p>
              </div>
            ) : null}
          </div>
        ) : null}

        <Button className="w-full" size="lg" disabled={!canSubmit} loading={submitting} onClick={confirm}>
          {item.kind === 'subscription' ? 'Confirm & continue to payment' : <>Confirm &amp; pay {money(item.amountMinor, item.currency, exponent)}</>}
        </Button>

        <p className="text-center text-xs text-muted">
          You'll be redirected to our secure payment provider to complete the transaction.
        </p>
      </CardBody>
    </Card>
  )
}
