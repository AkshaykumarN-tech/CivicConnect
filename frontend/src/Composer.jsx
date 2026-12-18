import Capture from './Capture.jsx'
import { fileLimit, maxBytes } from './capture.mjs'
import { PetitionMap } from './Map'
import React, { useEffect, useState, useRef } from 'react'
import { useParams, useNavigate } from 'react-router'
import { Paperclip, Upload } from 'lucide-react'
import { api, useApp, Media, Empty, label } from './api'
import { insertEvidence } from './evidence.mjs'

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
        <video playsInline controls src={url} />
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
    [recording, toggle] = useState(false)
  const [progress, note] = useState('')
  const description = useRef(null)
  const [used, setUsed] = useState([])
  useEffect(() => {
    if (id)
      api
        .get('petitions/' + id + '/')
        .then((r) =>
          r.data.status === 'DRAFT' ? set(r.data) : nav('/case/' + id),
        )
        .catch(fail)
  }, [id])
  const waiting = draft?.media.some((m) =>
    ['READING', 'QUEUED'].includes(m.state),
  )
  useEffect(() => {
    if (!id || !waiting) return
    let live = true
    let timer
    async function poll() {
      try {
        const { data } = await api.get('petitions/' + id + '/')
        if (live)
          set((d) =>
            d.version === data.version ? { ...d, media: data.media } : d,
          )
      } catch (error) {
        if (live) fail(error)
      } finally {
        if (live) timer = setTimeout(poll, 3000)
      }
    }
    timer = setTimeout(poll, 3000)
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [waiting, id, draft?.version])
  if (!draft) return <Empty>Loading draft…</Empty>
  const endpoint = 'petitions/' + draft.id + '/'
  const audio = draft.media.filter((m) => m.kind === 'audio')
  function useText(m) {
    const edit = insertEvidence(draft.description, m.extracted)
    if (edit.error) return show(edit.error)
    set({ ...draft, description: edit.value })
    setUsed((old) => [...old, m.id])
    confirm(false)
    note('')
    requestAnimationFrame(() => {
      description.current?.focus()
      description.current?.setSelectionRange(edit.start, edit.start)
    })
  }
  const field = (k) => ({
    value: draft[k] ?? '',
    onChange: (e) => {
      set({ ...draft, [k]: e.target.value })
      note('')
      confirm(false)
    },
  })
  const check = (k) => ({
    type: 'checkbox',
    checked: !!draft[k],
    onChange: (e) => {
      set({ ...draft, [k]: e.target.checked })
      confirm(false)
      note('')
    },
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
  const count = files.length + draft.media.length
  function addFiles(batch) {
    if (count + batch.length > fileLimit)
      return show('Attach up to five files in total.')
    if (batch.some((f) => !f.size || f.size > maxBytes))
      return show('Each file must contain data and be at most 25 MB.')
    queue((old) => [...old, ...batch])
    confirm(false)
    note('')
  }
  return (
    <form
      className="narrow"
      onSubmit={(e) => {
        e.preventDefault()
        if (recording || busy) return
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
            ref={description}
            rows={6}
            maxLength={8000}
            placeholder="Describe what happened, who is affected and what would help."
            {...field('description')}
          />
        </label>
        {audio.length > 0 && (
          <div className="review-audio">
            <strong>Check your wording against the recording</strong>
            <p>
              Replay the audio while editing. Check street names, dates and
              hazards. Only the final description above goes to triage with your
              title.
            </p>
            {audio.map((m, i) => (
              <div key={m.id}>
                <small>
                  Recording {i + 1} · {label(m.state)}
                </small>
                <Media m={m} />
                {m.extracted && (
                  <details open={!used.includes(m.id)}>
                    <summary className="cursor-pointer">
                      Original automatic transcript
                    </summary>
                    <p className="whitespace-pre-wrap">{m.extracted}</p>
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => useText(m)}
                      disabled={
                        used.includes(m.id) && !!draft.description.trim()
                      }
                    >
                      {used.includes(m.id) && draft.description.trim()
                        ? 'Added to description'
                        : 'Add transcript and edit'}
                    </button>
                  </details>
                )}
                {['QUEUED', 'READING'].includes(m.state) && (
                  <p role="status">
                    Transcribing… You can also type a description manually.
                  </p>
                )}
                {m.state === 'FAILED' && (
                  <p>
                    Audio saved. Type the report above or retry under Supporting
                    evidence.
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
        <div className="grid sm:grid-cols-2 gap-4">
          <label>
            Approximate area
            <input
              maxLength={100}
              placeholder="Neighbourhood (optional)"
              {...field('location')}
            />
            <small>Add an area or map pin to check for similar reports nearby.</small>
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
        <PetitionMap
          pin={draft.pin}
          onPick={(pin) => {
            set((current) => ({ ...current, pin, share_pin: false }))
            note('')
            confirm(false)
          }}
        />
        <h3>Who can see this?</h3>
        <p>
          Describe each issue in a separate sentence. If several departments are
          responsible, authorised staff in each can see the full petition and
          its evidence, including private reports.
        </p>
        <div className="tags">
          {['PUBLIC', 'PRIVATE'].map((x) => (
            <label key={x} className="choice">
              <input
                type="radio"
                name="visibility"
                required
                checked={draft.visibility === x}
                onChange={() => {
                  set({
                    ...draft,
                    visibility: x,
                    share_images: false,
                    share_location: false,
                    share_pin: false,
                  })
                  confirm(false)
                  note('')
                }}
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
              personal details. If Gemini is enabled, Google may process this
              text or its translation to prepare a summary for staff.
            </p>
            <label className="choice">
              <input {...check('share_location')} />
              Show approximate area
            </label>
            {draft.pin && (
              <label className="choice">
                <input {...check('share_pin')} />
                Share an approximate map pin with citizens (rounded to 0.01
                degrees)
              </label>
            )}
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
          Record voice for transcription, take a photo or video, or attach
          existing files. Audio and documents stay private. Upload to begin
          processing.
        </p>
        <Capture
          disabled={count >= fileLimit}
          attach={(file) => addFiles([file])}
          onActive={toggle}
        />
        <div className="row">
          <label className="choice">
            <Paperclip />
            Choose files
            <input
              className="sr-only"
              type="file"
              disabled={count >= fileLimit}
              multiple
              accept="audio/webm,audio/wav,audio/mpeg,audio/mp4,image/jpeg,image/png,video/webm,video/mp4,application/pdf"
              onChange={(e) => {
                if (e.target.files.length) addFiles([...e.target.files])
                e.target.value = ''
              }}
            />
          </label>
          <small role="status">
            {count} of {fileLimit} attachments &middot; 25 MB each
          </small>
        </div>
        <small>
          JPEG, PNG, PDF, MP3, WAV, M4A, WebM or MP4. Audio and video up to two
          minutes.
        </small>
        {!!files.length && (
          <h3 className="mt-4">Ready to upload ({files.length})</h3>
        )}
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
            {m.kind === 'audio' ? (
              <strong>Recording {audio.indexOf(m) + 1} · </strong>
            ) : (
              <Media m={m} />
            )}
            <b>{label(m.state)}</b>
            {m.state === 'FAILED' && (
              <p>
                Extraction failed. The original is saved. Enter text manually or
                retry.
              </p>
            )}
            {m.kind !== 'audio' && m.extracted && (
              <>
                <p>{m.extracted}</p>
                <button
                  type="button"
                  disabled={used.includes(m.id) && !!draft.description.trim()}
                  onClick={() => useText(m)}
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
        <span role="status">{progress}</span>
      </div>
    </form>
  )
}
