import { useAdminRates } from '@/features/b2c/console'

export function TokenCashEquivalent({ tokens }: { tokens: number | null | undefined }) {
  const rates = useAdminRates()
  if (tokens == null || !Number.isFinite(tokens) || tokens < 0) return null
  if (rates.isPending) return <p className="text-sm text-muted" role="status">Loading token value…</p>
  if (rates.isError) return <p className="text-sm text-muted" role="status">Token value could not be loaded.</p>
  const rate = Number(rates.data?.find(item => item.is_current)?.tokens_per_gbp_minor)
  if (!Number.isFinite(rate) || rate <= 0) return <p className="text-sm text-muted">Set a current token value in Token pricing to see the cash equivalent.</p>
  const equivalent = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' }).format(tokens / rate / 100)
  const unitValue = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP', minimumFractionDigits: 2, maximumFractionDigits: 8 }).format(1 / rate / 100)
  return <p className="text-sm text-muted" aria-live="polite">{tokens.toLocaleString('en-GB')} tokens ≈ <strong className="text-text">{equivalent}</strong> · 1 token = {unitValue} at the current platform rate</p>
}
