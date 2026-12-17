import { build } from 'vite'
await build({
  configFile: false,
  build: {
    ssr: 'tests/render.jsx',
    outDir: '.cache/render',
    rollupOptions: { output: { entryFileNames: 'render.mjs' } },
  },
})
await import('./.cache/render/render.mjs')
