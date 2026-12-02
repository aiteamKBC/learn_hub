import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'

export function useLmsAchievement(access: string, enabled: boolean) {
  return useQuery({ queryKey: ['lms-achievement', access], enabled: !!access && enabled, refetchOnWindowFocus: true, queryFn: () => unwrap(api.GET('/api/v1/learning/lms/{access_id}/achievement', { params: { path: { access_id: access } } })) })
}

export function useLmsClaimCertificate(access: string) {
  const client = useQueryClient()
  return useMutation({ mutationFn: () => unwrap(api.POST('/api/v1/learning/lms/{access_id}/certificate', { params: { path: { access_id: access } } })), onSuccess: () => { void client.invalidateQueries({ queryKey: ['lms-achievement', access] }); void client.invalidateQueries({ queryKey: ['my-courses'] }); void client.invalidateQueries({ queryKey: ['certificates'] }) } })
}
