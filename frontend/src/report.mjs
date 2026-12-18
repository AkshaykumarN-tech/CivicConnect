function cell(value) {
  const text = String(value ?? '')
  const safe =
    typeof value === 'string' && /^[\s\u0000-\u001f]*[=+@-]/.test(text)
      ? "'" + text
      : text
  return '"' + safe.replaceAll('"', '""') + '"'
}
export function reportCSV(report, period) {
  const rows = [
    ['Generated', report.as_of],
    ['Overdue threshold in days', report.days],
    [
      'Department',
      'Total',
      'Open',
      'Overdue',
      'Resolved or closed',
      'Rejected',
      'Mean resolution hours',
      'Timed cases',
      'Feedback responses',
      'Rating out of 5',
      'Ratings',
    ],
    ...[report.overall, ...report.departments].map((r) => [
      r.name,
      r.total,
      r.open,
      r.overdue,
      r.resolved,
      r.rejected,
      r.mean_hours,
      r.timed,
      r.feedback,
      r.satisfaction,
      r.ratings,
    ]),
    [],
    [period + ' period start (IST)', 'Submitted', 'First resolutions'],
    ...report.trends[period].map((t) => [t.start, t.submitted, t.resolved]),
  ]
  return rows.map((row) => row.map(cell).join(',')).join('\r\n')
}
export function downloadReport(report, period) {
  const url = URL.createObjectURL(
    new Blob(['\uFEFF', reportCSV(report, period)], {
      type: 'text/csv;charset=utf-8',
    }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download =
    'CivicConnect-' + period + '-' + report.as_of.slice(0, 10) + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
