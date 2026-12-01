import { Layers, LayoutGrid, Play, Radio } from 'lucide-react'

import { cn } from '@/lib/cn'

const DELIVERY_TABS = [['', 'All courses'], ['recorded', 'Recorded courses'], ['live', 'Live courses'], ['both', 'Recorded and live']] as const
// Icons for the separated pills only (the "Explore courses" header).
const DELIVERY_ICONS = { '': LayoutGrid, recorded: Play, live: Radio, both: Layers } as const

/** All / Recorded / Live: how the platform admin offers each course (a course can be both). */
export function DeliveryTabs({ value, onChange, className, separated = false }: { value: string; onChange: (v: '' | 'recorded' | 'live' | 'both') => void; className?: string; separated?: boolean }) {
  // `separated`: each option is its own pill (the "Explore courses" header) instead of one
  // segmented bar.
  if (separated) {
    return (
      <div role="tablist" aria-label="Course type" className={cn('flex max-w-full gap-2 overflow-x-auto pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden', className)}>
        {DELIVERY_TABS.map(([v, label]) => {
          const Icon = DELIVERY_ICONS[v]
          return (
            <button key={v} type="button" role="tab" aria-selected={value === v} onClick={() => onChange(v)} className={cn('inline-flex h-10 shrink-0 items-center gap-2 rounded-full border px-4 text-sm font-medium whitespace-nowrap transition-colors duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary sm:px-5', value === v ? 'border-primary bg-primary text-on-primary shadow-sm' : 'border-border bg-surface/85 text-text hover:border-primary/40 hover:text-primary')}>
              <Icon aria-hidden strokeWidth={2} className={cn('size-[18px] shrink-0', value === v ? 'text-on-primary' : 'text-primary')} />
              {label}
            </button>
          )
        })}
      </div>
    )
  }
  return (
    <div role="tablist" aria-label="Course type" className={cn('inline-flex max-w-full gap-1 overflow-x-auto rounded-full border border-border bg-surface/85 p-1 shadow-sm backdrop-blur-sm', className)}>
      {DELIVERY_TABS.map(([v, label]) => (
        <button key={v} type="button" role="tab" aria-selected={value === v} onClick={() => onChange(v)} className={cn('shrink-0 rounded-full px-3 py-1.5 text-[13px] font-medium whitespace-nowrap transition-colors duration-200 sm:px-4', value === v ? 'bg-primary text-on-primary shadow-sm' : 'text-muted hover:text-text')}>
          {label}
        </button>
      ))}
    </div>
  )
}
