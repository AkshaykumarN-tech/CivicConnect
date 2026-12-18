import React, { useEffect, useRef, useState } from 'react'
import { api, useApp } from './api'

let library
function loadGoogle() {
  if (window.google?.accounts?.id) return Promise.resolve(window.google.accounts.id)
  if (!library) {
    library = new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = 'https://accounts.google.com/gsi/client'
      script.async = true
      script.onload = () => window.google?.accounts?.id ? resolve(window.google.accounts.id) : reject()
      script.onerror = reject
      document.head.appendChild(script)
    }).catch(error => {
      library = null
      throw error
    })
  }
  return library
}

export function LinkGoogle() {
  const [open, setOpen] = useState(false)
  return (
    <details className="mt-5" onToggle={event => setOpen(event.currentTarget.open)}>
      <summary>Link Google account</summary>
      <p>Choose the Google account with this profile’s email address.</p>
      {open && <GoogleSignIn mode="google_link" />}
    </details>
  )
}

export default function GoogleSignIn({ mode = 'google' }) {
  const { run, busy, setUser } = useApp()
  const target = useRef(null)
  const current = useRef()
  const [failed, setFailed] = useState(false)
  const [attempt, retry] = useState(0)
  const linking = mode === 'google_link'
  const authority = mode === 'google_authority'
  current.current = ({ credential }) => {
    if (busy || !target.current) return
    const payload = { mode, credential }
    if (authority || linking) {
      const container = linking ? target.current.parentElement : target.current.closest('form')
      const fields = linking ? ['password'] : ['full_name', 'designation', 'office', 'department']
      for (const name of fields) {
        const field = container.querySelector('[name="' + name + '"]')
        if (!field.reportValidity()) return
        payload[name] = field.value
      }
    }
    run(async () => {
      const { data } = await api.post('session/', payload, { timeout: 20000 })
      if (linking) setUser(data)
      else window.location.replace(data.role === 'citizen' ? '/feed' : '/dashboard')
    })
  }
  useEffect(() => {
    let active = true
    const node = target.current
    setFailed(false)
    const timer = setTimeout(() => active && setFailed(true), 12000)
    async function setup() {
      const { data } = await api.get('session/?google=1', { timeout: 8000 })
      if (!data.client_id) throw new Error('Disabled')
      const google = await loadGoogle()
      if (!active) return
      google.initialize({
        client_id: data.client_id, nonce: data.nonce, auto_select: false,
        callback: response => active && current.current(response),
      })
      google.renderButton(node, {
        type: 'standard', theme: 'outline', size: 'large', text: 'continue_with',
        width: Math.min(360, node.clientWidth || 260),
      })
      setFailed(false)
    }
    setup().catch(() => active && setFailed(true)).finally(() => clearTimeout(timer))
    return () => {
      active = false
      clearTimeout(timer)
      node.replaceChildren()
    }
  }, [mode, attempt])
  return (
    <div className="google-auth">
      {linking && <label>Confirm your current password
        <input name="password" type="password" autoComplete="current-password" required />
      </label>}
      {authority && <small>Complete the department details above, then use your official Google account to request approval.</small>}
      <div ref={target} className="google-button" />
      {failed && <div role="status">Google sign-in unavailable.{' '}
        <button className="link" type="button" onClick={() => retry(n => n + 1)}>Retry</button>
      </div>}
      {!linking && <div className="google-divider">or use email and password</div>}
    </div>
  )
}
