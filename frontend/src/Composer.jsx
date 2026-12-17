import React, { useEffect, useState, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  Mic,
  Image,
  Paperclip,
  Video,
  Upload,
  StopCircle,
  AudioLines,
} from 'lucide-react'
import { api, useApp, Media, Empty, label } from './api'

function Preview({ file }) {
  const [url, set] = useState('')
  useEffect(() => {
    const obj = URL.createObjectURL(file)
    set(obj)
    return () => URL.revokeObjectURL(obj)
  }, [file])
  return (
    <div>
      {file.name}
      {file.type.startsWith('image') ? (
        <img alt="Selected evidence" className="evidence" src={url} />
      ) : file.type.startsWith('video') ? (
        <video controls src={url} />
      ) : file.type.startsWith('audio') ? (
        <audio controls src={url} />
      ) : null}
    </div>
  )
}
export default function Composer() {
  const { id } = useParams(),
    nav = useNavigate()
  const { deps, busy, run, fail, show } = useApp()
  const [draft, set] = useState(() =>
    id
      ? null
      : {
          id: crypto.randomUUID(),
          title: '',
          description: '',
          visibility: '',
          location: '',
          media: [],
          version: 0,
        },
  )
  const [files, queue] = useState([]),
    [confirmed, confirm] = useState(false),
    [recording, toggle] = useState(false),
    rec = useRef()
  const [progress, note] = useState('')
  useEffect(() => {
    if (id)
      api
        .get('petitions/' + id + '/')
        .then((r) =>
          r.data.status === 'DRAFT' ? set(r.data) : nav('/case/' + id),
        )
        .catch(fail)
    return () => rec.current?.stream.getTracks().forEach((t) => t.stop())
  }, [id])
  const waiting = draft?.media.some((m) =>
    ['READING', 'QUEUED'].includes(m.state),
  )
  useEffect(() => {
    if (!id || !waiting) return
    const t = setInterval(
      () =>
        api
          .get('petitions/' + id + '/')
          .then((r) => set((d) => ({ ...d, media: r.data.media })))
          .catch(fail),
      3000,
    )
    return () => clearInterval(t)
  }, [waiting, id])
  if (!draft) return <Empty>Loading draft…</Empty>
  const endpoint = 'petitions/' + draft.id + '/'
  const field = (k) => ({
    value: draft[k] ?? '',
    onChange: (e) => {
      set({ ...draft, [k]: e.target.value })
      confirm(false)
    },
  })
  const check = (k) => ({
    type: 'checkbox',
    checked: !!draft[k],
    onChange: (e) => set({ ...draft, [k]: e.target.checked }),
  })
  function persist(submit) {
    run(async () => {
      try {
        note('Saving draft…')
        let p = (
          await api.post('petitions/', {
            ...draft,
            suggestion: draft.suggestion || null,
          })
        ).data
        if (p.status !== 'DRAFT') {
          nav('/case/' + p.id)
          return
        }
        set(p)
        if (files.length) {
          note('Validating and uploading…')
          const form = new FormData()
          files.forEach((f) => form.append('files', f))
          p = (await api.post(endpoint + 'upload/', form)).data
          queue([])
          set(p)
          confirm(false)
        } else if (submit) {
          await api.post(endpoint + 'submit/', {
            version: p.version,
            confirmed,
          })
          nav('/case/' + p.id)
          return
        }
        if (!id) nav('/draft/' + p.id, { replace: true })
        else note('Draft saved')
      } finally {
        note((v) => (v === 'Draft saved' ? v : ''))
      }
    })
  }
  function evidence(m, op) {
    run(async () => {
      const r = await api.post(endpoint + 'evidence/', { id: m.id, [op]: true })
      set({ ...draft, media: r.data.media, version: r.data.version })
      confirm(false)
    })
  }
  async function record() {
    if (recording) {
      rec.current.stop()
      return
    }
    let stream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = (rec.current = new MediaRecorder(stream)),
        chunks = []
      recorder.ondataavailable = (e) => chunks.push(e.data)
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        toggle(false)
        const file = new File(chunks, 'recording.webm', {
          type: recorder.mimeType.split(';')[0],
        })
        if (file.size) queue((old) => [...old, file])
        else show('No audio captured. Try again.')
      }
      recorder.start()
      toggle(true)
    } catch {
      stream?.getTracks().forEach((t) => t.stop())
      show('Recording unavailable. Upload audio or enter text.')
    }
  }
  return (
    <form
      className="narrow"
      onSubmit={(e) => {
        e.preventDefault()
        persist(e.nativeEvent.submitter?.value === 'send')
      }}
    >
      <h2>{id ? 'Edit draft' : 'New petition'}</h2>
      <fieldset disabled={busy} className="panel">
        <label>
          Petition title
          <input
            required
            maxLength={160}
            placeholder="What needs attention?"
            {...field('title')}
          />
        </label>
        <label>
          Description or corrected transcript
          <textarea
            rows={6}
            maxLength={8000}
            placeholder="Describe what happened, who is affected and what would help."
            {...field('description')}
          />
        </label>
        <div className="grid sm:grid-cols-2 gap-4">
          <label>
            Approximate area
            <input
              maxLength={100}
              placeholder="Neighbourhood (optional)"
              {...field('location')}
            />
          </label>
          <label>
            Department suggestion
            <select {...field('suggestion')}>
              <option value="">Let the team review</option>
              {deps.map((d) => (
                <option value={d.id} key={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <h3>Who can see this?</h3>
        <div className="tags">
          {['PUBLIC', 'PRIVATE'].map((x) => (
            <label key={x} className="choice">
              <input
                type="radio"
                name="visibility"
                required
                checked={draft.visibility === x}
                onChange={() => set({ ...draft, visibility: x })}
              />
              {x === 'PUBLIC'
                ? 'Public · Community feed'
                : 'Private · Authorized staff'}
            </label>
          ))}
        </div>
        {draft.visibility === 'PUBLIC' && (
          <>
            <p>
              Everyone signed in as a citizen can read the title and text. Omit
              personal details.
            </p>
            <label className="choice">
              <input {...check('share_location')} />
              Show approximate area
            </label>
            <label className="choice">
              <input {...check('share_images')} />
              Share photos and videos publicly, including embedded metadata
            </label>
          </>
        )}
      </fieldset>
      <fieldset disabled={busy} className="panel">
        <h3>Supporting evidence</h3>
        <p>
          Choose files, then save to start transcription or text extraction.
          Audio and documents stay private.
        </p>
        <div className="tags">
          <button className="secondary" type="button" onClick={record}>
            {recording ? (
              <>
                <StopCircle />
                Stop
              </>
            ) : (
              <>
                <Mic />
                Record
              </>
            )}
          </button>
          {[
            [AudioLines, 'Audio', 'audio/webm,audio/wav,audio/mpeg,audio/mp4'],
            [Image, 'Photos', 'image/jpeg,image/png'],
            [Video, 'Video', 'video/webm,video/mp4'],
            [Paperclip, 'Scan', 'application/pdf,image/jpeg,image/png'],
          ].map(([I, t, accept]) => (
            <label className="choice" key={t}>
              <I />
              {t}
              <input
                className="sr-only"
                type="file"
                multiple
                accept={accept}
                onChange={(e) => {
                  queue([...files, ...e.target.files])
                  e.target.value = ''
                }}
              />
            </label>
          ))}
        </div>
        {files.map((f, i) => (
          <div key={i}>
            <Preview file={f} />
            <button
              className="ghost"
              type="button"
              onClick={() => queue(files.filter((_, j) => j !== i))}
            >
              Remove
            </button>
          </div>
        ))}
        {draft.media.map((m) => (
          <div className="step" key={m.id}>
            <Media m={m} />
            <b>{label(m.state)}</b>
            {m.state === 'FAILED' && (
              <p>
                Extraction failed. The original is saved. Enter text manually or
                retry.
              </p>
            )}
            {m.extracted && (
              <>
                <p>{m.extracted}</p>
                <button
                  type="button"
                  onClick={() => {
                    set({
                      ...draft,
                      description: (
                        draft.description +
                        '\n' +
                        m.extracted
                      ).trim(),
                    })
                    confirm(false)
                  }}
                >
                  Copy into description
                </button>
              </>
            )}
            <div className="row">
              {m.state === 'FAILED' && (
                <button type="button" onClick={() => evidence(m, 'retry')}>
                  Retry
                </button>
              )}
              <button
                type="button"
                className="ghost"
                onClick={() => evidence(m, 'remove')}
              >
                Remove
              </button>
            </div>
          </div>
        ))}
        {!!draft.media.length && (
          <label className="choice">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => confirm(e.target.checked)}
            />
            I reviewed the attachments and confirm the final description or
            manual transcript.
          </label>
        )}
      </fieldset>
      <div className="row flex-wrap">
        <button disabled={busy || recording} value="save" className="secondary">
          <Upload />
          {files.length ? 'Save & upload' : 'Save draft'}
        </button>
        <button
          value="send"
          disabled={
            busy ||
            recording ||
            !!files.length ||
            !draft.description.trim() ||
            (!!draft.media.length && !confirmed)
          }
        >
          Submit petition
        </button>
        {progress}
      </div>
    </form>
  )
}
