import { test as base, expect } from '@playwright/test'
import { createRequire } from 'node:module'
const require = createRequire(import.meta.url)
const fixture = {
  number: 701,
  user: { login: 'cmeyer90' },
  state: 'open',
  title: 'Compare APS cohort selection',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-02T00:00:00Z',
  comments: 0,
  labels: [{ name: 'atlas-ready' }, { name: 'source check' }],
  body: '### Question ID\r\n\r\naps/populations\r\n\r\n### Assignment\r\n\r\nRead the paper.\r\n\r\n### Done when\r\n\r\nReport the cohort definitions.\r\n\r\n### Time budget\r\n\r\n45 minutes',
}
const test = base.extend({
  page: async ({ page }, use) => {
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    // Keep tests deterministic and offline. Never create test activity in the public queue.
    await page.route('https://api.github.com/**', (route) => route.fulfill({ json: [fixture] }))
    await use(page)
    expect(errors).toEqual([])
  },
})
async function open(page, hash = 'map') {
  await page.goto('./#' + hash)
  await expect(page.locator('#boot')).toBeHidden()
  await page.evaluate(() => document.fonts.ready)
}
test('field, topic, source, close and browser history', async ({ page }) => {
  await open(page)
  await expect(page.locator('.field-label:visible')).toHaveCount(10)
  await page.locator('.field-label[href="#field/mathematics"]').click()
  await expect(page.locator('#detail-title')).toHaveText('Mathematics')
  await expect(page.locator('#zoom-readout')).not.toHaveText('100%')
  await page.locator('.panel-content a[href="#topic/triangular-numbers"]').click()
  await page.locator('.question-row').first().click()
  await expect(page.locator('.calc')).toContainText('55')
  await expect(page.locator('.source-card')).toHaveAttribute('href', /^https:\/\/mathworld/)
  await page.goBack()
  await expect(page.locator('#detail-title')).toHaveText('Triangular numbers')
  await page.keyboard.press('Escape')
  await expect(page.locator('#panel')).toBeHidden()
  await expect(page.locator('#zoom-readout')).toHaveText('100%')
})
test('query by alias, then open a matching task and generate its prompt', async ({ page }) => {
  await open(page)
  await expect(page.locator('[data-task-count]')).toHaveText('1')
  await page.keyboard.press('/')
  await page.locator('#query').fill('APS')
  await page.keyboard.press('Enter')
  await expect(page.locator('#detail-title')).toHaveText('Antiphospholipid syndrome')
  await page.locator('#panel a[href="#question/aps/populations"]').click()
  await page.locator('.task-card').click()
  await expect(page.locator('.task-notes')).toContainText('Report the cohort definitions.')
  await expect(page.locator('.task-notes a.text-link')).toHaveAttribute('href', /issues\/701$/)
  await page.locator('.panel-footer button').click()
  await expect(page.locator('#prompt')).toHaveValue(/AGENTS.md.*45 minutes.*#701.*specialist review/)
  await page.selectOption('#minutes', '60')
  await expect(page.locator('#prompt')).toHaveValue(/60 minutes/)
  await page.click('#human-mode')
  await expect(page.locator('#human-box a').first()).toHaveAttribute('href', /issues\/701$/)
})
test('user topic is quoted and links to the new area form', async ({ page }) => {
  await open(page)
  await page.click('.contribute')
  await page.locator('#subject').fill('History of "maps"')
  await expect(page.locator('#prompt')).toHaveValue(/history of .*maps.*propose it/i)
  await page.click('#human-mode')
  await expect(page.locator('a[href*="template=area.yml"]')).toBeVisible()
})
test('list and queue can be filtered', async ({ page }) => {
  await open(page, 'list')
  await page.locator('#filter-list').fill('Nyaya')
  await expect(page.locator('.directory-topics a:visible')).toHaveCount(1)
  await page.locator('.directory-topics a:visible').click()
  await expect(page.locator('#detail-title')).toContainText('Nyāya')
  await page.click('button[data-do=close-panel]')
  await expect(page.locator('#filter-list')).toHaveValue('Nyaya')
  await page.click('[data-page=tasks]')
  await page.selectOption('#filter-field', 'mathematics')
  await expect(page.locator('#task-total')).toContainText('0 tasks')
  await page.click('[data-do=reset-filters]')
  await page.fill('#filter-tasks', 'Hughes syndrome')
  await expect(page.locator('.queue-item')).toHaveCount(1)
})
test('malformed and already assigned issues are omitted, titles render as text', async ({ page }) => {
  await page.route('https://api.github.com/**', (r) =>
    r.fulfill({
      json: [
        { ...fixture, number: 702, title: 'A <b>title</b> with symbols' },
        { ...fixture, number: 703, body: 'no linked question' },
        { ...fixture, number: 710, user: { login: 'outsider' }, title: 'Untrusted proposal' },
        { ...fixture, number: 704, assignees: [{ login: 'someone' }] },
        { ...fixture, number: 705, pull_request: {} },
      ],
    })
  )
  await open(page, 'tasks')
  await expect(page.locator('.sync.live')).toBeVisible()
  await expect(page.locator('.queue-item')).toHaveCount(1)
  await expect(page.locator('.queue-title b')).toHaveText('A <b>title</b> with symbols')
})
test('offline snapshot survives a GitHub rate limit', async ({ page }) => {
  await page.route('**/atlas.json', async (route) => {
    const response = await route.fetch()
    const json = await response.json()
    json.github.tasks = [fixture]
    json.github.fetched = '2026-01-01T00:00:00Z'
    await route.fulfill({ json })
  })
  await page.route('https://api.github.com/**', (r) => r.fulfill({ status: 429, body: '' }))
  await open(page, 'tasks')
  await expect(page.locator('.sync')).toContainText('snapshot')
  await expect(page.locator('.queue-item')).toHaveCount(1)
  await page.click('.queue-item')
  await expect(page.locator('#detail-title')).toContainText('APS')
})

test('mobile reader expands, restores the map and opens navigation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await open(page, 'question/aps/purpose')
  await expect(page.locator('.claim')).toBeVisible()
  await page.click('[data-do=expand]')
  await expect(page.locator('#panel')).not.toHaveClass(/expanded/)
  await page.click('button[data-do=close-panel]')
  await page.click('.menu')
  await page.click('.mobile-nav a[href="#activity"]')
  await expect(page.locator('.timeline')).toBeVisible()
  await expect(page.locator('.event.issues, .event:has(.issues)')).toHaveCount(1)
})
test('fit, pan and zoom', async ({ page }) => {
  await open(page)
  await page.click('[data-do=zoom-in]')
  await expect(page.locator('#zoom-readout')).toHaveText('140%')
  const point = page.locator('.field-label[href="#field/computing"]')
  const before = await point.boundingBox()
  await page.mouse.move(400, 400)
  await page.mouse.down()
  await page.mouse.move(438, 450, { steps: 5 })
  await page.mouse.up()
  await expect.poll(async () => (await point.boundingBox())?.x).toBeGreaterThan(before.x + 25)
  await page.keyboard.press('0')
  await expect(page.locator('#zoom-readout')).toHaveText('100%')
})
test('direct links, unknown records and search escape', async ({ page }) => {
  await open(page, 'finding/aps-criteria-purpose')
  await expect(page.locator('.claim')).toContainText('ACR/EULAR')
  await page.click('.search-button')
  await page.locator('#query').fill('missing topic about pebbles')
  await expect(page.locator('#results')).toContainText('Propose a new area')
  await page.keyboard.press('Escape')
  await expect(page.locator('#panel')).toBeVisible()
  await page.goto('./#topic/unknown-record')
  await expect(page.locator('#page h1')).toHaveText('Record unavailable')
  await page.locator('#page a[href="#map"]').click()
  await expect(page.locator('#space')).toBeVisible()
})
test('responsive map keeps all fields inside the viewport', async ({ page }) => {
  await open(page)
  for (const [width, height] of [
    [320, 568],
    [390, 844],
    [768, 1024],
    [920, 720],
    [1280, 720],
    [1536, 900],
  ]) {
    await page.setViewportSize({ width, height })
    await page.waitForFunction((w) => parseInt(document.querySelector('#sky').style.width) === w, width)
    const errors = await page.evaluate(() => {
      const rects = [...document.querySelectorAll('.field-label')].map((a) => a.getBoundingClientRect())
      return rects.filter(
        (r, i) =>
          !r.width ||
          r.left < 0 ||
          r.right > innerWidth ||
          r.top < 0 ||
          r.bottom > innerHeight ||
          rects.some(
            (q, j) =>
              i !== j && q.left < r.right && q.right > r.left && q.top < r.bottom && q.bottom > r.top
          )
      ).length
    })
    expect(errors, 'field labels at ' + width + '×' + height).toBe(0)
    expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(width)
  }
})
test('accessibility audit of core views', async ({ page, browserName }) => {
  test.skip(browserName !== 'chromium', 'One engine suffices for the automated audit')
  await page.addInitScript({ path: require.resolve('axe-core/axe.min.js') })
  await page.addInitScript(() => Object.defineProperty(navigator, 'platform', { value: 'Linux x86_64' }))
  await open(page)
  let problems = []
  for (const route of [
    'map',
    'coverage',
    'list',
    'question/aps/purpose',
    'tasks',
    'activity',
    'about',
    'contribute',
    'search',
  ]) {
    if (route === 'contribute') await page.click('.contribute')
    else if (route === 'search') {
      await page.keyboard.press('Escape')
      await page.click('.search-button')
    } else await page.goto('./#' + route)
    await page.waitForTimeout(160)
    const results = await page.evaluate(async () => {
      const result = await window.axe.run(document, {
        runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'],
      })
      return result.violations.map((v) => [
        v.id,
        v.nodes.map((n) => n.target).slice(0, 4),
        v.nodes[0].failureSummary,
      ])
    })
    if (results.length) problems.push({ route, results })
  }
  expect(problems).toEqual([])
})

test('coverage follows questions with evidence and survives a round trip', async ({ page }) => {
  await open(page)
  await page.click('[data-do=layer]')
  await expect(page.locator('#atlas-title')).toHaveText('Evidence coverage')
  await expect(page.locator('.field-label .fraction')).toHaveCount(10)
  const field = page.locator('.field-label[href="#field/mathematics"]')
  const fraction = await field.locator('.fraction').innerText()
  await field.click()
  await expect(page.locator('.coverage-title b')).toHaveText(fraction)
  await page.click('button[data-do=close-panel]')
  await expect(page.locator('[data-do=layer]')).toHaveAttribute('aria-pressed', 'true')
  await page.click('[data-do=layer]')
  await expect(page.locator('.fraction')).toHaveCount(0)
})
test('triaged work in progress opens the PR instead of suggesting duplicate work', async ({ page }) => {
  await page.route('https://api.github.com/**', (r) =>
    r.fulfill({
      json: [
        { ...fixture, labels: [{ name: 'in-progress' }] },
        {
          number: 709,
          user: { login: 'cmeyer90' },
          pull_request: {},
          state: 'open',
          body: 'Closes #701',
          labels: [],
          title: 'Review fixture',
        },
      ],
    })
  )
  await open(page, 'question/aps/populations')
  await expect(page.locator('.panel-footer a')).toHaveAttribute('href', /pull\/709$/)
  await expect(page.locator('.empty-evidence')).toHaveCount(0)
  await expect(page.locator('.panel-content')).toContainText('Awaiting review')
  await page.click('[data-page=tasks]')
  await expect(page.locator('.queue-item')).toHaveCount(0)
})
