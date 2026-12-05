/** Coach add-on (C1): learner, coach, cart, company and console hooks.
 *
 * Keys all start with 'coaching'. Learner and coach keys carry the user id; company keys
 * carry the org id, so switching account or company never shows someone else's data. */
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'
import { useMe } from '@/features/identity/auth'
import { currentOrgId } from '@/lib/workspace'

type S = components['schemas']
export type CoachingPlan = S['CoachingPlanSummaryOut']
export type CoachingPlanDetail = S['CoachingPlanDetailOut']
export type CoachingBooking = S['CoachingBookingOut']
export type CoachingSlot = S['CoachingSlotOut']
export type CoachingMessage = S['CoachingMessageOut']
export type CoachLearner = S['CoachingLearnerOut']
export type CoachingPool = S['CoachingPoolOut']
export type CoachingQueueItem = S['CoachingQueueItemOut']
export type CoachChoice = S['CoachingCoachChoiceOut']

export const PLAN_STATUS: Record<string, { label: string; tone: 'warning' | 'success' | 'neutral' }> = {
  awaiting_coach: { label: 'Waiting for a coach', tone: 'warning' },
  active: { label: 'Active', tone: 'success' },
  ended: { label: 'Ended', tone: 'neutral' },
}

const learnerKey = (userId: string | undefined, ...parts: unknown[]) => ['coaching', 'me', userId ?? '', ...parts]
const companyKey = (...parts: unknown[]) => ['coaching', 'company', currentOrgId(), ...parts]

// ---------------------------------------------------------------- learner

export function useMyCoaching() {
  const { data: me } = useMe()
  return useQuery({ queryKey: learnerKey(me?.id, 'plans'), queryFn: () => unwrap(api.GET('/api/v1/learning/coaching')), enabled: !!me })
}

export function useCoachingOffer(courseId: string | undefined, enabled = true) {
  const { data: me } = useMe()
  return useQuery({
    queryKey: learnerKey(me?.id, 'offer', courseId),
    queryFn: () => unwrap(api.GET('/api/v1/learning/coaching/offer/{course_id}', { params: { path: { course_id: courseId! } } })),
    enabled: !!me && !!courseId && enabled,
    staleTime: 60_000,
  })
}

export function useCoachingCheckout() {
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.POST('/api/v1/learning/coaching/offer/{course_id}/checkout', { params: { path: { course_id: courseId } } })),
  })
}

export function useCoachingPlan(planId: string | undefined) {
  const { data: me } = useMe()
  return useQuery({
    queryKey: learnerKey(me?.id, 'plan', planId),
    queryFn: () => unwrap(api.GET('/api/v1/learning/coaching/{plan_id}', { params: { path: { plan_id: planId! } } })),
    enabled: !!me && !!planId,
  })
}

/** Booking or cancelling changes the plan (sessions left, slots) and the plan list. */
function usePlanRefresh() {
  const qc = useQueryClient()
  const { data: me } = useMe()
  return (planId: string) =>
    Promise.all([qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'plan', planId) }), qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'plans') })])
}

export function useBookSlot(planId: string) {
  const qc = useQueryClient()
  const { data: me } = useMe()
  return useMutation({
    mutationFn: (slotId: string) => unwrap(api.POST('/api/v1/learning/coaching/{plan_id}/bookings', { params: { path: { plan_id: planId } }, body: { slot_id: slotId } })),
    onSuccess: (detail) => {
      qc.setQueryData(learnerKey(me?.id, 'plan', planId), detail)
      return qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'plans') })
    },
  })
}

export function useCancelBooking(planId: string) {
  const refresh = usePlanRefresh()
  return useMutation({
    mutationFn: (bookingId: string) => unwrap(api.POST('/api/v1/learning/coaching/bookings/{booking_id}/cancel', { params: { path: { booking_id: bookingId } } })),
    onSuccess: () => refresh(planId),
  })
}

export function usePlanMessages(planId: string | undefined) {
  const { data: me } = useMe()
  return useQuery({
    queryKey: learnerKey(me?.id, 'messages', planId),
    queryFn: () => unwrap(api.GET('/api/v1/learning/coaching/{plan_id}/messages', { params: { path: { plan_id: planId! } } })),
    enabled: !!me && !!planId,
    refetchInterval: 30_000,
  })
}

export function useSendPlanMessage(planId: string) {
  const qc = useQueryClient()
  const { data: me } = useMe()
  return useMutation({
    mutationFn: (body: string) => unwrap(api.POST('/api/v1/learning/coaching/{plan_id}/messages', { params: { path: { plan_id: planId } }, body: { body } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'messages', planId) }),
  })
}

// ---------------------------------------------------------------- coach

export function useCoachLearners(enabled = true) {
  const { data: me } = useMe()
  return useQuery({
    queryKey: learnerKey(me?.id, 'coach', 'learners'),
    queryFn: () => unwrap(api.GET('/api/v1/learning/coach/learners')),
    enabled: !!me && enabled,
    staleTime: 60_000,
  })
}

export function useCoachLearner(planId: string | undefined) {
  const { data: me } = useMe()
  return useQuery({
    queryKey: learnerKey(me?.id, 'coach', 'learner', planId),
    queryFn: () => unwrap(api.GET('/api/v1/learning/coach/learners/{plan_id}', { params: { path: { plan_id: planId! } } })),
    enabled: !!me && !!planId,
  })
}

export function useCoachMessages(planId: string | undefined) {
  const { data: me } = useMe()
  return useQuery({
    queryKey: learnerKey(me?.id, 'coach', 'messages', planId),
    queryFn: () => unwrap(api.GET('/api/v1/learning/coach/learners/{plan_id}/messages', { params: { path: { plan_id: planId! } } })),
    enabled: !!me && !!planId,
    refetchInterval: 30_000,
  })
}

export function useSendCoachMessage(planId: string) {
  const qc = useQueryClient()
  const { data: me } = useMe()
  return useMutation({
    mutationFn: (body: string) => unwrap(api.POST('/api/v1/learning/coach/learners/{plan_id}/messages', { params: { path: { plan_id: planId } }, body: { body } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'coach', 'messages', planId) }),
  })
}

export function useMarkSessionDone(planId: string) {
  const qc = useQueryClient()
  const { data: me } = useMe()
  return useMutation({
    mutationFn: (bookingId: string) => unwrap(api.POST('/api/v1/learning/coach/bookings/{booking_id}/done', { params: { path: { booking_id: bookingId } } })),
    onSuccess: () =>
      Promise.all([
        qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'coach', 'learner', planId) }),
        qc.invalidateQueries({ queryKey: learnerKey(me?.id, 'coach', 'learners') }),
      ]),
  })
}

export function useCoachSlots(enabled = true) {
  const { data: me } = useMe()
  return useQuery({ queryKey: learnerKey(me?.id, 'coach', 'slots'), queryFn: () => unwrap(api.GET('/api/v1/learning/coach/slots')), enabled: !!me && enabled })
}

// ---------------------------------------------------------------- cart

export function useToggleCartCoaching() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ courseId, selected }: { courseId: string; selected: boolean }) =>
      unwrap(api.PUT('/api/v1/commerce/cart/{course_id}/coaching', { params: { path: { course_id: courseId } }, body: { selected } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['cart'] }),
  })
}

// ---------------------------------------------------------------- company

export function useCompanyCoaching() {
  return useQuery({ queryKey: companyKey('pools'), queryFn: () => unwrap(api.GET('/api/v1/corporate/coaching')) })
}

export function useGiveCoach() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ courseId, userId }: { courseId: string; userId: string }) =>
      unwrap(api.POST('/api/v1/corporate/coaching/{course_id}/give', { params: { path: { course_id: courseId } }, body: { user_id: userId } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: companyKey('pools') }),
  })
}

export function useBuyCoachingPlaces() {
  return useMutation({
    mutationFn: ({ courseId, quantity }: { courseId: string; quantity: number }) =>
      unwrap(api.POST('/api/v1/corporate/coaching/{course_id}/checkout', { params: { path: { course_id: courseId } }, body: { quantity } })),
  })
}

// ---------------------------------------------------------------- console

export function useConsoleCoachingOffer(courseId: string | undefined) {
  return useQuery({
    queryKey: ['coaching', 'console', 'offer', courseId],
    queryFn: () => unwrap(api.GET('/api/v1/console/coaching/offers/{course_id}', { params: { path: { course_id: courseId! } } })),
    enabled: !!courseId,
  })
}

export function useSaveCoachingOffer(courseId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: S['CoachingOfferAdminIn']) => unwrap(api.PUT('/api/v1/console/coaching/offers/{course_id}', { params: { path: { course_id: courseId } }, body })),
    onSuccess: (data) => qc.setQueryData(['coaching', 'console', 'offer', courseId], data),
  })
}

/** The coaching queue; with `courseId`, only that course's learners (status 'all' for every plan). */
export function useCoachingQueue(status: string, courseId?: string) {
  return useInfiniteQuery({
    queryKey: ['coaching', 'console', 'plans', status, courseId ?? ''],
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/console/coaching/plans', { params: { query: { status, cursor: pageParam, ...(courseId ? { course_id: courseId } : {}) } } })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
}

export function useCoachChoices(q: string, enabled = true) {
  return useQuery({
    queryKey: ['coaching', 'console', 'coaches', q],
    queryFn: () => unwrap(api.GET('/api/v1/console/coaching/coaches', { params: { query: { q } } })),
    enabled,
    staleTime: 30_000,
  })
}

export function useAssignCoach() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ planId, coachId }: { planId: string; coachId: string }) =>
      unwrap(api.POST('/api/v1/console/coaching/plans/{plan_id}/assign', { params: { path: { plan_id: planId } }, body: { coach_id: coachId } })),
    // the plan moves between tabs and the coach's learner count changes
    onSuccess: () =>
      Promise.all([qc.invalidateQueries({ queryKey: ['coaching', 'console', 'plans'] }), qc.invalidateQueries({ queryKey: ['coaching', 'console', 'coaches'] })]),
  })
}

export function useAdminSlots(coachId: string | undefined) {
  return useQuery({
    queryKey: ['coaching', 'console', 'slots', coachId],
    queryFn: () => unwrap(api.GET('/api/v1/console/coaching/slots', { params: { query: { coach_id: coachId! } } })),
    enabled: !!coachId,
  })
}

export function useAddSlot() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: S['CoachingSlotIn']) => unwrap(api.POST('/api/v1/console/coaching/slots', { body })),
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: ['coaching', 'console', 'slots', v.coach_id] }),
  })
}

export function useCancelSlot(coachId: string | undefined) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (slotId: string) => unwrap(api.POST('/api/v1/console/coaching/slots/{slot_id}/cancel', { params: { path: { slot_id: slotId } } })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['coaching', 'console', 'slots', coachId] }),
  })
}
