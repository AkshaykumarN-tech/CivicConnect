import { execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { setTimeout as wait } from 'node:timers/promises'

process.chdir(import.meta.dirname)
const base = 'http://127.0.0.1:5173'
const composeArgs = ['compose', '-f', 'docker-compose.yml', '-f', 'compose.app.yml']
if (process.argv.includes('--ml') || process.argv.includes('--media')) composeArgs.push('-f', 'compose.inference.yml')
if (process.argv.includes('--media')) composeArgs.push('-f', 'compose.media.yml')
function docker(args, capture = false) {
  return execFileSync('docker', args, {
    windowsHide: true,
    stdio: capture ? ['ignore', 'pipe', 'inherit'] : 'inherit',
    encoding: 'utf8',
  })
}
function compose(...args) {
  docker([...composeArgs, ...args])
}
async function checkWeb() {
  const get = path => fetch(base + path, {signal: AbortSignal.timeout(5000), redirect:'error'})
  const home = await get('/')
  if (!home.ok || !(await home.text()).includes('CivicConnect'))
    throw new Error('Unexpected frontend response')
  const session = await get('/api/session/')
  if (!session.ok || !(session.headers.get('set-cookie') || '').includes('csrftoken=') ||
      (await session.text()).trim() !== '{}')
    throw new Error('Expected an anonymous session with a CSRF cookie')
}
async function verify() {
  if (!existsSync('.env')) throw new Error('Create development credentials with python setup_env.py first.')
  const {services} = JSON.parse(docker([...composeArgs, 'config', '--format', 'json'], true))
  if (services.db.ports?.length) throw new Error('The full stack must keep PostgreSQL internal.')
  for (const name of ['api', 'worker', 'migrate']) {
    if (services[name].environment.POSTGRES_HOST !== 'db')
      throw new Error(name + ' must connect to the internal db service.')
  }
  if (process.argv.includes('--media')) {
    for (const name of ['api','worker']) {
      const env = services[name].environment
      if (!env.WHISPER_MODEL || !env.E5_PATH || !env.INDICBERT_PATH || !env.OCR_LANG)
        throw new Error('Incomplete media configuration for '+name)
    }
  }
  console.log('Verified internal PostgreSQL configuration.')
  if (process.argv.includes('--check-only')) return
  docker(['info', '--format', '{{.ServerVersion}}'])
  compose('up', process.argv.includes('--no-build') ? '--no-build' : '--build', '-d')
  const manage = (...args) => compose('exec', '-T', 'api', 'python', 'backend/manage.py', ...args)
  manage('check')
  manage('migrate', '--check')
  manage('test', 'civic', '--verbosity', '2')
  for (let i = 0; i < 20; i++) {
    try {
      await checkWeb()
      break
    } catch (error) {
      if (i === 19) throw error
      await wait(2000)
    }
  }
  const running = docker([...composeArgs, 'ps', '--status', 'running', '--services'], true).trim().split(/\s+/)
  for (const service of ['db','api','worker','web']) {
    if (!running.includes(service)) throw new Error(service + ' is not running.')
  }
  console.log('Django tests and HTTP checks passed. Open ' + base)
}
verify().catch(error => {
  console.error(error.message)
  process.exitCode = 1
})
