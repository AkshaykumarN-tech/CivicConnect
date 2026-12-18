import { LoadState } from './api'
import { PetitionMap } from './Map'
import React, { useEffect, useState } from 'react'
import { Link, useParams, useNavigate } from 'react-router'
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
  return groups
    .map((items, i) => ({
      title: ['Strong candidates', 'Possible matches', 'Reviewed'][i],
      items: items.sort((a, b) => b.score - a.score),
    }))
    .filter((group) => group.items.length)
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
        {p.departments?.length ? (
          p.departments.map((name) => <span key={name}>{name}</span>)
        ) : (
          <span>{p.department || 'Awaiting routing'}</span>
        )}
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
  return (
    priorities.includes(p.urgency) &&
    [
      'UNDER_REVIEW',
      'ASSIGNED',
      'IN_PROGRESS',
      'AWAITING_INFORMATION',
    ].includes(p.status)
  )
}
export function Progress({ p, citizen }) {
  const steps = ['Submitted', 'Review', 'Assigned', 'In progress', 'Resolved']
  const index = {
    SUBMITTED: 0,
    PROCESSING: 0,
    UNDER_REVIEW: 1,
    ASSIGNED: 2,
    IN_PROGRESS: 3,
    AWAITING_INFORMATION: 3,
    RESOLVED: 4,
    CLOSED: 4,
  }[p.status]
  const rejected = p.status === 'REJECTED'
  if (index == null && !rejected) return null
  const next = {
    SUBMITTED: 'The petition is waiting for processing.',
    PROCESSING: 'The report is being prepared for review.',
    UNDER_REVIEW: citizen
      ? p.department
        ? 'The department will review this petition.'
        : 'Awaiting department selection.'
      : p.department
        ? 'This petition is already in the department queue.'
        : 'Review the report and select a department.',
    ASSIGNED: citizen
      ? 'An officer has been assigned.'
      : 'Review the assignment before starting work.',
    IN_PROGRESS: 'Work is underway. Follow updates in the timeline.',
    AWAITING_INFORMATION: citizen
      ? 'Read the latest request and send the information below.'
      : 'Waiting for the citizen to respond.',
    REJECTED: 'See the official remarks in the timeline.',
  }
  return (
    <section className={'panel case-progress ' + (rejected ? 'stopped' : '')}>
      <div className="row justify-between">
        <h3>Petition progress</h3>
        <Badge value={p.status} />
      </div>
      {!rejected && (
        <ol>
          {steps.map((step, i) => (
            <li
              key={step}
              aria-current={i === index ? 'step' : undefined}
              className={i <= index ? 'reached' : ''}
            >
              <span>{i + 1}</span>
              {step}
            </li>
          ))}
        </ol>
      )}
      <p>
        {next[p.status] ||
          (citizen && !p.feedback
            ? 'Review the resolution and share feedback below.'
            : 'See the final update in the timeline.')}
      </p>
      {citizen &&
        !p.feedback &&
        ['AWAITING_INFORMATION', 'RESOLVED', 'CLOSED'].includes(p.status) && (
          <a className="link" href="#citizen-response">
            {p.status === 'AWAITING_INFORMATION'
              ? 'Respond to request'
              : 'Leave feedback'}{' '}
            <ChevronRight />
          </a>
        )}
    </section>
  )
}
export function Board({ mode, title }) {
  const { deps, user } = useApp(),
    feed = ['feed', 'explore'].includes(mode)
  const [data, reload, , error] = useData(
    feed ? 'feed/' : 'petitions/',
    30000,
    true,
  )
  const [f, set] = useState({
    sort:
      mode === 'explore'
        ? 'Popular'
        : mode === 'priority'
          ? 'Priority'
          : 'Newest',
  })
  const filtered = ['department', 'status', 'urgency', 'q', 'location'].some(
    (k) => f[k],
  )
  const unassessed = data?.filter(
    (p) => needsPriorityReview(p) && p.urgency === 'UNKNOWN',
  ).length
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
      (mode !== 'assigned' || (p.assigned_to_me ?? p.assignee === user.id)) &&
      (mode !== 'priority' || needsPriorityReview(p)) &&
      ['department', 'status', 'urgency'].every(
        (k) =>
          !f[k] ||
          p[k] === f[k] ||
          (k === 'department' && p.departments?.includes(f[k])),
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
    rows.sort(
      (a, b) => reviewOrder.indexOf(a.urgency) - reviewOrder.indexOf(b.urgency),
    )
  return (
    <>
      <div className="heading">
        <h2>{title}</h2>
        {select('sort', feed ? ['Newest', 'Popular'] : ['Newest', 'Priority'])}
      </div>
      {mode === 'priority' && (
        <section className="panel">
          <h3>Manual urgency review</h3>
          <p>
            Unknown urgency can include serious hazards. Read the original
            petition before setting a priority.
          </p>
          {unassessed > 0 && (
            <button
              className="secondary mt-3"
              onClick={() => set({ sort: 'Newest', urgency: 'UNKNOWN' })}
            >
              Show all unassessed ({unassessed})
            </button>
          )}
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
                value={f.q || ''}
                placeholder="Search petitions"
                onChange={(e) => set({ ...f, q: e.target.value })}
              />
            </div>
            {select(
              'department',
              deps.map((x) => x.name),
              'All departments',
            )}
            {select(
              'urgency',
              mode === 'priority' ? priorities : levels,
              'All priorities',
            )}
            {select(
              'status',
              [...new Set(data?.map((x) => x.status))],
              'All statuses',
            )}
            <input
              aria-label="Area"
              value={f.location || ''}
              placeholder="Area"
              onChange={(e) => set({ ...f, location: e.target.value })}
            />
          </div>
          {data && (
            <div className="result-count row justify-between">
              <span role="status">
                {rows.length} {rows.length === 1 ? 'petition' : 'petitions'}
                {filtered ? ' matching your filters' : ''}
              </span>
              {filtered && (
                <button className="ghost" onClick={() => set({ sort: f.sort })}>
                  Clear filters
                </button>
              )}
            </div>
          )}
          <PetitionMap rows={rows} feed={feed} />
          {!data || error ? (
            <LoadState error={error} retry={reload}>
              Loading petitions...
            </LoadState>
          ) : rows.length ? (
            rows.map((p) => (
              <Card key={p.id} p={p} feed={feed} change={reload} />
            ))
          ) : (
            <Empty>
              {filtered
                ? 'No matching petitions. Try a different area or clear the filters.'
                : mode === 'assigned'
                  ? 'You have no assigned petitions.'
                  : mode === 'mine'
                    ? 'Your drafts and submitted petitions will appear here.'
                    : 'No petitions here yet.'}
            </Empty>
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
  const [p, reload, set, error] = useData(
    (feed ? 'feed/' : 'petitions/') + id + '/',
    feed ? 0 : 10000,
    true,
  )
  if (!p)
    return (
      <LoadState error={error} retry={reload}>
        Opening petition...
      </LoadState>
    )
  return (
    <div className="narrow">
      <Link
        className="link mb-5"
        to={feed ? '/feed' : citizen ? '/mine' : '/queue'}
      >
        <ArrowLeft />
        Back to petitions
      </Link>
      {error && (
        <div className="panel fetch-error" role="alert">
          Showing the last available update.{' '}
          <button onClick={reload}>Retry</button>
        </div>
      )}
      {!feed && <Progress p={p} citizen={citizen} />}
      <Card p={p} feed={feed} detail change={set} />
      {citizen && p.tasks?.length > 0 && <DepartmentTasks p={p} />}
      <PetitionMap rows={[p]} feed={feed} detail />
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
            {p.rating && <p>Resolution rating {p.rating}/5</p>}
            {citizen &&
              !p.feedback &&
              ['AWAITING_INFORMATION', 'RESOLVED', 'CLOSED'].includes(
                p.status,
              ) && (
                <form
                  id="citizen-response"
                  onSubmit={(e) => {
                    e.preventDefault()
                    const body = e.target.body.value
                    const rating =
                      Number(e.target.elements.rating?.value) || null
                    run(async () =>
                      set(
                        (
                          await api.post('petitions/' + id + '/respond/', {
                            body,
                            rating,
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
                  {p.status !== 'AWAITING_INFORMATION' && (
                    <label>
                      How satisfied are you with the resolution?
                      <select name="rating" defaultValue="">
                        <option value="">Skip rating</option>
                        {[
                          'Very dissatisfied',
                          'Dissatisfied',
                          'Neutral',
                          'Satisfied',
                          'Very satisfied',
                        ].map((text, i) => (
                          <option key={text} value={i + 1}>
                            {i + 1} - {text}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                  <button disabled={busy}>Send response</button>
                </form>
              )}
          </section>
        </>
      )}
    </div>
  )
}
export function TriageOverview({ p }) {
  const assessment = p.steps.urgency?.value
  const prediction = p.steps.classification?.value?.[0]
  const multi = p.steps.issues?.value
  const original = p.description?.trim().replace(/\s+/g, ' ') || p.title
  return (
    <section className="panel triage-overview">
      <div className="row justify-between">
        <h3>Routing and urgency</h3>
        <Badge value={p.urgency} />
      </div>
      <p>
        <strong>Current queue</strong> &middot;{' '}
        {p.departments?.join(', ') || p.department || 'Administrator review'}
      </p>
      {multi?.length ? (
        <p>
          Each issue was scored separately. See processing details for
          individual predictions.
        </p>
      ) : (
        prediction && (
          <p>
            Predicted {prediction.name} ({(prediction.score * 100).toFixed(1)}%)
          </p>
        )
      )}
      {assessment ? (
        <p>
          <strong>Initial assessment &middot; {label(assessment.level)}</strong>{' '}
          &mdash; {assessment.explanation}
        </p>
      ) : (
        <p>Urgency assessment unavailable. Check the original report.</p>
      )}
      {assessment?.level === 'CRITICAL' && (
        <p role="alert">Reported risk requires prompt human review.</p>
      )}
      {!p.steps.summary?.ok && (
        <div className="step">
          <strong>Original report excerpt</strong>
          <p>
            {original.length > 240 ? original.slice(0, 240) + '...' : original}
          </p>
          <small>
            {p.steps.summary?.error || 'No generated summary available.'}
          </small>
        </div>
      )}
      {p.steps.duplicates?.ok && (
        <p>
          {!p.location && !p.pin
            ? 'Duplicate check skipped because no area or map pin was supplied.'
            : p.matches.length
            ? 'Earlier matches available for review: ' + p.matches.length
            : 'No earlier matches visible to you.'}
        </p>
      )}
    </section>
  )
}
export function StaffSummary({ result }) {
  if (!result?.ok) return null
  const data = result.value
  return (
    <section className="panel staff-summary">
      <div className="row justify-between">
        <strong>Gemini summary</strong>
        <span className="badge">For staff review</span>
      </div>
      <h3 className="mt-3">{data.summary}</h3>
      <dl className="grid sm:grid-cols-2 gap-4 my-4">
        {[
          ['issue', 'Reported issue'],
          ['location', 'Location in report'],
          ['action', 'Requested action'],
          ['evidence', 'Evidence mentioned'],
        ].map(([key, title]) => (
          <div key={key}>
            <dt className="font-semibold">{title}</dt>
            <dd>{data[key] || 'Not stated'}</dd>
          </div>
        ))}
      </dl>
      <small>
        Verify these details against the original petition before taking action.
      </small>
    </section>
  )
}

export function DepartmentTasks({ p, user, post, field, form, deps }) {
  return (
    <section className="route-summary">
      <h3>Department progress</h3>
      <p>
        {p.tasks.filter((t) => t.status === 'RESOLVED').length} of{' '}
        {p.tasks.length} complete. All departments must finish before the
        petition is resolved.
      </p>
      {p.tasks.map((t) => {
        const submit = (action, extra = {}) =>
          post('task', { task: t.id, action, ...extra })
        const reason = !!form?.body?.trim()
        const target = 'target' + t.id
        return (
          <div className="step" key={t.id}>
            <div className="row justify-between">
              <strong>{t.department}</strong>
              <Badge value={t.status} />
            </div>
            {Number.isFinite(t.score) && (
              <small>Issue match {(100 * t.score).toFixed(1)}%</small>
            )}
            {t.mine && t.status === 'UNDER_REVIEW' && (
              <button onClick={() => submit('accept')}>Accept task</button>
            )}
            {t.assigned && t.status === 'ASSIGNED' && (
              <button onClick={() => submit('start')}>Start work</button>
            )}
            {t.assigned && t.status === 'IN_PROGRESS' && (
              <>
                <p>Describe your work in the remarks above.</p>
                <button disabled={!reason} onClick={() => submit('resolve')}>
                  Complete department task
                </button>
              </>
            )}
            {t.mine &&
              (t.assigned || t.status === 'UNDER_REVIEW') &&
              ['ASSIGNED', 'UNDER_REVIEW', 'IN_PROGRESS'].includes(
                t.status,
              ) && (
                <details>
                  <summary>Wrong department?</summary>
                  <p>Explain the mismatch in the remarks above.</p>
                  <button disabled={!reason} onClick={() => submit('return')}>
                    Return task to administrator
                  </button>
                </details>
              )}
            {t.status==='PENDING_REVIEW' && <p>Unconfirmed issue. This department has not received the petition.</p>}
            {user?.role === 'admin' && ['RETURNED','PENDING_REVIEW'].includes(t.status) && (
              <>
                <p>
                  Add a reason above and choose the department to handle this
                  task.
                </p>
                <select
                  aria-label={'Redirect ' + t.department}
                  {...field(target)}
                >
                  <option value="">Select department</option>
                  {deps
                    .filter(
                      (d) =>
                        d.active &&
                        !p.tasks.some(
                          (other) =>
                            other.id !== t.id && other.department === d.name,
                        ),
                    )
                    .map((d) => (
                      <option value={d.id} key={d.id}>
                        {d.name}
                      </option>
                    ))}
                </select>
                <button
                  disabled={!reason || !form[target]}
                  onClick={() =>
                    submit('redirect', { department: form[target] })
                  }
                >
                  Route task
                </button>
                {p.tasks.length>1 && <button className="secondary" disabled={!reason} onClick={()=>submit('dismiss')}>Dismiss extra issue</button>}
              </>
            )}
          </div>
        )
      })}
    </section>
  )
}
export function DepartmentRouting({ p, user, deps, post, field, form }) {
  const admin = user.role === 'admin'
  const best = p.steps?.classification?.value?.[0]
  const assigned = p.officers.find((o) => o.id === p.assignee)
  const reason = !!form.body?.trim()
  const critical = p.urgency === 'CRITICAL'
  return (
    <section className="route-summary">
      <span className="eyebrow">
        {p.department ? 'Department queue' : 'Administrator review'}
      </span>
      <h3>{p.department || 'Department decision required'}</h3>
      {critical && (
        <p role="status">
          <strong>Critical report.</strong> Review the reported risk promptly.
        </p>
      )}
      {best && (
        <p>
          Model prediction: {best.name} ({(100 * best.score).toFixed(1)}%)
        </p>
      )}
      {p.department && !p.officers.length && (
        <p>
          Queued until an active officer is available. Check department
          staffing.
        </p>
      )}
      {assigned && <p>Assigned to {assigned.username}</p>}
      {p.department && !admin && !p.assignee && p.status === 'UNDER_REVIEW' && (
        <button onClick={() => post('assign', { officer: user.id })}>
          Accept petition
        </button>
      )}
      {admin && (
        <details open={!p.department}>
          <summary>
            {p.department ? 'Correct department' : 'Choose a department'}
          </summary>
          <p>Enter a reason in the citizen-visible remarks above.</p>
          <div className="row">
            <select aria-label="Department" {...field('department')}>
              <option value="">Select department</option>
              {deps
                .filter((d) => d.active && d.name !== p.department)
                .map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
            </select>
            <button
              disabled={!reason || !form.department}
              onClick={() => post('transfer')}
            >
              Route
            </button>
          </div>
        </details>
      )}
      {!admin && p.department && (
        <details>
          <summary>Wrong department?</summary>
          <p>Explain the mismatch in the citizen-visible remarks above.</p>
          <button
            className="secondary"
            disabled={!reason}
            onClick={() => post('reject_route')}
          >
            Return to administrator
          </button>
        </details>
      )}
      {!!p.officers.length && (admin || p.assignee) && (
        <details>
          <summary>
            {p.assignee ? 'Reassign officer' : 'Assign an officer'}
          </summary>
          <div className="row">
            <select aria-label="Officer" {...field('officer')}>
              <option value="">Select officer</option>
              {p.officers
                .filter((o) => o.id !== p.assignee)
                .map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.username}
                  </option>
                ))}
            </select>
            <button disabled={!form.officer} onClick={() => post('assign')}>
              Assign officer
            </button>
          </div>
        </details>
      )}
    </section>
  )
}

function Review({ p, reload }) {
  const { deps, run, busy, user } = useApp(),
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
      if (
        ['transfer', 'reject_route'].includes(op) ||
        extra.action === 'return'
      )
        nav('/queue')
      else reload()
    })
  }
  const s = p.steps
  return (
    <>
      {p.status === 'UNDER_REVIEW' && (
        <a className="link mb-4" href="#official-action">
          {p.department
            ? 'Open department actions'
            : 'Review routing exception'}{' '}
          <ChevronRight />
        </a>
      )}
      <TriageOverview p={p} />
      <StaffSummary result={s.summary} />
      <section className="panel">
        <details>
          <summary>Processing details and confidence</summary>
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
              <div className="row justify-between">
                <b>{label(k)}</b>
                <small>
                  {v.ok
                    ? 'Completed'
                    : v.retryable === false
                      ? 'Skipped'
                      : 'Review needed'}
                  {Number.isFinite(v.ms) && ' · ' + Math.round(v.ms) + ' ms'}
                </small>
              </div>
              {!v.ok ? (
                <p>{v.error}</p>
              ) : k === 'summary' ? (
                <p>See the staff summary above.</p>
              ) : k === 'language' ? (
                <>
                  <p>{v.value.note}</p>
                  {v.value.source !== 'eng_Latn' && (
                    <p className="whitespace-pre-wrap">{v.value.text}</p>
                  )}
                </>
              ) : k === 'issues' ? (
                v.value.map((item) => (
                  <p key={item.subject}>
                    {item.subject} &middot; {item.predictions.length
                      ? item.predictions[0].name + ' ' + (100 * item.predictions[0].score).toFixed(1) + '%'
                      : 'Needs review — no separate fault described'}
                  </p>
                ))
              ) : k === 'classification' ? (
                v.value.map((row) => (
                  <p key={row.name}>
                    {row.name} · {(100 * row.score).toFixed(1)}%
                  </p>
                ))
              ) : typeof v.value === 'object' ? (
                Object.entries(v.value).map(([a, b]) => (
                  <p key={a}>
                    {label(a)} ·{' '}
                    {Array.isArray(b)
                      ? b.join(', ') || 'None'
                      : typeof b === 'boolean'
                        ? b
                          ? 'Yes'
                          : 'No'
                        : String(b) || 'Not stated'}
                  </p>
                ))
              ) : (
                <p>{v.value}</p>
              )}
            </div>
          ))}
          {['NEEDS_REVIEW', 'FAILED'].includes(p.processing) && (
            <button disabled={busy} onClick={() => post('retry')}>
              Recheck incomplete stages
            </button>
          )}
        </details>
        {p.matches.length > 0 && (
          <div className="step">
            <h3>Duplicate review</h3>
            <p>
              Candidates must have matching areas or nearby map pins. Strong
              candidates have a similarity score of 0.937 or higher.
              Check the issue and location before confirming. Lower scores can
              still represent the same incident.
            </p>
          </div>
        )}
        {groupMatches(p.matches).map(({ title, items }) => (
          <details className="step" key={title} open={title !== 'Reviewed'}>
            <summary className="cursor-pointer font-semibold">
              {title} ({items.length})
            </summary>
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
          <h3 id="official-action">Official action</h3>
          <label>
            Remarks visible to the citizen
            <textarea maxLength={600} {...field('body')} />
          </label>
          <button className="secondary" onClick={() => post('remark')}>
            Add remark
          </button>
          {p.status !== 'RESOLVED' &&
            (p.tasks?.length ? (
              <DepartmentTasks {...{ p, user, deps, post, field, form }} />
            ) : (
              <DepartmentRouting {...{ p, user, deps, post, field, form }} />
            ))}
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
            {(!p.tasks?.length || p.status === 'RESOLVED' ? p.next : [])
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
export function notificationPath(n, user) {
  if (!n.petition_id) return user.role === 'admin' ? '/manage' : '/profile'
  const own = user.role !== 'citizen' || n.petition__owner_id === user.id
  return (own ? '/case/' : '/feed/') + n.petition_id
}

export function Inbox() {
  const { user, messages, markRead, refreshInbox, busy, run } = useApp()
  const [onlyUnread, filter] = useState(false)
  const nav = useNavigate()
  useEffect(() => {
    refreshInbox()
  }, [])
  const unread = messages?.filter((n) => !n.read) || []
  const rows = onlyUnread ? unread : messages
  return (
    <>
      <div className="heading">
        <h2>Notifications</h2>
        <button
          className="secondary"
          disabled={busy || !unread.length}
          onClick={() =>
            run(() =>
              markRead({
                all: true,
                through: unread.reduce((max, n) => Math.max(max, n.id), 0),
              }),
            )
          }
        >
          Mark all as read
        </button>
      </div>
      <div className="row mb-4">
        <button
          aria-pressed={!onlyUnread}
          className={onlyUnread ? 'secondary' : ''}
          onClick={() => filter(false)}
        >
          All
        </button>
        <button
          aria-pressed={onlyUnread}
          className={onlyUnread ? '' : 'secondary'}
          onClick={() => filter(true)}
        >
          Unread ({unread.length})
        </button>
      </div>
      {rows?.map((n) => (
        <button
          className="panel notice"
          key={n.id}
          disabled={busy}
          onClick={() =>
            run(async () => {
              if (!n.read) await markRead({ id: n.id })
              nav(notificationPath(n, user))
            })
          }
        >
          <span>
            {!n.read && (
              <b aria-label="Unread" className="mr-2">
                &bull;
              </b>
            )}
            {n.petition__ref ||
              (user.role === 'admin' ? 'Authority applications' : 'Account')}
            <small>
              {n.petition_id
                ? n.message.replace(/[A-Z_]{3,}$/, (value) => label(value))
                : n.message}
            </small>
          </span>
          <small>{date(n.created)}</small>
        </button>
      ))}
      {!messages ? (
        <Empty>Loading notifications...</Empty>
      ) : (
        !rows.length && (
          <Empty>
            {onlyUnread ? 'You are all caught up.' : 'No updates yet.'}
          </Empty>
        )
      )}
    </>
  )
}
