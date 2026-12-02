import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type AttendanceRow = components['schemas']['LmsAttendanceRowOut']

export function useLmsAttendance(source: string, access: string, enabled: boolean) {
  return useQuery({ queryKey: ['console', 'lms-attendance', source, access], enabled, staleTime: 0,
    queryFn: () => unwrap(api.GET('/api/v1/console/lms-sources/{source_id}/grants/{access_id}/attendance', { params: { path: { source_id: source, access_id: access } } })) })
}

export function useLmsVerifyAttendance(source: string, access: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: ({ occurrence, body }: { occurrence: string; body: components['schemas']['LmsAttendanceIn'] }) => unwrap(api.POST('/api/v1/console/lms-sources/{source_id}/grants/{access_id}/attendance/{occurrence_id}', { params: { path: { source_id: source, access_id: access, occurrence_id: occurrence } }, body })), onSuccess: () => {
    for (const key of [['console', 'lms-attendance', source, access], ['lms-delivery', access], ['lms-player', access], ['my-courses']]) void client.invalidateQueries({ queryKey: key })
  } })
}
