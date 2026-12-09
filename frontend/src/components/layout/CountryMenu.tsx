/** Country picker: lets the buyer pick their country so the site shows an indicative local
 * price next to every GBP/USD amount (payment is still taken in GBP or USD only).
 *
 * Every country in the world, searchable by name or ISO code, with the country's flag emoji
 * (built from its two-letter code). The chosen country is saved to the user's profile when
 * signed in, else to localStorage for the browser. */
import * as Popover from '@radix-ui/react-popover'
import { Check, Globe, Search } from 'lucide-react'
import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'

import { api } from '@/api/client'
import { Button } from '@/components/ui/button'
import { useCountries } from '@/features/commerce/api'
import { useMe } from '@/features/identity/auth'
import { cn } from '@/lib/cn'

const KEY = 'country'
const listeners = new Set<() => void>()
const readStored = () => {
  try {
    return localStorage.getItem(KEY)
  } catch {
    return null
  }
}

/** The 2-letter country code the site is showing local estimates for, and a setter.
 * Order: an explicit choice (this browser) -> the signed-in profile -> empty. */
export function useCountry() {
  const { data: me } = useMe()
  const picked = useSyncExternalStore((fn) => (listeners.add(fn), () => listeners.delete(fn)), readStored, () => null)
  const code = picked || me?.country || ''
  const setCountry = useCallback(
    async (next: string) => {
      const norm = next.toUpperCase().slice(0, 2)
      try {
        localStorage.setItem(KEY, norm)
      } catch {
        /* private mode: this visit only */
      }
      listeners.forEach((l) => l())
      if (me) await api.PATCH('/api/v1/identity/me', { body: { country: norm } })
    },
    [me],
  )
  return { code, setCountry }
}

/** A two-letter country code -> the flag emoji for that country. Works for every real code. */
export function flagEmoji(code: string): string {
  if (!/^[A-Za-z]{2}$/.test(code)) return '🌐'
  const A = 0x1f1e6 // regional-indicator A
  return String.fromCodePoint(A + (code.toUpperCase().charCodeAt(0) - 65), A + (code.toUpperCase().charCodeAt(1) - 65))
}

export function CountryMenu() {
  const { data } = useCountries()
  const { code, setCountry } = useCountry()
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const deferredQ = useDeferredValue(q)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (open) setTimeout(() => inputRef.current?.focus(), 30)
    else setQ('')
  }, [open])

  const current = useMemo(() => (code && data ? data.find((c) => c.code === code) : null), [code, data])

  const filtered = useMemo(() => {
    if (!data) return []
    const term = deferredQ.trim().toLowerCase()
    if (!term) return data
    return data.filter(
      (c) => c.name.toLowerCase().includes(term) || c.code.toLowerCase().startsWith(term) || c.currency.toLowerCase().includes(term),
    )
  }, [data, deferredQ])

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <Button
          variant="ghost"
          size="sm"
          className="gap-1.5 px-2 font-semibold text-muted"
          aria-label={current ? `Country for local estimate: ${current.name}` : 'Choose your country for a local-price estimate'}
        >
          {current ? (
            <span className="text-base leading-none" aria-hidden>
              {flagEmoji(current.code)}
            </span>
          ) : (
            <Globe aria-hidden />
          )}
          <span className="tabular text-primary">{current ? current.code : 'Country'}</span>
        </Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={8}
          className="z-50 w-[min(340px,92vw)] overflow-hidden rounded-lg border border-border bg-surface shadow-lg data-[state=closed]:animate-fade-out data-[state=open]:animate-pop-in focus:outline-none"
          data-lenis-prevent
        >
          <div className="border-b border-border p-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
              <input
                ref={inputRef}
                type="search"
                autoComplete="off"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search by country or currency"
                className="w-full rounded-md border border-border bg-surface-2 py-2 pl-8 pr-2 text-sm placeholder:text-muted focus:border-primary focus:outline-none"
                aria-label="Search countries"
              />
            </div>
            <p className="mt-1.5 px-1 text-[11px] text-muted">
              Local prices are an estimate. You pay in GBP or USD.
            </p>
          </div>
          <ul role="listbox" className="scrollbar-thin max-h-[min(400px,60vh)] overflow-y-auto overscroll-contain py-1">
            {filtered.length === 0 ? (
              <li className="px-4 py-6 text-center text-sm text-muted">No countries match “{q}”.</li>
            ) : (
              filtered.map((c) => {
                const selected = c.code === code
                return (
                  <li key={c.code}>
                    <button
                      type="button"
                      role="option"
                      aria-selected={selected}
                      onClick={() => {
                        void setCountry(c.code)
                        setOpen(false)
                      }}
                      className={cn(
                        'flex w-full items-center gap-2.5 px-3 py-2 text-left text-sm transition-colors hover:bg-surface-2 focus:bg-surface-2 focus:outline-none',
                        selected && 'bg-primary-soft/40',
                      )}
                    >
                      <span className="text-lg leading-none" aria-hidden>
                        {flagEmoji(c.code)}
                      </span>
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-medium">{c.name}</span>
                        <span className="ml-1.5 text-muted">· {c.currency}</span>
                      </span>
                      {selected ? <Check className="size-4 text-primary" /> : null}
                    </button>
                  </li>
                )
              })
            )}
          </ul>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
