import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: '.',
  testMatch: '**/*.spec.js',
  workers: 1,
  forbidOnly: true,
  reporter: 'list',
  timeout: 90000,
  expect: { timeout: 15000 },
})
