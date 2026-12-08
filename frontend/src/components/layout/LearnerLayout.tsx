import { Award, Bell, BookOpen, ClipboardCheck, Coins, Compass, Crown, GraduationCap, Heart, HeartPulse, LifeBuoy, Package, PenTool, ReceiptText, ScrollText, Settings, Sparkles, Trophy, Tag, type LucideIcon, UserRound, Users, Video } from 'lucide-react'
import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import { DashboardBackdrop } from '@/components/art/dashboard-backdrop'
import { Logo } from '@/components/ui/logo'
import { useMe } from '@/features/identity/auth'
import { useWorkspace } from '@/features/identity/workspace'
import { useQuery } from '@tanstack/react-query'
import { api, unwrap } from '@/api/client'
import { cn } from '@/lib/cn'
import { CourseLinksProvider } from '@/lib/course-links'
import { Link, NavLink } from '@/lib/router'
import { useScrollMemory } from '@/lib/scroll-restoration'

import { LearnerHeaderSlotContext } from './learner-header'

// `company`: employee self-service, only while "Learning as" a company is active.
// `personal`: consumer shopping, hidden only while the company learning workspace is active.
type LearnerNavItem = {
  to: string
  label: string
  Icon: LucideIcon
  end?: boolean
  company?: boolean
  personal?: boolean
  /** a small count next to the label */
  badge?: 'live'
}

type LearnerNavSection = { label: string; items: LearnerNavItem[] }

// Merged pages (hubs) hold the former separate links as sections: see app/learner-hubs.tsx.
const sections: LearnerNavSection[] = [
  {
    label: 'Learning',
    items: [
      { to: '/learn', label: 'My learning', Icon: BookOpen, end: true },
      { to: '/learn/browse', label: 'Browse courses', Icon: Compass },
      { to: '/learn/live', label: 'Live & coaching', Icon: Video, badge: 'live' },
      { to: '/learn/achievements', label: 'Achievements', Icon: Trophy },
    ],
  },
  {
    label: 'Growth',
    items: [
      { to: '/learn/skills', label: 'Skills', Icon: Sparkles, company: true },
      { to: '/learn/reviews', label: 'Reviews & policies', Icon: ClipboardCheck, company: true },
      { to: '/learn/wellbeing', label: 'Wellbeing', Icon: HeartPulse, company: true },
    ],
  },
  {
    label: 'Me',
    items: [
      { to: '/profile', label: 'My profile', Icon: UserRound },
      { to: '/billing', label: 'Wallet & billing', Icon: Wallet, personal: true },
      { to: '/account', label: 'Settings', Icon: Settings, end: true },
      { to: '/support', label: 'Help & support', Icon: LifeBuoy },
    ],
  },
]

/** The catalogue pages that used to sit in the top navigation (home keeps it). Guests
 *  see only this section; signed-in learners see it below their own learning. */
function exploreSection(signedIn: boolean): LearnerNavSection {
  return {
    label: 'Explore',
    items: [
      ...(signedIn ? [] : [{ to: '/courses', label: 'Browse courses', Icon: Compass }]),
      { to: '/programmes', label: 'Programmes', Icon: GraduationCap },
      { to: '/instructors', label: 'Instructors', Icon: Users },
      { to: '/plans', label: 'Plans', Icon: Tag, end: true },
    ],
  }
}

/** The learner's own area, inside the public header: the desktop sidebar follows
 * the same full-height navy treatment as the admin and business dashboards.
 *
 * Laid out as a grid so the page title sits in a band across the top (right of
 * the sidebar), and the sidebar card lines up with the first content card below
 * it. Pages feed the band through <LearnerHeader> / <PageHeader>. */
export function LearnerLayout() {
  const navRef = useScrollMemory<HTMLElement>('learner-nav')
  const { org } = useWorkspace()
  // "Learning as" a company is active; employee self-service belongs to this mode only.
  const inCompanyMode = !!org
  const { data: me } = useMe()
  const hidePersonal = inCompanyMode || !!me?.memberships.length
  const [slot, setSlot] = useState<HTMLDivElement | null>(null)
  const [closed, setClosed] = useState<Set<string>>(() => new Set())
  const { pathname } = useLocation()
  const visibleSections = (me ? [sections[0], exploreSection(true), ...sections.slice(1)] : [exploreSection(false)])
    .map((section) => ({
      ...section,
      items: section.items.filter((item) => {
        if (item.company) return inCompanyMode
        if (item.personal) return !hidePersonal
        return true
      }),
    }))
    .filter((section) => section.items.length)
  const owner = ownerOf(pathname)
  const isHere = (item: LearnerNavItem) =>
    owner === item.to || (item.end ? pathname === item.to : pathname === item.to || pathname.startsWith(item.to + '/'))
  // same cache entry as useMyLiveSessions(), fetched here without pulling the learning API module into the main bundle
  const live = useQuery({ queryKey: ['my-live-sessions'], queryFn: () => unwrap(api.GET('/api/v1/learning/my/live-sessions')) })
  const upcoming = live.data?.filter((x) => x.is_upcoming).length ?? 0
  const badgeOf = (item: LearnerNavItem) => (item.badge === 'live' && upcoming ? upcoming : 0)
  const links = (dark = false) => visibleSections.map((section) => {
    // the group holding the current page always stays open
    const open = !closed.has(section.label) || section.items.some(isHere)
    const id = `nav-${dark ? 'd' : 'm'}-${section.label.toLowerCase()}`
    return (
    <div key={section.label} className="mt-4 first:mt-2">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setClosed((prev) => { const next = new Set(prev); if (next.has(section.label)) next.delete(section.label); else next.add(section.label); return next })}
        className={cn('flex w-full items-center justify-between rounded px-3 pb-1 text-[10px] font-medium tracking-wider uppercase transition-colors', dark ? 'text-nav-text-muted hover:text-white' : 'text-subtle hover:text-text')}
      >
        {section.label}
        <ChevronDown className={cn('size-3.5 transition-transform duration-200 motion-reduce:transition-none', !open && '-rotate-90')} aria-hidden />
      </button>
      <div id={id} hidden={!open} className="grid gap-0.5">
        {section.items.map((item) => {
          const { to, label, Icon, end } = item
          const n = badgeOf(item)
          return (
          <NavLink
            key={to}
            to={to}
            end={end}
            aria-current={owner === to ? 'page' : undefined}
            className={({ isActive: active }) => { const isActive = active || owner === to; return (
              dark
                ? cn(
                    'relative flex h-10 items-center gap-2.5 rounded-md px-3 text-[13px] font-medium transition-colors',
                    isActive
                      ? "bg-nav-active text-nav-text-active before:absolute before:top-1/2 before:left-0 before:h-5 before:w-[3px] before:-translate-y-1/2 before:rounded-r-full before:bg-nav-active-bar before:content-['']"
                      : 'text-nav-text hover:bg-nav-hover hover:text-white',
                  )
                : cn(
                    'flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors',
                    isActive ? 'bg-primary-soft text-primary-soft-text' : 'text-muted hover:bg-surface-2 hover:text-text',
                  )
            ) }}
          >
            <Icon className={cn('shrink-0', dark ? 'size-[17px]' : 'size-[18px]')} strokeWidth={dark ? 1.9 : 2} aria-hidden />
            <span className="truncate">{label}</span>
            {n ? (
              <span className={cn('ml-auto rounded-full px-1.5 text-[11px] font-semibold tabular', dark ? 'bg-white/12 text-white' : 'bg-primary-soft text-primary-soft-text')} aria-label={`${n} upcoming`}>
                {n}
              </span>
            ) : null}
          </NavLink>
          )
        })}
      </div>
    </div>
    )
  })
  return (
    <div className="relative isolate min-h-[calc(100dvh-4rem)] lg:ml-[272px]">
      {/* Fixed to the viewport so the warm artwork sits behind the frosted header too,
          letting the nav bar blend into the background instead of being a white strip. */}
      <DashboardBackdrop className="animate-fade-in fixed inset-0 -z-10" />
      <aside className="fixed inset-y-0 left-0 z-50 hidden w-[272px] flex-col bg-nav text-nav-text lg:flex">
        <div className="flex h-16 shrink-0 items-center border-b border-white/10 bg-nav px-5">
          <Link to="/" aria-label="Home"><Logo /></Link>
        </div>
        <p className="mx-5 mt-2.5 mb-1 inline-flex w-fit rounded-full bg-white/8 px-2.5 py-0.5 text-[10.5px] font-medium tracking-wide text-nav-text uppercase">{me ? 'Learner' : 'Explore'}</p>
        <nav data-lenis-prevent aria-label="My learning" className="sidebar-scroll grid flex-1 content-start overflow-y-auto px-3 pt-0.5 pb-3">
          {links(true)}
        </nav>
      </aside>
      <div className="relative mx-auto grid max-w-[90rem] grid-cols-1 px-4 py-6 sm:px-6 lg:py-8">
        <details key={pathname} className="mb-5 rounded-xl border border-border bg-surface/90 p-2 shadow-sm lg:hidden">
          <summary className="cursor-pointer rounded-lg px-3 py-3 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-primary">Learning & work menu</summary>
          <nav aria-label="Learning and work" className="mt-2 grid gap-1">{links()}</nav>
        </details>
        <div ref={setSlot} />
        <div className="min-w-0">
          <LearnerHeaderSlotContext.Provider value={slot}>
            <CourseLinksProvider value={{ base: me ? '/learn/browse' : '/courses', inWorkspace: true }}>
              <Outlet />
            </CourseLinksProvider>
          </LearnerHeaderSlotContext.Provider>
        </div>
      </div>
    </div>
  )
}
