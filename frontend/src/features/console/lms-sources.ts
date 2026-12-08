import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type LmsSourceRow = components['schemas']['ConsoleLmsRowOut']
export type LmsSourceDetail = components['schemas']['ConsoleLmsDetailOut']

export function useLmsSources(filters: { q?: string; state?: string; delivery?: string } = {}) {
  return useInfiniteQuery({ queryKey: ['console', 'lms-sources', filters],
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/lms-sources', { params: { query: { ...filters, cursor: pageParam } } })),
    getNextPageParam: page => page.next_cursor ?? undefined,
    refetchInterval: query => query.state.data?.pages[0]?.synchronising ? 2000 : false })
}

export function useLmsActivityPreview(id: string, component: string, enabled: boolean) {
  return useQuery({ queryKey: ['console', 'lms-preview-activity', id, component], enabled,
    queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/preview/{component_id}', { params: { path: { source_id: id, component_id: component } } })) })
}

export function useLmsSource(id: string) {
  return useQuery({ queryKey: ['console', 'lms-source', id], enabled: !!id,
    queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}', { params: { path: { source_id: id } } })) })
}

export function useLmsPreview(id: string, revision: string | null) {
  return useInfiniteQuery({ queryKey: ['console', 'lms-preview', id, revision], enabled: !!revision,
    initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/preview', { params: { path: { source_id: id }, query: { revision_id: revision || undefined, cursor: pageParam } } })),
    getNextPageParam: page => page.next_cursor ?? undefined })
}

function useChanged() {
  const client = useQueryClient()
  return () => {
    for (const key of [['console', 'lms-defaults'], ['console', 'lms-catalogue'], ['console', 'lms-review'], ['console', 'lms-facets'], ['console', 'lms-sources'], ['console', 'lms-source'], ['console', 'lms-preview'], ['console', 'courses'], ['console', 'programmes'], ['programmes'], ['categories'], ['lms-library'], ['courses'], ['course'], ['catalogue'], ['catalog-stats']]) void client.invalidateQueries({ queryKey: key })
  }
}

export function useLmsSync() {
  const done = useChanged()
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleLmsSyncIn']) => unwrap(api.POST('/api/v1/console/lms-sources/sync', { body })), onSuccess: done })
}

export function useLmsPatch(id: string) {
  const done = useChanged()
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleLmsPatchIn']) => unwrap(api.PATCH('/api/v1/console/lms-sources/{source_id}', { params: { path: { source_id: id } }, body })), onSuccess: done })
}

export function useLmsPublication(id: string) {
  const done = useChanged()
  return useMutation({ mutationFn: (body: Omit<components['schemas']['ConsoleLmsPublishIn'], 'preview'> & { preview?: boolean }) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/publication', { params: { path: { source_id: id } }, body: { preview: false, ...body } })), onSuccess: done })
}

export function useLmsArchive(id: string) {
  const done = useChanged()
  return useMutation({ mutationFn: (archived: boolean) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/archive', { params: { path: { source_id: id } }, body: { archived } })), onSuccess: done })
}

export function useLmsGrants(id: string) {
  return useInfiniteQuery({ queryKey: ['console', 'lms-grants', id], initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/grants', { params: { path: { source_id: id }, query: { cursor: pageParam } } })),
    getNextPageParam: page => page.next_cursor ?? undefined })
}

export function useLmsGrant(id: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleLmsGrantIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/grants', { params: { path: { source_id: id } }, body })),
    onSuccess: () => { void client.invalidateQueries({ queryKey: ['console', 'lms-grants', id] }); void client.invalidateQueries({ queryKey: ['lms-library'] }) } })
}

export function useLmsRevoke(id: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (access: string) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/grants/{access_id}/revoke', { params: { path: { source_id: id, access_id: access } } })),
    onSuccess: () => { void client.invalidateQueries({ queryKey: ['console', 'lms-grants', id] }); void client.invalidateQueries({ queryKey: ['lms-library'] }) } })
}

export function useLmsDeliveryPreview(source: string, access: string, enabled: boolean) {
  return useQuery({ queryKey: ['console', 'lms-delivery-preview', source, access], enabled, staleTime: 0,
    queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/grants/{access_id}/delivery-preview', { params: { path: { source_id: source, access_id: access } } })) })
}

export function useLmsDeliveryUpdate(source: string, access: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['ConsoleLmsDeliveryRefreshIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/grants/{access_id}/delivery', { params: { path: { source_id: source, access_id: access } }, body })),
    onSuccess: () => { for (const key of [['console', 'lms-grants', source], ['console', 'lms-delivery-preview', source, access], ['lms-delivery', access], ['lms-player', access]]) void client.invalidateQueries({ queryKey: key }) } })
}
