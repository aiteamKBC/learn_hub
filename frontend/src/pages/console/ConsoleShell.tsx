import { ShieldCheck, BarChart3, BookOpen, Building2, CalendarDays, GraduationCap, LayoutDashboard, MessageSquare, MessagesSquare, Receipt, Settings, Stamp, Tags, Undo2, Users, Wallet, WalletCards } from 'lucide-react'

import { ApiError } from '@/api/client'
import { Backdrop } from '@/components/art/backdrops'
import { MarketplaceNav } from '@/components/layout/MarketplaceNav'
import { type NavSection, WorkspaceLayout } from '@/components/layout/WorkspaceLayout'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Link } from '@/lib/router'
import { useNavCounts } from '@/features/console/api'

type CountKey = 'approvals' | 'tickets_open' | 'reports_open' | 'payout_requests'

/** A live count in the sidebar (hidden at zero). */
function NavCount({ k, label }: { k: CountKey[]; label: string }) {
  const { data } = useNavCounts()
  const n = k.reduce((sum, key) => sum + (data?.[key] ?? 0), 0)
  if (!n) return null
  return (
    <span className="ml-auto inline-flex min-w-5 animate-pop-in items-center justify-center rounded-full bg-primary px-1.5 text-[11px] font-semibold text-on-primary tabular" aria-label={`${n} ${label}`}>
      {n > 99 ? '99+' : n}
    </span>
  )
}

// Merged pages (hubs) hold the former separate links as sections: see app/console-hubs.tsx.
// Currencies live inside Pricing, notification templates inside Communications.
const consoleNav: NavSection[] = [
  {
    items: [{ to: '/console', label: 'Dashboard', Icon: LayoutDashboard, end: true }],
  },
  {
    title: 'Learning',
    items: [
      { to: '/console/courses', label: 'Courses', Icon: BookOpen },
      { to: '/console/instructors', label: 'Instructors', Icon: GraduationCap },
      { to: '/console/students', label: 'Students', Icon: Users },
      { to: '/console/coaching', label: 'Coaching', Icon: MessagesSquare },
      { to: '/console/quality', label: 'Quality', Icon: Stamp, badge: <NavCount k={['approvals', 'reports_open']} label="items waiting for approval or review" /> },
    ],
  },
  {
    title: 'Money',
    items: [
      { to: '/console/sales', label: 'Sales', Icon: Receipt },
      { to: '/console/pricing', label: 'Pricing & offers', Icon: Tags },
      { to: '/console/wallets', label: 'Token wallets', Icon: WalletCards },
      { to: '/console/payouts', label: 'Instructor pay', Icon: Wallet, badge: <NavCount k={['payout_requests']} label="payout requests waiting" /> },
      { to: '/console/reports', label: 'Reports', Icon: BarChart3 },
    ],
  },
  {
    title: 'Companies',
    items: [
      { to: '/console/companies', label: 'Companies', Icon: Building2 },
      { to: '/console/corporate', label: 'Company training', Icon: CalendarDays, end: true },
      { to: '/console/corporate/cases', label: 'Refunds and departures', Icon: Undo2 },
    ],
  },
  {
    title: 'Platform',
    items: [
      { to: '/console/communications', label: 'Communications', Icon: MessageSquare, badge: <NavCount k={['tickets_open']} label="open tickets" /> },
      { to: '/console/settings', label: 'Site & settings', Icon: Settings },
    ],
  },
]

/** The admin console frame: navy sidebar (drawer on phones), circuit artwork by default,
 * the global search in the header. Loaded only by staff (its own chunk). */
export function ConsoleShell() {
  const { error } = useNavCounts()
  if (error instanceof ApiError && error.code === 'mfa_required') return <MfaRequired />
  return <WorkspaceLayout area="Admin" sections={consoleNav} art="circuit" topBar={<MarketplaceNav workspace />} />
}

/** Settings > Security can require 2-step sign-in for staff: until it is on, the console API
 * answers 403 mfa_required, so send the person to set it up instead of showing errors. */
function MfaRequired() {
  return (
    <main className="relative grid min-h-dvh place-items-center overflow-hidden bg-bg px-4">
      <Backdrop variant="circuit" height="100%" />
      <Card className="relative w-full max-w-md animate-reveal p-6 text-center">
        <span className="mx-auto flex size-12 items-center justify-center rounded-full bg-primary-soft text-primary-soft-text">
          <ShieldCheck className="size-6" aria-hidden />
        </span>
        <h1 className="mt-4 text-xl font-semibold tracking-tight">Turn on 2-step sign-in</h1>
        <p className="mt-2 text-sm text-muted">Staff must use 2-step sign-in to open the admin console. It takes a minute with an authenticator app.</p>
        <Button className="mt-5 w-full" asChild>
          <Link to="/account">Set up 2-step sign-in</Link>
        </Button>
      </Card>
    </main>
  )
}
