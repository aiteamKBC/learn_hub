import type { HTMLAttributes } from 'react'

import { cn } from '@/lib/cn'

/** Placeholder shaped like the content that is loading, so nothing jumps when it arrives.
 * Hidden from screen readers and never interactive; it stays still under reduced motion. */
export function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden className={cn('pointer-events-none rounded-md bg-surface-2 select-none motion-safe:animate-pulse', className)} {...props} />
}
