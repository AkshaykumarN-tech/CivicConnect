import {execFileSync} from 'node:child_process'
import {existsSync, mkdirSync} from 'node:fs'
import {resolve} from 'node:path'

process.chdir(import.meta.dirname)
const flags = new Set(process.argv.slice(2))
const translation = flags.has('--translation')
const fetchOnly = flags.has('--fetch-translation')
const build = translation ? '1' : 'voice'
const image = 'civicconnect-media:' + build
const env = {...process.env, CIVIC_MEDIA_BUILD:build,
  CIVIC_TRANSLATION_DIR:translation ? '/app/ml/models/indictrans' : ''}
const run = (cmd,...args) => execFileSync(cmd,args,{stdio:'inherit',windowsHide:true,env})
const docker = (...args) => run('docker',...args)
const verify = (...args) => run(process.execPath,'verify.mjs','--media',...args)
const bind = (local,remote,ro=true) =>
  'type=bind,source='+resolve(local)+',target=/app/'+remote+(ro?',readonly':'')
function task(mode,mount,options=[]) {
  docker('run','--rm','--mount',bind('ml/media_setup.py','media_setup.py'),
    '--mount',mount,...options,'--entrypoint','python',image,'-u','/app/media_setup.py',mode)
}
function main() {
  for (const flag of flags) {
    if (!['--check-only','--translation','--fetch-translation','--deploy'].includes(flag))
      throw new Error('Unknown option '+flag)
  }
  if (fetchOnly && (translation || flags.has('--deploy')))
    throw new Error('Review downloaded translation code before deploying in a separate step.')
  verify('--check-only')
  for (const file of ['indicbert/model.safetensors','e5/model.safetensors']) {
    if (!existsSync('ml/models/'+file)) throw new Error('Missing '+file+'. Run node start-ml.mjs first.')
  }
  if (flags.has('--check-only')) return
  if (fetchOnly && !process.env.HF_TOKEN) throw new Error('Set HF_TOKEN locally after accepting the model terms.')
  if (translation && !existsSync('ml/models/indictrans/model.safetensors'))
    throw new Error('Download and review the IndicTrans2 snapshot first.')
  docker('info','--format','{{.ServerVersion}}')
  docker('build','--build-arg','ML='+build,'-t',image,'.')
  if (fetchOnly) {
    mkdirSync('ml/models/indictrans',{recursive:true})
    task('fetch',bind('ml/models/indictrans','ml/models/indictrans',false),['-e','HF_TOKEN'])
    console.log('Review ml/models/indictrans before enabling --translation.')
    return
  }
  mkdirSync('ml/models/voice',{recursive:true})
  task('voice',bind('ml/models/voice','ml/models/voice',false))
  task(translation?'translate':'check',bind('ml/models','ml/models'),[
    '--network','none','-e','HF_HUB_OFFLINE=1','-e','OMP_NUM_THREADS=4',
    '-e','WHISPER_MODEL=/app/ml/models/voice/base.pt','-e','INDICTRANS_PATH='+env.CIVIC_TRANSLATION_DIR])
  if (flags.has('--deploy')) verify('--no-build')
  else console.log('Offline checks passed. Add --deploy to update CivicConnect.')
}
try {main()} catch(error) {console.error(error.message);process.exitCode=1}
