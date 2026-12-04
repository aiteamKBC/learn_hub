import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type Teacher = components['schemas']['ConsoleTeacherOut']
export type TeacherWrite = components['schemas']['ConsoleTeacherWrite']
export type Placement = '' | 'home' | 'directory' | 'needs_details'
export function useTeacherProfiles(q: string, placement: Placement) {
  return useInfiniteQuery({ queryKey: ['teacher-profiles', q, placement], initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/instructor-profiles', { params: { query: { q, placement, cursor: pageParam } } })),
    getNextPageParam: last => last.next_cursor ?? undefined })
}
export function useTeacherProfile(id: string) {
  return useQuery({ queryKey: ['teacher-profile', id], enabled: !!id, queryFn: () => unwrap(api.GET('/api/v1/console/instructor-profiles/{user_id}', { params: { path: { user_id: id } } })) })
}
export function useSaveTeacher() {
  const client = useQueryClient()
  return useMutation({ mutationFn: ({ id, body }: { id: string; body: TeacherWrite }) => id
    ? unwrap(api.PATCH('/api/v1/console/instructor-profiles/{user_id}', { params: { path: { user_id: id } }, body }))
    : unwrap(api.POST('/api/v1/console/instructor-profiles', { body })), onSuccess: () => void client.invalidateQueries() })
}
export function useAssignTeacher() {
  const client = useQueryClient()
  return useMutation({ mutationFn: ({ id, course_id, is_visible }: { id: string; course_id: string; is_visible: boolean }) => unwrap(api.POST('/api/v1/console/instructor-profiles/{user_id}/courses', { params: { path: { user_id: id } }, body: { course_id, is_visible } })), onSuccess: () => void client.invalidateQueries() })
}
export function useTeacherPhoto() {
  return useMutation({ mutationFn: (file: File) => {
    const form = new FormData(); form.append('file', file)
    return unwrap(api.POST('/api/v1/console/instructor-profiles/photo', { body: form as unknown as { file: string }, bodySerializer: body => body as unknown as FormData }))
  } })
}
