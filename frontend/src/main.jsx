import React, { useState, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import GoogleSignIn, { LinkGoogle } from './GoogleSignIn'
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  Navigate,
  useNavigate,
  useLocation,
} from 'react-router'
import {
  Landmark,
  ArrowRight,
  Mic,
  FileText,
  Users,
  House,
  Compass,
  Plus,
  Bell,
  LogOut,
  UserRound,
  ClipboardList,
  ChartColumn,
  Shield,
  Menu,
  X,
  MessagesSquare,
  LockKeyhole,
} from 'lucide-react'
import {
  Context,
  api,
  useApp,
  useData,
  errorText,
  date,
  Empty,
  LoadState,
} from './api'
import { Board, Detail, Inbox } from './Board'
import Composer from './Composer'
const Dashboard = React.lazy(() =>
  import('./Dashboard').then((m) => ({ default: m.Dashboard })),
)
const Manage = React.lazy(() =>
  import('./Dashboard').then((m) => ({ default: m.Manage })),
)
import './style.css'

function Logo() {
  return (
    <Link to="/" className="logo">
      <span>
        <Landmark size={23} />
      </span>
      Civic<b>Connect</b>
    </Link>
  )
}
function AuthorityFields() {
  const [departments] = useData('departments/')
  return (
    <>
      <label>
        Full name
        <input name="full_name" autoComplete="name" required maxLength={100} />
      </label>
      <label>
        Official designation
        <input name="designation" required maxLength={100} />
      </label>
      <label>
        Office or municipality
        <input name="office" required maxLength={150} />
      </label>
      <label>
        Department
        <select name="department" required defaultValue="">
          <option value="">
            {departments ? 'Choose a department' : 'Loading departments...'}
          </option>
          {departments?.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
      </label>
    </>
  )
}
export function Welcome() {
  const { pathname } = useLocation(),
    nav = useNavigate()
  const { setUser, run, busy } = useApp()
  const authority = pathname === '/register/authority'
  const register = authority || pathname === '/register'
  async function submit(e) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.target))
    run(async () => {
      const r = await api.post('session/', {
        ...values,
        mode: authority ? 'authority' : register ? 'register' : 'login',
      })
      setUser(r.data)
      nav('/')
    })
  }
  return (
    <div className="welcome">
      <header>
        <Logo />
        <div className="row">
          <Link to="/login">Sign in</Link>
          <Link to="/register" className="btn">
            Get started <ArrowRight />
          </Link>
        </div>
      </header>
      {pathname === '/' ? (
        <>
          <section className="hero">
            <div>
              <div className="eyebrow">
                <span /> Your local civic workspace
              </div>
              <h1>
                Every Voice Matters.
                <br />
                <em>Every Petition Counts.</em>
              </h1>
              <p>
                Tell your local department what needs attention. Share a photo,
                speak in your own words, or write a petition and follow its
                progress.
              </p>
              <div className="row hero-actions">
                <Link className="btn" to="/register">
                  Citizen registration <ArrowRight />
                </Link>
                <Link className="btn secondary" to="/register/authority">
                  Authority registration
                </Link>
              </div>
              <p className="hero-note">
                <LockKeyhole /> You choose whether your petition is public or
                private.
              </p>
            </div>
            <img
              src="/city.svg"
              alt="Illustration of a civic hall in a green neighbourhood"
            />
          </section>
          <div className="features">
            {[
              [
                Mic,
                'Speak or write',
                'Review your transcript, add photos, video or scans, then confirm your report.',
              ],
              [
                Users,
                'Connect locally',
                'Support public petitions and discuss issues with your community.',
              ],
              [
                LockKeyhole,
                'Choose who sees it',
                'Keep sensitive petitions between you and authorized staff.',
              ],
            ].map(([Icon, h, t]) => (
              <article key={h}>
                <Icon />
                <h3>{h}</h3>
                <p>{t}</p>
              </article>
            ))}
          </div>
        </>
      ) : (
        <form key={pathname} className="panel auth" onSubmit={submit}>
          {register && (
            <nav className="row" aria-label="Registration type">
              <Link className={authority ? 'link' : 'btn'} to="/register">
                Citizen
              </Link>
              <Link
                className={authority ? 'btn' : 'link'}
                to="/register/authority"
              >
                Authority
              </Link>
            </nav>
          )}
          <h2>
            {authority
              ? 'Authority registration'
              : register
                ? 'Join CivicConnect'
                : 'Welcome back'}
          </h2>
          <p>
            {authority
              ? 'Use your official email. Officer access requires administrator verification.'
              : register
                ? 'Create a citizen account.'
                : 'Sign in to your civic workspace.'}
          </p>
          {authority && <AuthorityFields />}
          <GoogleSignIn mode={authority ? 'google_authority' : 'google'} />
          <label>
            Email address
            <input name="email" autoComplete="email" type="email" required />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={register ? 'new-password' : 'current-password'}
              minLength={register ? 8 : 1}
              required
            />
          </label>
          <button disabled={busy}>
            {authority
              ? 'Request officer access'
              : register
                ? 'Register'
                : 'Sign in'}
            <ArrowRight />
          </button>
          <Link className="link" to={register ? '/login' : '/register'}>
            {register
              ? 'Already registered? Sign in'
              : 'Register as a citizen or authority'}
          </Link>
        </form>
      )}
    </div>
  )
}
export function Workspace() {
  const { user, setUser, run } = useApp(),
    nav = useNavigate(),
    loc = useLocation()
  const [open, toggle] = useState(false)
  useEffect(() => {
    if (!open) return
    const close = (e) => {
      if (e.key === 'Escape') {
        toggle(false)
        document.getElementById('menu-button')?.focus()
      }
    }
    document.addEventListener('keydown', close)
    return () => document.removeEventListener('keydown', close)
  }, [open])
  const [inbox, refreshInbox, setInbox] = useData('inbox/?workspace=1', 15000)
  const messages = inbox?.user.id === user.id ? inbox?.messages : null
  useEffect(() => {
    if (!inbox) return
    if (inbox.user.id !== user.id) {
      window.location.reload()
      return
    }
    setUser(inbox.user)
  }, [inbox, user.id, setUser])
  async function markRead(data) {
    await api.post('inbox/', data)
    setInbox(
      (current) =>
        current && {
          ...current,
          messages: current.messages.map((n) =>
            (data.all ? n.id <= data.through : n.id === data.id)
              ? { ...n, read: true }
              : n,
          ),
        },
    )
    refreshInbox()
  }
  const [deps, reload] = useData('departments/')
  const citizen = user.role === 'citizen'
  const links = citizen
    ? [
        ['/feed', MessagesSquare, 'Community feed'],
        ['/explore', Compass, 'Explore'],
        ['/dashboard', House, 'Overview'],
        ['/mine', FileText, 'My petitions'],
      ]
    : [
        ['/dashboard', ChartColumn, 'Overview'],
        ['/queue', ClipboardList, 'Incoming petitions'],
        ['/priority', Shield, 'Priority queue'],
        ['/assigned', FileText, 'Assigned to me'],
        ...(user.role === 'admin'
          ? [['/manage', Users, 'Administration']]
          : []),
      ]
  links.push(
    ['/inbox', Bell, 'Notifications'],
    ['/profile', UserRound, 'Profile'],
  )
  useEffect(() => {
    toggle(false)
    window.scrollTo(0, 0)
  }, [loc.pathname])
  const ctx = useApp()
  return (
    <Context.Provider
      value={{
        ...ctx,
        deps: deps || [],
        reload,
        citizen,
        messages,
        markRead,
        refreshInbox,
      }}
    >
      <header className="mobile">
        <button
          className="ghost"
          id="menu-button"
          aria-expanded={open}
          aria-controls="workspace-menu"
          aria-label={open ? 'Close menu' : 'Menu'}
          onClick={() => toggle(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
        <Logo />
        <Link className="mobile-inbox" to="/inbox" aria-label="Notifications">
          <Bell />
          {messages?.some((n) => !n.read) && <span />}
        </Link>
      </header>
      {open && (
        <button
          className="menu-shade"
          aria-label="Dismiss navigation"
          onClick={() => toggle(false)}
        />
      )}
      <aside id="workspace-menu" className={open ? 'open' : ''}>
        <Logo />
        <small>{user.role} workspace</small>
        {links.map(([path, I, name]) => (
          <NavLink key={path} to={path} onClick={() => toggle(false)}>
            <I />
            {name}
            {path === '/inbox' && messages?.some((m) => !m.read) ? (
              <b className="dot">{messages.filter((m) => !m.read).length}</b>
            ) : null}
          </NavLink>
        ))}
        {citizen && (
          <Link className="btn mt-5" to="/new">
            <Plus />
            New petition
          </Link>
        )}
        <div className="account">
          <div className="avatar">{user.alias[0]}</div>
          <div className="truncate flex-1">
            <strong>{user.alias}</strong>
            <p>{user.role}</p>
          </div>
          <button
            aria-label="Sign out"
            className="ghost"
            onClick={() =>
              run(async () => {
                await api.post('session/', { mode: 'logout' })
                setUser(null)
                nav('/')
              })
            }
          >
            <LogOut />
          </button>
        </div>
      </aside>
      <main key={user.role + loc.pathname}>
        {citizen && user.application && (
          <section role="status" className="panel">
            <strong>
              {user.application.department} officer access &middot;{' '}
              {user.application.status}
            </strong>
            <p>
              {user.application.status === 'PENDING'
                ? 'Your application is awaiting administrator verification. This page updates automatically.'
                : 'Contact your administrator to review this decision.'}
            </p>
          </section>
        )}
        <React.Suspense fallback={<LoadState>Opening workspace...</LoadState>}>
          <Routes>
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/inbox" element={<Inbox />} />
            <Route
              path="/profile"
              element={
                <section className="panel">
                  <h2>{user.alias}</h2>
                  <p>{user.email}</p>
                  <p>{user.departments.join(' · ') || user.role}</p>
                  {citizen && <p>Only your alias appears on public posts.</p>}
                  {user.google_linked ? <p>Google sign-in linked</p> : <LinkGoogle />}
                </section>
              }
            />
            {citizen && (
              <>
                <Route path="/new" element={<Composer />} />
                <Route path="/draft/:id" element={<Composer />} />
                <Route path="/feed/:id" element={<Detail feed />} />
              </>
            )}
            {links
              .slice(0, -2)
              .filter(([p]) => !['/manage', '/dashboard'].includes(p))
              .map(([path, , title]) => (
                <Route
                  key={path}
                  path={path}
                  element={<Board title={title} mode={path.slice(1)} />}
                />
              ))}
            <Route path="/case/:id" element={<Detail />} />
            {user.role === 'admin' && (
              <Route path="/manage" element={<Manage />} />
            )}
            <Route
              path="*"
              element={
                <Navigate replace to={citizen ? '/feed' : '/dashboard'} />
              }
            />
          </Routes>
        </React.Suspense>
      </main>
    </Context.Provider>
  )
}
function App() {
  const [user, setUser] = useState(undefined),
    [error, show] = useState(''),
    [busy, setBusy] = useState(false)
  const [attempt, retry] = useState(0)
  const fail = (e) => {
    show(errorText(e))
    if (
      e.response?.status === 403 &&
      e.response?.data?.detail?.includes('credentials')
    )
      setUser(null)
  }
  async function run(fn) {
    if (busy) return
    show('')
    setBusy(true)
    try {
      await fn()
    } catch (e) {
      fail(e)
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    api
      .get('session/', { timeout: 15000 })
      .then((r) => setUser(r.data.id ? r.data : null))
      .catch((e) => {
        show(errorText(e))
      })
  }, [attempt])
  return (
    <Context.Provider value={{ user, setUser, run, busy, fail, show }}>
      {error && user !== undefined && (
        <div className="alert" role="alert">
          {error}
          <button aria-label="Dismiss" onClick={() => show('')}>
            <X />
          </button>
        </div>
      )}
      {user === undefined ? (
        <LoadState
          error={error}
          retry={() => {
            show('')
            retry((v) => v + 1)
          }}
        >
          Connecting to CivicConnect...
        </LoadState>
      ) : user ? (
        <Workspace key={user.id} />
      ) : (
        <Welcome />
      )}
    </Context.Provider>
  )
}
if (typeof document !== 'undefined')
  createRoot(document.getElementById('root')).render(
    <BrowserRouter>
      <App />
    </BrowserRouter>,
  )
