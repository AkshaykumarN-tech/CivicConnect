import { build, preview } from 'vite'
import options from './vite.config.js'
const config = { ...options, configFile: false }
if (process.argv[2] !== 'preview') await build(config)
if (process.argv[2] !== 'build') {
  const server = await preview({
    ...config,
    preview: {
      ...options.preview,
      host: '127.0.0.1',
      port: 5173,
      strictPort: true,
    },
  })
  server.printUrls()
}
