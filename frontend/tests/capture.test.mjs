import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  capturedFile,
  recordingOptions,
  release,
  duration,
  maxBytes,
  maxSeconds,
  deviceError,
} from '../src/capture.mjs'

test('select supported audio and video formats with the correct extensions', () => {
  const mp4 = { isTypeSupported: (type) => type.endsWith('mp4') }
  assert.equal(recordingOptions(true, mp4).mimeType, 'video/mp4')
  assert.equal(recordingOptions(false, mp4).mimeType, 'audio/mp4')
  assert.throws(() => recordingOptions(true, undefined), /supported format/)
  const file = capturedFile(['bytes'], 'audio/webm;codecs=opus', 'voice')
  assert.equal(file.type, 'audio/webm')
  assert.match(file.name, /\.webm$/)
  assert.match(capturedFile(['bytes'], 'audio/mp4', 'voice').name, /\.m4a$/)
  assert.match(capturedFile(['bytes'], 'image/jpeg', 'photo').name, /\.jpg$/)
  assert.match(
    capturedFile(['bytes'], 'video/mp4; codecs=avc1', 'video').name,
    /\.mp4$/,
  )
})

test('limits and capture error messages', () => {
  assert.throws(() => capturedFile([], 'audio/webm', 'voice'), /Nothing/)
  assert.throws(
    () => capturedFile([new Uint8Array(maxBytes + 1)], 'video/webm', 'video'),
    /25 MB/,
  )
  assert.equal(duration(maxSeconds * 1000), '01:58')
  assert.equal(duration(9300), '00:09')
  assert.match(deviceError({ name: 'NotAllowedError' }), /Permission denied/)
})

test('cancel detaches recorder callbacks before stopping both camera and microphone', () => {
  const stopped = []
  const recorder = {
    state: 'recording',
    onstop: () => assert.fail('unexpected preview'),
    stop() {
      this.onstop?.()
      stopped.push('recorder')
    },
  }
  const stream = {
    getTracks: () =>
      ['camera', 'mic'].map((name) => ({ stop: () => stopped.push(name) })),
  }
  release({ stream, recorder })
  assert.deepEqual(stopped, ['recorder', 'camera', 'mic'])
})
