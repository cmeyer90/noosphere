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
