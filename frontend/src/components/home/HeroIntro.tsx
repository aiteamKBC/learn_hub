import { useCallback, useEffect, useRef, useState } from 'react'

import { useMe } from '@/features/identity/auth'
import { cn } from '@/lib/cn'
import { hasSeenHeroIntro, markHeroIntroSeen } from '@/lib/hero-intro'
import { reducedMotion } from '@/lib/motion'

// A short ending clip that lands on the homepage hero's first frame, so the hand-off is
// a cut rather than a dissolve. Played whole, from the start.
// Packaged locally so it starts instantly on every refresh, with no dependency on a CDN.
// Swap this for a new clip by dropping the file in /public and pointing here.
const INTRO_VIDEO = '/hero-intro.webm'
// Quick enough to feel like an instant cut, long enough to avoid a hard flash as the
// last video frame hands over to the hero section behind it.
const FADE_MS = 200

// TEMPORARY (preview): play the intro on every visit/refresh, ignoring both the
// "already seen" memory and the OS reduced-motion setting, so it can be reviewed.
// Set back to false for the one-time, motion-respecting launch behaviour.
const PREVIEW_ALWAYS = true

// HOLD ON MOBILE (per the user's request): the intro is paused on phones/tablets (below the
// lg breakpoint, 1024px — the same split the hero uses) and plays on desktop only. To let it
// play on mobile again, set this back to false.
const HOLD_ON_MOBILE = true

/** True on phones/tablets (viewport below the lg breakpoint used by the hero). */
function isMobileViewport() {
  return typeof window !== 'undefined' && window.matchMedia('(max-width: 1023px)').matches
}

/** A short, one-time brand intro shown only before the public homepage. */
export function HeroIntro() {
  const { data: me, isLoading } = useMe()
  if (isLoading) return null
  // Held back on mobile until the user asks to turn it on; desktop is unchanged.
  if (HOLD_ON_MOBILE && isMobileViewport()) return null
  return <HeroIntroMedia viewerId={me?.id ?? 'guest'} />
}

function HeroIntroMedia({ viewerId }: { viewerId: string }) {
  const [shouldShow] = useState(() => PREVIEW_ALWAYS || (!reducedMotion() && !hasSeenHeroIntro(viewerId)))
  const videoRef = useRef<HTMLVideoElement>(null)
  const fallbackTimer = useRef<number | undefined>(undefined)
  const [active, setActive] = useState(shouldShow)
  const [closing, setClosing] = useState(false)
  const [ready, setReady] = useState(false)
  const [remaining, setRemaining] = useState<number | null>(null)

  const close = useCallback(() => {
    setClosing((alreadyClosing) => {
      if (alreadyClosing) return true
      window.clearTimeout(fallbackTimer.current)
      markHeroIntroSeen(viewerId)
      window.setTimeout(() => setActive(false), FADE_MS)
      return true
    })
  }, [viewerId])

  // Reduced-motion visitors never receive autoplay, and the decision is remembered.
  useEffect(() => {
    if (!shouldShow) markHeroIntroSeen(viewerId)
  }, [shouldShow, viewerId])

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

  // Safety net only for media that never loads/decodes. It must outlast the clip itself,
  // so once we know the real duration we extend it to just past the end (onEnded is what
  // normally closes the intro). Starts generous in case metadata never arrives.
  useEffect(() => {
    if (!active) return
    fallbackTimer.current = window.setTimeout(close, 25_000)
    return () => window.clearTimeout(fallbackTimer.current)
  }, [active, close])

  if (!active) return null

  const beginPlayback = () => {
    const video = videoRef.current
    if (!video) return
    setReady(true)
    void video.play().catch(close)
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
            // Push the safety net to just past the real end so it never cuts the clip short.
            window.clearTimeout(fallbackTimer.current)
            fallbackTimer.current = window.setTimeout(close, (video.duration + 3) * 1000)
          }
          beginPlayback()
        }}
        onCanPlay={beginPlayback}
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
