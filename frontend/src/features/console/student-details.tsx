import { useQuery } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { InfoRow, LoadMore, StatusPill } from './ui'
import { day } from './money-ui'
import { useConsoleOrders } from './sales'
import { useSubscribers } from './subscriptions'
import { useIssuedCerts, certificatePdfPath } from './certificates'
import { Link } from '@/lib/router'

export function StudentOrders({ id }: { id: string }) {
  const query = useConsoleOrders({ user: id })
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-32" />
  const rows = query.data.pages.flatMap((p) => p.items)
  return <div className="grid gap-3">{!rows.length && <p>No orders.</p>}{rows.map((order) => <div key={order.id} className="rounded-lg border border-border p-3"><Link to={`/console/sales?order=${order.id}`} className="text-primary hover:underline">{order.number || order.id}</Link><p>{order.products}</p><p className="text-sm text-muted">{day(order.created_at)} · {order.currency} {(order.total_minor / 10 ** order.exponent).toFixed(order.exponent)}</p><StatusPill status={order.status} /></div>)}<LoadMore shown={rows.length} noun="orders" hasMore={!!query.hasNextPage} loading={query.isFetchingNextPage} onMore={() => void query.fetchNextPage()} /></div>
}

export function StudentSubscription({ id }: { id: string }) {
  const query = useSubscribers({ user: id })
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-32" />
  const rows = query.data.pages.flatMap((p) => p.items)
  return <div className="grid gap-3"><p className="text-sm text-muted">Personal subscriptions. Company access is managed by the company and remains independent.</p>{!rows.length && <p>No personal subscriptions.</p>}{rows.map((sub) => <div key={sub.id} className="rounded-lg border border-border p-3"><p className="font-medium">{sub.plan}</p><StatusPill status={sub.status} /><InfoRow label="Period ends">{sub.current_period_end ? day(sub.current_period_end) : 'Not recorded'}</InfoRow><InfoRow label="Renewal">{sub.cancel_at_period_end ? 'Cancels at period end' : 'Not scheduled to cancel'}</InfoRow></div>)}<LoadMore shown={rows.length} noun="subscriptions" hasMore={!!query.hasNextPage} loading={query.isFetchingNextPage} onMore={() => void query.fetchNextPage()} /></div>
}

export function StudentWallet({ id }: { id: string }) {
  const query = useQuery({ queryKey: ['console', 'wallet', id], queryFn: () => unwrap(api.GET('/api/v1/console/wallet/user/{user_id}', { params: { path: { user_id: id } } })) })
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-32" />
  const wallet = query.data
  return <div><InfoRow label="Available tokens">{wallet.balance.balance}</InfoRow><InfoRow label="Expiring within 7 days">{wallet.balance.expiring_within_7_days}</InfoRow><p className="my-3 text-sm text-muted">Latest {wallet.grants.length} grants (up to 50). Expired grants remain in history.</p>{wallet.grants.map((grant) => <div key={grant.id} className="mb-2 rounded-lg border border-border p-3 text-sm"><p>{grant.source} · {grant.remaining} remaining of {grant.amount}</p><p>{day(grant.granted_at)} · Expires: {grant.expires_at ? day(grant.expires_at) : 'No expiry'}</p><p>{grant.note}</p></div>)}</div>
}

export function StudentCertificates({ id }: { id: string }) {
  const query = useIssuedCerts({ user: id })
  if (query.error) return <ErrorState message={query.error.message} onRetry={() => void query.refetch()} />
  if (!query.data) return <Skeleton className="h-32" />
  const rows = query.data.pages.flatMap((p) => p.items)
  return <div className="grid gap-3">{!rows.length && <p>No certificates issued.</p>}{rows.map((cert) => <div key={cert.id} className="rounded-lg border border-border p-3"><p className="font-medium">{cert.course_title}</p><p className="text-sm">{cert.recipient_name} · {day(cert.issued_at)}</p><StatusPill status={cert.status} /><p><a href={certificatePdfPath(cert.id)} className="text-primary hover:underline">View certificate {cert.code}</a></p></div>)}<LoadMore shown={rows.length} noun="certificates" hasMore={!!query.hasNextPage} loading={query.isFetchingNextPage} onMore={() => void query.fetchNextPage()} /></div>
}
