import { BarChart3, UsersRound } from 'lucide-react'

import { PageHeader } from '@/components/ui/misc'
import { useRangeParam } from '@/features/console/ui'
import { cn } from '@/lib/cn'
import { type Schema, useUrlState } from '@/lib/url-state'

import { CommercialDashboard } from './CommercialDashboard'
import { departments, PEOPLE_QUARTERS, PeoplePerformanceDashboard, PeoplePerformanceFilters } from './PeoplePerformanceDashboard'

const DASHBOARD_STATE = {
  view: { kind: 'choice', options: ['people', 'commercial'] as const, default: 'people', push: true },
  department: { kind: 'choice', options: ['all', ...departments], default: 'all' },
  quarter: { kind: 'choice', options: PEOPLE_QUARTERS, default: 'Q4 2026' },
} satisfies Schema

/**
 * The Admin home has two focused workspaces. People & performance contains the
 * workforce view; Business & commercial mirrors the approved commercial-home
 * composition. Operational cards live on their dedicated console pages instead
 * of being repeated here.
 */
export function ConsoleDashboardPage() {
  const { value, set } = useUrlState(DASHBOARD_STATE)
  const { view, department, quarter } = value
  const setDepartment = (v: string) => set({ department: v })
  const setQuarter = (v: string) => set({ quarter: v })
  const [range, setRange] = useRangeParam()

  const setView = (nextView: 'people' | 'commercial') => set({ view: nextView })

  return (
    <>
      <PageHeader
        title={view === 'people' ? <><span className="mb-1 block font-mono text-[10px] font-semibold tracking-[.16em] text-primary uppercase">Good evening, Sam</span>Your people. Their potential.</> : 'Commercial home'}
        description={view === 'people' ? 'Cross-tenant workforce, learning and performance signals in one connected view.' : 'External course sales, platform revenue and the full customer funnel.'}
        actions={view === 'people'
          ? <PeoplePerformanceFilters department={department} quarter={quarter} onDepartmentChange={setDepartment} onQuarterChange={setQuarter} />
          : undefined}
      />

      <div className="mb-5 flex justify-end">
        <div className="inline-flex max-w-full overflow-x-auto rounded-xl border border-border bg-surface p-1 shadow-sm" role="tablist" aria-label="Admin dashboard view">
          <button type="button" role="tab" aria-selected={view === 'people'} onClick={() => setView('people')} className={cn('inline-flex h-9 items-center gap-2 rounded-lg px-3 text-xs font-medium whitespace-nowrap transition-colors [&_svg]:size-4', view === 'people' ? 'bg-primary text-on-primary shadow-sm' : 'text-muted hover:bg-surface-2 hover:text-text')}>
            <UsersRound /> People &amp; performance
          </button>
          <button type="button" role="tab" aria-selected={view === 'commercial'} onClick={() => setView('commercial')} className={cn('inline-flex h-9 items-center gap-2 rounded-lg px-3 text-xs font-medium whitespace-nowrap transition-colors [&_svg]:size-4', view === 'commercial' ? 'bg-primary text-on-primary shadow-sm' : 'text-muted hover:bg-surface-2 hover:text-text')}>
            <BarChart3 /> Business &amp; commercial
          </button>
        </div>
      </div>

      {view === 'people'
        ? <PeoplePerformanceDashboard department={department} quarter={quarter} />
        : <CommercialDashboard range={range} onRangeChange={setRange} />}
    </>
  )
}
