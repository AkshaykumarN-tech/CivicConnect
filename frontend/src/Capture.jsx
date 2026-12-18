import React, { useEffect, useRef, useState } from 'react'
import {
  Camera,
  Mic,
  Video,
  StopCircle,
  SwitchCamera,
  X,
  RotateCcw,
  Check,
} from 'lucide-react'
import {
  capturedFile,
  deviceError,
  duration,
  maxSeconds,
  maxBytes,
  recordingOptions,
  release,
} from './capture.mjs'

export default function Capture({ disabled, attach, onActive }) {
  const dialog = useRef(null),
    video = useRef(null),
    current = useRef(null)
  const [mode, setMode] = useState('photo'),
    [state, setState] = useState('idle')
  const [facing, face] = useState('environment'),
    [sound, setSound] = useState(true)
  const [elapsed, time] = useState(0),
    [level, meter] = useState(null)
  const [error, warn] = useState(''),
    [result, preview] = useState(null)
  const voice = mode === 'voice',
    recording = state === 'recording'
  function reset() {
    const s = current.current
    current.current = null
    release(s)
    if (s?.url) URL.revokeObjectURL(s.url)
    if (video.current) video.current.srcObject = null
  }
  function close() {
    reset()
    preview(null)
    setState('idle')
    dialog.current?.close()
    onActive(false)
  }
  useEffect(() => {
    function hidden() {
      if (document.hidden && current.current && !current.current.url) {
        const s = current.current
        if (s.recorder?.state === 'recording') finish(s)
        else if (!s.finishing)
          fail(
            s,
            new Error('Capture interrupted. Reopen your device to continue.'),
          )
      }
    }
    document.addEventListener('visibilitychange', hidden)
    return () => {
      document.removeEventListener('visibilitychange', hidden)
      reset()
    }
  }, [])
  function fail(s, e) {
    if (s !== current.current) return
    reset()
    setState('error')
    warn(deviceError(e))
  }
  function review(s, parts, type, kind) {
    if (s !== current.current) return
    try {
      const file = capturedFile(parts, type, kind)
      const url = URL.createObjectURL(file)
      current.current = { url }
      release(s)
      if (video.current) video.current.srcObject = null
      preview({ url, file })
      setState('review')
    } catch (e) {
      fail(s, e)
    }
  }
  async function open(kind, side = facing, withSound = sound) {
    reset()
    const s = {}
    current.current = s
    setMode(kind)
    face(side)
    setSound(withSound)
    preview(null)
    setState('opening')
    warn('')
    time(0)
    meter(null)
    if (!dialog.current.open) dialog.current.showModal()
    onActive(true)
    try {
      if (!navigator.mediaDevices?.getUserMedia)
        throw new Error(
          'Live capture needs HTTPS or localhost and a compatible browser. You can still attach saved files.',
        )
      if (kind === 'voice' && window.AudioContext) {
        try {
          s.context = new AudioContext()
          s.context.resume().catch(() => {})
        } catch {}
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: kind === 'voice' || (kind === 'video' && withSound),
        video:
          kind === 'voice'
            ? false
            : {
                facingMode: { ideal: side },
                width: { ideal: 1280 },
                height: { ideal: 720 },
                frameRate: { ideal: 24, max: 30 },
              },
      })
      if (s !== current.current) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      s.stream = stream
      stream.getTracks().forEach(
        (t) =>
          (t.onended = () => {
            if (s.finishing) return
            if (s.recorder?.state === 'recording') finish(s)
            else
              fail(
                s,
                new Error('Device disconnected. Reconnect and try again.'),
              )
          }),
      )
      if (kind === 'voice') {
        start(s, kind)
        return
      }
      video.current.srcObject = stream
      await video.current.play()
      if (s === current.current) setState('ready')
    } catch (e) {
      fail(s, e)
    }
  }
  function finish(s) {
    if (
      s !== current.current ||
      s.finishing ||
      s.recorder?.state !== 'recording'
    )
      return
    s.finishing = true
    clearInterval(s.timer)
    setState('finishing')
    s.recorder.stop()
  }
  function start(s, kind) {
    try {
      const opts = recordingOptions(kind === 'video', window.MediaRecorder)
      const recorder = (s.recorder = new MediaRecorder(s.stream, opts))
      const chunks = []
      let size = 0
      recorder.ondataavailable = (e) => {
        if (!e.data.size) return
        chunks.push(e.data)
        size += e.data.size
        if (size >= maxBytes - 1024 * 1024) finish(s)
      }
      recorder.onerror = (e) =>
        fail(s, e.error || new Error('Recording failed. Try again.'))
      recorder.onstop = () =>
        review(s, chunks, recorder.mimeType || opts.mimeType, kind)
      let analyser, samples
      if (s.context) {
        try {
          analyser = s.context.createAnalyser()
          analyser.fftSize = 256
          s.context.createMediaStreamSource(s.stream).connect(analyser)
          samples = new Uint8Array(analyser.fftSize)
        } catch {
          analyser = null
        }
      }
      recorder.start(500)
      setState('recording')
      const began = performance.now()
      s.timer = setInterval(() => {
        const ms = performance.now() - began
        time(ms)
        if (ms >= maxSeconds * 1000) {
          finish(s)
          return
        }
        if (analyser) {
          analyser.getByteTimeDomainData(samples)
          meter(
            Math.min(
              100,
              Math.max(...samples.map((n) => Math.abs(n - 128))) * 2,
            ),
          )
        }
      }, 100)
    } catch (e) {
      fail(s, e)
    }
  }
  function snap() {
    const s = current.current,
      v = video.current
    try {
      if (!v.videoWidth || !v.videoHeight)
        throw new Error('Camera is still warming up. Try again.')
      const canvas = document.createElement('canvas')
      const scale = Math.min(1, 2560 / Math.max(v.videoWidth, v.videoHeight))
      canvas.width = Math.round(v.videoWidth * scale)
      canvas.height = Math.round(v.videoHeight * scale)
      canvas.getContext('2d').drawImage(v, 0, 0, canvas.width, canvas.height)
      setState('finishing')
      canvas.toBlob(
        (blob) =>
          blob
            ? review(s, [blob], blob.type, 'photo')
            : fail(s, new Error('Photo not captured. Try again.')),
        'image/jpeg',
        0.92,
      )
    } catch (e) {
      fail(s, e)
    }
  }
  const ready = state === 'ready'
  return (
    <>
      <div className="row capture-actions">
        <button type="button" disabled={disabled} onClick={() => open('voice')}>
          <Mic />
          Record voice
        </button>
        <button
          type="button"
          disabled={disabled}
          className="secondary"
          onClick={() => open('photo')}
        >
          <Camera />
          Camera
        </button>
      </div>
      <dialog
        className="capture"
        ref={dialog}
        aria-labelledby="capture-title"
        onCancel={(e) => {
          e.preventDefault()
          close()
        }}
      >
        <div className="heading">
          <h3 id="capture-title">{voice ? 'Voice recorder' : 'Camera'}</h3>
          <button
            type="button"
            className="ghost"
            aria-label="Cancel capture"
            onClick={close}
          >
            <X />
          </button>
        </div>
        {!voice && !result && !recording && state !== 'finishing' && (
          <div className="row">
            {['photo', 'video'].map((k) => (
              <button
                type="button"
                key={k}
                aria-pressed={mode === k}
                className={mode === k ? '' : 'secondary'}
                onClick={() => open(k)}
              >
                {k === 'photo' ? (
                  <>
                    <Camera />
                    Photo
                  </>
                ) : (
                  <>
                    <Video />
                    Video
                  </>
                )}
              </button>
            ))}
            <button
              type="button"
              className="ghost"
              onClick={() =>
                open(mode, facing === 'user' ? 'environment' : 'user')
              }
            >
              <SwitchCamera />
              Switch camera
            </button>
          </div>
        )}
        {mode === 'video' && !result && !recording && state !== 'finishing' && (
          <label className="choice">
            <input
              type="checkbox"
              checked={sound}
              onChange={(e) => open('video', facing, e.target.checked)}
            />
            Record sound
          </label>
        )}
        <video
          ref={video}
          className="viewfinder"
          hidden={voice || !!result || !!error}
          muted
          playsInline
          autoPlay
        />
        {state === 'opening' && (
          <p role="status">Waiting for device access...</p>
        )}
        {state === 'finishing' && <p role="status">Preparing preview...</p>}
        {error && (
          <p className="capture-error" role="alert">
            {error}
          </p>
        )}
        {recording && (
          <div className="live-record">
            <strong>
              Recording &middot; {duration(elapsed)} /{' '}
              {duration(maxSeconds * 1000)}
            </strong>
            {level !== null && (
              <meter
                aria-label="Microphone level"
                min="0"
                max="100"
                value={level}
              />
            )}
            {mode === 'video' && !sound && <p>Sound off</p>}
          </div>
        )}
        {result && (
          <>
            {voice ? (
              <audio controls src={result.url} />
            ) : mode === 'photo' ? (
              <img alt="Captured photo" src={result.url} />
            ) : (
              <video controls playsInline src={result.url} />
            )}
            <p>
              Review before attaching. Choose Save &amp; upload in the draft to
              upload it.
            </p>
          </>
        )}
        <div className="row capture-footer">
          {ready && mode === 'photo' && (
            <button type="button" onClick={snap}>
              <Camera />
              Take photo
            </button>
          )}
          {ready && mode === 'video' && (
            <button
              type="button"
              onClick={() => start(current.current, 'video')}
            >
              <Video />
              Start video
            </button>
          )}
          {recording && (
            <button type="button" onClick={() => finish(current.current)}>
              <StopCircle />
              Stop recording
            </button>
          )}
          {result && (
            <button
              type="button"
              onClick={() => {
                attach(result.file)
                close()
              }}
            >
              <Check />
              Attach {voice ? 'recording' : mode}
            </button>
          )}
          {(result || error) && (
            <button
              type="button"
              className="secondary"
              onClick={() => open(mode)}
            >
              <RotateCcw />
              {result ? 'Retake' : 'Try again'}
            </button>
          )}
          <button type="button" className="ghost" onClick={close}>
            Cancel
          </button>
        </div>
      </dialog>
    </>
  )
}
