/** "≈ 200 AED" badge shown next to a GBP or USD price, so a buyer in any country sees roughly
 * what the price is in their own money. Display only — payment is always taken in GBP or USD.
 *
 * The buyer's country is picked once (see CountryMenu). Needs a GBP amount: callers that
 * already show a GBP price pass gbpMinor directly; callers showing USD convert on the server.
 */
import { useCountry } from '@/components/layout/CountryMenu'
import { useLocalEstimate } from '@/features/commerce/api'
import { cn } from '@/lib/cn'
import { money } from '@/lib/format'

type Props = {
  /** The displayed amount (minor units) — in GBP or USD. When null the estimate is hidden. */
  amountMinor: number | null | undefined
  /** The currency the amount is in. Defaults to GBP (the base). */
  sourceCurrency?: string
  className?: string
  /** Short form shows just "≈ 200 AED"; long form adds " in your local currency". */
  tone?: 'short' | 'long'
}

export function LocalEstimate({ amountMinor, sourceCurrency = 'GBP', className, tone = 'short' }: Props) {
  const { code: country } = useCountry()
  const { data } = useLocalEstimate(amountMinor, country, sourceCurrency)
  // No country picked, no amount, same-as-source, or source unavailable: show nothing.
  if (
    !country ||
    typeof amountMinor !== 'number' ||
    !data ||
    data.currency === sourceCurrency ||
    data.source === 'unavailable'
  ) {
    return null
  }
  const text = money(data.amount_minor, data.currency, data.exponent)
  const title = `Indicative local estimate at today's exchange rate. You pay in GBP or USD.`
  return (
    <span className={cn('inline-flex items-baseline gap-1 text-xs text-muted tabular', className)} title={title}>
      <span aria-hidden>≈</span>
      <span>{text}</span>
      {tone === 'long' ? <span className="text-muted/80">in your local currency</span> : null}
    </span>
  )
}
