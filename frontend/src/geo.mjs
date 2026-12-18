const rad = Math.PI / 180
export function project({ lat, lng }, zoom) {
  const size = 256 * 2 ** zoom
  return [
    ((lng + 180) / 360) * size,
    ((1 - Math.asinh(Math.tan(lat * rad)) / Math.PI) / 2) * size,
  ]
}
export function unproject(x, y, zoom) {
  const size = 256 * 2 ** zoom
  const lng = Math.max(-180, Math.min(180, (x / size) * 360 - 180))
  const lat = Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / size))) / rad
  return { lat: Math.max(-85.05112, Math.min(85.05112, lat)), lng }
}
export function fit(points, width, height) {
  if (!points.length) return { center: { lat: 21.5, lng: 79 }, zoom: 4 }
  let left = 256,
    right = 0,
    top = 256,
    bottom = 0
  for (const point of points) {
    const [x, y] = project(point, 0)
    left = Math.min(left, x)
    right = Math.max(right, x)
    top = Math.min(top, y)
    bottom = Math.max(bottom, y)
  }
  let zoom = 15
  while (
    zoom > 0 &&
    ((right - left) * 2 ** zoom > width - 56 ||
      (bottom - top) * 2 ** zoom > height - 70)
  )
    zoom--
  return { center: unproject((left + right) / 2, (top + bottom) / 2, 0), zoom }
}
export function tiles(x, y, w, h, z) {
  const out = []
  for (
    let i = Math.max(0, Math.floor(x / 256));
    i < Math.min(2 ** z, (x + w) / 256);
    i++
  )
    for (
      let j = Math.max(0, Math.floor(y / 256));
      j < Math.min(2 ** z, (y + h) / 256);
      j++
    )
      out.push({
        src: 'https://tile.openstreetmap.org/' + z + '/' + i + '/' + j + '.png',
        left: i * 256 - x,
        top: j * 256 - y,
      })
  return out
}
