import { useQuery } from '@tanstack/react-query'
import { ChevronDown, Coins, FileText, Layers3 } from 'lucide-react'
import { useState } from 'react'
import { API_BASE_URL } from '@/lib/env'

type Activity = { id: string; title: string; kind: string; token_price: number | null }
type Section = { id: string; title: string; activities: Activity[] }
type Stage = { id: string; title: string; sections: Section[] }
type Curriculum = { source_course_id: string | null; stages: Stage[] }

export function usePublicLmsCurriculum(courseId: string) {
  return useQuery({
    queryKey: ['lms-public-curriculum', courseId],
    enabled: !!courseId,
    queryFn: async ({ signal }): Promise<Curriculum> => {
      const response = await fetch(`${API_BASE_URL}/api/v1/learning/lms-offers/${encodeURIComponent(courseId)}/curriculum`, { signal, credentials: 'include' })
      if (!response.ok) throw new Error('The course curriculum could not be loaded.')
      return response.json() as Promise<Curriculum>
    },
  })
}

export function LmsCurriculum({ stages }: { stages: Stage[] }) {
  const [openStages, setOpenStages] = useState<Set<string>>(() => new Set(stages.slice(0, 1).map(stage => stage.id)))
  const [openSections, setOpenSections] = useState<Set<string>>(() => new Set(stages[0]?.sections[0] ? [`${stages[0].id}:${stages[0].sections[0].id}`] : []))
  const toggle = (setter: React.Dispatch<React.SetStateAction<Set<string>>>, id: string) => setter(previous => {
    const next = new Set(previous)
    if (next.has(id)) next.delete(id); else next.add(id)
    return next
  })
  const sectionCount = stages.reduce((sum, stage) => sum + stage.sections.length, 0)
  return <section id="curriculum" className="scroll-mt-24 space-y-4" aria-labelledby="lms-curriculum-title">
    <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 id="lms-curriculum-title" className="text-2xl font-bold">Course curriculum</h2><p className="mt-1 text-sm text-muted">{stages.length} {stages.length === 1 ? 'stage' : 'stages'} · {sectionCount} {sectionCount === 1 ? 'section' : 'sections'}</p></div><button type="button" className="rounded-xl border border-border bg-surface px-4 py-2 text-sm font-semibold" onClick={() => setOpenStages(new Set(stages.map(stage => stage.id)))}>Expand all stages</button></div>
    {stages.map((stage, index) => <div key={stage.id} className="overflow-hidden rounded-xl border border-border bg-surface">
      <button type="button" aria-expanded={openStages.has(stage.id)} onClick={() => toggle(setOpenStages, stage.id)} className="flex w-full items-center gap-3 bg-primary-soft/55 px-4 py-4 text-left"><ChevronDown className={`size-5 shrink-0 text-primary transition-transform ${openStages.has(stage.id) ? '' : '-rotate-90'}`} /><span className="min-w-0 flex-1 font-bold">{stage.id === 'unassigned' ? stage.title : `Stage ${index + 1}: ${stage.title}`}</span><span className="text-sm text-muted">{stage.sections.length} {stage.sections.length === 1 ? 'section' : 'sections'}</span></button>
      {openStages.has(stage.id) && <div className="divide-y divide-border px-4">{stage.sections.map(section => {
        const key = `${stage.id}:${section.id}`
        return <div key={key}><button type="button" aria-expanded={openSections.has(key)} onClick={() => toggle(setOpenSections, key)} className="flex w-full items-center gap-3 py-4 text-left"><ChevronDown className={`size-4 shrink-0 transition-transform ${openSections.has(key) ? '' : '-rotate-90'}`} /><Layers3 className="size-5 shrink-0 text-muted" /><span className="min-w-0 flex-1 font-semibold">{section.title}</span><span className="text-sm text-muted">{section.activities.length} {section.activities.length === 1 ? 'activity' : 'activities'}</span></button>{openSections.has(key) && <ul className="mb-3 divide-y divide-border rounded-xl bg-surface-2">{section.activities.map(activity => <li key={activity.id} className="flex items-center gap-3 px-4 py-3"><FileText className="size-4 shrink-0 text-primary" /><span className="min-w-0 flex-1"><span className="block font-medium">{activity.title}</span><span className="text-xs capitalize text-muted">{activity.kind.replaceAll('_', ' ')}</span></span>{activity.token_price != null && <span className="inline-flex items-center gap-1 rounded-lg bg-primary-soft px-2 py-1 text-xs font-semibold text-primary"><Coins className="size-4" />{activity.token_price} tokens</span>}</li>)}</ul>}</div>
      })}</div>}
    </div>)}
    {!stages.length && <p className="rounded-xl border border-border bg-surface p-5 text-sm text-muted">Course curriculum is not available yet.</p>}
  </section>
}
