import { ArrowLeft } from 'lucide-react'
import type { MouseEvent, ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { cn } from '@/lib/cn'
import { type FromState, isAppPath, Link } from '@/lib/router'

const pathOf = (p: string) => p.split(/[?#]/)[0]!.replace(/\/+$/, '') || '/'

/**
 * "Back to …" on a details page. One behaviour everywhere:
 *  - came here from that list inside the app: step back in history to it, so it shows the
 *    same search, filters, tab and scroll, and no extra history entry is added (and no
 *    list ↔ details loop builds up);
 *  - opened directly, in a new tab, or from somewhere else: go to the list (`to`, the right
 *    one for this area and role).
 * It is a real link (to the list with its filters), so open-in-new-tab and keyboard work.
 * `match` widens which earlier pages count as "that list" (e.g. "/console/" for any
 * console page); by default only the list's own path.
 */
export function BackLink({ to, children, className, match }: { to: string; children: ReactNode; className?: string; match?: string }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { from, fromIdx } = (location.state ?? {}) as FromState
  const here = (window.history.state as { idx?: number } | null)?.idx
  const fromList = isAppPath(from) && (match ? pathOf(from).startsWith(match) : pathOf(from) === pathOf(to))
  const steps = fromList && typeof fromIdx === 'number' && typeof here === 'number' && here > fromIdx ? fromIdx - here : 0
  const href = fromList ? from : to

  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    if (!steps || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    navigate(steps)
  }
  return (
    <Link
      to={href}
      onClick={onClick}
      className={cn('mb-2 inline-flex items-center gap-1.5 rounded-md text-[13px] font-medium text-muted transition-colors hover:text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary', className)}
    >
      <ArrowLeft className="size-4" aria-hidden />
      {children}
    </Link>
  )
}
