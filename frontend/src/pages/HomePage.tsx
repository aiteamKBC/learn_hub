import { ArrowRight, ArrowUpRight, Briefcase, CheckCircle2, ChevronLeft, ChevronRight, Megaphone, PlayCircle, Sparkles, Star, type LucideIcon } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'

import { useLocation } from 'react-router-dom'

import heroEagle from '@/assets/brand/hero-eagle-leadership.png'
import heroSectionMobile from '@/assets/brand/section-dashboard.png'
import { BlurText } from '@/components/art/blur-text'
import { HeroIntro } from '@/components/home/HeroIntro'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import { Skeleton } from '@/components/ui/skeleton'
import { StarBorder } from '@/components/ui/star-border'
import { useCourses } from '@/features/catalog/api'
import { catalogueHref, countAll, inArea, PROGRAMMES, type Programme, programmeHref, type SubjectAreaKey } from '@/features/catalog/programmes'
import { cn } from '@/lib/cn'
import { reducedMotion } from '@/lib/motion'
import { scrollToAnchor } from '@/lib/smooth-scroll'
import { Link } from '@/lib/router'

/**
 * Shared section eyebrow: the bordered "pill" badge with a star, used for every
 * section label so they read as one family. `text-text` adapts to light/dark;
 * pass `className="text-white"` on always-dark sections.
 */
function SectionEyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-4 py-1.5 font-mono text-[11px] font-medium tracking-[0.22em] text-text uppercase', className)}>
      <span className="size-1.5 rounded-full bg-primary" aria-hidden /> {children}
    </span>
  )
}

/** Evidrise-style full-bleed hero. Custom LearnHub artwork supplied by the user. */
const HERO_SRC = heroEagle
const TRANSPARENT_PIXEL = 'data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs='
const NOTEWORTHY_BG =
  'https://readdy.ai/api/search-image?query=Abstract%20layered%20paper%20ridges%20in%20warm%20sand%20cream%20and%20soft%20clay%20tones%20flowing%20like%20rolling%20dunes%2C%20gentle%20side%20light%20creating%20calm%20shadows%2C%20minimal%20editorial%20art%20direction%20with%20airy%20negative%20space%20and%20smooth%20gradient%20transitions&width=1600&height=900&seq=newnoteworthy-bg-2026-c3&orientation=landscape'
const FEATURED_BG = NOTEWORTHY_BG

function Hero() {
  const [ready, setReady] = useState(false)
  const [videoOpen, setVideoOpen] = useState(false)
  useEffect(() => {
    const t = window.setTimeout(() => setReady(true), 80)
    return () => window.clearTimeout(t)
  }, [])
  return (
    <section id="hero" aria-label="Evidrise" className="relative -mt-[calc(4rem+1px)] w-full overflow-hidden bg-[#1f262e] lg:h-[calc(100svh+1px)] lg:min-h-[600px]">
      {/* Desktop (lg+): full-bleed artwork with the copy overlaid to the left. */}
      <picture>
        {/* A media source prevents phones from downloading the 2 MB desktop artwork. */}
        <source media="(min-width: 1024px)" srcSet={HERO_SRC} />
        <img
          src={TRANSPARENT_PIXEL}
          width={1717}
          height={916}
          alt=""
          fetchPriority="high"
          decoding="async"
          // Soften the outer edges into the charcoal background so the artwork blends in rather
          // than reading as a boxed rectangle; the subject (centre-right) stays fully crisp.
          style={{
            WebkitMaskImage: 'radial-gradient(135% 130% at 60% 45%, #000 72%, transparent 100%)',
            maskImage: 'radial-gradient(135% 130% at 60% 45%, #000 72%, transparent 100%)',
          }}
          className={cn('absolute inset-0 hidden h-full w-full object-cover object-center transition-opacity duration-[650ms] ease-out lg:block', ready ? 'opacity-100' : 'opacity-0')}
        />
      </picture>
      {/* Light charcoal veil only for text contrast: the artwork's own left is already a smooth
          dark gradient matching the reference, so the veil stays gentle and clears early — just
          enough for the white copy to read, without turning the left into a separate dark panel. */}
      <div aria-hidden className="pointer-events-none absolute inset-0 hidden bg-[linear-gradient(90deg,rgba(31,38,46,0.52)_0%,rgba(31,38,46,0.32)_28%,rgba(31,38,46,0.08)_56%,transparent_72%)] lg:block" />
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 hidden h-1/3 bg-[linear-gradient(to_top,rgba(31,38,46,0.72),transparent)] lg:block" />

      <div className="absolute inset-0 z-10 hidden flex-col justify-center px-10 py-12 lg:flex lg:px-42 lg:py-16">
        <div className="stagger w-full max-w-[620px]">
          <SectionEyebrow className="text-white">Professional learning</SectionEyebrow>
          <h1 className="mt-4 text-[clamp(44px,5.4vw,60px)] leading-[1.1] font-bold tracking-tight text-white">
            <BlurText text="Professional learning," className="block" />
            <BlurText text="built for real work." delay={0.35} className="block font-semibold text-primary" />
          </h1>
          <p className="mt-5 max-w-[440px] text-[15px] leading-relaxed text-white/80">Explore Level 4 and Level 6 programmes in marketing, project management and project controls.</p>
          <div className="mt-8 flex flex-wrap items-center gap-2.5">
            <StarBorder>
              <Button size="lg" className="min-w-[9.5rem] rounded-full" asChild>
                <Link to="/courses">View courses</Link>
              </Button>
            </StarBorder>
            <Button size="lg" className="min-w-[9.5rem] rounded-full border border-white/30 bg-white/10 text-white hover:bg-white/20" onClick={() => setVideoOpen(true)}>
              <PlayCircle className="size-4 text-primary" /> Watch video
            </Button>
          </div>
          <p className="mt-5 font-mono text-[9.5px] tracking-[0.2em] text-white/55 uppercase">4 programmes · 2 subject areas · Levels 4 &amp; 6</p>
        </div>
      </div>

      {/* Mobile + tablet (below lg): ONE continuous charcoal scene — no seam, no overlay.
          The wrapper owns a single background matched to the artwork's own dark top
          (#1a222b, sampled from section.png) so the copy area and the illustration share
          the exact same tone and there is no visible boundary between them. The artwork is
          cropped to its lower portion (object-bottom) so the eagle sits just beneath the
          buttons with no dead gap, and no element below introduces its own opaque background. */}
      <div className="relative flex flex-col bg-[#1a222b] lg:hidden">
        <div className="flex flex-col items-center px-5 pt-8 text-center sm:px-6">
          <div className="stagger flex w-full max-w-md flex-col items-center">
            <SectionEyebrow className="text-white">Professional learning</SectionEyebrow>
            <h1 className="mt-4 text-[clamp(30px,7.5vw,44px)] leading-[1.12] font-bold tracking-tight text-white">
              <BlurText text="Professional learning," className="block" />
              <BlurText text="built for real work." delay={0.35} className="block font-semibold text-primary" />
            </h1>
            <p className="mt-4 max-w-sm text-[13.5px] leading-relaxed text-white/80">Explore Level 4 and Level 6 programmes in marketing, project management and project controls.</p>
            <div className="mt-7 flex w-full max-w-xs flex-col gap-3">
              <Button size="lg" className="w-full rounded-full" asChild>
                <Link to="/courses">View courses</Link>
              </Button>
              <Button size="lg" className="w-full rounded-full border border-white/30 bg-white/10 text-white hover:bg-white/20" onClick={() => setVideoOpen(true)}>
                <PlayCircle className="size-4 text-primary" /> Watch video
              </Button>
            </div>
          </div>
        </div>
        {/* aspect-[941/905] crops the image to its lower region (a little dark headroom above
            the eagle, then the eagle onward); object-bottom anchors it. The wrapper bg equals
            the image's dark, and a short top mask-fade (24px) melts the crop edge into it so any
            faint tone drift at the top-right of the artwork can't read as a seam. The fade sits
            in the dark headroom above the eagle, so the bird/laptop stay fully opaque. */}
        <div className="relative mt-1 w-full overflow-hidden aspect-[941/905] [mask-image:linear-gradient(to_bottom,transparent_0,#000_24px)] [-webkit-mask-image:linear-gradient(to_bottom,transparent_0,#000_24px)]">
          <picture>
            {/* Desktop receives only the tiny fallback instead of this 1.5 MB phone image. */}
            <source media="(max-width: 1023px)" srcSet={heroSectionMobile} />
            <img
              src={TRANSPARENT_PIXEL}
              width={941}
              height={1672}
              alt=""
              fetchPriority="high"
              decoding="async"
              className="absolute inset-0 h-full w-full object-cover object-bottom"
            />
          </picture>
        </div>
      </div>

      {/* Short intro clip, opened by either "Watch video" button. */}
      <Dialog open={videoOpen} onOpenChange={setVideoOpen}>
        <DialogContent title="Watch the Evidrise intro" description="A short look at how Evidrise works." className="max-w-3xl">
          <div className="relative overflow-hidden rounded-lg bg-black">
            {videoOpen ? (
              <video src="https://ik.imagekit.io/bmjbddbgyi/evidrise-reveal-v6.mp4?tr=orig-true" controls autoPlay playsInline className="aspect-video w-full" preload="metadata">
                Your browser cannot play this video.
              </video>
            ) : null}
            {/* Gentle charcoal shade over the clip. */}
            <div aria-hidden className="pointer-events-none absolute inset-0 bg-[rgba(31,38,46,0.4)]" />
          </div>
        </DialogContent>
      </Dialog>

      <a href="#categories" aria-label="Scroll to programmes" className="absolute bottom-6 left-1/2 z-10 hidden -translate-x-1/2 flex-col items-center gap-2 text-white/70 transition-colors hover:text-white lg:flex">
        <span className="h-9 w-px bg-white/40" aria-hidden />
        <span className="font-mono text-[9px] tracking-[0.3em] uppercase">Scroll</span>
      </a>
    </section>
  )
}

/** One browse entry: icon, title, a one-line note, a programme count and its destination. */
function BrowseCard({ icon: Icon, title, note, count, href }: { icon: LucideIcon; title: string; note: string; count: number; href: string }) {
  return (
    <Link to={href} className="group relative flex h-full flex-col rounded-2xl border border-border bg-gradient-to-br from-surface to-primary-soft/40 p-6 shadow-sm transition-all duration-300 ease-out hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <div className="flex items-start justify-between gap-2">
        <span className="flex size-11 items-center justify-center rounded-xl bg-primary-soft text-primary-soft-text">
          <Icon className="size-5" />
        </span>
        <span className="rounded-full bg-primary-soft px-2.5 py-1 font-mono text-[10px] tracking-[0.12em] text-primary-soft-text uppercase tabular">{count} {count === 1 ? 'programme' : 'programmes'}</span>
      </div>
      <h3 className="mt-6 text-lg font-semibold tracking-tight text-text">{title}</h3>
      <div className="mt-1.5 flex items-end justify-between gap-2">
        <p className="text-sm text-muted">{note}</p>
        <ArrowUpRight className="size-4 shrink-0 text-subtle transition-all group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary" />
      </div>
    </Link>
  )
}

/** Browse programmes: editorial header + three browse cards + decorative rings. */
function CategorySection() {
  const browse = [
    { icon: Megaphone, title: 'Marketing', note: 'Explore ME Level 4 and MM Level 6.', count: inArea('marketing').length, href: catalogueHref('marketing') },
    { icon: Briefcase, title: 'Projects & Controls', note: 'Explore APM Level 4 and PCP Level 6.', count: inArea('projects').length, href: catalogueHref('projects') },
    { icon: Sparkles, title: 'All programmes', note: 'Compare all four programmes.', count: countAll, href: catalogueHref() },
  ]
  return (
    <section id="categories" className="relative scroll-mt-20 overflow-hidden bg-surface-2">
      {/* decorative concentric rings, top-right */}
      <svg aria-hidden className="pointer-events-none absolute -top-24 right-[-10%] h-[520px] w-[520px] text-primary/15" viewBox="0 0 520 520" fill="none">
        {[80, 140, 200, 258].map((r) => (
          <circle key={r} cx="320" cy="200" r={r} stroke="currentColor" strokeWidth="1" />
        ))}
      </svg>
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-none">
            <SectionEyebrow>Browse programmes</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(30px,5vw,44px)] leading-[1.05] font-bold tracking-tight text-text">
              Two subject areas, four <span className="text-primary">programmes.</span>
            </h2>
            <p className="mt-4 text-muted">Find your focus in marketing, project management or project controls.</p>
          </div>
          <Button variant="secondary" size="lg" asChild className="shrink-0 rounded-full border-primary/40">
            <Link to="/courses" state={{ returnTo: '/#categories' }}>
              All programmes <ArrowRight className="size-4" />
            </Link>
          </Button>
        </div>

        <div className="stagger mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {browse.map((b) => (
            <BrowseCard key={b.title} {...b} />
          ))}
        </div>
      </div>
    </section>
  )
}

/** "Get started" — three ways to begin an enquiry. No prices, plans or billing toggle:
 * these cards route to the catalogue or the existing contact flow. */
const ENQUIRIES = [
  {
    title: 'For individual learners',
    emphasis: 'Explore',
    desc: 'Find a programme that matches your professional interests.',
    bullets: ['Browse all four programmes', 'Compare Levels 4 and 6', 'Explore the subject areas', 'Ask about programme details'],
    cta: 'View programmes',
    to: '/courses',
    featured: false,
    badge: '',
  },
  {
    title: 'For organisations',
    emphasis: 'Enquire',
    desc: 'Discuss programme interests for your team.',
    bullets: ["Discuss your team's learning goals.", 'Explore relevant programmes.', 'Share expected learner numbers.', 'Ask about the next steps.'],
    cta: 'Enquire for your team',
    to: '/contact',
    featured: true,
    badge: 'For teams',
  },
  {
    title: 'Help choosing',
    emphasis: 'Guidance',
    desc: 'Ask about programme focus, available levels and your next step.',
    bullets: ["Understand each programme's focus", 'Compare the available levels', 'Discuss your professional goals', 'Ask about the next steps'],
    cta: 'Ask a question',
    to: '/contact',
    featured: false,
    badge: '',
  },
]

/** "Get started" section (dark). Three enquiry routes — no membership or billing. */
function Membership() {
  return (
    <section id="membership" className="relative scroll-mt-20 overflow-hidden text-white">
      <img src={FEATURED_PHOTOS[5]} alt="" aria-hidden className="absolute inset-0 h-full w-full object-cover opacity-40" />
      <div aria-hidden className="absolute inset-0" />
      <div className="relative mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:py-20">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-none">
            <SectionEyebrow>Get started</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(30px,5vw,44px)] text-text leading-[1.05] font-bold tracking-tight">
              Choose your next <span className="text-primary">step.</span>
            </h2>
            <p className="mt-4 text-primary-soft-text">Explore a programme for yourself, enquire for your organisation or ask for guidance.</p>
          </div>
        </div>

        <div className="mt-10 grid gap-5 lg:grid-cols-3">
          {ENQUIRIES.map((t) => (
            <article key={t.title} className={cn('relative flex flex-col rounded-2xl p-6 shadow-lg transition-all duration-300 ease-out hover:-translate-y-0.5 hover:shadow-xl motion-reduce:transition-none motion-reduce:hover:translate-y-0', t.featured ? 'bg-[#2a333c] ring-1 ring-primary/50 hover:ring-primary/70' : 'border border-border bg-surface text-text')}>
              {t.badge ? <span className="absolute top-5 right-5 rounded-full bg-primary px-2.5 py-1 font-mono text-[10px] tracking-[0.1em] text-on-primary uppercase">{t.badge}</span> : null}
              <h3 className={cn('text-base font-semibold', t.featured ? 'text-white' : 'text-text')}>{t.title}</h3>
              <p className={cn('mt-1 text-sm', t.featured ? 'text-white/60' : 'text-muted')}>{t.desc}</p>
              <p className={cn('mt-5 text-4xl font-bold tracking-tight', t.featured ? 'text-white' : 'text-text')}>{t.emphasis}</p>
              <ul className="mt-5 grid flex-1 gap-2.5 text-sm">
                {t.bullets.map((f) => (
                  <li key={f} className={cn('flex items-center gap-2', t.featured ? 'text-white/85' : 'text-text')}>
                    <CheckCircle2 className="size-4 shrink-0 text-primary" /> {f}
                  </li>
                ))}
              </ul>
              <Button className={cn('mt-6 w-full rounded-full', !t.featured && 'border border-border bg-transparent text-text hover:bg-surface-2')} variant={t.featured ? 'primary' : 'secondary'} asChild>
                <Link to={t.to}>
                  {t.cta} <ArrowRight className="size-4" />
                </Link>
              </Button>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}

/** Instructor portrait photos — PLACEHOLDER imagery (see docs/NEEDS-USER.md). */
const INSTRUCTOR_PHOTOS = [
  'https://readdy.ai/api/search-image?query=Portrait%20of%20a%20confident%20woman%20in%20her%20forties%20with%20short%20natural%20hair%20wearing%20a%20dark%20navy%20blazer%2C%20warm%20cream%20studio%20background%2C%20soft%20editorial%20lighting%2C%20professional%20headshot%2C%20calm%20expression%2C%20premium%20corporate%20photography&width=600&height=750&seq=evidrise-faculty-01&orientation=portrait',
  'https://readdy.ai/api/search-image?query=Portrait%20of%20a%20thoughtful%20man%20in%20his%20fifties%20with%20silver%20hair%20and%20glasses%20wearing%20a%20charcoal%20knit%20sweater%2C%20warm%20cream%20studio%20background%2C%20soft%20editorial%20lighting%2C%20professional%20headshot%2C%20premium%20corporate%20photography&width=600&height=750&seq=evidrise-faculty-02&orientation=portrait',
  'https://readdy.ai/api/search-image?query=Portrait%20of%20a%20South%20Asian%20woman%20in%20her%20thirties%20with%20long%20dark%20hair%20wearing%20a%20sand%20colored%20blouse%2C%20warm%20cream%20studio%20background%2C%20soft%20editorial%20lighting%2C%20professional%20headshot%2C%20premium%20corporate%20photography&width=600&height=750&seq=evidrise-faculty-03&orientation=portrait',
  'https://readdy.ai/api/search-image?query=Portrait%20of%20a%20Black%20man%20in%20his%20thirties%20with%20a%20short%20beard%20wearing%20a%20light%20cream%20shirt%2C%20warm%20beige%20studio%20background%2C%20soft%20editorial%20lighting%2C%20professional%20headshot%2C%20premium%20corporate%20photography&width=600&height=750&seq=evidrise-faculty-04&orientation=portrait',
]

type Faculty = { name: string; specialty: string; courses: number; learners: number; photo: string }

function InstructorCard({ p }: { p: Faculty }) {
  return (
    <article data-card className="group">
      <div className="aspect-[4/5] w-full overflow-hidden rounded-2xl bg-surface-2 shadow-sm">
        <img src={p.photo} alt="Instructor portrait" loading="lazy" decoding="async" className="h-full w-full object-cover object-top transition-transform duration-500 ease-out group-hover:scale-[1.03]" />
      </div>
      <h3 className="mt-4 text-center text-[15px] font-semibold tracking-tight text-text">Instructor profile</h3>
      <p className="mt-1 text-center text-[12.5px] text-muted">Profile details coming soon</p>
    </article>
  )
}

/** Reduced-motion / fallback view: the original staggered 3-column arrangement. */
function InstructorGrid({ people }: { people: Faculty[] }) {
  const col1 = [people[0], people[3]].filter(Boolean)
  const centre = [people[2]].filter(Boolean)
  const col3 = [people[1], people[4]].filter(Boolean)
  return (
    <div className="grid gap-5 lg:grid-cols-3 lg:gap-7">
      <div className="flex flex-col gap-6">
        {col1.map((p) => (
          <InstructorCard key={p.name} p={p} />
        ))}
      </div>
      <div className="flex flex-col justify-center gap-6">
        {centre.map((p) => (
          <InstructorCard key={p.name} p={p} />
        ))}
      </div>
      <div className="flex flex-col gap-6">
        {col3.map((p) => (
          <InstructorCard key={p.name} p={p} />
        ))}
      </div>
    </div>
  )
}

type Slide = { key: string; label: string; content: ReactNode }

/**
 * Generic 3D cover-flow carousel. The active slide faces front and centre;
 * neighbours recede and rotate away in 3D. Navigate with the arrows, the dots,
 * arrow keys, a swipe, or by tapping a side slide. When `interactive` is set the
 * off-centre slides are made `inert` (so their own links/buttons stay out of the
 * tab order and can't be clicked by mistake) and a full-card tap target simply
 * brings them forward; the centred slide is live and fully usable. Callers fall
 * back to a plain grid under reduced motion.
 */
function Coverflow({
  slides,
  label,
  itemNoun,
  cardWidth,
  stageHeight,
  maxWidth = 'max-w-5xl',
  interactive = false,
  fill = false,
}: {
  slides: Slide[]
  label: string
  itemNoun: string
  cardWidth: string
  stageHeight: string
  maxWidth?: string
  interactive?: boolean
  fill?: boolean
}) {
  const count = slides.length
  const [active, setActive] = useState(0)
  const stageRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const drag = useRef<{ x: number; moved: boolean } | null>(null)
  const suppressClick = useRef(false)

  // Track the stage width so card spacing scales with the available room (no fixed px breakpoints).
  useEffect(() => {
    const el = stageRef.current
    if (!el) return
    setWidth(el.clientWidth)
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const go = (dir: number) => setActive((a) => (a + dir + count) % count)
  const gap = Math.max(Math.min(width * 0.25, 240), 100)
  // On phones the wide cards overlap and their captions collide, so show the centred card
  // only (neighbours fade out). Arrows and dots still move through every item.
  const maxVisible = width && width < 560 ? 0 : 2

  const onPointerDown = (e: React.PointerEvent) => {
    drag.current = { x: e.clientX, moved: false }
  }
  const onPointerMove = (e: React.PointerEvent) => {
    if (drag.current && Math.abs(e.clientX - drag.current.x) > 8) drag.current.moved = true
  }
  const onPointerUp = (e: React.PointerEvent) => {
    const d = drag.current
    drag.current = null
    if (!d) return
    const dx = e.clientX - d.x
    if (d.moved && Math.abs(dx) > 45) {
      suppressClick.current = true
      go(dx < 0 ? 1 : -1)
    } else {
      suppressClick.current = false
    }
  }
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1) } else if (e.key === 'ArrowRight') { e.preventDefault(); go(1) } else if (e.key === 'Home') { e.preventDefault(); setActive(0) } else if (e.key === 'End') { e.preventDefault(); setActive(count - 1) }
  }
  const bringForward = (i: number) => {
    if (suppressClick.current) { suppressClick.current = false; return }
    setActive(i)
  }

  return (
    <div className={cn('mx-auto', maxWidth)}>
      <div
        role="group"
        aria-roledescription="carousel"
        aria-label={label}
        tabIndex={0}
        onKeyDown={onKeyDown}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={() => (drag.current = null)}
        className="relative touch-pan-y overflow-hidden rounded-3xl outline-none select-none focus-visible:ring-2 focus-visible:ring-primary/50"
      >
        <div ref={stageRef} className={cn('relative [perspective:1400px]', stageHeight)}>
          <div className="absolute inset-0 [transform-style:preserve-3d]">
            {slides.map((s, i) => {
              let offset = i - active
              if (offset > count / 2) offset -= count
              if (offset < -count / 2) offset += count
              const abs = Math.abs(offset)
              const sign = Math.sign(offset)
              const hidden = abs > maxVisible
              const isActive = offset === 0
              return (
                <div
                  key={s.key}
                  aria-hidden={!isActive}
                  onClick={!interactive && !isActive ? () => bringForward(i) : undefined}
                  style={{
                    transform: `translateX(calc(-50% + ${offset * gap}px)) translateZ(${-abs * 170}px) rotateY(${-sign * 36}deg) scale(${Math.max(1 - abs * 0.12, 0.72)})`,
                    opacity: hidden ? 0 : 1 - abs * 0.22,
                    zIndex: 100 - abs,
                    pointerEvents: hidden ? 'none' : 'auto',
                  }}
                  className={cn(
                    'absolute top-0 left-1/2 transition-[transform,opacity] duration-500 ease-out will-change-transform motion-reduce:transition-none',
                    cardWidth,
                    fill && 'h-full',
                    isActive ? 'cursor-default' : 'cursor-pointer',
                  )}
                >
                  <div
                    inert={interactive && !isActive ? true : undefined}
                    className={cn('rounded-[20px] transition-shadow duration-500', fill && 'h-full', isActive && 'shadow-[0_28px_60px_-28px_rgba(31,38,46,0.55)]')}
                  >
                    {s.content}
                  </div>
                  {interactive && !isActive ? (
                    <button type="button" aria-label={`Show ${s.label}`} onClick={() => bringForward(i)} className="absolute inset-0 rounded-[20px]" />
                  ) : null}
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Controls: arrows + position dots. */}
      <div className="mt-6 flex items-center justify-center gap-4">
        <button type="button" onClick={() => go(-1)} aria-label={`Previous ${itemNoun}`} className="flex size-10 items-center justify-center rounded-full border border-border bg-surface text-text shadow-sm transition-all duration-200 hover:border-primary/40 hover:text-primary active:scale-95 motion-reduce:transition-none">
          <ChevronLeft className="size-5" />
        </button>
        <div className="flex items-center gap-2">
          {slides.map((s, i) => (
            <button
              key={s.key}
              type="button"
              onClick={() => setActive(i)}
              aria-label={`Show ${s.label}`}
              aria-current={i === active}
              className={cn('h-2 rounded-full transition-all duration-300 motion-reduce:transition-none', i === active ? 'w-6 bg-primary' : 'w-2 bg-border hover:bg-primary/40')}
            />
          ))}
        </div>
        <button type="button" onClick={() => go(1)} aria-label={`Next ${itemNoun}`} className="flex size-10 items-center justify-center rounded-full border border-border bg-surface text-text shadow-sm transition-all duration-200 hover:border-primary/40 hover:text-primary active:scale-95 motion-reduce:transition-none">
          <ChevronRight className="size-5" />
        </button>
      </div>
      <p aria-live="polite" className="sr-only">
        {slides[active]?.label}, {itemNoun} {active + 1} of {count}
      </p>
    </div>
  )
}

/** Instructors, derived from the real course feed; portrait photos are placeholders. */
function Instructors() {
  const { data, isLoading } = useCourses({ limit: 50 })
  const people: Faculty[] = (() => {
    const map = new Map<string, { name: string; courses: number; learners: number; cats: Record<string, number> }>()
    for (const c of data?.items ?? []) {
      for (const name of c.instructors) {
        const e = map.get(name) ?? { name, courses: 0, learners: 0, cats: {} }
        e.courses += 1
        e.learners += c.student_count ?? 0
        if (c.category) e.cats[c.category] = (e.cats[c.category] ?? 0) + 1
        map.set(name, e)
      }
    }
    return [...map.values()]
      .sort((a, b) => b.learners - a.learners || b.courses - a.courses)
      .slice(0, 5)
      .map((p, i) => ({
        name: p.name,
        specialty: Object.entries(p.cats).sort((a, b) => b[1] - a[1])[0]?.[0] ?? 'Course instructor',
        courses: p.courses,
        learners: p.learners,
        photo: INSTRUCTOR_PHOTOS[i % INSTRUCTOR_PHOTOS.length],
      }))
  })()

  if (isLoading) {
    return (
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className="aspect-[4/5] rounded-2xl" />
        ))}
      </div>
    )
  }

  if (people.length === 0) return null
  // The 3D cover-flow is the default; reduced motion keeps the calmer grid.
  if (reducedMotion()) return <InstructorGrid people={people} />
  return (
    <Coverflow
      label="Instructors"
      itemNoun="instructor"
      maxWidth="max-w-5xl"
      cardWidth="w-[264px] sm:w-[300px]"
      stageHeight="h-[452px] sm:h-[484px]"
      slides={people.map((p) => ({ key: p.name, label: p.name, content: <InstructorCard p={p} /> }))}
    />
  )
}

/** "Find your direction" — three ways to choose a programme by the kind of work. No prices,
 * discounts or purchase actions: each card just leads to the relevant programme(s). */
type Direction = { title: string; note: string; refs: string[]; focus: string[]; cta: string; href: string }
const DIRECTIONS: Direction[] = [
  { title: 'Marketing roles', note: 'Compare marketing delivery and management.', refs: ['ME · Level 4', 'MM · Level 6'], focus: ['ME · Level 4: campaigns and audiences.', 'MM · Level 6: strategy and leadership.'], cta: 'Explore marketing', href: catalogueHref('marketing') },
  { title: 'Project coordination', note: 'Explore the organisation and delivery of project work.', refs: ['APM · Level 4'], focus: ['APM · Level 4.', 'Activities, resources and stakeholders.'], cta: 'View APM', href: programmeHref('APM') },
  { title: 'Project controls', note: 'Explore planning and performance control.', refs: ['PCP · Level 6'], focus: ['PCP · Level 6.', 'Costs, schedules and risk.'], cta: 'View PCP', href: programmeHref('PCP') },
]

/** A single direction card — same shell in the grid and the cover-flow. */
function DirectionCard({ d, index }: { d: Direction; index: number }) {
  return (
    <article className="flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm">
      <div className="relative aspect-[16/9] overflow-hidden bg-surface-2">
        <img src={FEATURED_PHOTOS[(index + 2) % FEATURED_PHOTOS.length]} alt="" loading="lazy" decoding="async" className="h-full w-full object-cover object-center" />
        <div className="absolute top-3 left-3 flex flex-wrap gap-1.5">
          {d.refs.map((r) => (
            <span key={r} className="rounded-full bg-primary/90 px-2.5 py-1 font-mono text-[10px] tracking-[0.1em] text-on-primary uppercase shadow-sm">{r}</span>
          ))}
        </div>
      </div>
      <div className="flex flex-1 flex-col p-5">
        <h3 className="text-base font-semibold tracking-tight text-text">{d.title}</h3>
        <p className="mt-1.5 text-sm leading-relaxed text-muted">{d.note}</p>
        <ul className="mt-4 grid gap-2 text-sm">
          {d.focus.map((f) => (
            <li key={f} className="flex items-center gap-2 text-text">
              <CheckCircle2 className="size-4 shrink-0 text-primary" /> <span className="truncate">{f}</span>
            </li>
          ))}
        </ul>
        <div className="mt-auto pt-5">
          <Button className="h-10 w-full rounded-full" asChild>
            <Link to={d.href}>
              {d.cta} <ArrowRight className="size-4" />
            </Link>
          </Button>
        </div>
      </div>
    </article>
  )
}

function Offers() {
  // The 3D cover-flow is the default; reduced motion keeps the calmer grid.
  if (reducedMotion()) {
    return (
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {DIRECTIONS.map((d, i) => (
          <DirectionCard key={d.title} d={d} index={i} />
        ))}
      </div>
    )
  }
  return (
    <Coverflow
      label="Programme directions"
      itemNoun="option"
      interactive
      fill
      maxWidth="max-w-5xl"
      cardWidth="w-[calc(100vw-32px)] max-w-[336px] sm:w-[396px] sm:max-w-none"
      stageHeight="h-[510px] sm:h-[520px]"
      slides={DIRECTIONS.map((d, i) => ({ key: d.title, label: d.title, content: <DirectionCard d={d} index={i} /> }))}
    />
  )
}

/** "Skills in practice" cards — illustrate the kinds of work the programme areas relate to.
 * These are not products: each leads to the relevant programme(s). */
type Practice = { title: string; desc: string; label: string; refs: string; cta: string; href: string }
const PRACTICE: Practice[] = [
  { title: 'Plan and evaluate campaigns', desc: 'Connect marketing activity with audience needs and clear objectives.', label: 'Marketing', refs: 'ME · MM', cta: 'Explore marketing', href: catalogueHref('marketing') },
  { title: 'Coordinate project delivery', desc: 'Organise activities, communicate with stakeholders and follow progress.', label: 'Project management', refs: 'APM', cta: 'Explore APM', href: programmeHref('APM') },
  { title: 'Monitor project performance', desc: 'Use schedules, cost information and risk analysis to support decisions.', label: 'Project controls', refs: 'PCP', cta: 'Explore PCP', href: programmeHref('PCP') },
]

function PracticeCard({ c, index }: { c: Practice; index: number }) {
  return (
    <Link to={c.href} className="group flex flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition-all duration-300 ease-out hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-lg motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <div className="aspect-[16/10] overflow-hidden bg-surface-2">
        <img src={FEATURED_PHOTOS[index % FEATURED_PHOTOS.length]} alt="" loading="lazy" decoding="async" className="h-full w-full object-cover object-center transition-transform duration-500 ease-out group-hover:scale-[1.03]" />
      </div>
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] tracking-[0.14em] uppercase">
          <span className="rounded-full bg-primary-soft px-2.5 py-1 text-primary-soft-text">{c.label}</span>
          <span className="text-subtle">{c.refs}</span>
        </div>
        <h3 className="text-[16px] leading-snug font-semibold tracking-tight text-text group-hover:text-primary">{c.title}</h3>
        <p className="line-clamp-3 text-[13px] leading-relaxed text-muted">{c.desc}</p>
        <div className="mt-auto flex items-center justify-between border-t border-border pt-3">
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-primary group-hover:gap-2.5">
            {c.cta} <ArrowRight className="size-4" />
          </span>
        </div>
      </div>
    </Link>
  )
}

/** "About Evidrise": value prop + programme facts. */
const FACTS = [
  { value: '4', label: 'Programmes' },
  { value: '2', label: 'Subject areas' },
  { value: 'Level 4', label: 'ME and APM' },
  { value: 'Level 6', label: 'MM and PCP' },
]
const FOCUS_AREAS = ['Marketing', 'Campaigns', 'Planning', 'Risk', 'Project controls']

function WhyLearnHub() {
  return (
    <section className="scroll-mt-20 border-t border-border bg-[#f6f4f0] dark:bg-surface-2">
      <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 sm:px-6 py-12 sm:py-16 lg:grid-cols-2 lg:gap-14 lg:py-20">
        <div>
          <SectionEyebrow>About Evidrise</SectionEyebrow>
          <h2 className="mt-4 text-[clamp(30px,5vw,44px)] leading-[1.05] font-bold tracking-tight text-text">
            Focused learning for your professional <span className="text-primary">goals.</span>
          </h2>
          <p className="mt-4 max-w-md text-muted">Evidrise offers programmes in marketing, project management and project controls, with options at Levels 4 and 6.</p>
          <div className="mt-6 flex flex-wrap items-center gap-2.5">
            <Button asChild size="lg" className="rounded-full">
              <Link to="/courses">
                Explore programmes <ArrowRight className="size-4" />
              </Link>
            </Button>
            <Button variant="secondary" asChild size="lg" className="rounded-full">
              <a href="/#instructors">Meet the team</a>
            </Button>
          </div>
          <div className="mt-8 flex flex-wrap items-center gap-2">
            <span className="font-mono text-[10px] tracking-[0.14em] text-subtle uppercase">Focus areas</span>
            {FOCUS_AREAS.map((t) => (
              <span key={t} className="rounded-full bg-primary-soft px-2.5 py-1 text-[12px] font-medium text-primary-soft-text">{t}</span>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-primary/25 bg-gradient-to-br from-surface to-primary-soft/40 p-6 shadow-sm sm:p-8">
          <div className="flex items-center justify-between font-mono text-[10px] tracking-[0.14em] text-subtle uppercase">
            <span className="flex items-center gap-2 text-primary">
              <span className="size-1.5 rounded-full bg-primary" /> Programmes at a glance
            </span>
            <span>Levels 4 &amp; 6</span>
          </div>
          <div className="mt-6 grid grid-cols-2 gap-6">
            {FACTS.map((f) => (
              <div key={f.label} className="border-t border-border pt-4">
                <span className="block text-[clamp(26px,4vw,36px)] font-bold tracking-tight text-text tabular">{f.value}</span>
                <p className="mt-1 text-sm font-semibold text-text">{f.label}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

/** Warm editorial cover photos (used per the user's explicit sign-off; see docs/NEEDS-USER.md). */
const FEATURED_PHOTOS = [
  'https://readdy.ai/api/search-image?query=Minimal%20warm%20editorial%20photograph%20of%20a%20light%20conference%20table%20with%20an%20open%20laptop%20and%20printed%20strategy%20documents%2C%20soft%20morning%20daylight%2C%20cream%20walls%2C%20muted%20terracotta%20accents%2C%20shallow%20depth%20of%20field%2C%20premium%20business%20editorial%20photography%2C%20calm%20uncluttered%20composition&width=1200&height=750&seq=evidrise-course-01&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Warm%20minimal%20photograph%20of%20a%20researcher%20desk%20with%20a%20notebook%20of%20hand%20drawn%20diagrams%20and%20a%20matte%20laptop%2C%20soft%20window%20light%2C%20cream%20and%20sand%20palette%2C%20subtle%20orange%20detail%2C%20shallow%20depth%20of%20field%2C%20premium%20editorial%20photography%2C%20uncluttered&width=1200&height=750&seq=evidrise-course-02&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Minimal%20warm%20photograph%20of%20a%20product%20planning%20wall%20with%20sticky%20notes%20in%20amber%20and%20cream%20tones%2C%20soft%20natural%20light%2C%20muted%20neutral%20background%2C%20editorial%20business%20photography%2C%20calm%20uncluttered%20composition&width=1200&height=750&seq=evidrise-course-03&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Warm%20minimal%20photograph%20of%20printed%20charts%20and%20a%20fine%20pen%20on%20a%20linen%20desk%20surface%2C%20soft%20directional%20daylight%2C%20cream%20and%20warm%20grey%20palette%2C%20shallow%20depth%20of%20field%2C%20premium%20editorial%20style%2C%20uncluttered&width=1200&height=750&seq=evidrise-course-04&orientation=landscape',
  'https://readdy.ai/api/search-image?query=Minimal%20warm%20photograph%20of%20two%20stacked%20laptops%20and%20a%20notebook%20of%20equations%20on%20a%20light%20oak%20desk%2C%20soft%20diffused%20daylight%2C%20cream%20background%2C%20subtle%20orange%20object%20accent%2C%20premium%20editorial%20photography%2C%20calm%20composition&width=1200&height=750&seq=evidrise-course-05&orientation=landscape',
  'https://static.readdy.ai/image/d84279027d7bca7939cd7344401a26dd/58dd6d7a3c9f7b545b0e503080399fdc.png',
]

/** Programme card — same visual language as the course card, with programme data.
 * No fee/rating/lesson data is supplied, so the price slot shows "Enquire for details"
 * as plain text (never a currency formatter) and the metadata is the code, level and area. */
function ProgrammeCard({ p, index }: { p: Programme; index: number }) {
  return (
    <Link to={programmeHref(p.code)} className="group flex flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-sm transition-all duration-300 ease-out hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-lg motion-reduce:transition-none motion-reduce:hover:translate-y-0">
      <div className="aspect-[16/10] overflow-hidden bg-surface-2">
        <img src={FEATURED_PHOTOS[index % FEATURED_PHOTOS.length]} alt="" loading="lazy" decoding="async" className="h-full w-full object-cover object-center transition-transform duration-500 ease-out group-hover:scale-[1.03]" />
      </div>
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] tracking-[0.14em] uppercase">
          <span className="rounded-full bg-primary-soft px-2.5 py-1 text-primary-soft-text">{p.category}</span>
          <span className="text-subtle">{p.code} · Level {p.level}</span>
        </div>
        <h3 className="line-clamp-2 min-h-[2.6em] text-[16px] leading-snug font-semibold tracking-tight text-text group-hover:text-primary">{p.title}</h3>
        <div className="flex items-center gap-2.5">
          <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-primary-soft text-[10px] font-semibold text-primary-soft-text">E</span>
          <span className="min-w-0 truncate text-[12.5px] text-muted">Evidrise</span>
        </div>
        <p className="line-clamp-3 text-[13px] leading-relaxed text-muted">{p.summary}</p>
        <div className="mt-auto flex items-center justify-between border-t border-border pt-3">
          <span className="text-[13px] font-medium text-subtle">Enquire for details</span>
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-primary group-hover:gap-2.5">
            View programme <ArrowRight className="size-4" />
          </span>
        </div>
      </div>
    </Link>
  )
}

/** A clearly-labelled placeholder tile for the programme grid — signals more programmes are
 * on the way without inventing a fake course. Stretches to match the real cards' row height. */
function ComingSoonCard() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-dashed border-border bg-surface/50 p-8 text-center shadow-sm">
      <span className="flex size-12 items-center justify-center rounded-full bg-primary-soft text-primary-soft-text">
        <Sparkles className="size-5" />
      </span>
      <span className="rounded-full bg-primary-soft px-2.5 py-1 font-mono text-[10px] tracking-[0.12em] text-primary-soft-text uppercase">Coming soon</span>
      <h3 className="text-[16px] font-semibold tracking-tight text-text">More programmes</h3>
      <p className="max-w-[16rem] text-[13px] leading-relaxed text-muted">We're adding more marketing and project programmes. Register your interest to hear first.</p>
      <Link to="/contact" className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-primary transition-all hover:gap-2.5">
        Register interest <ArrowRight className="size-4" />
      </Link>
    </div>
  )
}

/** Featured programmes: the four Evidrise programmes with a subject-area filter. */
function FeaturedCourses() {
  const [active, setActive] = useState<'' | SubjectAreaKey>('')
  const tabs: { key: '' | SubjectAreaKey; name: string }[] = [
    { key: '', name: 'All' },
    { key: 'marketing', name: 'Marketing' },
    { key: 'projects', name: 'Projects & Controls' },
  ]
  const shown = active ? inArea(active) : PROGRAMMES
  return (
    <section id="courses" className="relative scroll-mt-20 overflow-hidden border-y border-border">
      <img
        src={FEATURED_BG}
        alt=""
        aria-hidden
        width={1600}
        height={900}
        loading="lazy"
        decoding="async"
        className="pointer-events-none absolute inset-0 size-full object-cover object-center"
      />
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-gradient-to-b from-background/88 via-background/72 to-background/92 dark:from-background/92 dark:via-background/82 dark:to-background/95" />
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-none">
            <SectionEyebrow>Our programmes</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(30px,5vw,44px)] leading-[1.05] font-bold tracking-tight text-text">
              Explore our four <span className="text-primary">programmes.</span>
            </h2>
            <p className="mt-4 text-muted">Explore focused learning in marketing, project management and project controls.</p>
          </div>
          <div className="flex w-full shrink-0 flex-nowrap items-center gap-1.5 sm:w-auto sm:gap-2.5">
            <Button asChild size="lg" className="h-10 gap-1.5 rounded-full px-3 text-[13px] sm:h-12 sm:gap-2 sm:px-6 sm:text-[15px]">
              <Link to="/courses">
                View all programmes <ArrowRight className="size-3.5 sm:size-4" />
              </Link>
            </Button>
            <Button variant="secondary" asChild size="lg" className="h-10 rounded-full px-3 text-[13px] sm:h-12 sm:px-6 sm:text-[15px]">
              <Link to="/contact">Help me choose</Link>
            </Button>
          </div>
        </div>

        {/* Compact subject-area filter chips. */}
        <div
          className="mt-8 inline-flex max-w-full flex-nowrap items-center gap-1 overflow-x-auto rounded-full border border-border bg-white/85 p-1 shadow-sm backdrop-blur-sm [-ms-overflow-style:none] [scrollbar-width:none] dark:bg-white/10 [&::-webkit-scrollbar]:hidden"
          role="tablist"
          aria-label="Filter programmes by subject area"
        >
          {tabs.map((t) => (
            <button
              key={t.key || 'all'}
              type="button"
              role="tab"
              aria-selected={active === t.key}
              onClick={() => setActive(t.key)}
              className={cn(
                'shrink-0 rounded-full px-4 py-1.5 text-[13px] font-medium whitespace-nowrap transition-colors duration-200',
                active === t.key ? 'bg-primary text-on-primary shadow-sm' : 'text-muted hover:text-text',
              )}
            >
              {t.name}
            </button>
          ))}
        </div>

        <div className="stagger mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((p, i) => (
            <ProgrammeCard key={p.id} p={p} index={i} />
          ))}
          {/* On the unfiltered view, two clearly-labelled "coming soon" tiles fill the last row
              rather than leaving a gap. They are not programmes — no fake title/summary. */}
          {!active ? [0, 1].map((n) => <ComingSoonCard key={`soon-${n}`} />) : null}
        </div>
      </div>
    </section>
  )
}

export function HomePage() {
  const { hash } = useLocation()

  // Arriving at /#section from another page: scroll once the (async) section has
  // rendered, and keep re-aiming as more content loads so we don't park on the wrong one.
  useEffect(() => {
    if (!hash) return
    return scrollToAnchor(hash.slice(1), true)
  }, [hash])

  return (
    <>
      <HeroIntro />
      <Hero />
      <CategorySection />
      <FeaturedCourses />
      <section id="sales" className="scroll-mt-20 bg-surface-2">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-none">
              <SectionEyebrow>Find your direction</SectionEyebrow>
              <h2 className="mt-4 text-[clamp(30px,5vw,44px)] leading-[1.05] font-bold tracking-tight text-text">
                Which programme fits your <span className="text-primary">goals?</span>
              </h2>
              <p className="mt-4 text-muted">Explore the focus of each programme before choosing your next step.</p>
            </div>
            <Button variant="secondary" size="lg" asChild className="w-[calc(100vw-32px)] max-w-[336px] shrink-0 self-center rounded-full sm:w-[396px] sm:max-w-none lg:w-auto lg:self-auto">
              <Link to="/courses">
                All programmes <ArrowRight className="size-4" />
              </Link>
            </Button>
          </div>
          <div className="mt-10">
            <Offers />
          </div>
        </div>
      </section>
      <section id="new" className="relative scroll-mt-20 overflow-hidden bg-[#1e252d]">
        {/* Decorative artwork: full-bleed layered dune-waves forming one broad valley (high on the
            left, dipping centre, rising to the right). Each crest catches a faint top sheen; a thin
            glowing orange rim runs along the rising right crest. Soft light grazes the top-left and a
            warm glow sits in the top-right. */}
        <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden">
          {/* Atmospheric lighting — soft cool sheen top-left, warm glow top-right. */}
          <div className="absolute -top-40 -left-32 size-[560px] rounded-full bg-white/[0.035] blur-[130px]" />
          <div className="absolute -top-32 -right-24 size-[520px] rounded-full bg-primary/20 blur-[150px]" />
          <div className="absolute top-1/3 -right-12 hidden size-[260px] rounded-full bg-primary/10 blur-[120px] sm:block" />
          <svg viewBox="0 0 1440 760" preserveAspectRatio="xMidYMax slice" fill="none" className="absolute inset-0 h-full w-full">
            <defs>
              <linearGradient id="nw-rim" x1="0" y1="0" x2="1440" y2="0" gradientUnits="userSpaceOnUse">
                <stop offset="0" stopColor="var(--color-primary)" stopOpacity="0" />
                <stop offset="0.06" stopColor="var(--color-primary)" stopOpacity="0.26" />
                <stop offset="0.35" stopColor="var(--color-primary)" stopOpacity="0.32" />
                <stop offset="0.60" stopColor="var(--color-primary)" stopOpacity="0.44" />
                <stop offset="0.84" stopColor="var(--color-primary)" stopOpacity="0.95" />
                <stop offset="0.94" stopColor="var(--color-primary)" stopOpacity="0.4" />
                <stop offset="1" stopColor="var(--color-primary)" stopOpacity="0" />
              </linearGradient>
              <radialGradient id="nw-atmo" cx="0.5" cy="0" r="0.8">
                <stop offset="0" stopColor="#2c3641" stopOpacity="0.35" />
                <stop offset="1" stopColor="#1e252d" stopOpacity="0" />
              </radialGradient>
            </defs>
            <rect x="0" y="0" width="1440" height="760" fill="url(#nw-atmo)" />
            {/* layered dune-waves — back bands sit lighter (lit), front bands darker, for depth */}
            <path d="M-60 330 C 240 322 470 420 720 498 C 930 562 1095 566 1270 506 C 1352 478 1414 450 1500 430 L1500 760 L-60 760 Z" fill="#2e3843" opacity="0.7" />
            <path d="M-60 388 C 240 380 470 478 720 556 C 930 620 1095 624 1270 564 C 1352 536 1414 508 1500 488 L1500 760 L-60 760 Z" fill="#242d37" />
            <path d="M-60 450 C 240 442 470 540 720 618 C 930 682 1095 686 1270 626 C 1352 598 1414 570 1500 550 L1500 760 L-60 760 Z" fill="#181f27" />
            <path d="M-60 512 C 240 504 470 602 720 680 C 930 744 1095 748 1270 688 C 1352 660 1414 632 1500 612 L1500 760 L-60 760 Z" fill="#0d1218" />
            {/* faint top sheen along two crests, catching the light */}
            <path d="M-60 330 C 240 322 470 420 720 498 C 930 562 1095 566 1270 506 C 1352 478 1414 450 1500 430" className="stroke-white/[0.06]" strokeWidth="1.5" strokeLinecap="round" />
            <path d="M-60 450 C 240 442 470 540 720 618 C 930 682 1095 686 1270 626 C 1352 598 1414 570 1500 550" className="stroke-white/[0.028]" strokeWidth="1.5" strokeLinecap="round" />
            {/* orange rim-light on the 2nd crest: wide blurred glow, then a crisp bright line, brightest as it rises to the right */}
            <path d="M-60 388 C 240 380 470 478 720 556 C 930 620 1095 624 1270 564 C 1352 536 1414 508 1500 488" stroke="url(#nw-rim)" strokeWidth="6" strokeLinecap="round" style={{ filter: 'blur(6px)' }} />
            <path d="M-60 388 C 240 380 470 478 720 556 C 930 620 1095 624 1270 564 C 1352 536 1414 508 1500 488" stroke="url(#nw-rim)" strokeWidth="1.4" strokeLinecap="round" />
            {/* a single warm node where the rim is brightest */}
            <circle cx="1210" cy="584" r="9" fill="var(--color-primary)" opacity="0.7" style={{ filter: 'blur(7px)' }} />
            <circle cx="1210" cy="584" r="2.5" fill="#ffd9b0" opacity="0.9" style={{ filter: 'blur(1.5px)' }} />
          </svg>
        </div>
        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-24">
          <div className="mb-10 text-center">
            <div className="mb-5 flex items-center justify-center gap-4">
              <span aria-hidden className="h-px w-14 bg-gradient-to-r from-transparent to-white/30 sm:w-24" />
              <span className="inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/10 px-4 py-1.5 font-mono text-[11px] font-medium tracking-[0.22em] text-white uppercase">
                <Star className="size-3.5 fill-primary text-primary" aria-hidden /> Skills in practice
              </span>
              <span aria-hidden className="h-px w-14 bg-gradient-to-l from-transparent to-white/30 sm:w-24" />
            </div>
            <h2 className="text-[clamp(30px,5vw,44px)] font-semibold tracking-tight text-white">What these skills look like at <span className="text-primary">work.</span></h2>
            <p className="mt-2 text-sm text-white/70">From marketing campaigns to project delivery and performance control.</p>
          </div>
          <div className="stagger grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {PRACTICE.map((c, i) => (
              <PracticeCard key={c.title} c={c} index={i} />
            ))}
          </div>
        </div>
      </section>
      <WhyLearnHub />
      <section id="instructors" className="scroll-mt-20 bg-[#faeee0] dark:bg-surface-2/40">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16 lg:py-20">
          <div className="mx-auto max-w-2xl text-center">
            <SectionEyebrow>Our instructors</SectionEyebrow>
            <h2 className="mt-4 text-[clamp(30px,5vw,44px)] leading-[1.05] font-bold tracking-tight text-text">
              The people behind your <span className="text-primary">learning.</span>
            </h2>
            <p className="mx-auto mt-4 max-w-md text-muted">Meet the teaching team for our professional programmes.</p>
          </div>
          <div className="mt-12">
            <Instructors />
          </div>
        </div>
      </section>
      <Membership />
    </>
  )
}
