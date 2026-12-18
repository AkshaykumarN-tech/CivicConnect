export const fileLimit = 5
export const maxBytes = 25 * 1024 * 1024
// Leave room for final encoder frames before the server's 120-second limit.
export const maxSeconds = 118
export function duration(ms) {
  const seconds = Math.floor(ms / 1000)
  return [Math.floor(seconds / 60), seconds % 60]
    .map((n) => String(n).padStart(2, '0'))
    .join(':')
}
export function recordingOptions(video, Recorder) {
  const formats = video
    ? ['video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4']
    : ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']
  const mimeType = formats.find((type) => Recorder?.isTypeSupported?.(type))
  if (!mimeType)
    throw new Error(
      'This browser cannot record a supported format. Choose an existing file instead.',
    )
  return {
    mimeType,
    audioBitsPerSecond: 96000,
    ...(video ? { videoBitsPerSecond: 1200000 } : {}),
  }
}
export function capturedFile(parts, mime, kind) {
  const type = mime.split(';')[0].trim().toLowerCase()
  const extension = {
    'video/webm': 'webm',
    'video/mp4': 'mp4',
    'audio/webm': 'webm',
    'audio/mp4': 'm4a',
    'image/jpeg': 'jpg',
  }[type]
  if (!extension)
    throw new Error('Unsupported recording format. Try another browser.')
  const file = new File(parts, kind + '-' + Date.now() + '.' + extension, {
    type,
  })
  if (!file.size) throw new Error('Nothing was captured. Please try again.')
  if (file.size > maxBytes)
    throw new Error('Capture exceeds 25 MB. Try a shorter recording.')
  return file
}
export function release(session) {
  if (!session) return
  clearInterval(session.timer)
  if (session.recorder) {
    session.recorder.onstop =
      session.recorder.onerror =
      session.recorder.ondataavailable =
        null
    if (session.recorder.state !== 'inactive') session.recorder.stop()
  }
  session.stream?.getTracks().forEach((track) => track.stop())
  session.context?.close().catch(() => {})
}
export function deviceError(error) {
  return (
    {
      NotAllowedError:
        'Permission denied. Allow access in your browser settings or choose a saved file.',
      NotFoundError:
        'No suitable device found. Connect one or choose a saved file.',
      NotReadableError:
        'The device is busy. Close other apps using it and try again.',
      SecurityError: 'Device access requires HTTPS or localhost.',
    }[error.name] ||
    (error.name === 'Error'
      ? error.message
      : 'Capture failed. Try again or choose a saved file.')
  )
}
