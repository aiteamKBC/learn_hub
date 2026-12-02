/**
 * The one owner of scroll position on navigation (window and inner panels).
 *
 *  - Back/Forward (POP): put the visit back where it was, once its content is ready.
 *  - A new page (PUSH/REPLACE to another path): open at the top, or at `#anchor`.
 *  - Same page, only the query changed (a filter, a tab, a search): leave the scroll
 *    alone, so the page never jumps while you work in it.
 *
 * "Ready" means the page is tall enough for the saved position and nothing on it is
 * still loading (`aria-busy="true"`, which every skeleton sets). It is driven by layout
 * changes (ResizeObserver + MutationObserver), not fixed delays. Any scroll the person
 * starts themselves (wheel, touch, keys, pointer) cancels it at once. If the content got
 * shorter (an item was removed), it lands at the nearest valid position (the bottom).
 */
import { type RefObject, useEffect, useRef } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

import { readScroll, saveScroll } from './nav-memory'
import { scrollToInstant, scrollToTopInstant } from './smooth-scroll'

// a hard stop only: a slow first load (reload, cold API) can take several seconds, and any
// scroll by the person cancels at once, so waiting longer never fights them
const GIVE_UP_MS = 15000
/** how long the page must stay unchanged before a shorter page counts as final */
const SETTLED_MS = 700

type Target = {
  /** current position and the furthest it can go */
  get: () => { y: number; max: number }
  set: (y: number) => void
  /** what to watch for size changes */
  observe: Element
}

export const windowTarget = (): Target => ({
  get: () => ({ y: window.scrollY, max: document.documentElement.scrollHeight - window.innerHeight }),
  set: (y) => scrollToInstant(y),
  observe: document.body,
})

export const elementTarget = (el: HTMLElement): Target => ({
  get: () => ({ y: el.scrollTop, max: el.scrollHeight - el.clientHeight }),
  set: (y) => {
    el.scrollTop = y
  },
  observe: el,
})

const loading = () => !!document.querySelector('[aria-busy="true"]')

/** Scroll `t` to `y` as soon as the content allows it. Returns a cancel function. */
export function restoreWhenReady(t: Target, y: number, onDone?: () => void): () => void {
  let done = false
  let frame = 0
  let quiet: ReturnType<typeof setTimeout> | undefined
  let lastChange = performance.now()
  const stop = () => {
    if (done) return
    done = true
    cancelAnimationFrame(frame)
    clearTimeout(quiet)
    ro.disconnect()
    mo.disconnect()
    USER_EVENTS.forEach((e) => window.removeEventListener(e, stop, true))
    clearTimeout(limit)
    onDone?.()
  }
  const attempt = () => {
    frame = 0
    if (done) return
    const { max } = t.get()
    const busy = loading()
    if (max >= y) {
      t.set(y)
      if (!busy && Math.abs(t.get().y - y) <= 2) stop()
      return
    }
    if (busy) return
    // Shorter than before and nothing says "loading": wait until the page has stopped
    // changing for a moment (sections without a skeleton may still be arriving), then
    // land at the nearest valid position (the content really did get shorter).
    const idle = performance.now() - lastChange
    clearTimeout(quiet)
    if (idle >= SETTLED_MS) {
      t.set(Math.max(0, max))
      stop()
    } else quiet = setTimeout(schedule, SETTLED_MS - idle)
  }
  const schedule = () => {
    if (!frame) frame = requestAnimationFrame(attempt)
  }
  const changed = () => ((lastChange = performance.now()), schedule())
  const ro = new ResizeObserver(changed)
  ro.observe(t.observe)
  // loading flags flip without a size change: watch them too
  const mo = new MutationObserver(changed)
  mo.observe(document.body, { subtree: true, attributes: true, attributeFilter: ['aria-busy'], childList: true })
  USER_EVENTS.forEach((e) => window.addEventListener(e, stop, { capture: true, passive: true }))
  const limit = setTimeout(() => (attempt(), stop()), GIVE_UP_MS)
  schedule()
  return stop
}

/** Things only a person does: any of them means "leave the scroll to me". */
const USER_EVENTS = ['wheel', 'touchstart', 'keydown', 'pointerdown'] as const

/** Scroll to the element with this id when it appears (links like /page#section). */
export function scrollToHashWhenReady(id: string): () => void {
  let done = false
  const tryIt = () => {
    const el = document.getElementById(decodeURIComponent(id))
    if (!el) return false
    el.scrollIntoView({ block: 'start' })
    return true
  }
  if (tryIt()) return () => {}
  const mo = new MutationObserver(() => {
    if (!done && tryIt()) stop()
  })
  const stop = () => {
    done = true
    mo.disconnect()
    clearTimeout(t)
  }
  mo.observe(document.body, { subtree: true, childList: true })
  const t = setTimeout(stop, GIVE_UP_MS)
  return stop
}

// ---------------------------------------------------------------- hooks

/** The router keeps each entry's key in history.state. */
const onEntry = (key: string) => {
  const k = (window.history.state as { key?: string } | null)?.key
  return k === undefined || k === key
}

/** Mounted once (SiteRoot): the window's scroll for every page. */
export function useWindowScrollRestoration() {
  const { pathname, hash, key, state } = useLocation()
  const nav = useNavigationType()
  const lastPath = useRef<string | null>(null)

  useEffect(() => {
    if ('scrollRestoration' in history) history.scrollRestoration = 'manual' // we do it, the browser doesn't
  }, [])

  // keep this visit's position up to date while it is on screen
  useEffect(() => {
    // only while this entry is the one in the address: when the next page renders shorter,
    // the browser clamps the scroll before React swaps listeners, and that must not count
    const save = () => onEntry(key) && saveScroll(key, 'window', window.scrollY)
    window.addEventListener('scroll', save, { passive: true })
    return () => window.removeEventListener('scroll', save)
  }, [key])

  useEffect(() => {
    const samePage = lastPath.current === pathname
    lastPath.current = pathname
    if (nav === 'POP') {
      const y = readScroll(key, 'window')
      if (y !== undefined) return restoreWhenReady(windowTarget(), y)
      if (!samePage && !hash) scrollToTopInstant()
      return
    }
    // the home page runs its own section scrolling (smooth, re-aimed while lists load)
    if (hash && pathname !== '/') return scrollToHashWhenReady(hash.slice(1))
    if (hash) return
    if (samePage || (state as { keepScroll?: boolean } | null)?.keepScroll) return // a filter or tab changed
    scrollToTopInstant()
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one decision per history entry
  }, [key])
}

/**
 * An inner scroll area (a sidebar, a panel with its own scrollbar) that keeps its place
 * for each visit, like the window does. `area` names it; unique on the page.
 */
export function useScrollMemory<T extends HTMLElement>(area: string): RefObject<T | null> {
  const ref = useRef<T>(null)
  const { key } = useLocation()
  const nav = useNavigationType()
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const save = () => onEntry(key) && saveScroll(key, area, el.scrollTop)
    el.addEventListener('scroll', save, { passive: true })
    let stop = () => {}
    if (nav === 'POP') {
      const y = readScroll(key, area)
      if (y !== undefined) stop = restoreWhenReady(elementTarget(el), y)
    } else save() // a new visit starts from wherever the panel is now
    return () => (el.removeEventListener('scroll', save), stop())
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per history entry
  }, [key, area])
  return ref
}

/** After moving to another page of results: bring the top of the results into view
 * (only if it is above the screen), and keep keyboard focus on it. */
export function scrollToResults(el: HTMLElement | null) {
  if (!el) return
  if (el.getBoundingClientRect().top < 0) el.scrollIntoView({ block: 'start' })
  if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1')
  el.focus({ preventScroll: true })
}
