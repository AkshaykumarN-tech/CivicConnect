import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const base = 'http://127.0.0.1:5173'
const password = 'Prototype!' + randomUUID()
async function enter(page, email, existing = false) {
  await page.goto(base)
  await expect(page.getByRole('heading', { name: /Every Voice/ })).toBeVisible()
  await page
    .getByRole('link', { name: existing ? 'Sign in' : 'Create an account' })
    .last()
    .click()
  await page.getByLabel('Email address').fill(email)
  await page
    .getByLabel('Password')
    .fill(existing ? process.env.TEST_ADMIN_PASSWORD : password)
  await page
    .getByRole('button', { name: existing ? 'Sign in' : 'Register' })
    .click()
  await expect(page.getByRole('link', { name: /Notifications/ })).toBeVisible()
}
async function submit(page, visibility, attachment = false) {
  const title = 'Park lights ' + randomUUID()
  await page.getByRole('link', { name: 'New petition' }).click()
  await page.getByLabel('Petition title').fill(title)
  const submit = page.getByRole('button', { name: 'Submit petition' })
  await expect(submit).toBeDisabled()
  await page
    .getByLabel('Description or corrected transcript')
    .fill('Repeated power outage near the east gate.')
  await submit.click()
  await expect(page.locator('input[name=visibility]').first()).toHaveJSProperty(
    'checked',
    false,
  )
  await page.getByLabel(visibility).check()
  if (attachment) {
    await page
      .getByLabel('Photos')
      .setInputFiles({
        name: 'pixel.png',
        mimeType: 'image/png',
        buffer: Buffer.from(
          'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
          'base64',
        ),
      })
    await page.getByRole('button', { name: 'Save & upload' }).click()
    await page.waitForURL('**/draft/*')
    await page.getByLabel(/I reviewed/).check()
  }
  await submit.click()
  await expect(page.getByText('Petition timeline')).toBeVisible()
  return { title, url: page.url() }
}
test('Citizen registration, evidence, timeline, isolated feed and community support', async ({
  page,
  browser,
}) => {
  await enter(page, randomUUID() + '@example.test')
  const hidden = await submit(page, 'Private ·', true)
  const shared = await submit(page, 'Public ·')
  const other = await browser.newPage()
  await enter(other, randomUUID() + '@example.test')
  await expect(other.getByText(shared.title)).toBeVisible()
  await expect(other.getByText(hidden.title)).toHaveCount(0)
  const card = other.locator('article').filter({ hasText: shared.title })
  await card.getByRole('button', { name: /Support/ }).click()
  await expect(card.getByText('1 Support')).toBeVisible()
  await other.goto(hidden.url)
  await expect(other.getByRole('alert')).toBeVisible()
  await expect(other.getByText(hidden.title)).toHaveCount(0)
  await other.close()
})
test('Staff opens a submitted petition and records a remark', async ({
  page,
  browser,
}) => {
  test.skip(!process.env.TEST_ADMIN_EMAIL || !process.env.TEST_ADMIN_PASSWORD)
  await enter(page, randomUUID() + '@example.test')
  const petition = await submit(page, 'Private ·')
  const admin = await browser.newPage()
  await enter(admin, process.env.TEST_ADMIN_EMAIL, true)
  await admin.goto(petition.url)
  await admin
    .getByLabel('Remarks visible to the citizen')
    .fill('Inspection requested', { timeout: 20000 })
  await admin.getByRole('button', { name: 'Add remark' }).click()
  await expect(
    admin.getByText('Inspection requested', { exact: true }).last(),
  ).toBeVisible()
  await page.reload()
  await expect(page.getByText('Inspection requested')).toBeVisible()
  await admin.close()
})
