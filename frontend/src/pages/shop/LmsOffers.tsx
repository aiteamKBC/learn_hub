import { Coins, LockKeyhole, ShoppingCart } from 'lucide-react'
import { useState } from 'react'
import type { useCourse } from '@/features/catalog/api'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { ErrorState } from '@/components/ui/misc'
import { Price } from '@/features/catalog/CourseCard'
import { useAddToCart, useCheckout } from '@/features/commerce/api'
import { useWalletBalance } from '@/features/b2c/api'
import { useMe } from '@/features/identity/auth'
import { useLmsOffers, useLmsTokenPurchase } from '@/features/learning/lms-sales'
import { Link, useNavigate } from '@/lib/router'
import { toast } from '@/lib/toast'

type Course = NonNullable<ReturnType<typeof useCourse>['data']>
type Choice = { kind: 'offer' | 'full'; id: string; version: number; price: number; title: string; termsVersion?: string }

export function LmsOffers({ course }: { course: Course }) {
  const query = useLmsOffers(course.id)
  const { data: me } = useMe()
  const wallet = useWalletBalance()
  const purchase = useLmsTokenPurchase(course.id)
  const cart = useAddToCart()
  const checkout = useCheckout()
  const navigate = useNavigate()
  const [choice, setChoice] = useState<Choice | null>(null)
  const data = query.data?.pages[0]
  const terms = data?.token_quote
  const offers = query.data?.pages.flatMap(page => page.items) ?? []
  const stages = offers.filter(offer => offer.component_count > 1)
  const singles = offers.filter(offer => offer.component_count <= 1)
  const unlock = (offer: (typeof offers)[number]) => me ? setChoice({ kind: 'offer', id: offer.id, title: offer.title, price: offer.token_price, version: offer.version }) : signIn()
  const signIn = () => navigate(`/login?next=${encodeURIComponent(`/courses/${course.slug}`)}`)
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!data?.source_course_id || !offers.length && !data.full_course_token_price && !terms && !data.access_id) return null
  const buyFull = () => {
    if (!me) return signIn()
    if (course.price?.free) return checkout.mutate({ courseIds: [course.id], currency: course.price.currency }, { onSuccess: () => navigate(`/learn/${course.slug}`), onError: error => toast.error(error.message) })
    cart.mutate(course.id, { onSuccess: () => navigate('/cart'), onError: error => toast.error(error.message) })
  }
  return <Card id="course-token-offers" className="mt-4 min-w-0 space-y-4 p-4 sm:p-5"><div><h2 className="flex items-center gap-2 font-semibold"><Coins className="size-5 text-primary" />Course access options</h2><p className="mt-2 text-sm text-muted">Choose full course access, or unlock only the parts you need.</p></div>
    {data.full_access ? data.access_id ? <Button asChild variant="secondary" className="w-full"><Link to={`/learn/materials/${data.access_id}`}>Continue your learning</Link></Button> : <p className="text-sm text-success">This course is included in your existing access. Use Start learning above.</p> : <>
      {data.access_id && course.price ? <div className="rounded-xl border border-border p-3"><p className="text-sm font-medium">Full course</p><Price price={course.price} className="mt-1 text-lg" /><Button className="mt-3 w-full" variant="secondary" loading={cart.isPending || checkout.isPending} onClick={buyFull}><ShoppingCart />{course.price.free ? 'Enrol on the full course' : 'Buy full course'}</Button></div> : null}
      {terms && <div className="rounded-xl bg-surface-2 p-3" aria-label="Whole-course token price">
        {terms.offer_price != null && <p><s>{terms.regular.toLocaleString()} tokens</s> <strong>{terms.offer_price.toLocaleString()} tokens · {terms.discount_percent > 0 ? `${terms.discount_percent}% off` : `Save ${terms.regular - terms.offer_price} tokens`}</strong></p>}
        {terms.ends_at && <p className="text-sm">Ends {new Date(terms.ends_at).toLocaleString()}</p>}
        {terms.remaining != null && <p className="text-sm">{terms.remaining} offer {terms.remaining === 1 ? 'place' : 'places'} left</p>}
        {terms.upgrade_credit > 0 && <p className="text-sm">Upgrade saving on the activities you own · {terms.upgrade_credit.toLocaleString()} tokens</p>}
        <p className="font-medium">Full course · {terms.price.toLocaleString()} tokens</p>
      </div>}
      {data.full_course_token_price != null && (data.full_course_token_price > 0 || !!terms) ? <Button className="w-full" variant="secondary" onClick={() => me ? setChoice({ kind: 'full', id: course.id, title: 'Full course access', version: 0, termsVersion: terms?.version, price: data.full_course_token_price! }) : signIn()}><Coins />Full course · {data.full_course_token_price.toLocaleString('en-GB')} tokens</Button> : null}
      {stages.length ? <div className="grid gap-3">{stages.map(offer => <div key={offer.id} className="rounded-xl bg-surface-2 p-3"><h3 className="break-words text-sm font-semibold">{offer.title}</h3><p className="mt-1 text-xs text-muted">{offer.component_count} activities · {offer.token_price.toLocaleString('en-GB')} tokens</p>{offer.owned ? <p className="mt-2 text-sm text-success">Already included in your access</p> : <Button className="mt-3 w-full" size="sm" variant="secondary" onClick={() => unlock(offer)}><LockKeyhole />Unlock with {offer.token_price.toLocaleString('en-GB')} tokens</Button>}</div>)}</div> : null}
      {singles.length ? <details className="group rounded-xl border border-border">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 p-3 text-sm font-medium">Unlock single activities<span className="text-xs text-muted">{singles.length}{query.hasNextPage ? '+' : ''} · show</span></summary>
        {/* One row per activity, in a short scrolling list, so a course with hundreds of activities keeps the page short. */}
        <ul className="max-h-80 divide-y divide-border overflow-y-auto border-t border-border" data-lenis-prevent>{singles.map(offer => <li key={offer.id} className="flex items-center gap-3 px-3 py-2"><span className="min-w-0 flex-1 truncate text-sm" title={offer.title}>{offer.title}</span>{offer.owned ? <span className="shrink-0 text-xs text-success">Owned</span> : <Button size="sm" variant="ghost" className="shrink-0" onClick={() => unlock(offer)} aria-label={`Unlock ${offer.title} with ${offer.token_price} tokens`}><LockKeyhole />{offer.token_price.toLocaleString('en-GB')}</Button>}</li>)}</ul>
        {query.hasNextPage ? <Button variant="ghost" className="w-full" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>Show more activities</Button> : null}
      </details> : query.hasNextPage ? <Button variant="ghost" loading={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>More access options</Button> : null}
      {data.access_id ? <Button asChild variant="ghost" className="w-full"><Link to="/account/instalments">Your course payments</Link></Button> : null}
    </>}
    <Dialog open={!!choice} onOpenChange={open => { if (!open && !purchase.isPending) setChoice(null) }}><DialogContent title="Confirm token purchase" description="Check the selected content and token price before paying.">{choice ? <div className="grid gap-4"><p className="font-medium">{choice.title}</p><p className="text-sm text-muted">Price: {choice.price.toLocaleString('en-GB')} tokens<br />Your balance: {wallet.data ? wallet.data.balance.toLocaleString('en-GB') : 'Loading…'} tokens</p>{wallet.error ? <ErrorState message={wallet.error.message} onRetry={() => void wallet.refetch()} /> : null}<Button loading={purchase.isPending} disabled={!wallet.data || wallet.data.balance < choice.price} onClick={() => purchase.mutate(choice, { onSuccess: result => { setChoice(null); toast.success('Your selected content is ready'); navigate(`/learn/materials/${result.access_id}`) }, onError: error => { setChoice(null); toast.error(error.message) } })}>Spend {choice.price.toLocaleString('en-GB')} tokens and unlock</Button>{wallet.data && wallet.data.balance < choice.price ? <Button asChild variant="secondary"><Link to="/wallet/buy">Add tokens to your wallet</Link></Button> : null}</div> : null}</DialogContent></Dialog>
  </Card>
}
