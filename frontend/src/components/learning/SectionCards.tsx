import { CheckCircle2 } from 'lucide-react'

import { sectionTitle } from '@/components/learning/CourseWorkspace'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { cn } from '@/lib/cn'

type SectionCard = { id: string; title: string; component_count: number; completed_count?: number }

/** A course's sections as cards, each with the learner's progress in that section.
 *  Used by the learner course page and the console's "Preview as learner". */
export function SectionCards({ weeks, resumeWeek, open }: { weeks: SectionCard[]; resumeWeek?: string | null; open: (id: string) => void }) {
  return <div className="stagger grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{weeks.map((item, number) => {
    const done = item.completed_count ?? 0
    const pct = item.component_count ? Math.round((done / item.component_count) * 100) : 0
    const status = pct >= 100 ? 'Completed' : pct > 0 ? 'In progress' : 'Not started'
    return <button key={item.id} type="button" onClick={() => open(item.id)} className="group flex min-h-48 flex-col rounded-2xl border border-border bg-surface p-5 text-left shadow-sm transition duration-200 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary motion-reduce:transform-none">
      <span className="flex items-start justify-between gap-3">
        <span className={cn('grid size-9 shrink-0 place-items-center rounded-full text-sm font-semibold', pct >= 100 ? 'bg-success-soft text-success' : 'bg-primary-soft text-primary-soft-text')}>{pct >= 100 ? <CheckCircle2 className="size-4" aria-hidden /> : number + 1}</span>
        <Badge tone={pct >= 100 ? 'success' : pct > 0 ? 'primary' : 'neutral'}>{status}</Badge>
      </span>
      <span className="mt-4 line-clamp-2 text-base leading-snug font-semibold group-hover:text-primary">{sectionTitle(item.title)}</span>
      <span className="mt-1 text-sm text-muted">{item.component_count} {item.component_count === 1 ? 'activity' : 'activities'}{resumeWeek === item.id ? ' · Continue here' : ''}</span>
      <span className="mt-auto block pt-5">
        <span className="mb-1.5 flex justify-between gap-2 text-xs text-muted"><span>{done} of {item.component_count} completed</span><strong className="tabular text-text">{pct}%</strong></span>
        <Progress value={pct} label={`${sectionTitle(item.title)} progress`} className="h-2" />
      </span>
    </button>
  })}</div>
}
