/**
 * Scroll helpers (anchors, back/forward restore, scroll to top). Smooth wheel scrolling
 * (Lenis) is switched off, so `lenis` stays null and every helper scrolls natively.
 */
import type Lenis from 'lenis'

// Kept so the helpers would use Lenis again if smooth scrolling were ever turned back on.
const lenis = null as Lenis | null

/** Jump to the top of the page at once (no animation) — used on navigation so a new
 * route opens at its top. Goes through Lenis when it's running, else native. */
export function scrollToTopInstant() {
  if (lenis) {
    // force: Lenis may still believe it is at the top when the page was scrolled another
    // way (keyboard, scrollbar, a script), and would skip the jump
    lenis.resize()
    lenis.scrollTo(0, { immediate: true, force: true })
    if (window.scrollY !== 0) window.scrollTo(0, 0)
    return
  }
  window.scrollTo(0, 0)
}

/** Jump to a given Y position at once (no animation) — used to restore the scroll
 * position on Back/Forward navigation. Goes through Lenis when it's running, else native. */
export function scrollToInstant(y: number) {
  if (lenis) {
    // Lenis caches the page height; after a page swap it can still hold the previous
    // (shorter) page's limit and would stop short, so measure again first
    lenis.resize()
    lenis.scrollTo(y, { immediate: true, force: true })
    return
  }
  window.scrollTo(0, y)
}

/** Smooth-scroll to an element (or the top), honouring the sticky header offset. */
export function smoothScrollTo(target: Element | number, offset = -72) {
  if (lenis) {
    lenis.scrollTo(target as HTMLElement, { offset })
    return
  }
  if (typeof target === 'number') window.scrollTo({ top: target, behavior: 'smooth' })
  else target.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

/**
 * Smooth-scroll to a section by id and *stay locked on it* while the page settles.
 * Sections above the target (e.g. the async course lists) can grow after the first
 * scroll and shove the target away, which used to land you on the wrong section. So
 * we wait for the section to exist, then re-aim a few times over ~1s. Any real user
 * scroll (wheel / touch / arrow keys) cancels it immediately, so it never fights you.
 * Returns a cleanup function.
 */
export function scrollToAnchor(id: string): () => void {
  let cancelled = false
  let timer: ReturnType<typeof setTimeout>

  const cancel = () => {
    cancelled = true
    clearTimeout(timer)
    window.removeEventListener('wheel', cancel)
    window.removeEventListener('touchmove', cancel)
    window.removeEventListener('keydown', cancel)
  }
  window.addEventListener('wheel', cancel, { passive: true })
  window.addEventListener('touchmove', cancel, { passive: true })
  window.addEventListener('keydown', cancel)

  // Re-aim at these elapsed times (ms); the gaps cover async content loading in.
  const marks = [0, 150, 400, 750, 1100]
  let i = 0
  let waited = 0

  const step = () => {
    if (cancelled) return
    const el = document.getElementById(id)
    if (!el) {
      // section not mounted yet (navigated in from another page): keep waiting
      if ((waited += 100) > 3000) return cancel()
      timer = setTimeout(step, 100)
      return
    }
    smoothScrollTo(el)
    i += 1
    if (i < marks.length) {
      timer = setTimeout(step, marks[i]! - marks[i - 1]!)
    } else {
      cancel()
    }
  }
  step()
  return cancel
}

/** Smooth (eased) wheel scrolling is switched off: it made the site feel heavy. The page
 *  scrolls natively; the helpers above fall back to native scrolling when Lenis is not
 *  running, so anchors, back/forward and scroll-to-top keep working. */
export function SmoothScroll() {
  return null
}
