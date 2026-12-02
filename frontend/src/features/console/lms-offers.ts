import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type LmsTokenOffer = components['schemas']['ConsoleLmsTokenOfferOut']
export type LmsTokenOfferInput = components['schemas']['ConsoleLmsTokenOfferIn']

export function useLmsSelection(source: string, enabled: boolean) {
  return useQuery({ queryKey: ['lms-selection', source], enabled, queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/selection', { params: { path: { source_id: source } } })) })
}

export function useLmsTokenOffers(source: string, enabled: boolean) {
  return useInfiniteQuery({ queryKey: ['lms-token-offers', source], enabled, initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/token-offers', { params: { path: { source_id: source }, query: { cursor: pageParam } } })), getNextPageParam: page => page.next_cursor ?? undefined })
}

export function useSaveLmsTokenOffer(source: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: ({ id, body }: { id?: string; body: LmsTokenOfferInput }) => id
    ? unwrap(api.PUT('/api/v1/console/lms-sources/{source_id}/token-offers/{offer_id}', { params: { path: { source_id: source, offer_id: id } }, body }))
    : unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/token-offers', { params: { path: { source_id: source } }, body })),
    onSuccess: () => { void client.invalidateQueries({ queryKey: ['lms-token-offers', source] }); void client.invalidateQueries({ queryKey: ['lms-public-offers'] }) } })
}
