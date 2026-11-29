/** Only a fresh, complete server result may answer a narrower search locally. */
export const INSTRUCTOR_PICKER_LIMIT = 50
export const INSTRUCTOR_PICKER_FRESH_MS = 30_000

export function cachedInstructorCourses<T extends { title: string }>(rows: T[] | undefined, updatedAt: number, query: string, now = Date.now()): T[] | undefined {
  if (!rows || rows.length >= INSTRUCTOR_PICKER_LIMIT || now - updatedAt >= INSTRUCTOR_PICKER_FRESH_MS) return undefined
  const term = query.trim().slice(0, 100).toLowerCase()
  return rows.filter(row => row.title.toLowerCase().includes(term))
}
