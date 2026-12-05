import { Suspense, type ReactNode } from 'react'
import { Navigate, useLocation, useSearchParams } from 'react-router-dom'

import { PageSpinner } from '@/app/guards'
import { useMe } from '@/features/identity/auth'
import { useWorkspace } from '@/features/identity/workspace'
import { cn } from '@/lib/cn'
import { Link } from '@/lib/router'

export type HubSection = {
  key: string
  label: string
  icon: ReactNode
  element: ReactNode
  /** only while "Learning as" a company is active (employee self-service) */
  company?: boolean
  /** personal shopping: hidden for company learners, as in the sidebar */
  personal?: boolean
}

/** One sidebar entry that holds several existing pages as sections (?section=…).
 * Each page renders exactly as it does on its own, title included; the hub only adds the
 * strip of section links above it. `section` is used (not `tab`) so the pages keep
 * their own ?tab= state. */
export function Hub({ label, sections }: { label: string; sections: HubSection[] }) {
  const [params] = useSearchParams()
  const { org } = useWorkspace()
  const { data: me } = useMe()
  const hidePersonal = !!org || !!me?.memberships.length
  const visible = sections.filter((s) => (!s.company || !!org) && (!s.personal || !hidePersonal))
  // a personal page opened by its own address still opens (as it did before the merge);
  // it is only left out of the strip for company learners
  const asked = sections.find((s) => s.key === params.get('section') && (!s.company || !!org))
  const current = asked ?? visible[0] ?? sections[0]
  return (
    <>
      {visible.length > 1 ? (
        <nav aria-label={label} className="mb-5 -mx-1 flex max-w-full min-w-0 gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none]">
          {visible.map((s) => {
            const on = s.key === current.key
            return (
              <Link
                key={s.key}
                // switching section starts that page fresh: its own filters belong to it
                to={`?section=${s.key}`}
                aria-current={on ? 'page' : undefined}
                className={cn(
                  'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-sm font-medium whitespace-nowrap transition-[background-color,border-color,color] duration-200 [&_svg]:size-4',
                  on ? 'border-primary bg-primary text-primary-fg shadow-sm' : 'border-border bg-surface text-muted hover:border-border-strong hover:text-text',
                )}
              >
                {s.icon}
                {s.label}
              </Link>
            )
          })}
        </nav>
      ) : null}
      <Suspense fallback={<PageSpinner />}>
        <div key={current.key} className="animate-reveal">
          {current.element}
        </div>
      </Suspense>
    </>
  )
}

/** An old address that now lives inside a hub: keeps its query string and opens the
 * right section, so saved links, emails and notifications still land in the right place. */
export function Moved({ to, section }: { to: string; section: string }) {
  const { search, hash } = useLocation()
  const params = new URLSearchParams(search)
  params.set('section', section)
  return <Navigate to={`${to}?${params}${hash}`} replace />
}
