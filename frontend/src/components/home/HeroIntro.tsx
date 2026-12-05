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
/** Fired by the header's section links (Offers, Courses...): the visitor wants that section. */
export const SKIP_INTRO_EVENT = 'learnhub:skip-intro'
export const skipHeroIntro = () => window.dispatchEvent(new Event(SKIP_INTRO_EVENT))

/** Play before the public homepage on every visit or refresh, unless motion is reduced. */
// Once per page load: a refresh plays it again, but clicking the logo (client-side
// navigation back to /) goes straight to the homepage.
let playedThisLoad = false

export function HeroIntro() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const closeTimer = useRef<number | undefined>(undefined)
  const closingRef = useRef(false)
  // A link to a section (/#sales, /#courses...) means the visitor wants that section, not the clip.
  const [active, setActive] = useState(() => {
    const play = !playedThisLoad && !reducedMotion() && window.location.hash.length <= 1
    playedThisLoad = true
    return play
  })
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

  // Offers / Courses / Instructors clicked while the clip plays: step aside at once.
  useEffect(() => {
    if (!active) return
    const skip = () => setActive(false)
    const onHash = () => window.location.hash.length > 1 && skip()
    window.addEventListener(SKIP_INTRO_EVENT, skip)
    window.addEventListener('hashchange', onHash)
    return () => {
      window.removeEventListener(SKIP_INTRO_EVENT, skip)
      window.removeEventListener('hashchange', onHash)
    }
  }, [active])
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
      aria-label="LearnHub introduction"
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
