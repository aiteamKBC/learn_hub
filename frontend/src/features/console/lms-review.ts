import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type ReviewWorkspace = components['schemas']['ConsoleReviewOut']
export type ReviewData = ReviewWorkspace['data']
export type CatalogueRow = components['schemas']['ConsoleLmsCatalogueRow']
export type CatalogueFilters = { q?: string; programme?: string; cohort?: string; group?: string; course?: string; tutor?: string; activity?: string; visibility?: string }

export const useLmsFacets = () => useQuery({ queryKey: ['console', 'lms-facets'], queryFn: () => unwrap(api.GET('/api/v1/console/lms-catalogue/facets')) })
export const useLmsCatalogue = (filters: CatalogueFilters) => useInfiniteQuery({
  queryKey: ['console', 'lms-catalogue', filters], initialPageParam: undefined as string | undefined,
  queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/lms-catalogue', { params: { query: { ...filters, cursor: pageParam } } })),
  getNextPageParam: page => page.next_cursor ?? undefined,
  refetchInterval: query => query.state.data?.pages[0]?.synchronising ? 2000 : false,
})
export const useLmsReview = (id: string) => useQuery({ queryKey: ['console', 'lms-review', id], enabled: !!id, staleTime: 0, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review', { params: { path: { source_id: id } } })) })

function useReviewed(id: string) {
  const client = useQueryClient()
  return (result: ReviewWorkspace) => {
    client.setQueryData(['console', 'lms-review', id], result)
    for (const key of [['console', 'lms-review-activity'], ['console', 'lms-review-editor'], ['console', 'lms-review-delivery'], ['console', 'lms-catalogue'], ['console', 'lms-source'], ['console', 'lms-sources'], ['console', 'courses'], ['console', 'lms-facets'], ['console', 'programmes'], ['courses'], ['course'], ['catalogue'], ['categories'], ['catalog-stats'], ['lms-library']]) void client.invalidateQueries({ queryKey: key })
  }
}
export function useSaveLmsReview(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewSaveIn']) => unwrap(api.PUT('/api/v1/console/lms-sources/{source_id}/review', { params: { path: { source_id: id } }, body })), onSuccess: useReviewed(id) })
}
export function usePublishLmsReview(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewPublishIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/publish', { params: { path: { source_id: id } }, body })), onSuccess: useReviewed(id) })
}
export function useDiscardLmsReview(id: string) {
  return useMutation({ mutationFn: (expected_version: number) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/discard', { params: { path: { source_id: id } }, body: { expected_version } })), onSuccess: useReviewed(id) })
}
export const useReviewActivity = (id: string, component: string) => useQuery({ queryKey: ['console', 'lms-review-activity', id, component], enabled: !!component, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}', { params: { path: { source_id: id, component_id: component } } })) })
export const useReviewAsset = (id: string, component: string, asset: string) => useQuery({ queryKey: ['console', 'lms-review-asset', id, component, asset], staleTime: 60_000, retry: false, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/assets/{asset_id}', { params: { path: { source_id: id, component_id: component, asset_id: asset } } })) })
export const useReviewQuiz = (id: string, component: string) => useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewQuizIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/try-quiz', { params: { path: { source_id: id, component_id: component } }, body })) })

export const useReviewEditor = (id: string, component: string, enabled: boolean) => useQuery({ queryKey: ['console', 'lms-review-editor', id, component], enabled, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/activities/{component_id}/edit', { params: { path: { source_id: id, component_id: component } } })) })
export function useSaveReviewContent(id: string) {
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleReviewContentIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/review/content', { params: { path: { source_id: id } }, body })), onSuccess: useReviewed(id) })
}
export const useReviewDelivery = (id: string, mode: string, enabled: boolean) => useQuery({ queryKey: ['console', 'lms-review-delivery', id, mode], enabled, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/delivery', { params: { path: { source_id: id }, query: { mode } } })) })
export const useReviewRecording = (id: string, occurrence: string, artifact: string, enabled: boolean) => useQuery({ queryKey: ['console', 'lms-review-recording', id, occurrence, artifact], enabled, staleTime: 60_000, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/delivery/{occurrence_id}/recordings/{artifact_id}', { params: { path: { source_id: id, occurrence_id: occurrence, artifact_id: artifact } } })) })

export const useReviewReadiness = (id: string, version: number) => useQuery({ queryKey: ['console', 'lms-readiness', id, version], enabled: false, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/review/readiness', { params: { path: { source_id: id } } })) })
