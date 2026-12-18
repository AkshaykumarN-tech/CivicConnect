import { randomBytes } from 'node:crypto'
import { spawnSync } from 'node:child_process'

const project = 'civic-e2e-' + randomBytes(8).toString('hex')
const env = { ...process.env, CIVIC_TEST_SECRET: randomBytes(32).toString('hex') }
function compose(...args) {
  const result = spawnSync('docker', ['compose', '-p', project, '-f', 'compose.e2e.yml', ...args],
    { cwd: new URL('.', import.meta.url), env, stdio: 'inherit' })
  if (result.error) console.error(result.error.message)
  return result.status ?? 1
}
process.exitCode = compose('config', '--quiet')
if (!process.exitCode && !process.argv.includes('--check-only')) {
  console.log('Temporary browser test project', project)
  try {
    const checks = []
    if (process.argv.includes('--phase8')) {
      console.log('Auditing frontend build dependencies')
      checks.push(compose('run', '--rm', '--build', '--no-deps', 'audit'))
      console.log('Running Django tests on temporary PostgreSQL')
      checks.push(compose('up', '-d', '--wait', 'db') ||
        compose('run', '--rm', '--build', '--no-deps', '--entrypoint', 'python',
          'api', 'backend/manage.py', 'test', 'civic'))
    }
    const output = process.argv.includes('--verbose') ? [] : ['--quiet-build', '--attach', 'browser']
    const browser = compose('up', '--build', ...output, '--abort-on-container-exit', '--exit-code-from', 'browser')
    if (checks.length) console.log('Exit codes', { audit: checks[0], django: checks[1], browser })
    process.exitCode = browser || checks.find(Boolean) || 0
  } finally {
    if (compose('--profile', 'checks', 'down', '--volumes', '--rmi', 'local')) process.exitCode = 1
  }
}
