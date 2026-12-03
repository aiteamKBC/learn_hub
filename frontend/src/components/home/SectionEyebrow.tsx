import type { ReactNode } from 'react'

import { cn } from '@/lib/cn'

/**
 * Home page section eyebrow: the bordered "pill" badge with an orange dot, used for every
 * section label so they read as one family. `text-text` adapts to light/dark; pass
 * `className="text-white"` on always-dark sections. `icon` replaces the dot when a label
 * already carries its own symbol.
 */
export function SectionEyebrow({ children, className, icon }: { children: ReactNode; className?: string; icon?: ReactNode }) {
  return (
    <span className={cn('inline-flex w-fit items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-4 py-1.5 font-mono text-[11px] font-semibold tracking-[0.22em] text-text uppercase', className)}>
      {icon ?? <span className="size-1.5 rounded-full bg-primary" aria-hidden />} {children}
    </span>
  )
}
