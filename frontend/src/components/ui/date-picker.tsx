import { CalendarDays, ChevronLeft, ChevronRight, Clock } from 'lucide-react'
import { type ChangeEvent, useMemo, useRef, useState } from 'react'

import { cn } from '@/lib/cn'

import { Button } from './button'
import { Dialog, DialogContent } from './dialog'
import { NativeSelect } from './input'

/**
 * A branded date / time / date-and-time picker that replaces the browser's native
 * `type="date|time|datetime-local"` controls, so dates read the same in light and dark
 * mode across the whole app. It is a drop-in: it takes and emits the SAME strings the
 * native inputs use — `YYYY-MM-DD`, `HH:mm`, or `YYYY-MM-DDTHH:mm` (local wall-clock) —
 * so no call site has to change. Times are 24-hour, matching the site's en-GB formatting.
 */
export type DateMode = 'date' | 'time' | 'datetime'

const pad = (n: number) => String(n).padStart(2, '0')
const WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa']
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

type Parts = { y: number; m: number; d: number; hh: number; mm: number }

/** Parse a native value string into calendar parts, or null when empty/unparseable. */
function parse(value: string | undefined, mode: DateMode): Parts | null {
  if (!value) return null
  if (mode === 'time') {
    const [hh, mm] = value.split(':')
    if (hh == null || mm == null) return null
    const now = new Date()
    return { y: now.getFullYear(), m: now.getMonth(), d: now.getDate(), hh: Number(hh), mm: Number(mm) }
  }
  const [date, time] = value.split('T')
  const [y, m, d] = (date ?? '').split('-').map(Number)
  if (!y || !m || !d) return null
  const [hh, mm] = (time ?? '').split(':').map(Number)
  return { y, m: m - 1, d, hh: hh || 0, mm: mm || 0 }
}

/** Build a native value string from parts, in the shape the given mode expects. */
function toNative(p: Parts, mode: DateMode): string {
  const date = `${p.y}-${pad(p.m + 1)}-${pad(p.d)}`
  const time = `${pad(p.hh)}:${pad(p.mm)}`
  if (mode === 'date') return date
  if (mode === 'time') return time
  return `${date}T${time}`
}

/** Human-readable label for the trigger button, in the site's en-GB style. */
function display(value: string | undefined, mode: DateMode): string {
  const p = parse(value, mode)
  if (!p) return ''
  if (mode === 'time') return `${pad(p.hh)}:${pad(p.mm)}`
  const dt = new Date(p.y, p.m, p.d, p.hh, p.mm)
  const date = dt.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
  return mode === 'date' ? date : `${date}, ${pad(p.hh)}:${pad(p.mm)}`
}

const triggerCls =
  'flex h-10 w-full items-center gap-2 rounded-full border border-border bg-surface px-3 text-left text-sm text-text shadow-sm transition-colors hover:border-border-strong focus-visible:border-primary focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-primary/20 disabled:cursor-not-allowed disabled:opacity-60 aria-[invalid=true]:border-danger'

export function DatePicker({
  mode,
  value,
  onChange,
  disabled,
  required,
  id,
  min,
  max,
  placeholder,
  className,
  'aria-describedby': describedBy,
  'aria-invalid': invalid,
}: {
  mode: DateMode
  value?: string
  onChange?: (e: ChangeEvent<HTMLInputElement>) => void
  disabled?: boolean
  required?: boolean
  id?: string
  min?: string
  max?: string
  placeholder?: string
  className?: string
  'aria-describedby'?: string
  'aria-invalid'?: boolean
}) {
  const [open, setOpen] = useState(false)
  const emit = (v: string) => onChange?.({ target: { value: v } } as unknown as ChangeEvent<HTMLInputElement>)

  const label = display(value, mode)
  const fallback = placeholder || (mode === 'date' ? 'Select date' : mode === 'time' ? 'Select time' : 'Select date & time')
  const title = mode === 'date' ? 'Select date' : mode === 'time' ? 'Select time' : 'Select date & time'

  return (
    <>
      <button
        type="button"
        id={id}
        disabled={disabled}
        aria-describedby={describedBy}
        aria-invalid={invalid}
        aria-required={required}
        onClick={() => setOpen(true)}
        className={cn(triggerCls, className)}
      >
        <span className="text-primary [&_svg]:size-4" aria-hidden>
          {mode === 'time' ? <Clock /> : <CalendarDays />}
        </span>
        <span className={cn('flex-1 truncate', !label && 'text-subtle')}>{label || fallback}</span>
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title={title} className="max-w-[360px]">
          <PickerBody
            mode={mode}
            value={value}
            min={min}
            max={max}
            onClear={() => { emit(''); setOpen(false) }}
            onConfirm={(p) => { emit(toNative(p, mode)); setOpen(false) }}
          />
        </DialogContent>
      </Dialog>
    </>
  )
}

function PickerBody({ mode, value, min, max, onClear, onConfirm }: {
  mode: DateMode
  value?: string
  min?: string
  max?: string
  onClear: () => void
  onConfirm: (p: Parts) => void
}) {
  const now = useMemo(() => new Date(), [])
  const start = useMemo(() => parse(value, mode) ?? { y: now.getFullYear(), m: now.getMonth(), d: now.getDate(), hh: mode === 'date' ? 0 : now.getHours(), mm: mode === 'date' ? 0 : now.getMinutes() }, [value, mode, now])
  // The day actually chosen (null in time-only mode). View month/year can roam without it.
  const [sel, setSel] = useState<{ y: number; m: number; d: number } | null>(mode === 'time' ? null : parse(value, mode) ? { y: start.y, m: start.m, d: start.d } : null)
  const [view, setView] = useState({ y: start.y, m: start.m })
  const [hh, setHh] = useState(start.hh)
  const [mm, setMm] = useState(start.mm)
  const gridRef = useRef<HTMLDivElement>(null)

  const minDate = mode === 'time' ? undefined : min?.split('T')[0]
  const maxDate = mode === 'time' ? undefined : max?.split('T')[0]

  const cells = useMemo(() => {
    const first = new Date(view.y, view.m, 1)
    const gridStart = new Date(view.y, view.m, 1 - first.getDay())
    return Array.from({ length: 42 }, (_, i) => {
      const dt = new Date(gridStart)
      dt.setDate(gridStart.getDate() + i)
      return dt
    })
  }, [view])

  const iso = (dt: Date) => `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}`
  const outOfRange = (dt: Date) => (minDate && iso(dt) < minDate) || (maxDate && iso(dt) > maxDate)
  const sameDay = (dt: Date, s: { y: number; m: number; d: number } | null) => !!s && dt.getFullYear() === s.y && dt.getMonth() === s.m && dt.getDate() === s.d

  const moveMonth = (delta: number) => setView((v) => {
    const d = new Date(v.y, v.m + delta, 1)
    return { y: d.getFullYear(), m: d.getMonth() }
  })

  const pick = (dt: Date) => {
    setSel({ y: dt.getFullYear(), m: dt.getMonth(), d: dt.getDate() })
    if (dt.getMonth() !== view.m) setView({ y: dt.getFullYear(), m: dt.getMonth() })
  }

  // Roving focus: arrow keys move day-to-day inside the grid.
  const onGridKey = (e: React.KeyboardEvent) => {
    const map: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
    const delta = map[e.key]
    if (!delta) return
    e.preventDefault()
    const focused = (document.activeElement as HTMLElement)?.dataset?.idx
    const i = focused ? Number(focused) : 0
    const next = gridRef.current?.querySelector<HTMLButtonElement>(`[data-idx="${i + delta}"]`)
    next?.focus()
  }

  const confirm = () => {
    const base = sel ?? (mode === 'time' ? { y: start.y, m: start.m, d: start.d } : null)
    if (!base) return
    onConfirm({ ...base, hh: mode === 'date' ? 0 : hh, mm: mode === 'date' ? 0 : mm })
  }

  const canConfirm = mode === 'time' || !!sel

  return (
    <div className="grid gap-4">
      {mode !== 'time' ? (
        <div className="grid gap-3">
          <div className="flex items-center justify-between">
            <button type="button" aria-label="Previous month" onClick={() => moveMonth(-1)} className="flex size-9 items-center justify-center rounded-lg text-text transition-colors hover:bg-surface-2">
              <ChevronLeft className="size-5" />
            </button>
            <span className="text-sm font-semibold">{MONTHS[view.m]} {view.y}</span>
            <button type="button" aria-label="Next month" onClick={() => moveMonth(1)} className="flex size-9 items-center justify-center rounded-lg text-text transition-colors hover:bg-surface-2">
              <ChevronRight className="size-5" />
            </button>
          </div>
          <div className="grid grid-cols-7 gap-1 text-center font-mono text-[11px] tracking-wide text-muted uppercase">
            {WEEKDAYS.map((w) => <span key={w} className="py-1">{w}</span>)}
          </div>
          <div ref={gridRef} role="grid" aria-label="Choose a day" onKeyDown={onGridKey} className="grid grid-cols-7 gap-1">
            {cells.map((dt, i) => {
              const inMonth = dt.getMonth() === view.m
              const selected = sameDay(dt, sel)
              const isToday = sameDay(dt, { y: now.getFullYear(), m: now.getMonth(), d: now.getDate() })
              const disabled = !!outOfRange(dt)
              return (
                <button
                  key={i}
                  type="button"
                  data-idx={i}
                  role="gridcell"
                  tabIndex={selected || (!sel && isToday) ? 0 : -1}
                  disabled={disabled}
                  aria-current={isToday ? 'date' : undefined}
                  aria-pressed={selected}
                  onClick={() => pick(dt)}
                  className={cn(
                    'flex h-9 items-center justify-center rounded-lg text-sm tabular transition-colors',
                    selected ? 'bg-primary font-semibold text-on-primary' : 'hover:bg-surface-2',
                    !selected && !inMonth && 'text-subtle',
                    !selected && inMonth && 'text-text',
                    !selected && isToday && 'font-semibold text-primary',
                    disabled && 'cursor-not-allowed opacity-30 hover:bg-transparent',
                  )}
                >
                  {dt.getDate()}
                </button>
              )
            })}
          </div>
          <div className="flex items-center justify-between border-t border-border pt-2 text-sm">
            <button type="button" onClick={onClear} className="font-medium text-muted transition-colors hover:text-text">Clear</button>
            <button type="button" onClick={() => { const t = new Date(); pick(t) }} className="font-medium text-primary transition-colors hover:text-primary/70">Today</button>
          </div>
        </div>
      ) : null}

      {mode !== 'date' ? (
        <div className="grid gap-1.5">
          <span className="text-sm font-medium">Time</span>
          <div className="grid grid-cols-2 gap-3">
            <label className="grid gap-1 text-center">
              <NativeSelect aria-label="Hour" value={String(hh)} onChange={(e) => setHh(Number(e.target.value))}>
                {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{pad(h)}</option>)}
              </NativeSelect>
              <span className="text-xs text-muted">Hour</span>
            </label>
            <label className="grid gap-1 text-center">
              <NativeSelect aria-label="Minute" value={String(mm)} onChange={(e) => setMm(Number(e.target.value))}>
                {Array.from({ length: 60 }, (_, m) => <option key={m} value={m}>{pad(m)}</option>)}
              </NativeSelect>
              <span className="text-xs text-muted">Minute</span>
            </label>
          </div>
          {mode === 'time' ? (
            <button type="button" onClick={onClear} className="mt-1 justify-self-start text-sm font-medium text-muted transition-colors hover:text-text">Clear</button>
          ) : null}
        </div>
      ) : null}

      <Button type="button" onClick={confirm} disabled={!canConfirm} className="w-full rounded-full">
        {mode === 'date' ? 'Confirm date' : mode === 'time' ? 'Confirm time' : 'Confirm date & time'}
      </Button>
    </div>
  )
}
