import assert from 'node:assert/strict'
import test from 'node:test'
import { insertEvidence } from '../src/evidence.mjs'

test('preserve written text and focus the new transcript', () => {
  const result = insertEvidence('At the school   ', ' broken wager pipe ')
  assert.equal(result.value, 'At the school\nbroken wager pipe')
  assert.equal(result.value.slice(result.start), 'broken wager pipe')
  assert.deepEqual(insertEvidence(result.value, 'broken wager pipe'), result)
})

test('never silently truncate a long transcript or add empty text', () => {
  assert.ok(insertEvidence('x'.repeat(7999), 'ab').error)
  assert.ok(insertEvidence('text', '   ').error)
  assert.equal(insertEvidence('', 'x'.repeat(8000)).value.length, 8000)
})
