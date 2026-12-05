import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import { useMe } from '@/features/identity/auth'
import { useWalletRefresh } from '@/features/b2c/api'

export function useLmsOffers(course: string) {
  const { data: me } = useMe()
  return useInfiniteQuery({ queryKey: ['lms-public-offers', course, me?.id ?? 'anonymous'], initialPageParam: undefined as string | undefined,
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/learning/lms-offers/{course_id}', { params: { path: { course_id: course }, query: { cursor: pageParam } } })),
    getNextPageParam: page => page.next_cursor ?? undefined })
}

export function useLmsTokenPurchase(course: string) {
  const client = useQueryClient()
  const refreshWallet = useWalletRefresh()
  return useMutation({ mutationFn: (choice: { kind: 'offer' | 'full'; id: string; version: number; price: number; termsVersion?: string }) => choice.kind === 'full'
    ? unwrap(api.POST('/api/v1/learning/lms-offers/{course_id}/unlock-course', { params: { path: { course_id: course } }, body: { expected_price: choice.price, expected_version: choice.termsVersion } }))
    : unwrap(api.POST('/api/v1/learning/lms-offers/{offer_id}/unlock', { params: { path: { offer_id: choice.id } }, body: { expected_version: choice.version } })),
    onSuccess: data => { void refreshWallet(); for (const key of [['lms-public-offers', course], ['lms-library'], ['lms-player', data.access_id], ['lms-achievement', data.access_id], ['my-courses']]) void client.invalidateQueries({ queryKey: key }) },
    onError: () => { void client.invalidateQueries({ queryKey: ['lms-public-offers', course] }); void refreshWallet() } })
}
