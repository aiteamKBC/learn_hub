import assert from 'node:assert/strict'
import test from 'node:test'
import { COMMERCIAL_KPIS, missingCommercialKpis, reportKpiDisplay, reportKpiValue } from '../../frontend/src/features/console/report-kpis.ts'

test('older Reports responses without purchasers preserve available metrics', () => {
  const report = Object.fromEntries(COMMERCIAL_KPIS.filter(key => key !== 'purchasers').map(key => [key, { value: 12 }]))
  assert.equal(reportKpiDisplay(report, 'purchasers'), 'Unavailable')
  assert.equal(reportKpiDisplay(report, 'orders'), 12)
  assert.deepEqual(missingCommercialKpis(report), ['purchasers'])
})

test('missing, null and malformed metrics never become zero or throw', () => {
  for (const report of [undefined, null, {}, { orders: null }, { orders: 10 }, { orders: { value: '10' } }, { orders: { value: NaN } }]) {
    assert.equal(reportKpiValue(report, 'orders'), null)
    assert.equal(reportKpiDisplay(report, 'orders'), 'Unavailable')
  }
})

test('real zero and negative net collected remain valid financial data', () => {
  assert.equal(reportKpiDisplay({ orders: { value: 0 } }, 'orders'), 0)
  assert.equal(reportKpiDisplay({ net: { value: -125 } }, 'net', value => `${value / 100}`), '-1.25')
  assert.equal(reportKpiDisplay({}, 'net', () => { throw new Error('Missing data must not be formatted') }), 'Unavailable')
})

test('current complete response has no missing metrics', () => {
  const report = Object.fromEntries(COMMERCIAL_KPIS.map(key => [key, { value: 0 }]))
  assert.deepEqual(missingCommercialKpis(report), [])
})
