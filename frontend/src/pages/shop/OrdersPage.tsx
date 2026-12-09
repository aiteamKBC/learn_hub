import { ReceiptText, RotateCcw } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Dialog, DialogClose, DialogContent } from '@/components/ui/dialog'
import { Field, Textarea } from '@/components/ui/input'
import { EmptyState, ErrorState, PageHeader } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { useOrders, useRefund } from '@/features/commerce/api'
import { money, shortDate } from '@/lib/format'
import { Link } from '@/lib/router'
import { toast } from '@/lib/toast'

const STATUS: Record<string, { label: string; tone: 'success' | 'warning' | 'neutral' | 'danger' }> = {
  paid: { label: 'Paid', tone: 'success' },
  partially_refunded: { label: 'Partly refunded', tone: 'warning' },
  refunded: { label: 'Refunded', tone: 'neutral' },
}

type RefundTarget = { itemId: string; title: string }

/** Ask for a refund on one bought course. A staff member reviews every request before any
 * money moves or access is removed, so sending this changes nothing on its own. */
function RefundDialog({ target, onClose }: { target: RefundTarget | null; onClose: () => void }) {
  const refund = useRefund()
  const [reason, setReason] = useState('')
  const send = (e: FormEvent) => {
    e.preventDefault()
    if (!target || refund.isPending) return
    refund.mutate(
      { itemId: target.itemId, reason: reason.trim() },
      {
        onSuccess: () => {
          toast.success('Refund requested. Our team will review it and reply by email.')
          setReason('')
          onClose()
        },
        onError: (err) => toast.error((err as Error).message),
      },
    )
  }
  return (
    <Dialog open={!!target} onOpenChange={(o) => !o && (setReason(''), onClose())}>
      {target ? (
        <DialogContent title="Request a refund" description="We look at each request and reply by email.">
          <form onSubmit={send} className="grid gap-4">
            <div className="rounded-lg border border-border bg-surface-2/50 px-3 py-2 text-sm">
              <p className="text-xs text-muted">Course</p>
              <p className="font-medium">{target.title}</p>
            </div>
            <Field label="Why would you like a refund?" hint="Optional, but it helps our team decide">
              {(p) => <Textarea {...p} value={reason} onChange={(e) => setReason(e.target.value.slice(0, 300))} rows={4} maxLength={300} />}
            </Field>
            <p className="text-xs text-muted">Nothing is refunded and your access stays until our team approves the request. Your legal rights are not affected.</p>
            <div className="flex flex-wrap justify-end gap-2">
              <DialogClose asChild>
                <Button type="button" variant="secondary">
                  Cancel
                </Button>
              </DialogClose>
              <Button type="submit" loading={refund.isPending} disabled={refund.isPending}>
                Send request
              </Button>
            </div>
          </form>
        </DialogContent>
      ) : null}
    </Dialog>
  )
}

export function OrdersPage() {
  const { data, isLoading, error, refetch, hasNextPage, fetchNextPage, isFetchingNextPage } = useOrders()
  const orders = data?.pages.flatMap((p) => p.items) ?? []
  const [target, setTarget] = useState<RefundTarget | null>(null)

  return (
    <>
      <PageHeader title="Purchase history" description="Receipts for courses you bought. Refunds are reviewed by our team before anything is returned." />
      {error ? (
        <ErrorState message={(error as Error).message} onRetry={() => void refetch()} />
      ) : isLoading ? (
        <div className="grid gap-3">
          <Skeleton className="h-40 rounded-lg" />
          <Skeleton className="h-40 rounded-lg" />
        </div>
      ) : !orders.length ? (
        <Card className="animate-reveal">
          <EmptyState icon={<ReceiptText />} title="No purchases yet" body="Courses you buy will show up here with their receipts." action={<Button asChild><Link to="/courses">Browse courses</Link></Button>} />
        </Card>
      ) : (
        <ul className="stagger grid gap-4">
          {orders.map((o) => {
            const s = STATUS[o.status] ?? { label: o.status, tone: 'neutral' as const }
            return (
              <li key={o.id}>
                <Card>
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4">
                    <div>
                      <p className="text-sm font-semibold">{o.paid_at ? shortDate(o.paid_at) : shortDate(o.created_at)}</p>
                      <p className="font-mono text-xs text-muted">Order {o.id.slice(0, 8).toUpperCase()}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <Badge tone={s.tone} dot>
                        {s.label}
                      </Badge>
                      <span className="text-lg font-semibold tabular">{money(o.total_minor, o.currency, o.exponent)}</span>
                    </div>
                  </div>
                  <ul className="divide-y divide-border">
                    {o.items.map((i) => (
                      <li key={i.id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
                        <Link to={`/learn`} className="flex-1 font-medium hover:text-primary">
                          {i.course_title}
                        </Link>
                        <span className="text-muted tabular">{money(i.gross_minor, o.currency, o.exponent)}</span>
                        {/* A refund is a request first: staff review it before money moves
                            or access is removed (see commerce.services.create_refund_request). */}
                        {i.refunded_at ? (
                          <Badge tone="neutral">Refunded {shortDate(i.refunded_at)}</Badge>
                        ) : i.refund_status === 'pending' ? (
                          <Badge tone="warning" dot>
                            Refund pending
                          </Badge>
                        ) : (
                          <div className="flex items-center gap-2">
                            {i.refund_status === 'rejected' ? <Badge tone="danger">Refund declined</Badge> : null}
                            {i.refundable ? (
                              <Button size="sm" variant="ghost" onClick={() => setTarget({ itemId: i.id, title: i.course_title })}>
                                <RotateCcw /> {i.refund_status === 'rejected' ? 'Ask again' : 'Request refund'}
                              </Button>
                            ) : null}
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                </Card>
              </li>
            )
          })}
        </ul>
      )}
      {hasNextPage ? (
        <Button variant="secondary" className="mt-4" loading={isFetchingNextPage} onClick={() => void fetchNextPage()}>
          Show older orders
        </Button>
      ) : null}

      <RefundDialog target={target} onClose={() => setTarget(null)} />
    </>
  )
}
