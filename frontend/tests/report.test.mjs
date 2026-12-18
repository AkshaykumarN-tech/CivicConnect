import test from 'node:test'
import assert from 'node:assert/strict'
import { reportCSV } from '../src/report.mjs'
test('report escapes spreadsheet formulas and exports only selected totals', () => {
  const report = {
    days: 7,
    as_of: '2026-01-01',
    overall: { name: 'All' },
    departments: [
      { name: ' =HYPERLINK(1)', feedback: 2, secret: 'never export' },
      { name: 'Roads, "North"' },
    ],
    trends: {
      daily: [{ start: '2026-01-01', submitted: 2, resolved: 1 }],
      monthly: [],
    },
  }
  const csv = reportCSV(report, 'daily')
  assert.ok(csv.includes("' =HYPERLINK"))
  assert.ok(csv.includes('Roads, ""North""'))
  assert.ok(csv.includes('"2026-01-01","2","1"'))
  assert.ok(!csv.includes('never export'))
})
