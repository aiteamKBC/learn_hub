import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'
import { useMe } from '@/features/identity/auth'
import { useWorkspace } from '@/features/identity/workspace'
import { useCurrency } from '@/lib/currency'

/**
 * Course cache (TanStack Query, in memory only; the one QueryClient in api/queryClient).
 *
 * Keys: every course list starts with 'courses' (public: the list endpoint ignores who
 * is signed in, so filters + sort + currency + page cursor are the whole key). A course
 * page starts with 'course' and adds the user and company, because it says what this
 * person owns or may buy. Mutations elsewhere invalidate the two prefixes
 * (courseKeys.all / courseKeys.details), never the whole cache.
 *
 * Freshness: shown at once for 60 s without asking the server again; after that it is
 * still shown and refreshed in the background. Unused results are dropped after 5 min.
 */
export const COURSE_CACHE = { staleTime: 60_000, gcTime: 5 * 60_000, meta: { ownRefreshError: true } } as const

export const courseKeys = {
  all: ['courses'] as const,
  list: (filters: CourseFilters, currency?: string) => ['courses', 'list', filters, currency] as const,
  feed: (filters: CourseFilters, currency?: string) => ['courses', 'feed', filters, currency] as const,
  details: ['course'] as const,
  detail: (slug: string, currency: string | undefined, userId: string, orgId: string) => ['course', slug, currency, userId, orgId] as const,
}

export type SearchIn = 'courses' | 'instructors' | 'topics'
export type CourseFilters = { q?: string; search_in?: SearchIn; category?: string; programme?: string; level?: string; price?: 'free' | 'paid'; rating?: number; delivery?: 'recorded' | 'live' | 'both'; sort?: string; limit?: number; featured?: boolean }

export function useCategories() {
  return useQuery({ queryKey: ['categories'], queryFn: () => unwrap(api.GET('/api/v1/catalog/categories')), staleTime: 10 * 60_000 })
}

/** Real marketplace headline figures for the home page (no hard-coded numbers). */
export function useCatalogStats() {
  return useQuery({ queryKey: ['catalog-stats'], queryFn: () => unwrap(api.GET('/api/v1/catalog/stats')), staleTime: 10 * 60_000 })
}

export function useCourses(filters: CourseFilters = {}, enabled = true, keepPrevious = true) {
  const { code } = useCurrency()
  return useQuery({
    queryKey: courseKeys.list(filters, code),
    enabled,
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/catalog/courses', { signal, params: { query: { ...filters, currency: code } } })),
    placeholderData: keepPrevious ? keepPreviousData : undefined,
    ...COURSE_CACHE,
  })
}

/** Catalogue pages, loaded 24 at a time with the server's cursor. */
export function useCourseFeed(filters: CourseFilters) {
  const { code } = useCurrency()
  return useInfiniteQuery({
    queryKey: courseKeys.feed(filters, code),
    queryFn: ({ pageParam, signal }) => unwrap(api.GET('/api/v1/catalog/courses', { signal, params: { query: { ...filters, currency: code, cursor: pageParam, limit: 24 } } })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    placeholderData: keepPreviousData, // public data: safe to keep while new filters load
    ...COURSE_CACHE,
  })
}

/** One course page. Waits until we know who is signed in (the answer depends on it), so a
 * visit never asks twice (once as a guest, then as the user). Never shows another
 * course or another person's answer while loading. */
export function useCourse(slug: string) {
  const { code } = useCurrency()
  const me = useMe()
  const { org } = useWorkspace()
  const userId = me.data?.id ?? ''
  return useQuery({
    queryKey: courseKeys.detail(slug, code, userId, org?.org_id ?? ''),
    queryFn: ({ signal }) => unwrap(api.GET('/api/v1/catalog/courses/{slug}', { signal, params: { path: { slug }, query: { currency: code } } })),
    enabled: !!slug && (me.data !== undefined || me.isError), // session known (signed in, a guest, or unknown)
    ...COURSE_CACHE,
  })
}

/** Other published courses in the same catalog category or with shared course topics. */
export function useRelatedCourses(slug: string) {
  const { code } = useCurrency()
  return useQuery({
    queryKey: ['courses', 'related', slug, code],
    queryFn: () => unwrap(api.GET('/api/v1/catalog/courses/{slug}/related', { params: { path: { slug }, query: { currency: code } } })),
    enabled: !!slug,
    staleTime: 10 * 60_000,
  })
}

export function usePreview(slug: string, key: string | null) {
  return useQuery({
    queryKey: ['preview', slug, key],
    queryFn: () => unwrap(api.GET('/api/v1/catalog/courses/{slug}/preview/{lecture_key}', { params: { path: { slug, lecture_key: key! } } })),
    enabled: !!key,
    staleTime: 60 * 60_000, // signed links last 2 hours
  })
}

export function useReviews(courseId: string) {
  return useInfiniteQuery({
    queryKey: ['reviews', courseId],
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/engagement/courses/{course_id}/reviews', { params: { path: { course_id: courseId }, query: { cursor: pageParam, limit: 6 } } })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
}

export function usePlans() {
  const { code } = useCurrency()
  return useQuery({ queryKey: ['plans', code], queryFn: () => unwrap(api.GET('/api/v1/commerce/plans', { params: { query: { currency: code } } })), staleTime: 10 * 60_000 })
}

export type CourseCardData = NonNullable<ReturnType<typeof useCourses>['data']>['items'][number]

/** The KBC faculty: one list for the /instructors page and the home page section. */
export function useFaculty() {
  return useQuery({ queryKey: ['faculty'], queryFn: () => unwrap(api.GET('/api/v1/catalog/instructors')), staleTime: 10 * 60_000 })
}

export type FacultyMember = NonNullable<ReturnType<typeof useFaculty>['data']>[number]

/** The KBC skills coaches for the /co-instructors page. */
export function useCoaches() {
  return useQuery({ queryKey: ['coaches'], queryFn: () => unwrap(api.GET('/api/v1/catalog/coaches')), staleTime: 10 * 60_000 })
}

export type Coach = NonNullable<ReturnType<typeof useCoaches>['data']>[number]
