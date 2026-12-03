/**
 * Shared artwork for the light home-page sections, so sections that share a look stay
 * identical. Each one is absolutely positioned and decorative: put it first inside a
 * `relative overflow-hidden` section and give the content after it `relative`.
 */

import { useId } from 'react'

// Charcoal-to-peach dusk with a glowing curve on the left and two arch outlines on the right,
// packaged locally (no CDN). The supplied artwork's dot grid and rounded white corners were
// removed when it was exported (1608x877). Smooth gradients block up under WebP's halved
// colour detail, so it ships as AVIF with full colour (37 KB) and a 4:4:4 JPEG fallback.
const PAPER_DUNES_AVIF = '/art/programmes-dusk.avif'
const PAPER_DUNES_SRC = '/art/programmes-dusk.jpg'

/** Charcoal-to-peach with glowing arches (Programmes). Dark artwork, so the section's heading
 * is white. Dark mode only adds a light shade so it sits with the darker page. */
export function PaperDunesBackdrop() {
  return (
    <>
      <picture>
        <source srcSet={PAPER_DUNES_AVIF} type="image/avif" />
        <img
          src={PAPER_DUNES_SRC}
          alt=""
          aria-hidden
          width={1608}
          height={877}
          loading="lazy"
          decoding="async"
          className="pointer-events-none absolute inset-0 size-full object-cover object-center"
        />
      </picture>
      <div aria-hidden className="pointer-events-none absolute inset-0 hidden bg-black/25 dark:block" />
    </>
  )
}

/**
 * The same dusk artwork as Programmes, for another dark panel (Why LearnHub). `position` picks
 * the crop so two panels using it do not look identical. Below lg the heading sits on top of a
 * tall panel, so a charcoal wash keeps the white heading readable there.
 */
export function DuskBackdrop({ position = 'object-center' }: { position?: string }) {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      <picture>
        <source srcSet={PAPER_DUNES_AVIF} type="image/avif" />
        <img src={PAPER_DUNES_SRC} alt="" width={1608} height={877} loading="lazy" decoding="async" className={`absolute inset-0 size-full object-cover ${position}`} />
      </picture>
      <div className="absolute inset-0 bg-gradient-to-b from-[#2a2f36]/80 via-[#2a2f36]/40 via-45% to-transparent to-70% lg:hidden" />
      {/* lg only: the panel is taller there, so the glowing curve crosses the heading; dim it */}
      <div className="absolute inset-0 hidden bg-gradient-to-r from-[#2a2f36]/70 via-[#2a2f36]/35 via-35% to-transparent to-55% lg:block xl:hidden" />
      <div className="absolute inset-0 hidden bg-black/25 dark:block" />
    </div>
  )
}

/**
 * Charcoal-to-peach panel (Why LearnHub): charcoal on the left for the white heading, warming
 * to peach on the right behind the figures card, with a soft diagonal sweep and two large arch
 * outlines in the right corner. Dark mode deepens the warm side. Put it inside a rounded panel.
 * Below lg the heading sits above the card, so the warm-up runs top to bottom instead (charcoal
 * behind the heading, peach behind the card) and the arches are left out.
 */
export function CharcoalArchBackdrop() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      <div className="absolute inset-0 bg-[linear-gradient(180deg,#2a2f36_0%,#30353c_42%,#6f655f_66%,#c9a68d_86%,#f2d6bf_100%)] lg:bg-[linear-gradient(100deg,#2a2f36_0%,#30353c_32%,#6f655f_56%,#c9a68d_78%,#f2d6bf_100%)] dark:bg-[linear-gradient(180deg,#1d2127_0%,#23272d_46%,#4a423c_70%,#8a6a52_90%,#a57d5f_100%)] lg:dark:bg-[linear-gradient(100deg,#1d2127_0%,#23272d_36%,#4a423c_62%,#8a6a52_86%,#a57d5f_100%)]" />
      <div className="absolute inset-0 hidden bg-[radial-gradient(45%_70%_at_95%_15%,rgba(255,232,212,0.65),transparent_70%)] lg:block dark:bg-[radial-gradient(45%_70%_at_95%_15%,rgba(255,200,160,0.12),transparent_70%)]" />
      <svg className="absolute inset-0 hidden size-full lg:block" viewBox="0 0 1200 500" preserveAspectRatio="xMaxYMid slice" fill="none">
        {/* soft diagonal sweep under the heading */}
        <path d="M0 430 C 260 330, 520 290, 760 330 C 900 352, 1040 420, 1200 500 L0 500 Z" className="fill-white/[0.05]" />
        <path d="M0 430 C 260 330, 520 290, 760 330 C 900 352, 1040 420, 1200 500" className="stroke-white/15" strokeWidth="1" vectorEffect="non-scaling-stroke" />
        {/* two arch outlines in the right corner, the outer one a soft thick band */}
        <path d="M1000 520 V 230 A 150 150 0 0 1 1300 230 V 520" className="stroke-white/20" strokeWidth="26" />
        <path d="M1060 520 V 260 A 95 95 0 0 1 1250 260 V 520" className="stroke-white/25" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      </svg>
    </div>
  )
}

/** Concentric orange rings in the top-right corner, on a `bg-surface-2` section (Categories, Courses). */
export function RingsBackdrop() {
  return (
    <svg aria-hidden className="pointer-events-none absolute -top-24 right-[-10%] h-[520px] w-[520px] text-primary/15" viewBox="0 0 520 520" fill="none">
      {[80, 140, 200, 258].map((r) => (
        <circle key={r} cx="320" cy="200" r={r} stroke="currentColor" strokeWidth="1" />
      ))}
    </svg>
  )
}

/**
 * Dark section artwork, shared by Offers (bundles), Programmes and Why LearnHub: full-bleed layered dune-waves forming
 * one broad valley (high on the left, dipping centre, rising to the right). Each crest catches
 * a faint top sheen; a thin glowing orange rim runs along the rising right crest. Soft light
 * grazes the top-left and a warm glow sits in the top-right. Sits on a `bg-[#1e252d]` section;
 * gradient ids come from useId so two copies on one page never clash.
 */
export function DuneBackdrop() {
  const id = useId()
  const rim = `${id}-rim`
  const atmo = `${id}-atmo`
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
      {/* Atmospheric lighting — soft cool sheen top-left, warm glow top-right. */}
      <div className="absolute -top-40 -left-32 size-[560px] rounded-full bg-white/[0.035] blur-[130px]" />
      <div className="absolute -top-32 -right-24 size-[520px] rounded-full bg-primary/20 blur-[150px]" />
      <div className="absolute top-1/3 -right-12 hidden size-[260px] rounded-full bg-primary/10 blur-[120px] sm:block" />
      <svg viewBox="0 0 1440 760" preserveAspectRatio="xMidYMax slice" fill="none" className="absolute inset-0 h-full w-full">
        <defs>
          <linearGradient id={rim} x1="0" y1="0" x2="1440" y2="0" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="var(--color-primary)" stopOpacity="0" />
            <stop offset="0.06" stopColor="var(--color-primary)" stopOpacity="0.26" />
            <stop offset="0.35" stopColor="var(--color-primary)" stopOpacity="0.32" />
            <stop offset="0.60" stopColor="var(--color-primary)" stopOpacity="0.44" />
            <stop offset="0.84" stopColor="var(--color-primary)" stopOpacity="0.95" />
            <stop offset="0.94" stopColor="var(--color-primary)" stopOpacity="0.4" />
            <stop offset="1" stopColor="var(--color-primary)" stopOpacity="0" />
          </linearGradient>
          <radialGradient id={atmo} cx="0.5" cy="0" r="0.8">
            <stop offset="0" stopColor="#2c3641" stopOpacity="0.35" />
            <stop offset="1" stopColor="#1e252d" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect x="0" y="0" width="1440" height="760" fill={`url(#${atmo})`} />
        {/* layered dune-waves — back bands sit lighter (lit), front bands darker, for depth */}
        <path d="M-60 330 C 240 322 470 420 720 498 C 930 562 1095 566 1270 506 C 1352 478 1414 450 1500 430 L1500 760 L-60 760 Z" fill="#2e3843" opacity="0.7" />
        <path d="M-60 388 C 240 380 470 478 720 556 C 930 620 1095 624 1270 564 C 1352 536 1414 508 1500 488 L1500 760 L-60 760 Z" fill="#242d37" />
        <path d="M-60 450 C 240 442 470 540 720 618 C 930 682 1095 686 1270 626 C 1352 598 1414 570 1500 550 L1500 760 L-60 760 Z" fill="#181f27" />
        <path d="M-60 512 C 240 504 470 602 720 680 C 930 744 1095 748 1270 688 C 1352 660 1414 632 1500 612 L1500 760 L-60 760 Z" fill="#0d1218" />
        {/* faint top sheen along two crests, catching the light */}
        <path d="M-60 330 C 240 322 470 420 720 498 C 930 562 1095 566 1270 506 C 1352 478 1414 450 1500 430" className="stroke-white/[0.06]" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M-60 450 C 240 442 470 540 720 618 C 930 682 1095 686 1270 626 C 1352 598 1414 570 1500 550" className="stroke-white/[0.028]" strokeWidth="1.5" strokeLinecap="round" />
        {/* orange rim-light on the 2nd crest: wide blurred glow, then a crisp bright line, brightest as it rises to the right */}
        <path d="M-60 388 C 240 380 470 478 720 556 C 930 620 1095 624 1270 564 C 1352 536 1414 508 1500 488" stroke={`url(#${rim})`} strokeWidth="6" strokeLinecap="round" style={{ filter: 'blur(6px)' }} />
        <path d="M-60 388 C 240 380 470 478 720 556 C 930 620 1095 624 1270 564 C 1352 536 1414 508 1500 488" stroke={`url(#${rim})`} strokeWidth="1.4" strokeLinecap="round" />
        {/* a single warm node where the rim is brightest */}
        <circle cx="1210" cy="584" r="9" fill="var(--color-primary)" opacity="0.7" style={{ filter: 'blur(7px)' }} />
        <circle cx="1210" cy="584" r="2.5" fill="#ffd9b0" opacity="0.9" style={{ filter: 'blur(1.5px)' }} />
      </svg>
    </div>
  )
}
