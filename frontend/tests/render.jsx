import React from 'react'
import { MemoryRouter } from 'react-router-dom'
import { renderToStaticMarkup } from 'react-dom/server'
import assert from 'node:assert/strict'
import { Welcome, Workspace } from '../src/main'
import { Context } from '../src/api'
import { needsPriorityReview, groupMatches } from '../src/Board'
const candidates = [
  {score:0.9369}, {score:0.937}, {score:0.99, confirmed:false},
  {score:0.85, confirmed:true}, {score:0.96},
]
assert.deepEqual(groupMatches(candidates).map(g => [g.title, g.items.map(m => m.score)]), [
  ['Strong candidates', [0.96, 0.937]],
  ['Possible matches', [0.9369]],
  ['Reviewed', [0.99, 0.85]],
])
assert.equal(candidates[0].score, 0.9369)
assert.deepEqual(groupMatches([]), [])
assert.ok(needsPriorityReview({status:'UNDER_REVIEW', urgency:'UNKNOWN'}))
assert.ok(needsPriorityReview({status:'ASSIGNED', urgency:'CRITICAL'}))
assert.ok(!needsPriorityReview({status:'RESOLVED', urgency:'HIGH'}))
assert.ok(!needsPriorityReview({status:'PROCESSING', urgency:'UNKNOWN'}))
for (const [path, role, expected] of [
  ['/', null, 'Every Voice Matters'],
  ['/register', null, 'Join CivicConnect'],
  ['/login', null, 'Welcome back'],
  ['/feed', 'citizen', 'What needs attention'],
  ['/new', 'citizen', 'Who can see this'],
  ['/queue', 'officer', 'Incoming petitions'],
  ['/priority', 'officer', 'Manual urgency review'],
  ['/profile', 'admin', 'Administration'],
]) {
  const user = role ? { role, alias: 'Demo', departments: [] } : null
  const html = renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <Context.Provider value={{ user }}>
        {user ? <Workspace /> : <Welcome />}
      </Context.Provider>
    </MemoryRouter>,
  )
  assert.ok(html.includes(expected), path)
  console.log('PASS', path)
}
