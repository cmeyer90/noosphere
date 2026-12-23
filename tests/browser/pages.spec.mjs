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

test('a reader can move from an introduction to a question and its sources', async ({ page }) => {
  await page.goto('./topics/')
  await page.getByRole('link', { name: 'Antiphospholipid syndrome', exact: true }).click()
  await expect(page).toHaveURL(/topics\/aps\/$/)
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Antiphospholipid syndrome')
  await expect(page.locator('.lead').first()).toContainText(/\S/)
  await page.locator('nav a[href="#aps/purpose"]').click()
  await expect(page.locator('[id="aps/purpose"] h2')).toBeInViewport()
  await expect(page.locator('a[href*="rheumatology.org/"]').first()).toBeVisible()
  await expect(page.locator('a[href*="data/findings/aps-criteria-purpose.json"]')).toHaveCount(1)
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBeTruthy()
  await page.getByRole('link', { name: 'Question list', exact: true }).first().click()
  await expect(page.locator('#questions')).toBeInViewport()
})
