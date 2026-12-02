import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export function useLmsWorkQueue(status: string) {
  return useInfiniteQuery({ queryKey: ['console', 'lms-work', status], initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/lms-work', { params: { query: { status, cursor: pageParam } } })), getNextPageParam: data => data.next_cursor ?? undefined })
}

export function useLmsWorkReviewDetail(id: string) {
  return useQuery({ queryKey: ['console', 'lms-work-detail', id], enabled: !!id,
    queryFn: () => unwrap(api.GET('/api/v1/console/lms-work/{submission_id}', { params: { path: { submission_id: id } } })) })
}

export function useLmsWorkReview(id: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsWorkReviewIn']) => unwrap(api.POST('/api/v1/console/lms-work/{submission_id}/review', { params: { path: { submission_id: id } }, body })),
    onSuccess: () => { for (const key of [['console', 'lms-work'], ['console', 'lms-work-detail', id], ['lms-work'], ['lms-player'], ['my-courses']]) void client.invalidateQueries({ queryKey: key }) } })
}

export async function openStaffLmsWorkFile(file: string) {
  const opened = window.open('about:blank', '_blank')
  if (!opened) throw new Error('Allow the file window, then try opening it again.')
  opened.opener = null
  try { const result = await unwrap(api.GET('/api/v1/console/lms-work-files/{file_id}/download', { params: { path: { file_id: file } } })); opened.location.href = result.url }
  catch (error) { opened.close(); throw error }
}

export function useLmsCoaches(q: string) {
  return useQuery({ queryKey: ['console', 'lms-coaches', q], queryFn: () => unwrap(api.GET('/api/v1/console/lms-coaches', { params: { query: { q } } })) })
}

export function useLmsStaffCoachingSlots(source: string) {
  return useQuery({ queryKey: ['console', 'lms-coaching-slots', source], queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/coaching-slots', { params: { path: { source_id: source } } })) })
}

export function useLmsCreateCoachingSlot(source: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsCoachingSlotIn']) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/coaching-slots', { params: { path: { source_id: source } }, body })),
    onSuccess: () => { for (const key of [['console', 'lms-coaching-slots', source], ['lms-coaching-slots']]) void client.invalidateQueries({ queryKey: key }) } })
}

export function useLmsCancelCoachingSlot(source: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (slot: string) => unwrap(api.DELETE('/api/v1/console/lms-sources/{source_id}/coaching-slots/{slot_id}', { params: { path: { source_id: source, slot_id: slot } } })),
    onSuccess: () => { for (const key of [['console', 'lms-coaching-slots', source], ['lms-coaching-slots']]) void client.invalidateQueries({ queryKey: key }) } })
}
