import { keepPreviousData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type RecordingReview = 'all' | 'pending' | 'reviewed'
export type RecordingSource = components['schemas']['ConsoleRecordingSourceOut']

export function useRecordingSources(q: string, review: RecordingReview) {
  return useInfiniteQuery({
    queryKey: ['console', 'recording-sources', q, review],
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/recording-sources', { params: { query: { q, review, after: pageParam, limit: 24 } } })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: last => last.next_cursor ?? undefined,
    placeholderData: keepPreviousData,
  })
}

export function useRecordingSource(id: string) {
  return useQuery({ queryKey: ['console', 'recording-source', id], enabled: !!id, queryFn: () => unwrap(api.GET('/api/v1/console/recording-sources/{source_id}', { params: { path: { source_id: id } } })) })
}

export function useReviewRecordingSource(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: components['schemas']['ConsoleRecordingReviewIn']) => unwrap(api.PATCH('/api/v1/console/recording-sources/{source_id}', { params: { path: { source_id: id } }, body })),
    onSuccess: () => {
      for (const key of [['console', 'recording-sources'], ['console', 'recording-source', id], ['console', 'courses'], ['courses'], ['course'], ['catalog-stats']]) void client.invalidateQueries({ queryKey: key })
    },
  })
}
