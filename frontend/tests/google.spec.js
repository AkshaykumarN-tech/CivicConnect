import { test, expect } from '@playwright/test'

test('Google authority request sends the selected department without password or role', async ({ page }) => {
  const base = process.env.CIVIC_E2E_URL || 'http://127.0.0.1:5173'
  await page.route('**/api/session/', route => route.request().method() === 'GET'
    ? route.fulfill({ json: {} })
    : route.fulfill({ status: 400, json: { detail: 'Synthetic request received' } }))
  await page.route('**/api/session/?google=1', route => route.fulfill({
    json: { client_id: 'fixture', nonce: 'challenge' },
  }))
  await page.route('**/api/departments/', route => route.fulfill({ json: [{ id: 2, name: 'Roads' }] }))
  await page.route('https://accounts.google.com/gsi/client', route => route.fulfill({
    contentType: 'application/javascript',
    body: `window.google = { accounts: { id: {
      initialize(options) { this.config = options },
      renderButton(node) {
        if (this.config.nonce !== 'challenge' || this.config.client_id !== 'fixture') return
        const button = document.createElement('button')
        button.type = 'button'
        button.textContent = 'Continue with Google'
        button.onclick = () => this.config.callback({credential:'fixture-token'})
        node.append(button)
      }
    } } }`,
  }))
  await page.goto(base + '/register/authority')
  await page.getByLabel('Full name').fill('Demo Officer')
  await page.getByLabel('Official designation').fill('Inspector')
  await page.getByLabel('Office or municipality').fill('Central')
  await page.locator('select[name=department]').selectOption('2')
  await page.getByLabel('Password').fill('never-send-this')
  const pending = page.waitForRequest(r => r.url().endsWith('/api/session/') && r.method() === 'POST')
  await page.getByRole('button', { name: 'Continue with Google' }).click()
  expect((await pending).postDataJSON()).toEqual({
    mode: 'google_authority', credential: 'fixture-token', full_name: 'Demo Officer',
    designation: 'Inspector', office: 'Central', department: '2',
  })
  await expect(page.getByRole('alert')).toContainText('Synthetic request received')
})
