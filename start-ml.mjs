import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import {existsSync, mkdirSync, readFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {resolve} from 'node:path'

const root = fileURLToPath(new URL('.', import.meta.url))
const read = path => JSON.parse(readFileSync(path, 'utf8'))
const run = (program, ...args) => execFileSync(program, args, {stdio:'inherit', windowsHide:true})
const compose = (...args) => run('docker','compose','-f','compose.ml.yml',...args)
const offline = script => compose('run','--rm','--no-deps','training','ml/'+script+'.py')
const verify = (...args) => run(process.execPath,'verify.mjs','--ml',...args)

export function checkReport(report) {
  for (const [name, count] of [['department',72],['duplicates',144]]) {
    const metrics = report[name]?.metrics
    const score = metrics?.accuracy
    if (!Number.isFinite(score) || score < 0 || score > 1 || metrics?.['macro avg']?.support !== count)
      throw new Error('Incomplete evaluation for '+name)
  }
}

function trained() {
  const dir = 'ml/models/indicbert/'
  if (existsSync(dir+'.training') || !existsSync(dir+'training.json') || !existsSync(dir+'model.safetensors')) return false
  const {hashes} = read(dir+'training.json')
  return ['train','validation'].every(name => hashes?.[name] ===
    createHash('sha256').update(readFileSync('data/processed/'+name+'.csv')).digest('hex'))
}

function main(args) {
  process.chdir(root)
  if (args.some(a => !['--check-only','--deploy','--retrain'].includes(a))) throw new Error('Unknown option')
  for (const file of ['train','validation','test','duplicate_pairs']) {
    if (!existsSync('data/processed/'+file+'.csv')) throw new Error('Missing '+file+'.csv')
  }
  compose('config','--services')
  verify('--check-only')
  if (args.includes('--check-only')) return
  run('docker','info','--format','{{.ServerVersion}}')
  mkdirSync('ml/models',{recursive:true})
  compose('build','training')
  offline('validate')
  compose('run','--rm','--no-deps','downloads')
  if (args.includes('--retrain') || !trained()) offline('train')
  if (!trained()) throw new Error('Classifier checkpoint is incomplete')
  offline('evaluate')
  checkReport(read('ml/evaluation/results.json'))
  console.log('Evaluation complete. Review ml/evaluation/results.json and matches.csv.')
  if (args.includes('--deploy')) verify()
}
if (resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { main(process.argv.slice(2)) }
  catch(error) { console.error(error.message); process.exitCode=1 }
}
