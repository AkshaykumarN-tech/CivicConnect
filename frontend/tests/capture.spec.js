import { test, expect } from '@playwright/test'

test.use({launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}})

test('record, review and queue camera and microphone captures before uploading',async({page,browserName})=>{
  test.skip(browserName!=='chromium','Uses Chromium simulated devices')
  const user={id:'demo',role:'citizen',alias:'Demo',departments:[]}
  await page.route('**/api/session/',r=>r.fulfill({json:user}))
  await page.route('**/api/departments/',r=>r.fulfill({json:[]}))
  await page.route('**/api/inbox/**',r=>r.fulfill({json:{user,messages:[]}}))
  await page.addInitScript(()=>{
    const api=navigator.mediaDevices
    if(!api)return
    const get=api.getUserMedia.bind(api)
    window.captureTracks=[]
    api.getUserMedia=async constraints=>{
      const stream=await get(constraints)
      window.captureTracks.push(...stream.getTracks())
      return stream
    }
  })
  await page.goto((process.env.CIVIC_E2E_URL || 'http://127.0.0.1:5173') + '/new')
  const click=name=>page.getByRole('button',{name,exact:true}).click()
  const released=()=>expect.poll(()=>page.evaluate(()=>window.captureTracks.every(t=>t.readyState==='ended'))).toBe(true)
  await click('Camera')
  await click('Take photo')
  await expect(page.getByAltText('Captured photo')).toBeVisible()
  await released()
  await click('Retake')
  await click('Take photo')
  await click('Attach photo')
  await click('Camera')
  await click('Video')
  await click('Start video')
  await expect(page.getByText(/Recording .*00:01/)).toBeVisible()
  await click('Stop recording')
  await click('Attach video')
  await released()
  await click('Record voice')
  await expect(page.getByText(/Recording .*00:01/)).toBeVisible()
  await click('Stop recording')
  await expect(page.getByRole('dialog').locator('audio')).toBeVisible()
  await click('Attach recording')
  await released()
  await click('Camera')
  await expect(page.getByRole('button',{name:'Take photo'})).toBeVisible()
  await click('Cancel')
  await released()
  await expect(page.getByText('Ready to upload (3)')).toBeVisible()
  await expect(page.getByRole('button',{name:'Save & upload'})).toBeEnabled()
})
