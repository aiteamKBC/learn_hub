import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

type WireAnswers = components['schemas']['LmsReflectionAnswers']
export type ReflectionAnswers = Omit<Required<WireAnswers>, 'claims'> & { claims: Required<components['schemas']['LmsReflectionClaim']>[] }
export type ReflectionPage = components['schemas']['LmsReflectionPageOut']
export type ReflectionDocument = components['schemas']['LmsWorkDocumentOut']

export function normaliseReflection(value?: WireAnswers | null, today = ''): ReflectionAnswers {
  return {
    learningReflection: '', applicationType: '', applicationText: '', evidenceConsent: false,
    benefitExplanation: '', actualTimeHours: null, dateCompleted: today, paidHours: 'yes',
    otjhConfirmed: false, signedDeclaration: false, ...value,
    claims: (value?.claims ?? []).map(claim => ({ ...claim, explanation: claim.explanation ?? '', before: claim.before ?? null, after: claim.after ?? null })),
    evidence: value?.evidence ?? [], selectedBenefits: value?.selectedBenefits ?? [],
  }
}

export function useLmsReflection(access: string, component: string) {
  return useQuery({ queryKey: ['lms-work', access, component, 'reflection'], queryFn: () => unwrap(api.GET('/api/v1/learning/lms/{access_id}/components/{component_id}/reflection', { params: { path: { access_id: access, component_id: component } } })) })
}

export function useLmsReflectionSave(access: string, component: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsReflectionSaveIn']) => unwrap(api.PATCH('/api/v1/learning/lms/{access_id}/components/{component_id}/reflection', { params: { path: { access_id: access, component_id: component } }, body })), onSuccess: () => void client.invalidateQueries({ queryKey: ['lms-work', access, component] }) })
}

export function useLmsReflectionSubmit(access: string, component: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (version: number) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/components/{component_id}/reflection/submit', { params: { path: { access_id: access, component_id: component } }, body: { expected_version: version } })), onSuccess: () => {
    for (const key of [['lms-work', access, component], ['lms-player', access], ['my-courses']]) void client.invalidateQueries({ queryKey: key })
  } })
}
