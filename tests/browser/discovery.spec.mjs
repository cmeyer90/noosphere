import { test as base, expect } from '@playwright/test'

const test = base.extend({
  page: async ({ page }, use) => {
    const errors = []
    page.on('pageerror', (err) => errors.push(err.message))
    await page.route('https://api.github.com/**', (route) => route.fulfill({ json: [] }))
    await use(page)
    expect(errors).toEqual([])
  },
})

async function open(page, route) {
  await page.goto('./#' + route)
  await expect(page.locator('#page h1')).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
}

test('guide links have room for a tap', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 754 })
  await open(page, 'topic/aps')
  const guide = page.locator('.neighbor .connection-meta a').first()
  await expect(guide).toBeVisible()
  expect((await guide.boundingBox()).height).toBeGreaterThanOrEqual(24)
})

test('task instructions follow the title at the next heading level', async ({ page }) => {
  const issue = {
    number: 728,
    title: 'Check who participated',
    user: { login: 'cmeyer90' },
    labels: [{ name: 'atlas-ready' }],
    state: 'open',
    body: '### Question ID\n\naps/populations\n\n### Assignment\n\nRead the original report.',
  }
  await page.route('https://api.github.com/**', (route) => route.fulfill({ json: [issue] }))
  await open(page, 'task/728')
  await expect(page.locator('.task-detail h1')).toHaveText(issue.title)
  await expect(page.getByRole('heading', { level: 2, name: 'Assignment' })).toBeVisible()
})

test('quick search starts exact topics and definition questions with their introduction', async ({
  page,
}) => {
  await open(page, 'about')
  await page.keyboard.press('Control+k')
  const input = page.locator('#query')
  const first = page.locator('.result').first()
  for (const [text, topic] of [
    ['dataset-documentation', 'dataset-documentation'],
    ['What is APS?', 'aps'],
    ['What does Hughes syndrome mean?', 'aps'],
    ['Define photosynthesis', 'photosynthesis'],
    ['What are exoplanets?', 'exoplanets'],
    ['Meaning of Ren', 'ren'],
  ]) {
    await input.fill(text)
    await expect(first).toHaveAttribute('href', '#topic/' + topic)
    await expect(page.locator('.result[href^="#topic/"]')).toHaveCount(1)
    await expect(page.locator('.result[href^="#question/' + topic + '/"]').first()).toBeVisible()
  }
  await input.fill('APS')
  await expect(page.locator('#results')).not.toContainText('Spectroscopy')
  await input.fill('What does an unknown term mean?')
  await expect(page.locator('#results')).toContainText('Propose a new area')
  await input.fill('aps/populations')
  await input.press('Enter')
  await expect(page).toHaveURL(/#question\/aps\/populations$/)
})
