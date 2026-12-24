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

test('script-free reading preserves the link to a problem in another field', async ({ page }) => {
  await page.goto('./topics/aps/')
  const link = page.locator('.near a[href*="/#"]').first()
  const dest = new URL(await link.getAttribute('href'), page.url())
  const text = await link.textContent()
  await link.click()
  await expect(page).toHaveURL(dest.href)
  await expect(page.locator('article:target h2')).toHaveText(text)
  await expect(page.locator('article:target h2')).toBeInViewport()
  await page.goBack()
  await expect(link).toBeInViewport()
})

test('a question link from JSON opens at the copyable identifiers without scripts', async ({ page }) => {
  const topic = await (await page.request.get('./topics/triangular-numbers.json')).json()
  const row = topic.questions.find((q) => q.id === 'triangular-numbers/ten')
  const suffix = row.html.split('/noosphere/')[1]
  await page.goto('./' + suffix)
  const article = page.locator('article:target')
  await expect(article.locator('h2')).toBeInViewport()
  await expect(article.locator('code').first()).toHaveText(row.id)
  await expect(article.locator('#finding-ten-rows code').first()).toHaveText('ten-rows')
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBeTruthy()
})

test('follow a worked proof to its source and distinguish the next question', async ({ page }) => {
  await page.goto('./topics/triangular-numbers/')
  const question = page.locator('[id="triangular-numbers/ten"]')
  await expect(question.getByRole('heading', { name: 'A proof you can draw' })).toBeVisible()
  await question.getByRole('link', { name: 'Source 1', exact: true }).click()
  await expect(page.locator('li:target')).toContainText('Equations (1) and (2)')
  await expect(page.locator('li:target')).toBeInViewport()
  await expect(question).toContainText('Sum of the integers from 1 through 10 = 55')
  const more = page.locator('#finding-hundred-row-pairing')
  await expect(more).toContainText('Suggested follow-up')
  await expect(more).toContainText('101 rows')
})

test('a reader without scripts can check the queue from a question with no findings', async ({ page }) => {
  const catalog = await (await page.request.get('./answers.json')).json()
  const row = catalog.questions.find((q) => q.status === 'open')
  if (!row) return
  await page.goto('./' + row.html.split('/noosphere/')[1])
  const article = page.locator('article:target')
  await expect(article).toContainText('Before starting work')
  for (const path of ['issues', 'pulls']) {
    const link = article.locator('a[href*="/noosphere/' + path + '?"]')
    const url = new URL(await link.getAttribute('href'))
    expect(url.searchParams.get('q')).toContain('"' + row.id + '"')
    expect(url.searchParams.get('q')).toContain('is:open')
  }
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBeTruthy()
})
