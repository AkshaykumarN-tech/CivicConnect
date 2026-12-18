import test from 'node:test'
import assert from 'node:assert/strict'
import { project, unproject, fit, tiles } from '../src/geo.mjs'
const points = [
  { lat: 13.08271, lng: 80.27072 },
  { lat: 0, lng: 0 },
  { lat: -33.9, lng: 151.2 },
]
test('pins retain their positions at different zoom levels', () => {
  for (const point of points)
    for (const z of [0, 4, 15, 18]) {
      const result = unproject(...project(point, z), z)
      for (const k of ['lat', 'lng'])
        assert.ok(Math.abs(result[k] - point[k]) < 1e-8)
    }
})
test('reset fits all visible pins on a narrow map', () => {
  const { center, zoom } = fit(points, 300, 320)
  const [x, y] = project(center, zoom)
  for (const point of points) {
    const [a, b] = project(point, zoom)
    assert.ok(Math.abs(a - x) < 150 && Math.abs(b - y) < 160)
  }
})
test('only visible valid tiles are requested', () => {
  assert.deepEqual(tiles(-10, -10, 320, 320, 0), [
    { src: 'https://tile.openstreetmap.org/0/0/0.png', left: 10, top: 10 },
  ])
  assert.equal(tiles(0, 0, 256, 256, 4).length, 1)
})
