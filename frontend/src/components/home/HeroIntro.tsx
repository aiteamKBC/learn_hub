import { useCallback, useEffect, useRef, useState } from 'react'

import { cn } from '@/lib/cn'
import { reducedMotion } from '@/lib/motion'

// A short ending clip that lands on the homepage hero's first frame, so the hand-off is
// a cut rather than a dissolve. Played whole, from the start.
// Packaged locally, with no dependency on a CDN.
// Swap this for a new clip by dropping the file in /public and pointing here.
const INTRO_VIDEO = '/hero-intro.webm'
// Quick enough to feel like an instant cut, long enough to avoid a hard flash as the
// last video frame hands over to the hero section behind it.
const FADE_MS = 200

// PREVIEW: play the intro on every visit/refresh, ignoring the OS reduced-motion setting,
// so it can be reviewed. Set back to false for the one-time, motion-respecting launch.
const PREVIEW_ALWAYS = true

// HOLD ON MOBILE (per the user's request): the intro is paused on phones/tablets (below the
// lg breakpoint, 1024px — the same split the hero uses) and plays on desktop only. To let it
// play on mobile again, set this back to false.
const HOLD_ON_MOBILE = true

/** True on phones/tablets (viewport below the lg breakpoint used by the hero). */
function isMobileViewport() {
  return typeof window !== 'undefined' && window.matchMedia('(max-width: 1023px)').matches
}

// The intro belongs to opening the site, not to moving around it: it plays only when the
// browser itself loaded the home page (opening the link or refreshing). Clicking the logo
// or a nav link later brings you home in-app, and the intro stays away.
// This flag lives for the life of the page, so a refresh resets it.
let introUsed = false

/** True when this browser page load (not an in-app navigation) started on the home page. */
function loadedOnHome() {
  try {
    const entry = performance.getEntriesByType('navigation')[0]
    if (entry) return new URL(entry.name).pathname === '/'
  } catch {
    // Older browsers: fall through to the once-per-load flag alone.
  }
  return true
}

/** A short brand intro shown before the public homepage. Held back on phones/tablets. */
export function HeroIntro() {
  // The first home render of this page load uses up the intro, even when it is held back
  // on a small screen, so widening the window and coming home later can't start it.
  useEffect(() => {
    introUsed = true
  }, [])
  // Held back on mobile until the user asks to turn it on; desktop is unchanged.
  if (HOLD_ON_MOBILE && isMobileViewport()) return null
  return <HeroIntroMedia />
}

function HeroIntroMedia() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const closeTimer = useRef<number | undefined>(undefined)
  const closingRef = useRef(false)
  // Read before HeroIntro's effect marks it used (render runs before effects), so the
  // first home render of a page load still gets the intro.
  const [active, setActive] = useState(() => !introUsed && loadedOnHome() && (PREVIEW_ALWAYS || !reducedMotion()))
  const [closing, setClosing] = useState(false)
  const [ready, setReady] = useState(false)
  const [remaining, setRemaining] = useState<number | null>(null)

  const close = useCallback(() => {
    if (closingRef.current) return
    closingRef.current = true
    setClosing(true)
    videoRef.current?.pause()
    closeTimer.current = window.setTimeout(() => setActive(false), FADE_MS)
  }, [])

  useEffect(() => () => window.clearTimeout(closeTimer.current), [])

  // Escape and Enter both dismiss the intro immediately.
  useEffect(() => {
    if (!active) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' || event.key === 'Enter') {
        event.preventDefault()
        close()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [active, close])

  // Keep the homepage fixed behind the full-screen intro without changing scrollbar width.
  useEffect(() => {
    if (!active) return
    const block = (event: Event) => event.preventDefault()
    window.addEventListener('wheel', block, { passive: false })
    window.addEventListener('touchmove', block, { passive: false })
    return () => {
      window.removeEventListener('wheel', block)
      window.removeEventListener('touchmove', block)
    }
  }, [active])

  // Watch actual playback progress, including stalls after a successful start. A
  // frozen frame must not block the whole site for the duration of the clip.
  useEffect(() => {
    if (!active) return
    let previousTime = 0
    let lastProgress = performance.now()
    const timer = window.setInterval(() => {
      const currentTime = videoRef.current?.currentTime ?? 0
      const now = performance.now()
      if (document.hidden || currentTime > previousTime + 0.02) lastProgress = now
      previousTime = currentTime
      if (now - lastProgress >= 6000) close()
    }, 500)
    return () => window.clearInterval(timer)
  }, [active, close])

  if (!active) return null

  const beginPlayback = () => {
    const video = videoRef.current
    if (!video) return
    if (video.paused && !closingRef.current) void video.play().catch(close)
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Evidrise introduction"
      className={cn(
        'fixed inset-0 z-[100] flex items-center justify-center overflow-hidden bg-[#111a24] transition-opacity ease-out',
        closing ? 'pointer-events-none opacity-0' : 'opacity-100',
      )}
      style={{ transitionDuration: `${FADE_MS}ms` }}
    >
      <video
        ref={videoRef}
        muted
        autoPlay
        playsInline
        preload="auto"
        onLoadedMetadata={() => {
          const video = videoRef.current
          if (!video) return
          if (Number.isFinite(video.duration)) {
            setRemaining(Math.max(1, Math.ceil(video.duration)))
          }
          beginPlayback()
        }}
        onCanPlay={beginPlayback}
        onPlaying={() => setReady(true)}
        onTimeUpdate={() => {
          const video = videoRef.current
          if (!video || !Number.isFinite(video.duration)) return
          setRemaining(Math.max(0, Math.ceil(video.duration - video.currentTime)))
        }}
        onEnded={close}
        onError={close}
        className={cn('absolute inset-0 size-full object-cover object-center transition-opacity duration-300 ease-out', ready ? 'opacity-100' : 'opacity-0')}
      >
        <source src={INTRO_VIDEO} type="video/webm" />
      </video>

      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[rgba(12,21,31,0.28)]" />
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(90%_70%_at_82%_10%,rgba(0,0,0,0.42),transparent_60%)]" />

      <button
        type="button"
        autoFocus
        onClick={close}
        className="absolute top-4 right-4 inline-flex h-12 items-center gap-3 rounded-full border border-white/30 bg-[#111a24]/65 px-4 text-sm font-semibold text-white shadow-xl backdrop-blur-md transition-colors hover:bg-[#111a24]/85 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white sm:top-6 sm:right-6"
      >
        {remaining != null ? (
          <>
            <span className="font-bold text-primary tabular" aria-live="polite">
              ({remaining}s)
            </span>
            <span aria-hidden className="h-5 w-px bg-white/25" />
          </>
        ) : null}
        <span>Skip</span>
      </button>
    </div>
  )
}
