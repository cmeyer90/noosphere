import { test, expect } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [] }))
})

test('follow a whole topic in the exported order, independent of answer status', async ({ page }) => {
  const data = await (await page.request.get('./answers.json')).json()
  const ids = Object.keys(data.paths.aps.questions)
  const nav = page.getByRole('navigation', { name: 'Reading order' })
  await page.goto('./#question/' + ids[0])
  const previous = nav.locator('a').first()
  const next = nav.locator('a').last()
  await expect(previous).toHaveText('Introduction')
  for (const [i, key] of ids.entries()) {
    const row = data.questions.find((q) => q.id === key)
    await expect(page.locator('h1')).toHaveText(row.question)
    await expect(nav).toContainText(`Question ${i + 1} of ${ids.length}`)
    if (i) await expect(previous).toHaveAttribute('href', '#question/' + ids[i - 1])
    if (i + 1 < ids.length) {
      await expect(next).toHaveAttribute('href', '#question/' + ids[i + 1])
      await next.press('Enter')
    }
  }
  await expect(next).toHaveText('All questions')
  await previous.click()
  await expect(next).toHaveAttribute('href', '#question/' + ids.at(-1))
  await page.goBack()
  await expect(previous).toBeFocused()
  await next.click()
  await expect(page).toHaveURL(/#topic\/aps$/)
})

test('a branch ending on a phone leads into the next root when one exists', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 660 })
  const data = await (await page.request.get('./atlas.json')).json()
  const path = data.paths.aps
  const root = 'aps/purpose'
  const child = 'aps/populations'
  const second = 'aps/comparison'
  path.questions = {
    [root]: { builds_on: null, branches: [child] },
    [child]: { builds_on: root, branches: [] },
    [second]: { builds_on: null, branches: [] },
  }
  path.roots = [root, second]
  data.topics.aps.questions = data.topics.aps.questions.filter((q) => path.questions[q.id])
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.goto('./#question/' + child)
  const row = page.locator('#related-questions a[href="#question/aps/comparison"]')
  await expect(row).toContainText('Continue with another branch')
  await expect(page.locator('.reader-order')).toContainText('Question 2 of 3')
  await row.click()
  await expect(page.locator('.reader-order')).toContainText('Question 3 of 3')
  await expect(page.locator('.reader-order a').first()).toHaveAttribute('href', '#question/' + child)
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBeTruthy()
})
