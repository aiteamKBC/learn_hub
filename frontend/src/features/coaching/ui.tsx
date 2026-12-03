import { Send } from 'lucide-react'
import { type FormEvent, useEffect, useRef, useState } from 'react'

import { Avatar } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/input'
import { ErrorState } from '@/components/ui/misc'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/cn'
import { toast } from '@/lib/toast'

import { type CoachingMessage, PLAN_STATUS } from './api'

/** "Tue 9 Dec, 14:00–14:45" in the viewer's time zone. */
export function sessionTime(start: string, end?: string) {
  const s = new Date(start)
  const day = s.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
  const t = (d: Date) => d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
  return `${day}, ${t(s)}${end ? `–${t(new Date(end))}` : ''}`
}

export function dayLabel(iso: string) {
  return new Date(iso).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })
}

export function timeOnly(iso: string) {
  return new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
}

/** Group items by local calendar day, in the order given. */
export function byDay<T extends { starts_at: string }>(items: T[]) {
  const groups: { day: string; items: T[] }[] = []
  for (const it of items) {
    const day = dayLabel(it.starts_at)
    const last = groups[groups.length - 1]
    if (last && last.day === day) last.items.push(it)
    else groups.push({ day, items: [it] })
  }
  return groups
}

export function PlanStatusPill({ status }: { status: string }) {
  const s = PLAN_STATUS[status] ?? { label: status, tone: 'neutral' as const }
  return (
    <Badge tone={s.tone} dot>
      {s.label}
    </Badge>
  )
}

const BOOKING_STATUS: Record<string, { label: string; tone: 'success' | 'neutral' | 'danger' | 'primary' }> = {
  confirmed: { label: 'Booked', tone: 'primary' },
  completed: { label: 'Done', tone: 'success' },
  cancelled: { label: 'Cancelled', tone: 'neutral' },
}

export function BookingStatusPill({ status }: { status: string }) {
  const s = BOOKING_STATUS[status] ?? { label: status, tone: 'neutral' as const }
  return <Badge tone={s.tone}>{s.label}</Badge>
}

/** A message thread with a send box. Newest at the bottom; scrolls to it on change. */
export function MessageThread({
  messages,
  loading,
  error,
  onRetry,
  onSend,
  sending,
  disabled,
  disabledText,
  emptyText = 'No messages yet. Say hello.',
}: {
  messages?: CoachingMessage[]
  loading: boolean
  error?: Error | null
  onRetry: () => void
  onSend: (body: string, done: () => void) => void
  sending: boolean
  disabled?: boolean
  disabledText?: string
  emptyText?: string
}) {
  const [body, setBody] = useState('')
  const listRef = useRef<HTMLOListElement>(null)
  useEffect(() => {
    const el = listRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [messages?.length])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const text = body.trim()
    if (!text || sending) return
    onSend(text, () => setBody(''))
  }

  return (
    <div className="grid gap-3">
      {error ? (
        <ErrorState message={error.message} onRetry={onRetry} />
      ) : loading ? (
        <div className="grid gap-2">
          <Skeleton className="h-12 w-2/3 rounded-lg" />
          <Skeleton className="ml-auto h-12 w-1/2 rounded-lg" />
        </div>
      ) : !messages?.length ? (
        <p className="rounded-lg bg-surface-2/60 px-4 py-6 text-center text-sm text-muted">{emptyText}</p>
      ) : (
        <ol ref={listRef} aria-label="Messages" className="grid max-h-96 animate-reveal gap-3 overflow-y-auto pr-1" data-lenis-prevent>
          {messages.map((m) => (
            <li key={m.id} className={cn('flex max-w-[85%] gap-2', m.mine && 'ml-auto flex-row-reverse')}>
              <Avatar name={m.author.name} src={m.author.photo_url || undefined} size="sm" />
              <div className={cn('min-w-0 rounded-lg px-3 py-2 text-sm', m.mine ? 'bg-primary-soft text-primary-soft-text' : 'bg-surface-2')}>
                <p className="text-[11px] text-muted">
                  {m.mine ? 'You' : m.author.name} · {sessionTime(m.created_at)}
                </p>
                <p className="mt-0.5 break-words whitespace-pre-wrap">{m.body}</p>
              </div>
            </li>
          ))}
        </ol>
      )}
      {disabled ? (
        disabledText ? <p className="text-sm text-muted">{disabledText}</p> : null
      ) : (
        <form onSubmit={submit} className="grid gap-2">
          <label htmlFor="coaching-message" className="sr-only">
            Write a message
          </label>
          <Textarea id="coaching-message" rows={3} maxLength={4000} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Write a message…" />
          <div className="flex justify-end">
            <Button type="submit" size="sm" loading={sending} loadingText="Sending…" disabled={!body.trim()}>
              <Send /> Send
            </Button>
          </div>
        </form>
      )}
    </div>
  )
}

/** Shared send handler: clears the box on success, toasts on error. */
export function sendWith(mutate: (body: string, opts: { onSuccess: () => void; onError: (e: Error) => void }) => void) {
  return (body: string, done: () => void) => mutate(body, { onSuccess: done, onError: (e) => toast.error(e.message) })
}

export function ListSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="grid gap-3">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-20 rounded-lg" />
      ))}
    </div>
  )
}
