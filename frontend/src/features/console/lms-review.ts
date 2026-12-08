import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type ReviewWorkspace = components['schemas']['ConsoleReviewOut']
export type ReviewData = ReviewWorkspace['data']
export type CatalogueRow = components['schemas']['ConsoleLmsCatalogueRow']
export type CatalogueFilters = { q?: string; programme?: string; cohort?: string; group?: string; course?: string; tutor?: string; activity?: string; visibility?: string }

export const useLmsFacets = () => useQuery({ queryKey: ['console', 'lms-facets'], staleTime: 30_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-catalogue/facets', { signal })) })
export const useLmsCatalogue = (filters: CatalogueFilters) => useInfiniteQuery({
  queryKey: ['console', 'lms-catalogue', filters], initialPageParam: undefined as string | undefined,
  staleTime: 30_000,
  queryFn: ({ pageParam, signal }) => unwrap(api.GET('/api/v1/console/lms-catalogue', { signal, params: { query: { ...filters, cursor: pageParam } } })),
  getNextPageParam: page => page.next_cursor ?? undefined,
  refetchInterval: query => query.state.data?.pages[0]?.synchronising ? 2000 : false,
})
export const useLmsReview = (id: string) => useQuery({ queryKey: ['console', 'lms-review', id], enabled: !!id, staleTime: 30_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/summary', { signal, params: { path: { source_id: id } } })) })

export const useLmsReviewPrices = (id: string, enabled: boolean) => useQuery({ queryKey: ['console', 'lms-review-prices', id], enabled, staleTime: 60_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review', { signal, params: { path: { source_id: id } } })) })
export const useLmsReviewWeek = (id: string, week: string) => useInfiniteQuery({ queryKey: ['console', 'lms-review-week', id, week], enabled: !!week, staleTime: 60_000, initialPageParam: undefined as string | undefined, queryFn: ({ pageParam, signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/weeks/{week_id}', { signal, params: { path: { source_id: id, week_id: week }, query: { cursor: pageParam } } })), getNextPageParam: page => page.next_cursor ?? undefined })
export const useLmsTutors = () => useQuery({ queryKey: ['console', 'lms-tutors'], queryFn: () => unwrap(api.GET('/api/v1/console/lms-tutors')) })
export const useCoursePricingOptions = (id: string) => useQuery({ queryKey: ['console', 'lms-pricing-options', id], enabled: !!id, staleTime: 30_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/pricing-options', { signal, params: { path: { source_id: id } } })) })
export const useLmsDefaults = (id: string) => useQuery({ queryKey: ['console', 'lms-defaults', id], enabled: !!id, staleTime: 30_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/defaults', { signal, params: { path: { source_id: id } } })) })
export const useTokenAllocation = (id: string) => useMutation({ mutationFn: (body: components['schemas']['ConsoleTokenAllocationIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/token-allocation', { params: { path: { source_id: id } }, body })) })

function useReviewed(id: string) {
  const client = useQueryClient()
  return (result: ReviewWorkspace) => {
    client.setQueryData(['console', 'lms-review', id], result)
    void client.invalidateQueries({ queryKey: ['console', 'lms-pricing-options', id] })
    for (const key of [['console', 'lms-review-asset', id], ['console', 'lms-review-document', id], ['console', 'lms-review-week', id], ['console', 'lms-review-prices', id], ['console', 'lms-review-activity', id], ['console', 'lms-review-editor'], ['console', 'lms-review-delivery'], ['console', 'lms-catalogue'], ['console', 'lms-source'], ['console', 'lms-sources'], ['console', 'courses'], ['console', 'lms-facets'], ['console', 'programmes'], ['courses'], ['course'], ['catalogue'], ['categories'], ['catalog-stats'], ['lms-library']]) void client.invalidateQueries({ queryKey: key })
  }
}
export function useSaveLmsReview(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewSaveIn']) => unwrap(api.PUT('/api/v1/console/lms-sources/{source_id}/review', { params: { path: { source_id: id }, query: { compact: true } }, body })), onSuccess: useReviewed(id) })
}
export function usePublishLmsReview(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewPublishIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/publish', { params: { path: { source_id: id }, query: { compact: true } }, body })), onSuccess: useReviewed(id) })
}
export function useDiscardLmsReview(id: string) {
  return useMutation({ mutationFn: (expected_version: number) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/discard', { params: { path: { source_id: id }, query: { compact: true } }, body: { expected_version } })), onSuccess: useReviewed(id) })
}
export const useReviewActivity = (id: string, component: string) => useQuery({ queryKey: ['console', 'lms-review-activity', id, component], enabled: !!component, staleTime: 60_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}', { signal, params: { path: { source_id: id, component_id: component } } })) })
export const useReviewAsset = (id: string, component: string, asset: string) => useQuery({ queryKey: ['console', 'lms-review-asset', id, component, asset], staleTime: 60_000, retry: false, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/assets/{asset_id}', { signal, params: { path: { source_id: id, component_id: component, asset_id: asset } } })) })
export const useReviewDocument = (id: string, component: string, asset: string) => useQuery({ queryKey: ['console', 'lms-review-document', id, component, asset], staleTime: 60_000, retry: false, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/assets/{asset_id}/document-preview', { signal, params: { path: { source_id: id, component_id: component, asset_id: asset } } })) })
export const useReviewQuiz = (id: string, component: string) => useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewQuizIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/try-quiz', { params: { path: { source_id: id, component_id: component } }, body })) })

export const useReviewEditor = (id: string, component: string, enabled: boolean) => useQuery({ queryKey: ['console', 'lms-review-editor', id, component], enabled, staleTime: 60_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/edit', { signal, params: { path: { source_id: id, component_id: component } } })) })
export function useSaveReviewContent(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewContentIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/content', { params: { path: { source_id: id }, query: { compact: true } }, body })), onSuccess: useReviewed(id) })
}
export function useReviewStructure(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewStructureIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/structure', { params: { path: { source_id: id } }, body })), onSuccess: useReviewed(id) })
}
export function useReviewFiles(id: string, component: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewFileIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/files', { params: { path: { source_id: id, component_id: component } }, body })), onSuccess: useReviewed(id) })
}
export function useReviewUpload(id: string, component: string) {
  return useMutation({ mutationFn: ({ file, version, replace = '' }: { file: File; version: number; replace?: string }) => {
    const body = new FormData()
    body.set('file', file); body.set('expected_version', String(version)); body.set('replace_asset', replace)
    return unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/upload', { params: { path: { source_id: id, component_id: component } }, body: body as unknown as { file: string; expected_version: number; replace_asset?: string }, bodySerializer: value => value as unknown as FormData }))
  }, onSuccess: useReviewed(id) })
}
export const useReviewDelivery = (id: string, mode: string, enabled: boolean, component = '') => useQuery({ queryKey: ['console', 'lms-review-delivery', id, mode, component], enabled, staleTime: 60_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/delivery', { signal, params: { path: { source_id: id }, query: { mode, component } } })) })
export const useReviewRecording = (id: string, occurrence: string, artifact: string, enabled: boolean) => useQuery({ queryKey: ['console', 'lms-review-recording', id, occurrence, artifact], enabled, staleTime: 60_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/delivery/{occurrence_id}/recordings/{artifact_id}', { signal, params: { path: { source_id: id, occurrence_id: occurrence, artifact_id: artifact } } })) })

export const useReviewReadiness = (id: string, version: number) => useQuery({ queryKey: ['console', 'lms-readiness', id, version], enabled: false, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/readiness', { params: { path: { source_id: id } } })) })
