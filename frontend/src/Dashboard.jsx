import React, { useState } from 'react'
import {
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from 'recharts'
import { Link } from 'react-router'
import { api, useApp, useData, label, date, Empty } from './api'
import { downloadReport } from './report.mjs'
import { LoadState } from './api'
import {
  ArrowUpRight,
  ClipboardList,
  FilePenLine,
  MessageCircle,
  Shield,
} from 'lucide-react'
import { Card, needsPriorityReview } from './Board'
export function Worklist({ rows, user }) {
  const citizen = user.role === 'citizen'
  const waiting = rows.filter((p) => p.status === 'AWAITING_INFORMATION')
  const drafts = rows.filter((p) => p.status === 'DRAFT')
  const assigned = rows.filter(
    (p) => p.assigned_to_me ?? p.assignee === user.id,
  )
  const actions = citizen
    ? [
        [
          MessageCircle,
          'Reply requested',
          waiting.length,
          waiting.length ? '/case/' + waiting[0].id : '/mine',
        ],
        [
          FilePenLine,
          'Saved drafts',
          drafts.length,
          drafts.length ? '/draft/' + drafts[0].id : '/mine',
        ],
        [ClipboardList, 'My petitions', rows.length, '/mine'],
      ]
    : [
        [
          Shield,
          'Priority queue',
          rows.filter(needsPriorityReview).length,
          '/priority',
        ],
        [ClipboardList, 'Assigned to me', assigned.length, '/assigned'],
        ...(user.role === 'admin'
          ? [[FilePenLine, 'Administration', null, '/manage']]
          : []),
      ]
  return (
    <nav className="worklist" aria-label="Workspace shortcuts">
      {actions.map(([Icon, title, count, path]) => (
        <Link key={title} to={path}>
          <Icon />
          <span>{title}</span>
          <strong>{count}</strong>
          <ArrowUpRight />
        </Link>
      ))}
    </nav>
  )
}
export function Dashboard() {
  const [days, changeDays] = useState(7)
  const [period, changePeriod] = useState('daily')
  const [stats, retry, , error] = useData(
      'analytics/?days=' + days,
      30000,
      true,
    ),
    [rows, reload, , rowError] = useData('petitions/', 30000, true)
  const { citizen, user } = useApp()
  if (!stats || error)
    return (
      <LoadState error={error} retry={retry}>
        Loading overview...
      </LoadState>
    )
  return (
    <>
      <div className="heading">
        <h2>{citizen ? 'Your overview' : 'Service overview'}</h2>
        <Link className="btn" to={citizen ? '/new' : '/queue'}>
          {citizen ? 'New petition' : 'Review queue'}
        </Link>
      </div>
      {rows && !rowError && <Worklist rows={rows} user={user} />}
      {user.role === 'admin' && stats.pending_applications > 0 && (
        <Link className="panel notice" to="/manage#applications">
          <Shield /> Officer access requests ({stats.pending_applications})
          <ArrowUpRight />
        </Link>
      )}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        {Object.entries(stats)
          .filter(
            ([k, x]) =>
              k !== 'performance' &&
              !Array.isArray(x) &&
              ['total', 'pending', 'progress', 'resolved'].includes(k),
          )
          .map(([k, x]) => (
            <div className="panel metric" key={k}>
              <p>
                {{
                  progress: 'In progress',
                  mean_ms: 'Mean stage total (ms)',
                  completion: 'All stages complete (%)',
                  failures: 'Incomplete jobs',
                }[k] || label(k)}
              </p>
              <h2>{x ?? '—'}</h2>
            </div>
          ))}
      </div>
      {!citizen && (
        <details className="panel secondary-stats">
          <summary>Additional service metrics</summary>
          <dl>
            {[
              'critical',
              'high',
              'unassigned',
              'duplicates',
              'users',
              'officers',
              'failures',
              'completion',
              'mean_ms',
            ]
              .filter((k) => k in stats)
              .map((k) => (
                <div key={k}>
                  <dt>
                    {{
                      unassigned: 'Without assigned officer',
                      completion: 'All stages complete (%)',
                      mean_ms: 'Mean stage total (ms)',
                      failures: 'Incomplete jobs',
                    }[k] || label(k)}
                  </dt>
                  <dd>{stats[k] ?? 'N/A'}</dd>
                </div>
              ))}
          </dl>
        </details>
      )}
      {!citizen && stats.performance && (
        <Performance
          report={stats.performance}
          {...{ period, changePeriod, changeDays }}
        />
      )}
      {!citizen &&
        ['urgency', 'visibility'].map((k) => (
          <section key={k} className="panel">
            <h3>{label(k)}</h3>
            {stats[k].length ? (
              <ResponsiveContainer
                width="100%"
                height={Math.max(110, stats[k].length * 46)}
              >
                <BarChart data={stats[k]} layout="vertical">
                  <XAxis type="number" allowDecimals={false} />
                  <YAxis
                    width={145}
                    type="category"
                    dataKey="name"
                    tick={{ fontSize: 11 }}
                  />
                  <Tooltip />
                  <Bar dataKey="value" fill="#168564" radius={5} barSize={18} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <p>No submissions yet</p>
            )}
          </section>
        ))}
      <h3 className="mb-4">Recent petitions</h3>
      {(!rows || rowError) && (
        <LoadState error={rowError} retry={reload}>
          Loading recent petitions...
        </LoadState>
      )}
      {!rowError && rows?.slice(0, 4).map((p) => <Card key={p.id} p={p} />)}
      {rows && !rowError && !rows.length && <Empty>No petitions yet.</Empty>}
    </>
  )
}
function hours(value) {
  if (value == null) return 'No data'
  if (value < 1)
    return value < 0.01 ? '<1 min' : Math.round(value * 60) + ' min'
  return value.toLocaleString('en-IN', { maximumFractionDigits: 1 }) + ' h'
}
export function Performance({ report, period, changePeriod, changeDays }) {
  const { overall, departments, days, trends } = report
  const series = trends[period]
  const shortDate = (s) =>
    new Date(s + 'T00:00:00Z').toLocaleDateString('en-GB', {
      timeZone: 'UTC',
      month: 'short',
      ...(period === 'monthly' ? { year: '2-digit' } : { day: 'numeric' }),
    })
  return (
    <>
      <section className="panel performance">
        <div className="heading">
          <h3>Department performance</h3>
          <button
            className="secondary"
            onClick={() => downloadReport(report, period)}
          >
            Download CSV
          </button>
        </div>
        <p>
          All visible submissions by current department. Updated{' '}
          {date(report.as_of)}.
        </p>
        <label>
          Flag open petitions as overdue after
          <select
            value={days}
            onChange={(e) => changeDays(Number(e.target.value))}
          >
            {[1, 3, 7, 14, 30, 60, 90].map((d) => (
              <option key={d} value={d}>
                {d} {d === 1 ? 'day' : 'days'}
              </option>
            ))}
          </select>
        </label>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 my-4">
          {[
            ['Open', overall.open, 'Includes work in progress'],
            [
              'Overdue',
              overall.overdue,
              'Of ' + overall.open + ' open petitions',
            ],
            [
              'Mean resolution',
              hours(overall.mean_hours),
              overall.timed + ' timed cases',
            ],
            [
              'Satisfaction',
              overall.satisfaction == null
                ? 'Unrated'
                : overall.satisfaction + ' / 5',
              overall.ratings +
                ' ratings from ' +
                overall.feedback +
                ' responses',
            ],
          ].map(([title, value, note]) => (
            <div className="step" key={title}>
              <p>{title}</p>
              <h3>{value}</h3>
              <small>{note}</small>
            </div>
          ))}
        </div>
        {departments.length > 0 && (
          <div
            className="report-scroll"
            tabIndex={0}
            role="region"
            aria-label="Department performance table"
          >
            <table>
              <thead>
                <tr>
                  {[
                    'Department',
                    'Total',
                    'Open',
                    'Overdue',
                    'Resolved',
                    'Rejected',
                    'Mean time',
                    'Rating',
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {departments.map((r, i) => (
                  <tr key={i}>
                    <th scope="row">
                      {r.name}
                      <progress
                        aria-label={r.name + ' resolved'}
                        value={r.resolved}
                        max={r.total}
                      />
                    </th>
                    <td>{r.total}</td>
                    <td>{r.open}</td>
                    <td>{r.overdue}</td>
                    <td>{r.resolved}</td>
                    <td>{r.rejected}</td>
                    <td>{hours(r.mean_hours)}</td>
                    <td>
                      {r.ratings
                        ? r.satisfaction + ' / 5 (' + r.ratings + ')'
                        : 'Unrated'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="mt-3">
          Resolved includes closed petitions. Time runs from submission to first
          resolution. Overdue uses elapsed days, including time awaiting
          information. This filter does not change deadlines.
        </p>
      </section>
      <section className="panel performance">
        <div className="heading">
          <h3>Petition trends</h3>
          <select
            aria-label="Trend interval"
            value={period}
            onChange={(e) => changePeriod(e.target.value)}
          >
            <option value="daily">Last 14 days</option>
            <option value="weekly">Last 12 weeks</option>
            <option value="monthly">Last 12 months</option>
          </select>
        </div>
        <p>
          Periods start at midnight IST. Weeks begin on Monday. The current
          period is incomplete.
        </p>
        <div className="row my-3">
          <strong style={{ color: '#087352' }}>Submitted</strong>
          <strong style={{ color: '#4656a5' }}>First resolutions</strong>
        </div>
        {series.some((t) => t.submitted || t.resolved) ? (
          <ResponsiveContainer width="100%" height={230}>
            <BarChart data={series}>
              <XAxis
                dataKey="start"
                tickFormatter={shortDate}
                minTickGap={16}
                tick={{ fontSize: 11 }}
              />
              <YAxis allowDecimals={false} width={36} />
              <Tooltip />
              <Bar
                dataKey="submitted"
                name="Submitted"
                fill="#087352"
                radius={[4, 4, 0, 0]}
              />
              <Bar
                dataKey="resolved"
                name="First resolutions"
                fill="#4656a5"
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <p>No submissions or resolutions during this period.</p>
        )}
        <details>
          <summary>View counts by period</summary>
          <table>
            <thead>
              <tr>
                <th>Period start</th>
                <th>Submitted</th>
                <th>Resolved</th>
              </tr>
            </thead>
            <tbody>
              {series.map((t) => (
                <tr key={t.start}>
                  <th scope="row">{t.start}</th>
                  <td>{t.submitted}</td>
                  <td>{t.resolved}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </section>
    </>
  )
}
export function Applications({ rows, send, busy }) {
  return (
    <section className="panel">
      <h3 id="applications">Authority applications ({rows.length})</h3>
      {rows.length === 0 ? (
        <p>No applications awaiting review.</p>
      ) : (
        <p>
          Verify the applicant and office independently before granting access
          to department petitions, including private reports.
        </p>
      )}
      {rows.map((a) => (
        <form
          className="step"
          key={a.id}
          onSubmit={(e) => {
            e.preventDefault()
            send('approve', { id: a.id })
          }}
        >
          <h4>
            {a.full_name} &middot; {a.department__name}
          </h4>
          <p>
            {a.designation} &middot; {a.office}
          </p>
          <p>
            {a.user__email} &middot; {date(a.created)}
          </p>
          {a.department__active ? (
            <label className="choice">
              <input type="checkbox" required /> I verified this applicant's
              identity and department.
            </label>
          ) : (
            <p>Department inactive. Reactivate it before approval.</p>
          )}
          <div className="row">
            <button disabled={busy || !a.department__active}>
              Approve access
            </button>
            <button
              type="button"
              className="secondary"
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm(
                    'Decline the application from ' + a.user__email + '?',
                  )
                )
                  send('decline', { id: a.id })
              }}
            >
              Decline
            </button>
          </div>
        </form>
      ))}
    </section>
  )
}
export function Manage() {
  const [search, setSearch] = useState('')
  const [data, refresh, , error] = useData('manage/', 0, true),
    { deps, reload, run, busy } = useApp()
  function send(op, d) {
    run(async () => {
      await api.post('manage/', { ...d, op })
      refresh()
      reload()
    })
  }
  if (!data || error)
    return (
      <LoadState error={error} retry={refresh}>
        Loading administration...
      </LoadState>
    )
  return (
    <>
      <div className="heading">
        <h2>Administration</h2>
        <button className="secondary" onClick={refresh}>
          Refresh
        </button>
      </div>
      <nav className="admin-jumps" aria-label="Administration sections">
        <a href="#applications">Applications ({data.applications.length})</a>
        {!!data.unrouted.length && (
          <a href="#routing">Routing ({data.unrouted.length})</a>
        )}
        <a href="#departments">Departments</a>
        <a href="#access">Accounts</a>
        <a href="#reports">Reports ({data.reports.length})</a>
        <a href="#services">Services</a>
        <a href="#settings">Settings</a>
        <a href="#audit">Audit</a>
      </nav>
      <Applications rows={data.applications} send={send} busy={busy} />
      {!!data.returned_tasks?.length && (
        <section className="panel">
          <h3>Department tasks needing review</h3>
          {data.returned_tasks.map((t) => (
            <Link className="link" key={t.id} to={'/case/' + t.petition_id}>
              {t.petition__ref} &middot; {t.department__name}
            </Link>
          ))}
        </section>
      )}
      {!!data.staffing?.length && (
        <section className="panel">
          <h3>Departments awaiting staff</h3>
          <p>
            These reports are already routed. Grant a verified officer access to
            the department.
          </p>
          {data.staffing.map((d) => (
            <p key={d.name}>
              <strong>{d.name}</strong> &middot; {d.waiting} waiting
            </p>
          ))}
          <a className="link" href="#access">
            Manage officer access
          </a>
        </section>
      )}
      {data.unrouted.length > 0 && (
        <section className="panel">
          <h3 id="routing">Routing exceptions ({data.unrouted.length})</h3>
          <p>
            Check uncertain predictions and returned petitions. Critical reports
            appear first.
          </p>
          {data.unrouted.map((p) => (
            <div className="step" key={p.id}>
              <Link className="link" to={'/case/' + p.id}>
                {p.urgency === 'CRITICAL' && 'Critical - '}
                {p.ref} &middot; {p.title}
              </Link>
            </div>
          ))}
        </section>
      )}
      <section className="panel">
        <div className="heading">
          <h3 id="services">AI and media services</h3>
        </div>
        <div className="grid sm:grid-cols-2 gap-3">
          {data.integrations.map(({ name, status }) => (
            <div key={name} className="step">
              <strong>{name}</strong>
              <p>{status}</p>
            </div>
          ))}
        </div>
        <h3 className="mt-6">Recent processing</h3>
        <p>
          Successful stages and mean processing time across the latest 100
          finished jobs. Retries use the latest result for each stage.
        </p>
        {data.stages.length === 0 && <p>No measured stages yet.</p>}
        {data.stages.map(({ name, total, success, ms }) => (
          <div key={name} className="step">
            <div className="row justify-between">
              <strong>{label(name)}</strong>
              <span>
                {success} of {total} · {ms} ms
              </span>
            </div>
            <progress
              className="w-full accent-emerald-700"
              aria-label={name + ' successes'}
              value={success}
              max={total}
            />
          </div>
        ))}
      </section>
      <fieldset disabled={busy}>
        <section className="panel">
          <h3 id="departments">Departments</h3>
          {deps.map((d) => (
            <div key={d.id} className="row justify-between">
              <span>{d.name}</span>
              <button
                className="ghost"
                onClick={() => send('department', { ...d, active: !d.active })}
              >
                {d.active ? 'Deactivate' : 'Activate'}
              </button>
            </div>
          ))}
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault()
              send('department', { name: e.target.dep.value })
              e.target.reset()
            }}
          >
            <input name="dep" placeholder="Department name" required />
            <button>Add</button>
          </form>
        </section>
        <section className="panel">
          <h3 id="access">Accounts & officer access</h3>
          <p>
            Select departments to grant officer access. Clear all to return the
            account to citizen access.
          </p>
          <label>
            Search all accounts by email
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Showing officers by default"
            />
          </label>
          {data.users
            .filter(
              (u) =>
                u.role !== 'admin' &&
                (search.trim()
                  ? u.email.toLowerCase().includes(search.trim().toLowerCase())
                  : u.role === 'officer'),
            )
            .map((u) => (
              <form
                key={u.id + JSON.stringify(u)}
                className="step"
                onSubmit={(e) => {
                  e.preventDefault()
                  let f = new FormData(e.target)
                  send('account', {
                    id: u.id,
                    active: f.has('active'),
                    departments: f.getAll('dep'),
                  })
                }}
              >
                <b>
                  {u.email} · {u.role}
                </b>
                <div className="tags">
                  <label className="choice">
                    <input
                      type="checkbox"
                      defaultChecked={u.active}
                      name="active"
                    />
                    Active
                  </label>
                  {deps
                    .filter((d) => d.active)
                    .map((d) => (
                      <label className="choice" key={d.id}>
                        <input
                          type="checkbox"
                          value={d.id}
                          name="dep"
                          defaultChecked={u.departments.includes(d.id)}
                        />
                        {d.name}
                      </label>
                    ))}
                </div>
                <button>Save access</button>
              </form>
            ))}
        </section>
        <section className="panel">
          <h3 id="reports">Reports</h3>
          {!data.reports.length && <p>No open reports.</p>}
          {data.reports.map((r) => (
            <div key={r.id} className="step">
              <strong>
                {r.petition__ref} · {r.comment__body || r.petition__title}
              </strong>
              <p>{r.reason}</p>
              <div className="row">
                {[true, false].map((hide) => (
                  <button
                    key={String(hide)}
                    onClick={() => send('moderate', { id: r.id, hide })}
                  >
                    {hide ? 'Hide' : 'Dismiss'}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </section>
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault()
            const f = new FormData(e.target)
            send('settings', {
              ...Object.fromEntries(f),
              enabled: f.has('enabled'),
            })
          }}
        >
          <h3 id="settings">Model settings</h3>
          <label className="choice">
            <input
              type="checkbox"
              name="enabled"
              defaultChecked={data.settings.enabled}
            />
            Enable configured models
          </label>
          {['route_threshold', 'match_threshold'].map((k) => (
            <label key={k}>
              {label(k)}
              <input
                name={k}
                type="number"
                required
                min="0"
                max="1"
                step=".001"
                defaultValue={data.settings[k]}
              />
            </label>
          ))}
          <button>Save settings</button>
        </form>
        <section className="panel">
          <h3 id="audit">Recent audit events</h3>
          {data.logs.map((l, i) => (
            <div className="step" key={i}>
              <small>
                {date(l.created)} · {l.actor__username || 'Worker'} ·{' '}
                {l.petition__ref}
              </small>
              <p>{l.action}</p>
            </div>
          ))}
        </section>
      </fieldset>
    </>
  )
}
