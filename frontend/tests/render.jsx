import React from 'react'
import { MemoryRouter } from 'react-router'
import { renderToStaticMarkup } from 'react-dom/server'
import assert from 'node:assert/strict'
import { Welcome, Workspace } from '../src/main'
import { Context } from '../src/api'
import { notificationPath, Inbox } from '../src/Board'
const citizen = { role: 'citizen', id: 'a' }
assert.equal(notificationPath({}, citizen), '/profile')
assert.equal(notificationPath({}, { role: 'admin' }), '/manage')
assert.equal(
  notificationPath({ petition_id: 1, petition__owner_id: 'a' }, citizen),
  '/case/1',
)
assert.equal(
  notificationPath({ petition_id: 1, petition__owner_id: 'b' }, citizen),
  '/feed/1',
)
assert.equal(
  notificationPath({ petition_id: 1 }, { role: 'officer' }),
  '/case/1',
)
const notice = renderToStaticMarkup(
  <MemoryRouter>
    <Context.Provider
      value={{
        user: citizen,
        messages: [
          {
            id: 1,
            message: 'Petition received.',
            created: '2026-01-01',
            read: false,
          },
          {
            id: 2,
            message: 'Status updated',
            created: '2026-01-01',
            read: true,
          },
        ],
      }}
    >
      <Inbox />
    </Context.Provider>
  </MemoryRouter>,
)
assert.ok(
  notice.includes('Unread (1)') && notice.includes('Petition received.'),
)
import { needsPriorityReview, groupMatches, StaffSummary } from '../src/Board'
import { Applications, Performance } from '../src/Dashboard'
const performanceView = renderToStaticMarkup(
  <Performance
    period="daily"
    report={{
      overall: { open: 0, overdue: 0, ratings: 0, feedback: 0, timed: 0 },
      departments: [],
      days: 7,
      as_of: '2026-01-01',
      trends: { daily: [] },
    }}
  />,
)
assert.ok(
  performanceView.includes('Unrated') &&
    performanceView.includes('Download CSV'),
)
const requests = renderToStaticMarkup(
  <Applications
    rows={[
      {
        id: 1,
        full_name: 'Test applicant',
        department__name: 'Water Supply',
        department__active: true,
        user__email: 'office@example.test',
        created: '2026-01-01',
      },
    ]}
  />,
)
assert.ok(
  requests.includes('Water Supply') &&
    requests.includes('Approve access') &&
    requests.includes('Decline'),
)
import { Progress } from '../src/Board'
import { Worklist } from '../src/Dashboard'
import { LoadState } from '../src/api'
const pending = { id: 'abc', status: 'AWAITING_INFORMATION' }
const tracker = renderToStaticMarkup(<Progress p={pending} citizen />)
assert.ok(
  tracker.includes('#citizen-response') &&
    tracker.includes('aria-current="step"'),
)
const rejected = renderToStaticMarkup(
  <Progress p={{ status: 'REJECTED' }} citizen />,
)
assert.ok(
  rejected.includes('official remarks') && !rejected.includes('Resolved'),
)
const shortcuts = (role) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <Worklist
        user={{ role, id: 'a' }}
        rows={[pending, { id: 'def', status: 'DRAFT' }]}
      />
    </MemoryRouter>,
  )
assert.ok(
  shortcuts('citizen').includes('/draft/def') &&
    shortcuts('citizen').includes('/case/abc'),
)
assert.ok(
  shortcuts('admin').includes('/manage') &&
    !shortcuts('officer').includes('/manage'),
)
assert.ok(
  renderToStaticMarkup(<LoadState error="Offline" />).includes('Try again'),
)
import { DepartmentRouting } from '../src/Board'
function routing(role, department) {
  const p = {
    department,
    officers: [{ id: 'officer', username: 'Officer' }],
    status: 'UNDER_REVIEW',
    steps: {},
  }
  return renderToStaticMarkup(
    <DepartmentRouting
      p={p}
      user={{ role, id: 'officer' }}
      deps={[]}
      field={() => ({})}
      form={{}}
    />,
  )
}
const officerView = routing('officer', 'Water Supply')
assert.ok(
  officerView.includes('Accept petition') &&
    officerView.includes('Return to administrator'),
)
assert.ok(!officerView.includes('Select department'))
assert.ok(routing('admin', null).includes('Department decision required'))
assert.ok(routing('admin', 'Water Supply').includes('Correct department'))
import { DepartmentTasks } from '../src/Board'
const shared = {
  tasks: [
    {
      id: 1,
      department: 'Roads',
      status: 'UNDER_REVIEW',
      mine: true,
      score: 0.95,
    },
    {
      id: 2,
      department: 'Sanitation',
      status: 'RESOLVED',
      mine: false,
      score: 0.89,
    },
  ],
}
const progress = renderToStaticMarkup(
  <DepartmentTasks p={shared} user={{ role: 'officer' }} />,
)
assert.ok(
  progress.includes('1 of 2 complete') &&
    progress.includes('Accept task') &&
    progress.includes('95.0%'),
)
import { TriageOverview } from '../src/Board'
const triage = renderToStaticMarkup(
  <TriageOverview
    p={{
      title: 'Wiring',
      description: 'Exposed <wires>',
      department: 'Electricity',
      urgency: 'HIGH',
      matches: [],
      steps: {
        urgency: {
          value: {
            level: 'CRITICAL',
            explanation: 'Reported indicator: live wire',
          },
        },
        summary: { ok: false, error: 'Private report' },
        duplicates: { ok: true },
      },
    }}
  />,
)
assert.ok(
  triage.includes('live wire') && triage.includes('Exposed &lt;wires&gt;'),
)
assert.ok(
  triage.includes('Duplicate check skipped because no area or map pin was supplied') &&
    !triage.includes('Gemini summary'),
)
const summary = renderToStaticMarkup(
  <StaffSummary
    result={{
      ok: true,
      value: { summary: 'Test <script>', issue: 'Leaking pipe' },
    }}
  />,
)
assert.ok(summary.includes('Test &lt;script&gt;'))
assert.ok(summary.includes('Not stated'))
assert.equal(renderToStaticMarkup(<StaffSummary result={{ ok: false }} />), '')
const candidates = [
  { score: 0.9369 },
  { score: 0.937 },
  { score: 0.99, confirmed: false },
  { score: 0.85, confirmed: true },
  { score: 0.96 },
]
assert.deepEqual(
  groupMatches(candidates).map((g) => [g.title, g.items.map((m) => m.score)]),
  [
    ['Strong candidates', [0.96, 0.937]],
    ['Possible matches', [0.9369]],
    ['Reviewed', [0.99, 0.85]],
  ],
)
assert.equal(candidates[0].score, 0.9369)
assert.deepEqual(groupMatches([]), [])
assert.ok(needsPriorityReview({ status: 'UNDER_REVIEW', urgency: 'UNKNOWN' }))
assert.ok(needsPriorityReview({ status: 'ASSIGNED', urgency: 'CRITICAL' }))
assert.ok(!needsPriorityReview({ status: 'RESOLVED', urgency: 'HIGH' }))
assert.ok(!needsPriorityReview({ status: 'PROCESSING', urgency: 'UNKNOWN' }))
for (const [path, role, expected] of [
  ['/', null, 'Every Voice Matters'],
  ['/register', null, 'Join CivicConnect'],
  ['/register/authority', null, 'Request officer access'],
  ['/login', null, 'Welcome back'],
  ['/feed', 'citizen', 'What needs attention'],
  ['/new', 'citizen', 'Who can see this'],
  ['/new', 'citizen', 'Choose on map'],
  ['/queue', 'officer', 'Incoming petitions'],
  ['/priority', 'officer', 'Manual urgency review'],
  ['/inbox', 'citizen', 'Mark all as read'],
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
  if (path === '/new') {
    assert.ok(html.includes('Record voice') && html.includes('Choose files'))
    assert.equal(html.match(/>Camera<\/button>/g)?.length, 1)
    assert.ok(html.includes('Photo') && html.includes('Video'))
  }
  console.log('PASS', path)
}
