import assert from 'node:assert/strict'
import test from 'node:test'
import { readFileSync } from 'node:fs'
import { cachedInstructorCourses, smartInstructorCourses } from '../../frontend/src/features/console/instructor-picker-cache.ts'

test('fresh complete server results answer search without another request', () => {
  const rows = [{ title: 'Python Basics' }, { title: 'Project management' }]
  assert.deepEqual(cachedInstructorCourses(rows, 1000, '  PYTH  ', 1100), [rows[0]])
  assert.deepEqual(cachedInstructorCourses(rows, 1000, 'missing', 1100), [])
  assert.equal(rows.length, 2)
})
test('a full page cannot establish completeness and must search the server', () => {
  for (const size of [50, 51]) assert.equal(cachedInstructorCourses(Array.from({ length: size }, () => ({ title: 'Python' })), 1000, 'python', 1100), undefined)
})
test('missing or expired snapshots must search the server', () => {
  assert.equal(cachedInstructorCourses(undefined, 1000, 'python', 1100), undefined)
  assert.equal(cachedInstructorCourses([{ title: 'Python' }], 1000, 'python', 31000), undefined)
})
test('empty complete result and blank search remain valid', () => {
  assert.deepEqual(cachedInstructorCourses([], 1000, 'python', 1100), [])
  const rows = [{ title: 'Python' }]
  assert.deepEqual(cachedInstructorCourses(rows, 1000, ' ', 1100), rows)
})
test('query length matches the server limit', () => {
  const title = 'a'.repeat(100)
  assert.deepEqual(cachedInstructorCourses([{ title }], 1000, title + 'b', 1100), [{ title }])
})

const cases = JSON.parse(readFileSync(new URL('./instructor_search_cases.json', import.meta.url), 'utf8'))
for (const scenario of cases) test(`smart search: ${scenario.name}`, () => {
  const rows = scenario.titles.map((title, i) => ({ title, id: String(i) }))
  assert.deepEqual(smartInstructorCourses(rows, scenario.query).map(row => row.title), scenario.expected)
  assert.deepEqual(cachedInstructorCourses(rows, 1000, scenario.query, 1100).map(row => row.title), scenario.expected)
})
