import assert from 'node:assert/strict'

async function get(path, status) {
  const response = await fetch('http://127.0.0.1:5173' + path, {
    redirect: 'error',
    signal: AbortSignal.timeout(10000),
  })
  assert.equal(response.status, status, path)
  return response
}

const home = await get('/', 200)
assert.match(await home.text(), /id="root"/)
const session = await get('/api/session/', 200)
assert.deepEqual(await session.json(), {})
assert.match(session.headers.get('set-cookie') || '', /csrftoken=/)
const departments = await (await get('/api/departments/', 200)).json()
assert.ok(departments.some(d => d.active), 'No active department available')
for (const endpoint of ['petitions', 'feed', 'inbox', 'manage', 'analytics']) {
  const denial = await get('/api/' + endpoint + '/', 403)
  assert.ok((await denial.json()).detail, endpoint)
}
console.log('Web, anonymous session, CSRF cookie, departments and five access checks passed.')
