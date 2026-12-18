import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const base = process.env.CIVIC_E2E_URL || 'http://127.0.0.1:5173'
const password = 'Prototype!' + randomUUID()
test.beforeEach(async ({context}) => {
  await context.route('https://accounts.google.com/**', route => route.abort())
})
test('Mobile navigation, petition progress and filter reset', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const fits = async () => expect(await page.evaluate(() =>
    document.documentElement.scrollWidth <= window.innerWidth
  )).toBe(true)
  await page.goto(base)
  await expect(page.getByRole('link', { name: 'Citizen registration' })).toBeVisible()
  await fits()
  await page.route('**/api/session/', route => route.fulfill({json:{
    role:'citizen', id:'sample', alias:'Sample', departments:[],
  }}))
  const user={role:'citizen', id:'sample', alias:'Sample', departments:[]}
  const sample={id:'example',ref:'CC-123',title:'Street lighting',description:'Light out',
    created:'2026-01-01',visibility:'PRIVATE',status:'AWAITING_INFORMATION',
    urgency:'LOW',media:[],history:[],department:'Electricity'}
  await page.route('**/api/inbox/**',route=>route.fulfill({json:{user,messages:[]}}))
  await page.route('**/api/departments/',route=>route.fulfill({json:[]}))
  await page.route('**/api/petitions/',route=>route.fulfill({json:[sample]}))
  await page.route('**/api/petitions/example/',route=>route.fulfill({json:sample}))
  await page.goto(base+'/mine')
  await page.getByRole('button',{name:'Menu',exact:true}).click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button',{name:'Menu',exact:true})).toHaveAttribute('aria-expanded','false')
  await page.getByLabel('Search',{exact:true}).fill('missing')
  await page.getByRole('button',{name:'Clear filters'}).click()
  await expect(page.getByLabel('Search',{exact:true})).toHaveValue('')
  await fits()
  await page.getByRole('link',{name:'View petition'}).click()
  await expect(page.getByRole('link',{name:'Respond to request'})).toBeVisible()
  await fits()
})
async function submitAccount(page, button, expectedRole) {
  const [response] = await Promise.all([
    page.waitForResponse(r => new URL(r.url()).pathname === '/api/session/' &&
      r.request().method() === 'POST', { timeout: 20000 }),
    page.getByRole('button', { name: button, exact: true }).click(),
  ])
  if (!response.ok()) {
    const message = await page.getByRole('alert').first().innerText({ timeout: 3000 })
      .catch(() => response.statusText())
    throw new Error(button + ' returned HTTP ' + response.status() + ' — ' + message)
  }
  expect((await response.json()).role).toBe(expectedRole)
  await expect(page).toHaveURL(base + (expectedRole === 'admin' ? '/dashboard' : '/feed'))
  await expect(page.locator('#workspace-menu a[href="/inbox"]')).toBeVisible()
}
async function enter(page, email, existing = false) {
  await page.route('https://accounts.google.com/**', route => route.abort())
  await page.goto(base)
  await expect(page.getByRole('heading', { name: /Every Voice/ })).toBeVisible()
  await page
    .getByRole('link', { name: existing ? 'Sign in' : 'Citizen registration' })
    .last()
    .click()
  await page.getByLabel('Email address').fill(email)
  await page
    .getByLabel('Password')
    .fill(existing ? process.env.TEST_ADMIN_PASSWORD : password)
  await submitAccount(page, existing ? 'Sign in' : 'Register', existing ? 'admin' : 'citizen')
}
async function submit(page, visibility, attachment = false) {
  const title = 'Park lights ' + randomUUID().replace(/[^a-f]/g, '')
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
      .getByLabel('Choose files')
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
  if (process.env.CIVIC_E2E_URL) {
    await resolveExistingPetition(browser, admin, page, petition)
  }
  await admin.close()
})

async function resolveExistingPetition(browser, admin, citizen, petition) {
  const department = { label: 'Electricity' }
  const email = randomUUID() + '@example.test'
  const officer = await browser.newPage()
  await officer.route('https://accounts.google.com/**', route => route.abort())
  try {
    await test.step('Route the private report before the officer registers', async () => {
      await admin.getByLabel('Department', { exact: true }).selectOption(department)
      await admin.getByLabel('Remarks visible to the citizen').fill('Inspect the lighting circuit.')
      await admin.getByRole('button', { name: 'Route', exact: true }).click()
      await admin.waitForURL('**/queue')
    })
    await test.step('Pending applicants cannot read private petitions', async () => {
      await officer.goto(base + '/register/authority')
      await officer.getByLabel('Full name').fill('Sample Inspector')
      await officer.getByLabel('Official designation').fill('Engineer')
      await officer.getByLabel('Office or municipality').fill('Central Office')
      await officer.locator('select[name=department]').selectOption(department)
      await officer.getByLabel('Email address').fill(email)
      await officer.getByLabel('Password').fill(password)
      await submitAccount(officer, 'Request officer access', 'citizen')
      await officer.goto(base + '/dashboard')
      await expect(officer.getByRole('heading', { name: 'Your overview' })).toBeVisible()
      await expect(officer.getByText(/officer access|authority applications/i)).toHaveCount(0)
      await officer.goto(base + '/inbox')
      await expect(officer.getByRole('heading', { name: 'Notifications' })).toBeVisible()
      await expect(officer.getByText(/officer access|authority applications/i)).toHaveCount(0)
      await officer.goto(petition.url)
      await expect(officer.getByRole('alert').first()).toBeVisible()
      await expect(officer.getByText(petition.title)).toHaveCount(0)
    })
    await test.step('Approval exposes the existing report in the department queue', async () => {
      await admin.goto(base + '/inbox')
      await expect(admin.getByText('New authority application for Electricity')).toBeVisible()
      await admin.goto(base + '/dashboard')
      await admin.getByRole('link', { name: /Officer access requests/ }).click()
      const application = admin.locator('section:has(> #applications) form').filter({ hasText: email })
      await application.getByRole('checkbox').check()
      await application.getByRole('button', { name: 'Approve access' }).click()
      await expect(application).toHaveCount(0)
      const account = admin.locator('section:has(> #access) form').filter({ hasText: email })
      await expect(account.locator('b')).toHaveText(email + ' · officer')
      await expect(account.getByRole('checkbox', { name: department.label, exact: true })).toBeChecked()
      await officer.goto(base + '/queue')
      const card = officer.locator('article').filter({ hasText: petition.title })
      await card.getByRole('link', { name: 'View petition' }).click()
      await expect(officer).toHaveURL(petition.url)
    })
    await test.step('Officer resolves the report and the citizen rates the repair', async () => {
      const action = name => officer.getByRole('button', { name, exact: true }).click()
      await action('Accept petition')
      await action('In Progress')
      await expect(officer.getByRole('button', { name: 'Resolved', exact: true })).toBeVisible()
      await officer.getByLabel('Remarks visible to the citizen').fill('Lighting restored.')
      await action('Resolved')
      await expect(officer.locator('.timeline').getByText('Lighting restored.')).toBeVisible()
      await citizen.reload()
      await citizen.getByLabel('Resolution feedback').fill('The lights work again.')
      await citizen.getByLabel(/How satisfied/).selectOption('5')
      await citizen.getByRole('button', { name: 'Send response' }).click()
      await expect(citizen.getByText('Resolution rating 5/5')).toBeVisible()
    })
  } finally {
    await officer.close()
  }
}
