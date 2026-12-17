import React, { useEffect, useState } from 'react'
import { Link, useParams, useNavigate } from 'react-router-dom'
import {
  Search,
  MapPin,
  Heart,
  MessageCircle,
  Flag,
  Plus,
  ArrowLeft,
  ChevronRight,
  Trash2,
  PenLine,
  Mic,
  Image,
  Video,
  Paperclip,
} from 'lucide-react'
import {
  api,
  useData,
  useApp,
  date,
  Empty,
  Badge,
  Media,
  label,
  levels,
} from './api'

// Multilingual-E5 Small validation cutoff. This only orders staff review.
export function groupMatches(matches) {
  const groups = [[], [], []]
  for (const match of matches) {
    const index = match.confirmed != null ? 2 : match.score >= 0.937 ? 0 : 1
    groups[index].push(match)
  }
  return groups.map((items, i) => ({
    title: ['Strong candidates', 'Possible matches', 'Reviewed'][i],
    items: items.sort((a, b) => b.score - a.score),
  })).filter(group => group.items.length)
}

export function Card({ p, feed = false, detail = false, change }) {
  const { run, busy, show } = useApp()
  const [comment, set] = useState('')
  const link = p.status === 'DRAFT' ? '/draft/' : feed ? '/feed/' : '/case/'
  function act(op, data = {}) {
    if (op === 'report') {
      data.body = prompt('Why should this be reviewed?')
      if (!data.body) return
    }
    run(async () => {
      const r = await api.post('feed/' + p.id + '/interact/', { op, ...data })
      change(r.data)
      if (op === 'comment') set('')
      if (op === 'report') window.alert('Sent for moderator review.')
    })
  }
  return (
    <article className="panel">
      <div className="row">
        <div className="avatar">{feed ? 'C' : '#'}</div>
        <div className="flex-1">
          <strong>{feed ? p.alias : p.ref}</strong>
          <p className="meta">
            {date(p.submitted || p.created)} · {feed ? p.ref : p.visibility}
          </p>
        </div>
        <Badge value={p.status} />
      </div>
      <h3 className="mt-4">
        <Link to={link + p.id}>{p.title}</Link>
      </h3>
      <p className={'whitespace-pre-wrap ' + (detail ? '' : 'line-clamp-3')}>
        {p.description}
      </p>
      {feed && p.media.map((m) => <Media key={m.id} m={m} />)}
      <div className="tags">
        <span>{p.department || 'Awaiting routing'}</span>
        <Badge value={p.urgency} />
        {p.location && (
          <span>
            <MapPin />
            {p.location}
          </span>
        )}
        {p.duplicate && <span>Potential duplicate</span>}
      </div>
      {feed ? (
        <div className="actions">
          <button
            className={'ghost ' + (p.supported ? 'liked' : '')}
            disabled={busy}
            onClick={() => act('support', { value: !p.supported })}
          >
            <Heart fill={p.supported ? 'currentColor' : 'none'} />
            {p.supports} Support
          </button>
          <Link to={link + p.id}>
            <MessageCircle />
            {p.comment_count} Comments
          </Link>
          <button
            className="ghost ml-auto"
            aria-label="Report post"
            onClick={() => act('report')}
          >
            <Flag />
          </button>
        </div>
      ) : (
        !detail && (
          <Link className="link" to={link + p.id}>
            {p.status === 'DRAFT' ? 'Edit draft' : 'View petition'}
            <ChevronRight />
          </Link>
        )
      )}
      {detail && feed && (
        <>
          <h3>Discussion</h3>
          {p.comments.map((c) => (
            <section className="comment" key={c.id}>
              <div className="row">
                <strong>{c.alias}</strong>
                <small>{date(c.created)}</small>
                <button
                  className="ghost ml-auto"
                  aria-label={c.mine ? 'Remove comment' : 'Report comment'}
                  onClick={() =>
                    act(c.mine ? 'remove' : 'report', { comment: c.id })
                  }
                >
                  {c.mine ? <Trash2 /> : <Flag />}
                </button>
              </div>
              <p>{c.body}</p>
            </section>
          ))}
          <form
            className="row mt-3"
            onSubmit={(e) => {
              e.preventDefault()
              act('comment', { body: comment })
            }}
          >
            <input
              aria-label="Comment"
              required
              maxLength={600}
              placeholder="Join the discussion…"
              value={comment}
              onChange={(e) => set(e.target.value)}
            />
            <button disabled={busy}>Post</button>
          </form>
        </>
      )}
    </article>
  )
}
const priorities = ['CRITICAL', 'HIGH', 'UNKNOWN']
const reviewOrder = [...priorities, 'MEDIUM', 'LOW']
export function needsPriorityReview(p) {
  return priorities.includes(p.urgency) &&
    ['UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'AWAITING_INFORMATION'].includes(p.status)
}
export function Board({ mode, title }) {
  const { deps, user } = useApp(),
    feed = ['feed', 'explore'].includes(mode)
  const [data, reload] = useData(feed ? 'feed/' : 'petitions/', 30000)
  const [f, set] = useState({ sort: mode === 'explore' ? 'Popular' : mode === 'priority' ? 'Priority' : 'Newest' })
  const unassessed = data?.filter(p => needsPriorityReview(p) && p.urgency === 'UNKNOWN').length
  const select = (key, items, placeholder) => (
    <select
      aria-label={key}
      value={f[key] || ''}
      onChange={(e) => set({ ...f, [key]: e.target.value })}
    >
      {placeholder && <option value="">{placeholder}</option>}
      {items.map((x) => (
        <option key={x} value={x}>
          {label(x)}
        </option>
      ))}
    </select>
  )
  const rows = (data || []).filter(
    (p) =>
      (mode !== 'assigned' || p.assignee === user.id) &&
      (mode !== 'priority' || needsPriorityReview(p)) &&
      ['department', 'status', 'urgency'].every(
        (k) => !f[k] || p[k] === f[k],
      ) &&
      (p.location || '')
        .toLowerCase()
        .includes((f.location || '').toLowerCase()) &&
      [p.title, p.ref, p.description]
        .join(' ')
        .toLowerCase()
        .includes((f.q || '').toLowerCase()),
  )
  if (f.sort === 'Popular') rows.sort((a, b) => b.supports - a.supports)
  if (f.sort === 'Priority')
    rows.sort((a, b) => reviewOrder.indexOf(a.urgency) - reviewOrder.indexOf(b.urgency))
  return (
    <>
      <div className="heading">
        <h2>{title}</h2>
        {select('sort', feed ? ['Newest', 'Popular'] : ['Newest', 'Priority'])}
      </div>
      {mode === 'priority' && (
        <section className="panel">
          <h3>Manual urgency review</h3>
          <p>Unknown urgency can include serious hazards. Read the original petition before setting a priority.</p>
          {unassessed > 0 && <button className="secondary mt-3" onClick={() => set({sort:'Newest', urgency:'UNKNOWN'})}>
            Show all unassessed ({unassessed})
          </button>}
        </section>
      )}
      <div className={feed ? 'columns' : ''}>
        <div>
          {feed && (
            <Link className="panel composer" to="/new">
              <div className="row">
                <div className="avatar">{user.alias[0]}</div>
                <span className="flex-1">
                  What needs attention in your area?
                </span>
                <Plus />
              </div>
              <div className="tags">
                <span>
                  <PenLine />
                  Write
                </span>
                <span>
                  <Mic />
                  Voice
                </span>
                <span>
                  <Image />
                  Photos
                </span>
                <span>
                  <Video />
                  Video
                </span>
                <span>
                  <Paperclip />
                  Scan
                </span>
              </div>
            </Link>
          )}
          <div className="filters">
            <div className="search">
              <Search />
              <input
                aria-label="Search"
                placeholder="Search petitions"
                onChange={(e) => set({ ...f, q: e.target.value })}
              />
            </div>
            {select(
              'department',
              deps.map((x) => x.name),
              'All departments',
            )}
            {select('urgency', mode === 'priority' ? priorities : levels, 'All priorities')}
            {select(
              'status',
              [...new Set(data?.map((x) => x.status))],
              'All statuses',
            )}
            <input
              aria-label="Area"
              placeholder="Area"
              onChange={(e) => set({ ...f, location: e.target.value })}
            />
          </div>
          {!data ? (
            <Empty>Loading petitions…</Empty>
          ) : rows.length ? (
            rows.map((p) => (
              <Card key={p.id} p={p} feed={feed} change={reload} />
            ))
          ) : (
            <Empty>No petitions here yet.</Empty>
          )}
        </div>
        {feed && (
          <div>
            <section className="panel trend">
              <h3>Trending issues</h3>
              {[...(data || [])]
                .filter((p) => p.supports)
                .sort((a, b) => b.supports - a.supports)
                .slice(0, 5)
                .map((p, i) => (
                  <Link key={p.id} to={'/feed/' + p.id}>
                    <b>0{i + 1}</b>
                    <div>
                      {p.title}
                      <p>{p.supports} supporters</p>
                    </div>
                  </Link>
                ))}
              {!data?.some((p) => p.supports) && (
                <p>Supported issues will appear here.</p>
              )}
            </section>
            <section className="hint">
              <h3>Prefer to report privately?</h3>
              <p>Only you and authorized staff can see private petitions.</p>
              <Link to="/new" className="link">
                Create petition <ChevronRight />
              </Link>
              <img alt="" src="/city.svg" />
            </section>
          </div>
        )}
      </div>
    </>
  )
}
export function Detail({ feed = false }) {
  const { id } = useParams(),
    { citizen, run, busy } = useApp()
  const [p, reload, set] = useData(
    (feed ? 'feed/' : 'petitions/') + id + '/',
    feed ? 0 : 10000,
  )
  if (!p) return <Empty>Opening petition…</Empty>
  return (
    <div className="narrow">
      <Link
        className="link mb-5"
        to={feed ? '/feed' : citizen ? '/mine' : '/queue'}
      >
        <ArrowLeft />
        Back to petitions
      </Link>
      <Card p={p} feed={feed} detail change={set} />
      {!feed && (
        <>
          {p.media.map((m) => (
            <div key={m.id} className="panel">
              <Media m={m} />
            </div>
          ))}
          {!citizen && <Review p={p} reload={reload} />}
          <section className="panel">
            <h3>Petition timeline</h3>
            <p>Processing · {label(p.processing)}</p>
            {p.history.map((h, i) => (
              <div key={i} className="timeline">
                <strong>{label(h.status)}</strong>
                <small>{date(h.created)}</small>
                <p>{h.remarks}</p>
              </div>
            ))}
            {p.feedback && <p>Feedback · {p.feedback}</p>}
            {citizen &&
              !p.feedback &&
              ['AWAITING_INFORMATION', 'RESOLVED', 'CLOSED'].includes(
                p.status,
              ) && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault()
                    const body = e.target.body.value
                    run(async () =>
                      set(
                        (
                          await api.post('petitions/' + id + '/respond/', {
                            body,
                            version: p.version,
                          })
                        ).data,
                      ),
                    )
                  }}
                >
                  <label>
                    {p.status === 'AWAITING_INFORMATION'
                      ? 'Additional information'
                      : 'Resolution feedback'}
                    <textarea name="body" maxLength={600} required />
                  </label>
                  <button disabled={busy}>Send response</button>
                </form>
              )}
          </section>
        </>
      )}
    </div>
  )
}
function Review({ p, reload }) {
  const { deps, run, busy } = useApp(),
    nav = useNavigate()
  const [form, set] = useState({})
  const field = (k) => ({
    value: form[k] || '',
    onChange: (e) =>
      set({ ...form, version: form.version ?? p.version, [k]: e.target.value }),
  })
  function post(op, extra = {}) {
    run(async () => {
      await api.post('petitions/' + p.id + '/review/', {
        op,
        ...form,
        ...extra,
        version: form.version ?? p.version,
      })
      set({})
      if (['transfer', 'reject_route'].includes(op)) nav('/queue')
      else reload()
    })
  }
  const s = p.steps
  return (
    <>
      <section className="panel">
        <div className="heading">
          <h3>Triage review</h3>
          <Badge value={p.processing} />
        </div>
        <p>
          Citizen suggestion ·{' '}
          {deps.find((d) => d.id === p.suggestion)?.name || 'None'}
        </p>
        {Object.entries(s).map(([k, v]) => (
          <div className="step" key={k}>
            <b>{label(k)}</b>
            {!v.ok ? (
              <p>{v.error}</p>
            ) : k === 'classification' ? (
              v.value.map((row) => (
                <p key={row.name}>
                  {row.name} · {(100 * row.score).toFixed(1)}%
                </p>
              ))
            ) : typeof v.value === 'object' ? (
              Object.entries(v.value).map(([a, b]) => (
                <p key={a}>
                  {label(a)} · {String(b)}
                </p>
              ))
            ) : (
              <p>{v.value}</p>
            )}
          </div>
        ))}
        {['NEEDS_REVIEW', 'FAILED'].includes(p.processing) && (
          <button disabled={busy} onClick={() => post('retry')}>
            Retry failed stages
          </button>
        )}
        {p.matches.length > 0 && (
          <div className="step">
            <h3>Duplicate review</h3>
            <p>Strong candidates have a similarity score of 0.937 or higher. Check the issue and location before confirming. Lower scores can still represent the same incident.</p>
          </div>
        )}
        {groupMatches(p.matches).map(({title, items}) => (
          <details className="step" key={title} open={title !== 'Reviewed'}>
            <summary className="cursor-pointer font-semibold">{title} ({items.length})</summary>
            {items.map((m) => (
          <div key={m.id} className="step">
            <Link className="link" to={'/case/' + m.other}>
              {m.ref} · Similarity {m.score.toFixed(4)} · {label(m.status)}
            </Link>
            <div className="row">
              {m.confirmed === null
                ? [true, false].map((v) => (
                    <button
                      disabled={busy}
                      key={String(v)}
                      onClick={() =>
                        post('duplicate', { match: m.id, confirmed: v })
                      }
                    >
                      {v ? 'Confirm duplicate' : 'Different issue'}
                    </button>
                  ))
                : m.confirmed
                  ? 'Confirmed duplicate'
                  : 'Different issue'}
            </div>
          </div>
            ))}
          </details>
        ))}
      </section>
      {!['CLOSED', 'REJECTED', 'PROCESSING', 'SUBMITTED'].includes(
        p.status,
      ) && (
        <fieldset disabled={busy} className="panel controls">
          <h3>Official action</h3>
          <label>
            Remarks visible to the citizen
            <textarea maxLength={600} {...field('body')} />
          </label>
          <button className="secondary" onClick={() => post('remark')}>
            Add remark
          </button>
          {p.status !== 'RESOLVED' && (
            <>
              <div className="row">
                <select aria-label="Department" {...field('department')}>
                  <option value="">Select department</option>
                  {deps
                    .filter((d) => d.active)
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name}
                      </option>
                    ))}
                </select>
                <button onClick={() => post('transfer')}>Route</button>
              </div>
              {p.department && (
                <button
                  className="secondary"
                  onClick={() => post('reject_route')}
                >
                  Return to administrator
                </button>
              )}
            </>
          )}
          {p.officers.length > 0 && p.status !== 'RESOLVED' && (
            <div className="row">
              <select aria-label="Officer" {...field('officer')}>
                <option value="">Select officer</option>
                {p.officers.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.username}
                  </option>
                ))}
              </select>
              <button onClick={() => post('assign')}>Approve & assign</button>
            </div>
          )}
          <div className="row">
            <select aria-label="Priority" {...field('urgency')}>
              <option value="">Priority</option>
              {levels.slice(0, 4).map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
            <button onClick={() => post('priority')}>Justify priority</button>
          </div>
          <div className="tags">
            {p.next
              .filter((x) => x !== 'ASSIGNED')
              .map((status) => (
                <button key={status} onClick={() => post('status', { status })}>
                  {label(status)}
                </button>
              ))}
          </div>
        </fieldset>
      )}
    </>
  )
}
export function Inbox() {
  const [rows, reload] = useData('inbox/', 15000),
    { user, setUser, run } = useApp(),
    nav = useNavigate()
  return (
    <>
      <h2>Notifications</h2>
      {rows?.map((n) => (
        <button
          className="panel notice"
          key={n.id}
          onClick={() =>
            run(async () => {
              await api.post('inbox/', { id: n.id })
              if (!n.read)
                setUser({ ...user, unread: Math.max(0, user.unread - 1) })
              nav(
                (user.role !== 'citizen' || n.petition__owner_id === user.id
                  ? '/case/'
                  : '/feed/') + n.petition_id,
              )
            })
          }
        >
          {!n.read && <b>●</b>} {n.petition__ref} · {n.message}
          <small>{date(n.created)}</small>
        </button>
      ))}
      {!rows?.length && <Empty>No updates yet.</Empty>}
    </>
  )
}
