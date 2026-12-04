import { useMutation, useQuery } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'

// B2C live places (an individual, no company). Keys start with ['personal-live', …].

export function useLiveIntakes(slug: string) {
  return useQuery({
    queryKey: ['personal-live', 'intakes', slug],
    queryFn: () => unwrap(api.GET('/api/v1/corporate/live/courses/{slug}/intakes', { params: { path: { slug } } })),
  })
}
export type LiveOffer = NonNullable<ReturnType<typeof useLiveIntakes>['data']>
export type LiveIntake = LiveOffer['intakes'][number]

/** Starts Stripe checkout; the place is confirmed by the payment webhook. */
export function useBookLiveIntake() {
  return useMutation({
    mutationFn: ({ cohortId, withCoaching = false }: { cohortId: string; withCoaching?: boolean }) =>
      unwrap(api.POST('/api/v1/corporate/live/intakes/{cohort_id}/book', { params: { path: { cohort_id: cohortId }, query: { with_coaching: withCoaching } } })),
    onSuccess: (r) => window.location.assign(r.checkout_url),
  })
}

export function useMyLivePlaces() {
  return useQuery({ queryKey: ['personal-live', 'mine'], queryFn: () => unwrap(api.GET('/api/v1/corporate/my/personal-live')) })
}
export type MyLivePlace = NonNullable<ReturnType<typeof useMyLivePlaces>['data']>[number]

export function usePayLiveInstalment() {
  return useMutation({
    mutationFn: (id: string) => unwrap(api.POST('/api/v1/corporate/my/personal-live/instalments/{instalment_id}/pay', { params: { path: { instalment_id: id } } })),
    onSuccess: (r) => window.location.assign(r.checkout_url),
  })
}
