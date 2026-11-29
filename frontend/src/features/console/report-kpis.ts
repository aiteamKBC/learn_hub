/** Runtime responses can lag the generated API contract during deployments. */
export const COMMERCIAL_KPIS = [
  'net_collected_gbp_minor', 'orders', 'purchasers', 'revenue_gbp_minor',
  'gross_list_gbp_minor', 'discounts_gbp_minor', 'refunds_gbp_minor', 'enrolments',
] as const

export function reportKpiValue(report: unknown, key: string): number | null {
  if (!report || typeof report !== 'object') return null
  const kpi: unknown = (report as Record<string, unknown>)[key]
  if (!kpi || typeof kpi !== 'object') return null
  const value: unknown = (kpi as Record<string, unknown>).value
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

export function reportKpiDisplay(report: unknown, key: string, format?: (value: number) => string): string | number {
  const value = reportKpiValue(report, key)
  return value === null ? 'Unavailable' : format ? format(value) : value
}

export function missingCommercialKpis(report: unknown): string[] {
  return COMMERCIAL_KPIS.filter((key) => reportKpiValue(report, key) === null)
}
