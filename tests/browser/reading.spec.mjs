import { test, expect } from '@playwright/test'
import { readFile } from 'node:fs/promises'

test('the site advertises matching topic, collection and agent entry points', async ({ page }) => {
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [] }))
  await page.goto('./#topic/aps')
  await expect(page.locator('head link[rel="alternate"][type="application/json"]')).toHaveCount(2)
  const catalog = await (await page.request.get('./topics.json')).json()
  const entry = catalog.topics.find((t) => t.id === 'aps')
  const link = page.getByRole('link', { name: 'Download topic (JSON)' })
  await expect(link).toHaveAttribute('href', './topics/aps.json')
  const [file] = await Promise.all([page.waitForEvent('download'), link.click()])
  expect(file.suggestedFilename()).toBe('aps.json')
  const topic = JSON.parse(await readFile(await file.path(), 'utf8'))
  expect(topic.topic).toEqual(entry)
  expect(topic.revision).toBe(catalog.revision)
  expect(topic.field.id).toBe('medicine')
  expect(entry.html).toMatch(/\/topics\/aps\/$/)
  await expect(page.getByRole('link', { name: 'Read as one page' })).toHaveAttribute(
    'href',
    './topics/aps/'
  )
  expect(topic.questions.some((q) => q.id === 'aps/purpose')).toBeTruthy()
  const guide = await (await page.request.get('./llms.txt')).text()
  expect(guide).toContain('/topics.json')
  expect(guide).toContain('/AGENTS.md')
})
