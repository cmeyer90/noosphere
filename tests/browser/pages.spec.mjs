import { test, expect } from '@playwright/test'

test.use({ javaScriptEnabled: false, viewport: { width: 320, height: 700 } })

test('the home page offers a complete topic directory without scripting', async ({ page }) => {
  const requests = new Set()
  page.on('request', (r) => requests.add(new URL(r.url()).origin))
  await page.goto('./')
  await page.getByRole('link', { name: 'Browse topics by field' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Topics by field')
  const catalog = await (await page.request.get('./topics.json')).json()
  await expect(page.getByRole('article')).toHaveCount(catalog.topics.length)
  await page.getByRole('link', { name: 'Medicine', exact: true }).click()
  await expect(page).toHaveURL(/#field-medicine$/)
  await expect(page.locator('#field-medicine')).toBeInViewport()
  await expect(page.getByRole('heading', { name: 'Antiphospholipid syndrome' })).toBeVisible()
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBeTruthy()
  expect([...requests]).toEqual([new URL(page.url()).origin])
})
