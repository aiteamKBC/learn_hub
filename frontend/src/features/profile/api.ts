import { useQuery } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'

export type MyProfile = components['schemas']['MyProfileOut']
export type ProfileCourse = components['schemas']['ProfileCourseOut']

/** The learner's own profile: courses with delivery (live / recorded) and how each was paid. */
export function useMyProfile() {
  return useQuery({ queryKey: ['my-profile'], queryFn: () => unwrap(api.GET('/api/v1/learning/my/profile')) })
}
