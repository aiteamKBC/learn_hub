/**
 * Shared source of truth for the four Evidrise launch programmes.
 *
 * These are owner-supplied display records for the marketing homepage. Fees, durations,
 * lesson counts, delivery modes, ratings, accreditation and instructor assignments have NOT
 * been supplied, so they are intentionally absent — an unknown price is not zero and must
 * never render as "Free". The homepage uses the text "Enquire for details" instead.
 *
 * NOTE: there are no backend catalogue records for these four programmes yet, so a true
 * per-programme detail page and code search need backend seeding. Until then the helpers
 * below resolve to the closest working destination (the catalogue, filtered by subject area
 * where the backend has a matching category). See docs/NEEDS-USER.md.
 */

export type ProgrammeCode = 'ME' | 'MM' | 'PCP' | 'APM'
export type SubjectAreaKey = 'marketing' | 'projects'

export type Programme = {
  id: string
  code: ProgrammeCode
  title: string
  level: 4 | 6
  /** Display category. */
  category: string
  /** Subject-area key used for catalogue filtering and the browse groups. */
  area: SubjectAreaKey
  summary: string
}

export const PROGRAMMES: Programme[] = [
  {
    id: 'me-l4',
    code: 'ME',
    title: 'Marketing Executive',
    level: 4,
    category: 'Marketing',
    area: 'marketing',
    summary: 'Plan marketing campaigns, understand audiences and evaluate results.',
  },
  {
    id: 'mm-l6',
    code: 'MM',
    title: 'Marketing Management',
    level: 6,
    category: 'Marketing',
    area: 'marketing',
    summary: 'Develop marketing strategy, manage budgets and lead campaign delivery.',
  },
  {
    id: 'pcp-l6',
    code: 'PCP',
    title: 'Project Control Professional',
    level: 6,
    category: 'Project Management & Controls',
    area: 'projects',
    summary: 'Plan and monitor project costs, schedules, risks and performance.',
  },
  {
    id: 'apm-l4',
    code: 'APM',
    title: 'Associate Project Management',
    level: 4,
    category: 'Project Management & Controls',
    area: 'projects',
    summary: 'Coordinate project activities, resources, stakeholders and delivery.',
  },
]

/** Compact subject-area labels for filter chips and browse cards. */
export const AREA_LABEL: Record<SubjectAreaKey, string> = {
  marketing: 'Marketing',
  projects: 'Projects & Controls',
}

export const byCode = (code: ProgrammeCode) => PROGRAMMES.find((p) => p.code === code)
export const inArea = (area: SubjectAreaKey) => PROGRAMMES.filter((p) => p.area === area)
export const countAll = PROGRAMMES.length

/**
 * Catalogue destination for a subject area (or the whole catalogue when omitted).
 * The backend has a `marketing` category; it has no "projects" category yet, so that area
 * opens the unfiltered catalogue for now (reported in docs/NEEDS-USER.md).
 */
export function catalogueHref(area?: SubjectAreaKey) {
  if (area === 'marketing') return '/courses?category=marketing'
  return '/courses'
}

/**
 * Best-effort destination for a single programme. No backend record exists yet, so this
 * resolves to the catalogue filtered by the programme's subject area — the closest working
 * page — until the programmes are seeded and real detail pages exist.
 */
export function programmeHref(code: ProgrammeCode) {
  const p = byCode(code)
  return catalogueHref(p?.area)
}
