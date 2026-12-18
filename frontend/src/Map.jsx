import React, { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { MapPin, Crosshair } from 'lucide-react'
import { fit, project, unproject, tiles } from './geo.mjs'

const height = 320
const coords = (p) => p.lat.toFixed(5) + ', ' + p.lng.toFixed(5)

export function PetitionMap({
  rows = [],
  feed = false,
  pin,
  onPick,
  detail = false,
}) {
  const [open, toggle] = useState(false)
  const mapped = rows.filter((p) => p.pin)
  if (!onPick && !mapped.length) return null
  return (
    <section className="panel geo">
      <div className="row justify-between">
        <strong>
          {onPick
            ? 'Issue location (optional)'
            : detail
              ? 'Issue location'
              : 'Mapped petitions (' + mapped.length + ')'}
        </strong>
        <button
          type="button"
          className="secondary"
          aria-expanded={open}
          onClick={() => toggle(!open)}
        >
          <MapPin />
          {open ? 'Close map' : onPick ? 'Choose on map' : 'View map'}
        </button>
      </div>
      {pin && (
        <div className="row">
          <span>Selected {coords(pin)}</span>
          <button type="button" className="ghost" onClick={() => onPick(null)}>
            Remove pin
          </button>
        </div>
      )}
      {detail && (
        <p>{feed ? 'Approximate public location' : coords(mapped[0].pin)}</p>
      )}
      <small>
        Opening the map requests tiles from OpenStreetMap and reveals the viewed
        area to that service.
      </small>
      {open && <MapView rows={mapped} {...{ feed, pin, onPick, detail }} />}
    </section>
  )
}

function MapView({ rows, feed, pin, onPick, detail }) {
  const frame = useRef(null),
    drag = useRef(null)
  const [offset, shift] = useState([0, 0])
  const [width, resize] = useState(0)
  const [view, move] = useState(null)
  const [error, warn] = useState('')
  const [selected, select] = useState([])
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) =>
      resize(entry.contentRect.width),
    )
    observer.observe(frame.current)
    return () => observer.disconnect()
  }, [])
  const initial = fit(pin ? [pin] : rows.map((p) => p.pin), width, height)
  const { center, zoom } = view || initial
  const [cx, cy] = project(center, zoom)
  const x = cx - width / 2,
    y = cy - height / 2
  const pan = (dx, dy) =>
    move({ center: unproject(cx + dx, cy + dy, zoom), zoom })
  function locate() {
    if (!navigator.geolocation)
      return warn('Location unavailable. Move the map manually.')
    warn('Finding your location...')
    navigator.geolocation.getCurrentPosition(
      ({ coords: c }) => {
        warn('')
        move({
          center: {
            lat: Math.max(-85, Math.min(85, c.latitude)),
            lng: c.longitude,
          },
          zoom: 16,
        })
      },
      () => warn('Location unavailable. Move the map manually.'),
      { timeout: 10000 },
    )
  }
  const markers = []
  for (const p of rows) {
    const [px, py] = project(p.pin, zoom)
    const left = px - x,
      top = py - y
    if (left < 0 || left > width || top < 0 || top > height) continue
    const group = markers.find(
      (m) => Math.hypot(m.left - left, m.top - top) < 32,
    )
    if (group) group.items.push(p)
    else markers.push({ left, top, items: [p] })
  }
  const choices = rows.filter((p) => selected.includes(p.id))
  return (
    <>
      <div className="row my-3">
        {[1, -1].map((d) => (
          <button
            type="button"
            className="secondary"
            key={d}
            aria-label={d === 1 ? 'Zoom in' : 'Zoom out'}
            disabled={zoom + d < 0 || zoom + d > 18}
            onClick={() => move({ center, zoom: zoom + d })}
          >
            {d === 1 ? '+' : '-'}
          </button>
        ))}
        <button
          type="button"
          className="secondary"
          onClick={() => {
            move(null)
            select([])
            warn('')
          }}
        >
          Reset view
        </button>
        {onPick && (
          <button type="button" className="secondary" onClick={locate}>
            <Crosshair />
            Use my location
          </button>
        )}
      </div>
      <div
        className="geo-frame"
        ref={frame}
        tabIndex={0}
        role="group"
        aria-label="Map. Use arrow keys to pan."
        onKeyDown={(e) => {
          const delta = {
            ArrowLeft: [-80, 0],
            ArrowRight: [80, 0],
            ArrowUp: [0, -80],
            ArrowDown: [0, 80],
          }[e.key]
          if (delta) {
            e.preventDefault()
            pan(...delta)
          }
        }}
        onPointerDown={(e) => {
          if (e.target !== frame.current || !e.isPrimary) return
          e.currentTarget.setPointerCapture(e.pointerId)
          drag.current = { x: e.clientX, y: e.clientY, cx, cy, zoom }
        }}
        onPointerMove={(e) => {
          if (drag.current && e.isPrimary)
            shift([e.clientX - drag.current.x, e.clientY - drag.current.y])
        }}
        onPointerCancel={() => {
          drag.current = null
          shift([0, 0])
        }}
        onPointerUp={(e) => {
          const d = drag.current
          if (!d || !e.isPrimary) return
          drag.current = null
          shift([0, 0])
          const dx = d.x - e.clientX,
            dy = d.y - e.clientY
          if (Math.hypot(dx, dy) < 5) {
            if (onPick)
              pan(
                e.clientX -
                  frame.current.getBoundingClientRect().left -
                  width / 2,
                e.clientY -
                  frame.current.getBoundingClientRect().top -
                  height / 2,
              )
          } else
            move({
              center: unproject(d.cx + dx, d.cy + dy, d.zoom),
              zoom: d.zoom,
            })
        }}
      >
        {width > 0 &&
          tiles(x, y, width, height, zoom).map(({ src, left, top }) => (
            <img
              key={src}
              alt=""
              draggable={false}
              referrerPolicy="origin"
              style={{ left: left + offset[0], top: top + offset[1] }}
              src={src}
              onError={() =>
                warn(
                  'Some map tiles could not load. Check your connection or continue without a map.',
                )
              }
            />
          ))}
        {onPick && <Crosshair className="geo-target" size={32} />}
        {markers.map(({ left, top, items }) => (
          <button
            type="button"
            key={items[0].id}
            className="geo-marker"
            style={{ left: left + offset[0], top: top + offset[1] }}
            title={items[0].title}
            aria-label={
              items.length > 1 ? items.length + ' petitions' : items[0].title
            }
            onClick={() => select(items.map((p) => p.id))}
          >
            {items.length > 1 ? items.length : <MapPin size={17} />}
          </button>
        ))}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
        >
          &copy; OpenStreetMap contributors
        </a>
      </div>
      {error && <p role="status">{error}</p>}
      {onPick ? (
        <>
          <p>
            Tap to centre, drag to move or use arrow keys. Place the target on
            the issue. Only you and authorised staff see the precise pin.
          </p>
          <button type="button" onClick={() => onPick(center)}>
            Set pin at {coords(center)}
          </button>
        </>
      ) : (
        !detail && (
          <p>
            Select a marker to see the matching petitions.
            {feed ? ' Public pins are approximate.' : ''}
          </p>
        )
      )}
      {!detail &&
        choices.map((p) => (
          <div key={p.id}>
            <Link
              className="link"
              to={
                (p.status === 'DRAFT'
                  ? '/draft/'
                  : feed
                    ? '/feed/'
                    : '/case/') + p.id
              }
            >
              {p.ref} &middot; {p.title}
            </Link>
          </div>
        ))}
    </>
  )
}
