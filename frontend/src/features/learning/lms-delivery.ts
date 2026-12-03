import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type LmsSession = components['schemas']['LmsSessionOut']
export type LmsRecording = components['schemas']['LmsRecordingStateOut']

export function useLmsDelivery(access: string, enabled = true) {
  return useQuery({ queryKey: ['lms-delivery', access], enabled, staleTime: 30_000, refetchInterval: enabled ? 60_000 : false,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/delivery', { signal, params: { path: { access_id: access } } })) })
}

export function useLmsRecording(access: string, occurrence: string, recording: string) {
  return useQuery({ queryKey: ['lms-recording', access, occurrence, recording], staleTime: 240_000, refetchInterval: 240_000, retry: false,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/learning/lms/{access_id}/delivery/{occurrence_id}/recordings/{artifact_id}', { signal, params: { path: { access_id: access, occurrence_id: occurrence, artifact_id: recording } } })) })
}

export function useLmsRecordingProgress(access: string, occurrence: string, recording: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: (body: components['schemas']['LmsRecordingWatchIn']) => unwrap(api.POST('/api/v1/learning/lms/{access_id}/delivery/{occurrence_id}/recordings/{artifact_id}/progress', { params: { path: { access_id: access, occurrence_id: occurrence, artifact_id: recording } }, body })),
    onSuccess: data => { if (data.completed) for (const key of [['lms-delivery', access], ['lms-player', access], ['my-courses']]) void client.invalidateQueries({ queryKey: key }) } })
}
