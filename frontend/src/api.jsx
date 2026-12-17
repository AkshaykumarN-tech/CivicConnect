import React, { useEffect, useState, createContext, useContext } from 'react'
import axios from 'axios'
export const Context = createContext()
export const useApp = () => useContext(Context)
export const api = axios.create({
  baseURL: '/api/',
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
})
export function errorText(e) {
  const data = e.response?.data
  if (data && typeof data === 'object')
    return Object.values(data).flat().join(' ')
  return 'Could not reach CivicConnect. Check the server and try again.'
}
export function useData(path, delay = 0) {
  const [data, set] = useState(null),
    [tick, reload] = useState(0)
  const { fail } = useApp()
  useEffect(() => {
    set(null)
  }, [path])
  useEffect(() => {
    let live = true
    const get = () =>
      api
        .get(path)
        .then((r) => {
          if (live) set(r.data)
        })
        .catch((e) => {
          if (live) fail(e)
        })
    get()
    const id = delay && setInterval(get, delay)
    return () => {
      live = false
      clearInterval(id)
    }
  }, [path, tick, delay])
  return [data, () => reload((i) => i + 1), set]
}
export function label(s) {
  return s
    ?.replaceAll('_', ' ')
    .toLowerCase()
    .replace(/(^| )\w/g, (x) => x.toUpperCase())
}
export function date(s) {
  return new Date(s).toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })
}
export const levels = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'UNKNOWN']
export function Badge({ value }) {
  return <span className={'badge ' + value}>{label(value)}</span>
}
export function Empty({ children }) {
  return <div className="panel text-center py-12">{children}</div>
}
export function Media({ m }) {
  const url = '/api/media/' + m.id + '/'
  return m.kind === 'image' ? (
    <img className="evidence" src={url} alt="Petition evidence" />
  ) : m.kind === 'audio' ? (
    <audio controls src={url} />
  ) : m.kind === 'video' ? (
    <video controls src={url} />
  ) : (
    <a className="link" href={url}>
      Download document
    </a>
  )
}
