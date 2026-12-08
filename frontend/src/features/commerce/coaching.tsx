import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ExternalLink } from 'lucide-react'
import { api, unwrap } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { ErrorState } from '@/components/ui/misc'
import { useCurrency } from '@/lib/currency'
import { money } from '@/lib/format'
import { useMe } from '@/features/identity/auth'
import { useNavigate } from '@/lib/router'
import { toast } from '@/lib/toast'

export function useCoachingOffer(courseId: string, enabled = true) {
  const { code } = useCurrency()
  return useQuery({ queryKey: ['coaching-offer', courseId, code], enabled: !!courseId && enabled, queryFn: ({ signal }) => unwrap(api.GET('/api/v1/commerce/coaching/courses/{course_id}/offer', { signal, params: { path: { course_id: courseId }, query: { currency: code } } })) })
}

export function LearnerCourseCoaching({ access }: { access: string }) {
  const { code } = useCurrency(), me = useMe(), client = useQueryClient(), navigate = useNavigate()
  const query = useQuery({ queryKey: ['course-coaching', me.data?.id, access, code], queryFn: ({ signal }) => unwrap(api.GET('/api/v1/commerce/coaching/access/{access_id}', { signal, params: { path: { access_id: access }, query: { currency: code } }, headers: { 'X-Org-Id': '' } })) })
  const upgrade = useMutation({ mutationFn: () => unwrap(api.POST('/api/v1/commerce/coaching/access/{access_id}/checkout', { params: { path: { access_id: access } }, body: { currency: code ?? 'GBP' }, headers: { 'X-Org-Id': '' } })) })
  const add = () => upgrade.mutate(undefined, { onSuccess: result => { if (result.checkout_url) window.location.assign(result.checkout_url); else if (result.status === 'paid') { void client.invalidateQueries({ queryKey: ['course-coaching'] }); toast.success('Coaching is now included') } else navigate(`/checkout/success?order=${result.order_id}`) }, onError: error => toast.error(error.message) })
  if (query.error) return <Card className="p-5"><ErrorState message={query.error.message} onRetry={() => void query.refetch()} /></Card>
  const state = query.data
  if (!state || !state.included && !state.can_add) return null
  return <Card className="grid gap-4 p-5 sm:p-6"><h2 className="text-lg font-semibold">Coach support</h2>{state.included ? <><p className="text-muted">Coaching is included in your purchase. Choose an appointment on your Coach's booking page.</p><div className="flex flex-wrap gap-3">{state.coaches.map(coach => <Button key={coach.user_id} asChild variant="secondary" className="h-auto min-h-12 max-w-full whitespace-normal py-3 text-left"><a href={coach.booking_url} target="_blank" rel="noopener noreferrer"><ExternalLink />Book with {coach.name}</a></Button>)}</div></> : <><p className="text-muted">Add a Coach for support when you need help. Your course progress and access dates stay as they are.</p><Button className="justify-self-start" loading={upgrade.isPending} onClick={add}>{state.extra_minor ? `Add coaching · ${money(state.extra_minor, state.currency, state.exponent)}` : 'Add coaching at no extra charge'}</Button></>}</Card>
}
