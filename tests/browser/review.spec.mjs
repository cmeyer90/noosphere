import { test, expect } from '@playwright/test'

const id = 'aps-criteria-purpose'
const pr = { pr: 901, reviewers: ['another'] }
const automated = {
  pr: 902,
  reviewers: [],
  automation: 'https://github.com/cmeyer90/noosphere/actions/runs/17',
}

async function prepare(page, history) {
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [] }))
  const data = await (await page.request.get('./atlas.json')).json()
  data.github.provenance[id] = { reviews: [], ...history }
  data.knowledge['aps/purpose'] = { status: 'answered', lead: id, answer: data.guides[id].answer }
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
}

test('readers see the absence of approval and jump directly to the method', async ({ page }) => {
  await prepare(page, { guide: { reviews: [automated] } })
  await page.goto('./#finding/' + id)
  const summary = page.locator('.publication')
  await expect(summary).toContainText('No independent approval recorded for this finding')
  await expect(summary).toContainText('or its guide')
  await summary.getByRole('button').press('Enter')
  await expect(page.locator('.record summary')).toBeFocused()
  await expect(page.locator('.record .claim')).toBeVisible()
  await expect(page.locator('.record')).toContainText('No independent approval recorded for this guide')
  await expect(page.locator('.record')).not.toContainText('AI approved')
})

test('the map opens evidence and keeps local guide changes apart from finding approval', async ({
  page,
}) => {
  await prepare(page, { reviews: [pr], guide: { local: true, reviews: [] } })
  await page.goto('./#graph/aps/questions/purpose')
  const map = page.locator('.map-review')
  await expect(map.getByText('Human reviewed')).toHaveAttribute('href', /pull\/901$/)
  await map.getByText('Check sources').click()
  await expect(page.locator('#sources-' + id)).toBeFocused()
  await expect(page.locator('.publication')).toContainText('Local reader guide')
  await expect(page.locator('.publication')).not.toContainText('No independent approval')
  await page.locator('.publication button').click()
  await expect(page.locator('.record')).toContainText('Prior approval does not cover')
})

test('a shallow checkout identifies a snapshot and discloses the missing review history', async ({
  page,
}) => {
  await prepare(page, { review_lookup: 'shallow', sha: 'a'.repeat(40) })
  await page.goto('./#question/aps/purpose')
  await expect(page.locator('.answer-meta').first()).toContainText('Review history unavailable')
  await page.locator('.publication button').click()
  const record = page.locator('.record')
  await expect(record).toContainText('Snapshot commit')
  await expect(record).not.toContainText('Publication commit')
  await expect(record).not.toContainText('initial collection')
  await page.goto('./#coverage')
  await expect(page.locator('.coverage-page')).toContainText('counts may be incomplete')
})

test('a partial lookup keeps confirmed reviewers and explains the missing automation', async ({
  page,
}) => {
  const partial = { review_lookup: 'partial', reviews: [{ ...pr, automation_lookup: 'unavailable' }] }
  await prepare(page, {
    ...partial,
    guide: { ...partial, reviews: [{ ...partial.reviews[0], pr: 903 }] },
  })
  await page.goto('./#finding/' + id)
  await expect(page.locator('.publication')).toContainText('incomplete review information')
  await page.locator('.publication button').click()
  const record = page.locator('.record')
  await expect(record).toContainText('Automated review history incomplete')
  await expect(record.locator('[href$="/pull/901"]')).toBeVisible()
  await expect(record.locator('[href$="/pull/903"]')).toBeVisible()
  await expect(record).not.toContainText('No independent approval')
  await expect(record).not.toContainText('AI approved')
})

test('separate guide approvals keep human and automated review identifiable', async ({ page }) => {
  await prepare(page, {
    reviews: [{ ...automated, approved_by_ai: true }],
    guide: { reviews: [pr, { ...automated, pr: 903, approved_by_ai: true }] },
  })
  await page.goto('./#finding/' + id)
  await expect(page.locator('.publication')).not.toContainText('No independent approval')
  await page.locator('.publication button').click()
  const record = page.locator('.record')
  await expect(record.locator('[href$="/pull/903"]')).toContainText('AI approved')
  await expect(record.locator('[href$="/pull/901"]')).toContainText('human reviewer')
})
