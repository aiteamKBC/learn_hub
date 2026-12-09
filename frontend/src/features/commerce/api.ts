/** Cart, wishlist, checkout, orders and subscriptions. Every price shown comes from the
 * server (the same pricing code that charges the card). */
import { keepPreviousData, useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, unwrap } from '@/api/client'
import type { components } from '@/api/schema'
import { useMe } from '@/features/identity/auth'
import { useWorkspace } from '@/features/identity/workspace'
import { useCurrency } from '@/lib/currency'
import { emit } from '@/lib/motion'

const PERSONAL = { 'X-Org-Id': '' } // personal purchases, whichever space is selected
type WishlistOut = components['schemas']['WishlistOut']

export function useCurrencies() {
  return useQuery({ queryKey: ['currencies'], queryFn: () => unwrap(api.GET('/api/v1/commerce/currencies')), staleTime: 30 * 60_000 })
}

/** Every country we can show a local-price estimate in. Static-ish, cached for the session. */
export function useCountries() {
  return useQuery({ queryKey: ['countries'], queryFn: () => unwrap(api.GET('/api/v1/commerce/countries')), staleTime: 24 * 60 * 60_000 })
}

/** The indicative amount in the chosen country's currency — for display only; payment is still
 * taken in GBP or USD. `sourceCurrency` is the currency the amount is in (GBP or USD). */
export function useLocalEstimate(amountMinor: number | null | undefined, country: string | null | undefined, sourceCurrency: string | null | undefined = 'GBP') {
  const ready = typeof amountMinor === 'number' && amountMinor >= 0 && !!country && !!sourceCurrency
  return useQuery({
    queryKey: ['estimate', amountMinor, country, sourceCurrency],
    queryFn: () => unwrap(api.GET('/api/v1/commerce/estimate', { params: { query: { amount_minor: amountMinor!, country: country!, source_currency: sourceCurrency ?? 'GBP' } } })),
    enabled: ready,
    staleTime: 30 * 60_000, // rates are a daily feed; half an hour is plenty
  })
}

export function useCourseInstalmentOffer(courseId: string, enabled = true) {
  return useQuery({
    queryKey: ['course-instalment-offer', courseId],
    queryFn: () => unwrap(api.GET('/api/v1/commerce/instalments/offer/{course_id}', { params: { path: { course_id: courseId } }, headers: PERSONAL })),
    enabled: !!courseId && enabled,
  })
}

export function useStartCourseInstalments() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.POST('/api/v1/commerce/instalments/courses/{course_id}/start', { params: { path: { course_id: courseId } }, headers: PERSONAL })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['course-instalments'] }),
  })
}

export function useMyCourseInstalments() {
  return useQuery({
    queryKey: ['course-instalments'],
    queryFn: () => unwrap(api.GET('/api/v1/commerce/instalments/mine', { headers: PERSONAL })),
    refetchInterval: false,
  })
}

export function useCancelCourseInstalments() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => unwrap(api.POST('/api/v1/commerce/instalments/{purchase_id}/cancel', { params: { path: { purchase_id: id } }, headers: PERSONAL })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['course-instalments'] }),
  })
}

export function useCourseInstalmentPayoff() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => unwrap(api.POST('/api/v1/commerce/instalments/{purchase_id}/payoff', { params: { path: { purchase_id: id } }, headers: PERSONAL })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['course-instalments'] }),
  })
}

export function usePayCourseInstalment() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ purchaseId, instalmentId }: { purchaseId: string; instalmentId: string }) => unwrap(api.POST('/api/v1/commerce/instalments/{purchase_id}/instalments/{instalment_id}/pay', { params: { path: { purchase_id: purchaseId, instalment_id: instalmentId } }, headers: PERSONAL })),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['course-instalments'] }),
  })
}

export function useCartCount() {
  const { data: me } = useMe()
  return useQuery({ queryKey: ['cart-count'], queryFn: () => unwrap(api.GET('/api/v1/commerce/cart/count')), enabled: !!me, staleTime: 60_000 })
}

export function useCart(coupon?: string) {
  const { code } = useCurrency()
  // keep showing the current cart while a new coupon or currency is priced (no flash)
  return useQuery({ queryKey: ['cart', code, coupon ?? ''], queryFn: () => unwrap(api.GET('/api/v1/commerce/cart', { params: { query: { currency: code, coupon } } })), placeholderData: keepPreviousData })
}

function useCommerceRefresh() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries({ predicate: (q) => ['cart', 'cart-count', 'wishlist', 'course', 'my-courses'].includes(String(q.queryKey[0])) })
}

export function useAddToCart() {
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (value: string | { courseId: string; includeCoaching: boolean }) => unwrap(api.POST('/api/v1/commerce/cart', { body: typeof value === 'string' ? { course_id: value } : { course_id: value.courseId, include_coaching: value.includeCoaching } })),
    onSuccess: async () => {
      emit('cart:added')
      await refresh()
    },
  })
}

export function useRemoveFromCart() {
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.DELETE('/api/v1/commerce/cart/{course_id}', { params: { path: { course_id: courseId } } })),
    onSuccess: () => refresh(),
  })
}

export function useWishlist() {
  const { code } = useCurrency()
  const { data: me } = useMe()
  const { org } = useWorkspace()
  return useQuery({ queryKey: ['wishlist', me?.id, org?.org_id ?? '', code], queryFn: () => unwrap(api.GET('/api/v1/commerce/wishlist', { params: { query: { currency: code } } })), enabled: !!me })
}

export function useToggleWishlist() {
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.POST('/api/v1/commerce/wishlist/{course_id}/toggle', { params: { path: { course_id: courseId } } })),
    onSuccess: () => { void refresh() },
  })
}

export function useSaveWishlist() {
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.PUT('/api/v1/commerce/wishlist/{course_id}', { params: { path: { course_id: courseId } } })),
    onSuccess: () => { void refresh() },
  })
}

export function useRemoveWishlist() {
  const qc = useQueryClient()
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.DELETE('/api/v1/commerce/wishlist/{course_id}', { params: { path: { course_id: courseId } } })),
    onMutate: async (courseId) => {
      await qc.cancelQueries({ queryKey: ['wishlist'] })
      const previous = qc.getQueriesData<WishlistOut>({ queryKey: ['wishlist'] })
      qc.setQueriesData<WishlistOut>({ queryKey: ['wishlist'] }, (current) => current ? { ...current, items: current.items.filter((course) => course.id !== courseId) } : current)
      return { previous }
    },
    onError: (_error, _courseId, context) => {
      context?.previous.forEach(([key, data]) => qc.setQueryData(key, data))
    },
    onSettled: () => { void refresh() },
  })
}

/** The real /commerce/checkout response shape (commerce.schemas.CheckoutOut).
 *
 * WORKAROUND — B2B shared-contract bug: apps/corporate/api.py reuses the class names
 * `CheckoutIn` and `CheckoutOut`, which already belong to apps/commerce/schemas.py. In the
 * generated OpenAPI/TypeScript types the duplicate names collide and the corporate shape
 * ({quantity} / {purchase_id, checkout_url}) silently overwrites the commerce one. The
 * runtime response is unchanged — only the generated types are wrong — so we assert the true
 * commerce shape here, in one place, until B2B renames its classes. Logged in docs/NEEDS-USER.md. */
type CheckoutResult = { order_id: string; status: string; checkout_url: string | null; total_minor: number; currency: string }

export function useCheckout() {
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (v: { courseIds: string[]; currency: string; coupon?: string; coaching?: Record<string, boolean> }) =>
      unwrap(api.POST('/api/v1/commerce/checkout', { body: { course_ids: v.courseIds, currency: v.currency, coupon: v.coupon || null, coaching: v.coaching ?? {} } as never })) as unknown as Promise<CheckoutResult>,
    onSuccess: () => refresh(),
  })
}

/** The embedded-checkout response (commerce.schemas.CheckoutIntentOut). Asserted here for the
 * same reason as CheckoutResult above: the shared CheckoutIn body collides in the generated
 * types with apps/corporate, so we send the body untyped and assert the true shape. */
type CheckoutIntentResult = { order_id: string; status: string; client_secret: string | null; publishable_key: string; total_minor: number; currency: string }

export function useCheckoutIntent() {
  const refresh = useCommerceRefresh()
  return useMutation({
    mutationFn: (v: { courseIds: string[]; currency: string; coupon?: string; coaching?: Record<string, boolean> }) =>
      unwrap(api.POST('/api/v1/commerce/checkout/intent', { body: { course_ids: v.courseIds, currency: v.currency, coupon: v.coupon || null, coaching: v.coaching ?? {} } as never })) as unknown as Promise<CheckoutIntentResult>,
    onSuccess: () => refresh(),
  })
}

/** The order on the thank-you page, re-checked until Stripe's webhook marks it paid. */
export function useOrder(id: string | null) {
  return useQuery({
    queryKey: ['order', id],
    queryFn: () => unwrap(api.GET('/api/v1/commerce/orders/{order_id}', { params: { path: { order_id: id! } } })),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data?.status === 'pending' && q.state.dataUpdateCount < 40 ? 1500 : false),
  })
}

export function useOrders() {
  return useInfiniteQuery({
    queryKey: ['orders'],
    queryFn: ({ pageParam }) => unwrap(api.GET('/api/v1/commerce/orders', { params: { query: { cursor: pageParam, limit: 10 } } })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
}

export function useRefund() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: { itemId: string; reason: string }) => unwrap(api.POST('/api/v1/commerce/orders/items/{item_id}/refund', { params: { path: { item_id: v.itemId } }, body: { reason: v.reason } })),
    onSuccess: () => qc.invalidateQueries({ predicate: (q) => ['orders', 'my-courses', 'course'].includes(String(q.queryKey[0])) }),
  })
}

export function useMySubscriptions(enabled = true, poll = false) {
  return useQuery({
    queryKey: ['subscriptions', 'personal'],
    queryFn: () => unwrap(api.GET('/api/v1/commerce/subscriptions', { headers: PERSONAL })),
    enabled,
    // the thank-you page checks until Stripe's webhook has started the subscription
    refetchInterval: (q) => (poll && !q.state.data?.some((s) => ['active', 'trialing'].includes(s.status)) && q.state.dataUpdateCount < 40 ? 1500 : false),
  })
}

export function useSubscribe() {
  return useMutation({
    mutationFn: (v: { planId: string; currency: string; seats?: number; orgId?: string }) =>
      unwrap(api.POST('/api/v1/commerce/subscriptions', { body: { plan_id: v.planId, currency: v.currency, seats: v.seats ?? 1, promo_code: '' }, headers: { 'X-Org-Id': v.orgId ?? '' } })),
  })
}

export function useBillingPortal() {
  return useMutation({ mutationFn: () => unwrap(api.POST('/api/v1/commerce/billing-portal', { headers: PERSONAL })) })
}

export function usePlanEnroll() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (courseId: string) => unwrap(api.POST('/api/v1/commerce/plan/enroll', { body: { course_id: courseId } })),
    onSuccess: () => qc.invalidateQueries({ predicate: (q) => ['course', 'my-courses'].includes(String(q.queryKey[0])) }),
  })
}
