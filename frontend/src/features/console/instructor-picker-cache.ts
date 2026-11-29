/** Only a fresh, complete server result may answer a narrower search locally. */
export const INSTRUCTOR_PICKER_LIMIT = 50
export const INSTRUCTOR_PICKER_FRESH_MS = 30_000

export function normalizeCourseTitle(value: string): string {
  return value.normalize('NFKD').toLowerCase().replace(/[\p{M}\u0640]/gu, '')
    .replace(/[\u0649\u06cc]/g, '\u064a').replace(/\u0629/g, '\u0647').replace(/\u06a9/g, '\u0643')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim()
}

function oneTypo(a: string, b: string): boolean {
  if (Math.abs(a.length - b.length) > 1) return false
  if (a.length === b.length) {
    const diff = [...a].flatMap((char, i) => char === b[i] ? [] : [i])
    return diff.length <= 1 || (diff.length === 2 && diff[1] === diff[0] + 1 && a[diff[0]] === b[diff[1]] && a[diff[1]] === b[diff[0]])
  }
  const [shorter, longer] = a.length < b.length ? [a, b] : [b, a]
  for (let i = 0; i < shorter.length; i++) if (shorter[i] !== longer[i]) return shorter.slice(i) === longer.slice(i + 1)
  return true
}

function titleScore(title: string, term: string): number | undefined {
  if (title === term) return 0
  const words = title.split(' ')
  let score = 10
  for (const token of term.split(' ')) {
    const best = Math.min(...words.map(word => word === token ? 0 : word.startsWith(token) ? 1 : word.includes(token) ? 2 : token.length >= 4 && oneTypo(token, word) ? 3 : 100))
    if (best === 100) return undefined
    score += best
  }
  return title.includes(term) ? Math.min(score, title.startsWith(term) ? 1 : 2) : score
}

export function smartInstructorCourses<T extends { title: string; id?: string }>(rows: T[], query: string): T[] {
  if (!query.trim()) return rows
  const term = normalizeCourseTitle(query.trim().slice(0, 100))
  if (!term) return []
  const compare = (a: string, b: string) => a < b ? -1 : a > b ? 1 : 0
  return rows.map(row => ({ row, title: normalizeCourseTitle(row.title), score: titleScore(normalizeCourseTitle(row.title), term) }))
    .filter((hit): hit is typeof hit & { score: number } => hit.score !== undefined)
    .sort((a, b) => a.score - b.score || compare(a.title, b.title) || compare(a.row.id ?? '', b.row.id ?? ''))
    .slice(0, INSTRUCTOR_PICKER_LIMIT).map(hit => hit.row)
}

export function cachedInstructorCourses<T extends { title: string }>(rows: T[] | undefined, updatedAt: number, query: string, now = Date.now()): T[] | undefined {
  if (!rows || rows.length >= INSTRUCTOR_PICKER_LIMIT || now - updatedAt >= INSTRUCTOR_PICKER_FRESH_MS) return undefined
  return smartInstructorCourses(rows, query)
}
