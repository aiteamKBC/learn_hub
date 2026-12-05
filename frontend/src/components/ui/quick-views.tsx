import { X } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/lib/cn'

export type QuickView<K extends string> = { key: K; label: string; count?: number; icon?: ReactNode }

/** One-tap views above a list ("All", "Live", "Needs a coach"…), each with its count.
 * Scrolls sideways inside its own strip on a phone, so the page never does. */
export function QuickViews<K extends string>({ views, value, onChange, label, className }: { views: QuickView<K>[]; value: K; onChange: (key: K) => void; label: string; className?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className={cn('-mx-1 flex max-w-full min-w-0 gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none]', className)}>
      {views.map((v) => {
        const on = v.key === value
        return (
          <button
            key={v.key}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(v.key)}
            className={cn(
              'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-sm font-medium whitespace-nowrap transition-[background-color,border-color,color] duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary',
              on ? 'border-primary bg-primary text-primary-fg shadow-sm' : 'border-border bg-surface text-muted hover:border-border-strong hover:text-text',
            )}
          >
            {v.icon ? <span className="[&_svg]:size-3.5">{v.icon}</span> : null}
            {v.label}
            {v.count !== undefined ? (
              <span className={cn('rounded-full px-1.5 text-xs tabular', on ? 'bg-white/20' : 'bg-surface-2')}>{v.count.toLocaleString('en-GB')}</span>
            ) : null}
          </button>
        )
      })}
    </div>
  )
}

export type ActiveFilter = { key: string; label: string; onRemove: () => void }

/** The filters that are on, each removable, plus "Clear all". Renders nothing when none are on. */
export function ActiveFilters({ filters, onClear }: { filters: ActiveFilter[]; onClear: () => void }) {
  if (!filters.length) return null
  return (
    <div className="flex animate-reveal flex-wrap items-center gap-2" aria-label="Filters in use">
      {filters.map((f) => (
        <button
          key={f.key}
          type="button"
          onClick={f.onRemove}
          aria-label={`Remove filter: ${f.label}`}
          className="inline-flex items-center gap-1 rounded-full bg-primary-soft px-2.5 py-1 text-xs font-medium text-primary-soft-text transition-colors duration-200 hover:bg-primary/20"
        >
          {f.label} <X className="size-3.5" aria-hidden />
        </button>
      ))}
      <button type="button" onClick={onClear} className="text-xs font-medium text-muted underline-offset-2 hover:text-text hover:underline">
        Clear all
      </button>
    </div>
  )
}

/** A group of on/off chips inside a filter panel: pick one value or none. */
export function ChipGroup<V extends string>({ legend, options, value, onChange }: { legend: string; options: { value: V; label: string }[]; value: V | ''; onChange: (v: V | '') => void }) {
  return (
    <fieldset>
      <legend className="mb-2 text-xs font-semibold tracking-wide text-muted uppercase">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => {
          const on = o.value === value
          return (
            <button
              key={o.value}
              type="button"
              aria-pressed={on}
              onClick={() => onChange(on ? '' : o.value)}
              className={cn(
                'rounded-full border px-3 py-1.5 text-sm transition-[background-color,border-color,color] duration-200',
                on ? 'border-primary bg-primary-soft font-medium text-primary-soft-text' : 'border-border bg-surface text-muted hover:border-border-strong hover:text-text',
              )}
            >
              {o.label}
            </button>
          )
        })}
      </div>
    </fieldset>
  )
}
