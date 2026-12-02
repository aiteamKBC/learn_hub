import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { Loader2 } from 'lucide-react'
import type { ButtonHTMLAttributes } from 'react'

import { cn } from '@/lib/cn'

const buttonVariants = cva(
  'inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-full font-medium transition-[color,background-color,border-color,box-shadow,scale,opacity] duration-(--motion-fast) ease-(--motion-ease-out) select-none active:scale-[0.97] aria-busy:active:scale-100 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        primary: 'bg-primary text-on-primary shadow-sm hover:bg-primary-hover',
        secondary: 'border border-border bg-surface text-text shadow-sm hover:bg-surface-2',
        soft: 'bg-primary-soft text-primary-soft-text hover:bg-primary-soft/70',
        ghost: 'text-muted hover:bg-surface-2 hover:text-text',
        danger: 'bg-danger text-white shadow-sm hover:bg-danger/90',
        link: 'h-auto px-0 text-primary underline-offset-4 hover:underline',
      },
      size: {
        sm: 'h-8 px-3 text-[13px]',
        md: 'h-9 px-3.5 text-[13px] sm:h-10 sm:px-4 sm:text-sm',
        lg: 'h-10 px-5 text-sm sm:h-12 sm:px-6 sm:text-[15px]',
        icon: 'size-9 sm:size-10',
        'icon-sm': 'size-8',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)

type Props = ButtonHTMLAttributes<HTMLButtonElement> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
    loading?: boolean
    /** shown while loading (e.g. "Saving…"); the button keeps the width of its longer label */
    loadingText?: string
  }

export function Button({ className, variant, size, asChild, loading, loadingText, disabled, children, ...props }: Props) {
  if (asChild) {
    // Slot merges onto exactly one child (a Link, usually)
    return (
      <Slot className={cn(buttonVariants({ variant, size }), className)} {...props}>
        {children}
      </Slot>
    )
  }
  return (
    <button
      className={cn(buttonVariants({ variant, size }), className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loadingText ? (
        // both labels share one grid cell, so swapping them never changes the button's size
        <span className="grid">
          <span className={cn('col-start-1 row-start-1 inline-flex items-center justify-center gap-2', loading && 'invisible')}>
            {children}
          </span>
          <span className={cn('col-start-1 row-start-1 inline-flex items-center justify-center gap-2', !loading && 'invisible')} aria-hidden={!loading}>
            <Loader2 className="motion-safe:animate-spin" aria-hidden />
            {loadingText}
          </span>
        </span>
      ) : (
        <>
          {loading ? <Loader2 className="motion-safe:animate-spin" aria-hidden /> : null}
          {children}
        </>
      )}
      {loading ? <span className="sr-only" role="status">{loadingText ?? 'Working…'}</span> : null}
    </button>
  )
}
