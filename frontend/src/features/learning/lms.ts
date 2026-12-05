import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type LmsQuestion = components['schemas']['LmsQuizQuestionOut']
export type LmsQuiz = components['schemas']['LmsQuizOut']
export const useLmsLibrary = () => useInfiniteQuery({ queryKey: ['lms-library'], initialPageParam: undefined as string | undefined, queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/learning/lms', { params: { query: { cursor: pageParam } } })), getNextPageParam: page => page.next_cursor ?? undefined })
export const useLmsPlayer = (id: string) => useQuery({ queryKey: ['lms-player', id], enabled: !!id, staleTime: 30_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}', { signal, params: { path: { access_id: id }, query: { summary: true } } })) })
export const useLmsPlayerWeek = (id: string, week: string) => useInfiniteQuery({ queryKey: ['lms-player', id, 'week', week], enabled: !!id && !!week, staleTime: 30_000, initialPageParam: undefined as string | undefined, queryFn: ({ pageParam, signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/weeks/{week_id}', { signal, params: { path: { access_id: id, week_id: week }, query: { cursor: pageParam } } })), getNextPageParam: page => page.next_cursor ?? undefined })
export const useLmsActivity = (id: string, component: string) => useQuery({ queryKey: ['lms-activity', id, component], enabled: !!id && !!component, staleTime: 30_000, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/components/{component_id}', { signal, params: { path: { access_id: id, component_id: component } } })) })
export const useLmsAttempts = (id: string, component: string) => useQuery({ queryKey: ['lms-attempts', id, component], queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/components/{component_id}/attempts', { signal, params: { path: { access_id: id, component_id: component } } })) })
export const useLmsAsset = (id: string, component: string, asset: string) => useQuery({ queryKey: ['lms-asset', id, component, asset], enabled: !!asset, staleTime: 60_000, retry: false, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/components/{component_id}/assets/{asset_id}', { signal, params: { path: { access_id: id, component_id: component, asset_id: asset } } })) })
export const useLmsDocument = (id: string, component: string, asset: string) => useQuery({ queryKey: ['lms-document', id, component, asset], enabled: !!id && !!component && !!asset, staleTime: 60_000, retry: false, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/components/{component_id}/assets/{asset_id}/document-preview', { signal, params: { path: { access_id: id, component_id: component, asset_id: asset } } })) })

export function useLmsProgress(id: string, component: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsProgressIn']) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/components/{component_id}/progress', { params: { path: { access_id: id, component_id: component } }, body })),
    onSuccess: (_data, body) => { if (body.complete) { void client.invalidateQueries({ queryKey: ['lms-player', id] }); void client.invalidateQueries({ queryKey: ['lms-achievement', id] }); void client.invalidateQueries({ queryKey: ['lms-activity', id, component] }); void client.invalidateQueries({ queryKey: ['my-courses'] }) } } })
}

export function useLmsStartQuiz(id: string, component: string) {
  return useMutation({ mutationFn: () => unwrap(api.POST('/api/v1/learning/lms/{access_id}/components/{component_id}/attempts', { params: { path: { access_id: id, component_id: component } } })) })
}

export function useLmsSubmitQuiz(id: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: ({ attempt, answers }: { attempt: string; answers: Record<string, unknown> }) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/attempts/{attempt_id}', { params: { path: { access_id: id, attempt_id: attempt } }, body: { answers } })),
    onSuccess: () => { void client.invalidateQueries({ queryKey: ['lms-player', id] }); void client.invalidateQueries({ queryKey: ['lms-activity', id] }); void client.invalidateQueries({ queryKey: ['lms-attempts', id] }); void client.invalidateQueries({ queryKey: ['my-courses'] }) } })
}
