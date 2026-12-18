import {execFileSync} from 'node:child_process'
import {existsSync, mkdirSync} from 'node:fs'
import {resolve} from 'node:path'

process.chdir(import.meta.dirname)
const flags = new Set(process.argv.slice(2))
const translation = flags.has('--translation')
const fetchOnly = flags.has('--fetch-translation')
const gemini = flags.has('--gemini')
const disableGemini = flags.has('--disable-gemini')
const build = translation ? '1' : 'voice'
const image = 'civicconnect-media:' + build
const env = {...process.env, CIVIC_MEDIA_BUILD:build,
  CIVIC_TRANSLATION_DIR:translation ? '/app/ml/models/indictrans' : ''}
delete env.HF_TOKEN
delete env.GEMINI_API_KEY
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
    if (!['--check-only','--translation','--fetch-translation','--deploy','--gemini','--disable-gemini','--evaluate-languages'].includes(flag))
      throw new Error('Unknown option '+flag)
  }
  const evaluate = flags.has('--evaluate-languages')
  if (evaluate && (!translation || fetchOnly || disableGemini || (gemini && !flags.has('--deploy'))))
    throw new Error('Run --evaluate-languages with --translation and a reviewed snapshot.')
  if (gemini && disableGemini) throw new Error('Choose enable or disable, not both.')
  if (fetchOnly && (translation || flags.has('--deploy') || gemini || disableGemini))
    throw new Error('Review downloaded translation code before deploying in a separate step.')
  verify('--check-only')
  for (const file of ['base/tokenizer.json','indicbert/model.safetensors','e5/model.safetensors']) {
    if (!existsSync('ml/models/'+file)) throw new Error('Missing '+file+'. Run node start-ml.mjs first.')
  }
  if (translation && !existsSync('ml/models/indictrans/model.safetensors'))
    throw new Error('Download and review the IndicTrans2 snapshot first.')
  if (flags.has('--check-only')) return
  if (gemini && !process.stdin.isTTY) throw new Error('Use an interactive terminal for Gemini setup.')
  if (fetchOnly && !process.env.HF_TOKEN && !process.stdin.isTTY)
    throw new Error('Use an interactive terminal for the private token prompt.')
  docker('info','--format','{{.ServerVersion}}')
  function configureGemini() {
    docker('run','--rm',...(disableGemini ? [] : ['-it']),
      '--mount','type=volume,source=civicconnect_gemini_settings,target=/app/gemini',
      '-e','CIVIC_GEMINI_DIR=/app/gemini','--workdir','/app/backend',
      '--entrypoint','python',image,'-m','civic.gemini',...(disableGemini ? ['--disable'] : []))
  }
  if (disableGemini || (gemini && !flags.has('--deploy'))) return configureGemini()
  docker('build','--build-arg','ML='+build,'-t',image,'.')
  if (fetchOnly) {
    mkdirSync('ml/models/indictrans',{recursive:true})
    const token = process.env.HF_TOKEN?.trim()
    // Credentials never go into arguments, image layers or container environment.
    execFileSync('docker', ['run','--rm',token ? '-i' : '-it',
      '--mount',bind('ml/media_setup.py','media_setup.py'),
      '--mount',bind('ml/models/indictrans','ml/models/indictrans',false),
      '--entrypoint','python',image,'-u','/app/media_setup.py','fetch'], {
      env, windowsHide:true,
      stdio:token ? ['pipe','inherit','inherit'] : 'inherit',
      input:token ? token+'\n' : undefined,
    })
    console.log('Snapshot saved. Review ml/models/indictrans before enabling --translation.')
    return
  }
  mkdirSync('ml/models/voice',{recursive:true})
  task('voice',bind('ml/models/voice','ml/models/voice',false))
  task(translation?'translate':'check',bind('ml/models','ml/models'),[
    '--mount',bind('data/processed/processed_petitions.csv','synthetic.csv'),
    '--network','none','-e','HF_HUB_OFFLINE=1','-e','OMP_NUM_THREADS=4',
    '-e','WHISPER_MODEL=/app/ml/models/voice/base.pt','-e','INDICTRANS_PATH='+env.CIVIC_TRANSLATION_DIR])
  if (evaluate) {
    mkdirSync('ml/evaluation',{recursive:true})
    docker('run','--rm','--network','none',
      '--mount',bind('ml/phase6.py','ml/phase6.py'),
      '--mount',bind('data','data'),
      '--mount',bind('ml/models','ml/models'),
      '--mount',bind('ml/evaluation','ml/evaluation',false),
      '-e','HF_HUB_OFFLINE=1','-e','OMP_NUM_THREADS=4',
      '-e','INDICBERT_PATH=/app/ml/models/indicbert',
      '-e','INDICTRANS_PATH='+env.CIVIC_TRANSLATION_DIR,
      '--entrypoint','python',image,'-u','/app/ml/phase6.py','--models')
  }
  if (flags.has('--deploy')) {
    docker('compose','-f','docker-compose.yml','-f','compose.app.yml',
      '-f','compose.inference.yml','-f','compose.media.yml','build','web')
    verify('--no-build')
  }
  else console.log('Offline checks passed. Add --deploy to update CivicConnect.')
  if (gemini) configureGemini()
}
try {main()} catch(error) {console.error(error.message);process.exitCode=1}
