import { test, expect } from '@playwright/test'

const key = 'aps-criteria-purpose'
const route = '#finding/' + key + '/sources/'
const first = 'a'.repeat(40)
const second = 'b'.repeat(40)

async function sourceData(page, local = false) {
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [] }))
  const data = await (await page.request.get('./atlas.json')).json()
  data.github.provenance[key] = {
    sha: first,
    reviews: [],
    guide: { sha: second, reviews: [], local },
  }
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  return data
}

test('copied citations distinguish the finding and guide and keep the exact locator', async ({
  page,
}) => {
  const data = await sourceData(page)
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: async (text) => (window.lastCopy = text) },
    })
  })
  await page.goto('./?sample=private#question/aps/purpose')
  const rows = page.locator('.reader-sources li')
  const sources = [...data.findings[key].sources, ...data.guides[key].sources]
  for (const [i, source] of sources.entries()) {
    await rows
      .nth(i)
      .getByRole('button', { name: /Copy citation/ })
      .click()
    const text = await page.evaluate(() => window.lastCopy)
    for (const part of [source.title, source.author, source.locator, source.url])
      expect(text).toContain(part)
    expect(text).toContain(route + (i + 1))
    expect(text).toContain(i ? second + '/data/guides/' : first + '/data/findings/')
    expect(text).not.toContain('sample=')
  }
  await expect(page.getByText('Citation copied')).toBeVisible()
})

test('manual copy is available when clipboard access is denied', async ({ page }) => {
  const data = await sourceData(page, true)
  await page.addInitScript(() => Object.defineProperty(navigator, 'clipboard', { value: undefined }))
  await page.goto('./' + route + '2')
  const row = page.locator('#source-' + key + '-2')
  await expect(row).toBeFocused()
  await expect(row.getByRole('link', { name: /Source link/ })).toHaveCount(0)
  await row.getByRole('button', { name: /Copy citation/ }).click()
  const text = page.getByRole('dialog').getByRole('textbox')
  await expect(text).toBeFocused()
  const value = await text.inputValue()
  expect(value).toContain(data.guides[key].sources[0].locator)
  expect(value).not.toContain(route)
  expect(value).not.toContain(second)
  expect(await text.evaluate((t) => t.selectionEnd - t.selectionStart)).toBe(value.length)
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()
})

test('the same source link refocuses the citation at phone width', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 })
  await sourceData(page)
  await page.goto('./' + route + '2')
  const row = page.locator('#source-' + key + '-2')
  await expect(row).toBeFocused()
  await row.getByRole('link', { name: 'Source link 2' }).click()
  await expect(row).toBeFocused()
  await expect(row).toBeInViewport()
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBeTruthy()
})
