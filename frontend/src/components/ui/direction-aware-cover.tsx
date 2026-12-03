import { type ReactNode, useRef } from 'react'

import { cn } from '@/lib/cn'
import { reducedMotion } from '@/lib/motion'

type Side = 'top' | 'right' | 'bottom' | 'left'
const OFF: Record<Side, string> = {
  top: 'translate3d(0,-100%,0)',
  right: 'translate3d(100%,0,0)',
  bottom: 'translate3d(0,100%,0)',
  left: 'translate3d(-100%,0,0)',
}

/**
 * Direction-aware hover on a cover image: a dark layer slides in from the side the pointer
 * came in from, and leaves towards the side it went out. Pointer devices only (a tap on a
 * phone just follows the link); reduced motion fades it instead of sliding. The layer only
 * repeats details already on the card, so it is hidden from screen readers. Styles are set
 * on the layer directly, so hovering never re-renders the card.
 */
export function DirectionAwareCover({ children, overlay, className }: { children: ReactNode; overlay: ReactNode; className?: string }) {
  const box = useRef<HTMLDivElement>(null)
  const layer = useRef<HTMLDivElement>(null)

  const sideOf = (e: React.MouseEvent): Side => {
    const r = box.current!.getBoundingClientRect()
    const x = (e.clientX - r.left - r.width / 2) / (r.width / 2)
    const y = (e.clientY - r.top - r.height / 2) / (r.height / 2)
    if (Math.abs(x) > Math.abs(y)) return x > 0 ? 'right' : 'left'
    return y > 0 ? 'bottom' : 'top'
  }

  const enter = (e: React.MouseEvent) => {
    const el = layer.current
    if (!el || !box.current || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return
    if (reducedMotion()) {
      el.style.transition = 'opacity 200ms ease-out'
      el.style.transform = 'none'
      el.style.opacity = '1'
      return
    }
    // Jump to the entry side with no transition, then slide in.
    el.style.transition = 'none'
    el.style.transform = OFF[sideOf(e)]
    el.style.opacity = '1'
    void el.offsetWidth
    el.style.transition = 'transform 300ms cubic-bezier(0.2, 0.8, 0.2, 1)'
    el.style.transform = 'translate3d(0,0,0)'
  }

  const leave = (e: React.MouseEvent) => {
    const el = layer.current
    if (!el || !box.current) return
    if (reducedMotion()) {
      el.style.opacity = '0'
      return
    }
    el.style.transition = 'transform 260ms cubic-bezier(0.4, 0, 0.6, 1)'
    el.style.transform = OFF[sideOf(e)]
  }

  return (
    <div ref={box} onMouseEnter={enter} onMouseLeave={leave} className={cn('relative overflow-hidden', className)}>
      {children}
      <div
        ref={layer}
        aria-hidden
        className="pointer-events-none absolute inset-0 flex flex-col justify-end bg-gradient-to-t from-black/75 via-black/45 to-black/20 p-5 text-white opacity-0 will-change-transform"
        style={{ transform: OFF.bottom }}
      >
        {overlay}
      </div>
    </div>
  )
}
