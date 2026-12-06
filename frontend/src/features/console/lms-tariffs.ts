import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type TokenPolicy = components['schemas']['CourseTokenPolicy']
export type Rate = components['schemas']['ActivityRate']
export type TokenOffer = components['schemas']['TokenUnlockOffer']
export type RatePreview = components['schemas']['TariffPreviewOut']

export function activityRuleKey(activity: { kind: string; pricing_kind?: string | null }, rules: Record<string, Rate>) {
  return activity.pricing_kind && rules[activity.pricing_kind] ? activity.pricing_kind : activity.kind
}

export function activityRateError(rule: Rate): string | null {
  if (!Number.isInteger(rule.block_size) || rule.block_size < 1 || rule.block_size > 100000) return 'Enter a whole number of units from 1 to 100,000.'
  if (!/^(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,4})?$/.test(rule.rate) || Number(rule.rate) <= 0) return 'Enter a positive token rate with up to four decimal places.'
  return null
}

export function reviewedQuantityError(unit: string, value: number): string | null {
  if (!Number.isFinite(value) || value <= 0 || value > 1000000000) return 'Enter a positive reviewed quantity up to one billion.'
  if (unit !== 'minute' && unit !== 'hour' && !Number.isInteger(value)) return 'Use a whole-number count for this unit.'
  return null
}

export function useLmsRateDefaults() {
  const client = useQueryClient()
  const defaults = useQuery({ queryKey: ['console', 'lms-token-rates'],
    queryFn: () => unwrap(api.GET('/api/v1/console/lms-token-rates')) })
  const saveDefaults = useMutation({
    mutationFn: (body: components['schemas']['TariffDefaultsIn']) => unwrap(api.PUT('/api/v1/console/lms-token-rates', { body })),
    onSuccess: result => client.setQueryData(['console', 'lms-token-rates'], result),
  })
  return { defaults, saveDefaults }
}

export function useActivityRates(id: string) {
  const params = { path: { source_id: id } }
  const { defaults, saveDefaults } = useLmsRateDefaults()
  const preview = useMutation({ mutationFn: (body: TokenPolicy) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/activity-rates', { params, body })) })
  const measure = useMutation({ mutationFn: (component_id: string) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/measure', { params: { path: { source_id: id, component_id } } })) })
  const audience = useMutation({ mutationFn: (body: TokenPolicy) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/offer-audience', { params, body })) })
  return { defaults, saveDefaults, preview, measure, audience }
}
