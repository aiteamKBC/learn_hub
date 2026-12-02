/**
 * List state in the address (search, filters, sort, tab, view), so a list can be shared,
 * opened directly, and found exactly as it was after Back. The URL is the only source of
 * truth: components read it and write it; nothing copies it into local state (except the
 * text box while typing, see `useUrlSearch`).
 *
 * History: typing and filters REPLACE the current entry (Back never steps through each
 * letter or each filter); tabs and pages of results PUSH (Back returns to the previous
 * tab). Other parameters on the page are kept. Changing a filter takes the list back to
 * its first page; restoring an old entry (Back, a shared link) does not.
 * Values that are not allowed fall back to the default.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'

export type ParamSpec =
  | { kind: 'text'; default?: string; max?: number }
  | { kind: 'choice'; options: readonly string[]; default: string; push?: boolean }
  | { kind: 'int'; default: number; min?: number; max?: number; push?: boolean }
  | { kind: 'bool'; default?: boolean }
export type Schema = Record<string, ParamSpec>
type Value<S extends ParamSpec> = S extends { kind: 'int' } ? number : S extends { kind: 'bool' } ? boolean : string
export type UrlState<S extends Schema> = { [K in keyof S]: Value<S[K]> }

const PAGE_KEYS = new Set(['page', 'cursor'])

/**
 * Writes the address from the newest query (not the one from the last render), so several
 * updates in one click (e.g. "Reset": clear the search, the filters and the person) all
 * apply, and a search that lands after a filter change never puts the old filter back.
 */
let pending: string | null = null
export function useWriteParams() {
  const navigate = useNavigate()
  const ref = useRef(navigate)
  ref.current = navigate
  return useCallback((change: (next: URLSearchParams) => void, opts: { replace: boolean; state: unknown }) => {
    const next = new URLSearchParams(pending ?? window.location.search)
    change(next)
    const search = next.toString()
    pending = search ? `?${search}` : ''
    queueMicrotask(() => (pending = null))
    void ref.current({ pathname: window.location.pathname, search: pending, hash: window.location.hash }, { replace: opts.replace, state: opts.state, preventScrollReset: true })
  }, [])
}

function read(spec: ParamSpec, raw: string | null): string | number | boolean {
  switch (spec.kind) {
    case 'text':
      return (raw ?? spec.default ?? '').slice(0, spec.max ?? 200)
    case 'choice':
      return raw !== null && spec.options.includes(raw) ? raw : spec.default
    case 'int': {
      const n = raw === null ? NaN : Number(raw)
      return Number.isInteger(n) && n >= (spec.min ?? 1) && n <= (spec.max ?? 10_000) ? n : spec.default
    }
    case 'bool':
      return raw === null ? (spec.default ?? false) : raw === '1' || raw === 'true'
  }
}

const isDefault = (spec: ParamSpec, v: unknown) =>
  spec.kind === 'text' ? v === (spec.default ?? '') : spec.kind === 'bool' ? v === (spec.default ?? false) : v === spec.default

/** Read and write a set of URL parameters. `set` takes a partial update. */
export function useUrlState<S extends Schema>(schema: S) {
  const [params] = useSearchParams()
  const write = useWriteParams()
  const location = useLocation()
  const stateRef = useRef(location.state)
  stateRef.current = location.state
  const specRef = useRef(schema)
  specRef.current = schema

  const raw = Object.keys(schema).map((k) => params.get(k) ?? '\u0000').join('\u0001')
  const value = useMemo(() => {
    const out: Record<string, unknown> = {}
    for (const [k, spec] of Object.entries(specRef.current)) out[k] = read(spec, params.get(k))
    return out as UrlState<S>
    // eslint-disable-next-line react-hooks/exhaustive-deps -- recomputed when these params change
  }, [raw])

  const set = useCallback(
    (patch: Partial<UrlState<S>>, opts: { push?: boolean } = {}) => {
      const keys = Object.keys(patch)
      const spec = specRef.current
      const push = opts.push ?? keys.some((k) => (spec[k] as { push?: boolean } | undefined)?.push)
      write(
        (next) => {
          for (const k of keys) {
            const v = (patch as Record<string, unknown>)[k]
            if (spec[k] && isDefault(spec[k], v)) next.delete(k)
            else if (spec[k]?.kind === 'bool') next.set(k, v ? '1' : '0')
            else next.set(k, String(v))
          }
          // a new search or filter starts again from the first page of results
          if (keys.some((k) => !PAGE_KEYS.has(k))) for (const p of PAGE_KEYS) if (spec[p] && !keys.includes(p)) next.delete(p)
        },
        // keep where the visit came from (the "Back" link depends on it)
        { replace: !push, state: stateRef.current },
      )
    },
    [write],
  )

  /** Everything back to its default (the parameters this hook owns; others stay). */
  const reset = useCallback(() => {
    // filters only: the tab (and other push keys) stays, and clearing replaces the entry
    const blank: Record<string, unknown> = {}
    for (const [k, spec] of Object.entries(specRef.current)) if (!(spec as { push?: boolean }).push) blank[k] = read(spec, null)
    set(blank as Partial<UrlState<S>>, { push: false })
  }, [set])

  const changed = Object.entries(schema).some(([k, spec]) => !isDefault(spec, (value as Record<string, unknown>)[k]))
  return { value, set, reset, changed }
}

/**
 * A search box backed by `?name=`: the box answers every key at once, the address (and
 * so the request) follows a moment after typing stops, replacing the history entry.
 * When the address changes by itself (Back, "Clear"), the box follows it.
 */
export function useUrlSearch(name = 'q', delay = 300): [string, (v: string) => void, string] {
  const [params] = useSearchParams()
  const write = useWriteParams()
  const location = useLocation()
  const url = params.get(name) ?? ''
  const [text, setText] = useState(url)
  const pending = useRef<ReturnType<typeof setTimeout>>(undefined)
  const sent = useRef(url)
  const stateRef = useRef(location.state)
  stateRef.current = location.state

  // the address changed from outside (Back, "Clear", a link): show it
  useEffect(() => {
    if (url !== sent.current) {
      sent.current = url
      clearTimeout(pending.current)
      setText(url)
    }
  }, [url])

  useEffect(() => () => clearTimeout(pending.current), [])

  const onChange = useCallback(
    (v: string) => {
      setText(v)
      clearTimeout(pending.current)
      // what the address held when typing started: if something else changes it meanwhile
      // (e.g. "Clear filters"), that wins and this late search is dropped
      const base = new URLSearchParams(window.location.search).get(name) ?? ''
      pending.current = setTimeout(() => {
        const now = new URLSearchParams(window.location.search).get(name) ?? ''
        if (now !== base) return setText(now)
        const q = v.trim() ? v : ''
        sent.current = q
        write(
          (next) => {
            if (q) next.set(name, q.slice(0, 200))
            else next.delete(name)
            for (const p of PAGE_KEYS) next.delete(p)
          },
          { replace: true, state: stateRef.current },
        )
      }, delay)
    },
    [name, delay, write],
  )
  return [text, onChange, url]
}
