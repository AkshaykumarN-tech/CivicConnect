import React, { useState } from 'react'
import {
  BarChart,
  Bar,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
} from 'recharts'
import { Link } from 'react-router-dom'
import { api, useApp, useData, label, date, Empty } from './api'
import { Card } from './Board'
export function Dashboard() {
  const [stats] = useData('analytics/', 30000),
    [rows] = useData('petitions/', 30000)
  const { citizen, user } = useApp()
  if (!stats) return <Empty>Loading overview…</Empty>
  return (
    <>
      <div className="heading">
        <h2>{citizen ? 'Your overview' : 'Service overview'}</h2>
        <Link className="btn" to={citizen ? '/new' : '/queue'}>
          {citizen ? 'New petition' : 'Review queue'}
        </Link>
      </div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        {Object.entries(stats)
          .filter(
            ([k, x]) =>
              !Array.isArray(x) &&
              (!citizen ||
                ['total', 'pending', 'progress', 'resolved'].includes(k)),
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
      {!citizen &&
        ['departments', 'urgency', 'visibility'].map((k) => (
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
      {rows?.slice(0, 4).map((p) => (
        <Card key={p.id} p={p} />
      ))}
      {!rows?.length && <Empty>No petitions yet.</Empty>}
    </>
  )
}
export function Manage() {
  const [data, refresh] = useData('manage/'),
    { deps, reload, run, busy } = useApp()
  function send(op, d) {
    run(async () => {
      await api.post('manage/', { ...d, op })
      refresh()
      reload()
    })
  }
  if (!data) return <Empty>Loading administration…</Empty>
  return (
    <>
      <h2>Administration</h2>
      <section className="panel">
        <div className="heading">
          <h3>AI and media services</h3>
          <button className="secondary" onClick={refresh}>Refresh</button>
        </div>
        <div className="grid sm:grid-cols-2 gap-3">
          {data.integrations.map(({ name, status }) => (
            <div key={name} className="step"><strong>{name}</strong><p>{status}</p></div>
          ))}
        </div>
        <h3 className="mt-6">Recent processing</h3>
        <p>Successful stages and mean processing time across the latest 100 finished jobs. Retries use the latest result for each stage.</p>
        {data.stages.length === 0 && <p>No measured stages yet.</p>}
        {data.stages.map(({ name, total, success, ms }) => (
          <div key={name} className="step">
            <div className="row justify-between">
              <strong>{label(name)}</strong><span>{success} of {total} · {ms} ms</span>
            </div>
            <progress className="w-full accent-emerald-700" aria-label={name + ' successes'} value={success} max={total}/>
          </div>
        ))}
      </section>
      <fieldset disabled={busy}>
        <section className="panel">
          <h3>Departments</h3>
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
          <h3>Accounts & officer access</h3>
          <p>
            Select departments to grant officer access. Clear all to return the
            account to citizen access.
          </p>
          {data.users
            .filter((u) => u.role !== 'admin')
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
          <h3>Reports</h3>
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
          <h3>Model settings</h3>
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
          <h3>Recent audit events</h3>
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
