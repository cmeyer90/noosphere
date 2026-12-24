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

test('definition searches work in all three library tabs and keep the requested subject', async ({
  page,
}) => {
  await open(page, 'library')
  const input = page.locator('#library-query')
  for (const query of ['Define APS', 'What does Hughes syndrome mean?', 'What is APS?']) {
    await input.fill(query)
    const row = page.locator('.topic-row')
    await expect(row).toHaveCount(1)
    await expect(row.locator('h2 a')).toHaveAttribute('href', '#topic/aps')
    await expect(row.locator('.answer-meta')).toContainText(/introduction|definition|scope/i)
  }
  await page.locator('[data-tab=open]').click()
  await expect(page.locator('#topic-match [data-exact]')).toHaveAttribute('href', '#topic/aps')
  const packet = await (await page.request.get('./answers.json')).json()
  const available = new Set(packet.questions.filter((q) => q.status !== 'answered').map((q) => q.id))
  const expected = Object.keys(packet.paths.aps.questions).filter((id) => available.has(id))
  const links = page.locator('#results-list h2 a[href^="#question/"]')
  expect(await links.evaluateAll((list) => list.map((a) => a.hash.slice(10)))).toEqual(expected)
  await page.locator('[data-tab=answers]').click()
  await expect(input).toHaveValue('What is APS?')
  await expect(page.locator('#topic-match a').first()).toHaveAttribute('href', '#topic/aps')
  await input.press('Enter')
  await expect(page).toHaveURL(/#topic\/aps$/)
  await page.goBack()
  await expect(input).toHaveValue('What is APS?')
  await input.fill('aps/purpose')
  await input.press('Enter')
  await expect(page).toHaveURL(/#question\/aps\/purpose$/)
})

test('an introduction query preserves field filtering and does not match extra words', async ({
  page,
}) => {
  await open(page, 'field/medicine')
  const input = page.locator('#library-query')
  await input.fill('What is an exoplanet?')
  await expect(page.locator('.topic-row')).toHaveCount(0)
  await input.fill('What are exoplanets?')
  await expect(page.locator('.topic-row')).toHaveCount(0)
  await expect(page.locator('[data-field=physics] .field-count')).toHaveText('1')
  await page.locator('[data-field=physics]').click()
  await expect(page.locator('.topic-row h2 a')).toHaveAttribute('href', '#topic/exoplanets')
  await input.fill('Define exoplanets and unrelated stars')
  await expect(page.locator('.topic-row')).toHaveCount(0)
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
    ['What is an exoplanet?', 'exoplanets'],
    ['Define a prime number', 'primes'],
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
  await input.fill('What is an AP?')
  await expect(page.locator('.result[href="#topic/aps"]')).toHaveCount(0)
  await input.fill('aps/populations')
  await input.press('Enter')
  await expect(page).toHaveURL(/#question\/aps\/populations$/)
})

test('keyboard focus keeps fields and topics in view without losing the zoom level', async ({
  page,
}) => {
  await open(page, 'graph')
  for (let i = 0; i < 4; i++) await page.getByRole('button', { name: 'Zoom in' }).click()
  const scale = page.locator('#zoom-readout')
  await expect(scale).toHaveText('286%')
  await page.keyboard.press('Tab')
  const fields = page.locator('.field-caption')
  const nodes = page.locator('.network a.node')
  for (const link of [fields.first(), fields.last(), nodes.first(), nodes.last()]) {
    await link.focus()
    await expect(link).toBeFocused()
    await expect(link).toBeInViewport({ ratio: 0.9 })
    await expect(scale).toHaveText('286%')
    const box = await link.boundingBox()
    const controls = await page.locator('.graph-tools').boundingBox()
    expect(box.y + box.height).toBeLessThan(controls.y)
  }
})

test('opening a topic focuses its details and Escape returns to that node', async ({
  page,
  browserName,
}) => {
  await open(page, 'graph')
  const node = page.locator('.node[href="#graph/aps"]')
  const heading = page.locator('.graph-card h2')
  await node.press('Enter')
  await expect(heading).toBeFocused()
  await expect(node).toHaveAttribute('aria-current', 'page')
  // WebKit on macOS uses Option-Tab to include links.
  await page.keyboard.press(
    browserName === 'webkit' && process.platform === 'darwin' ? 'Alt+Tab' : 'Tab'
  )
  await expect(page.locator('.explore-path')).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(node).toBeFocused()
  await expect(node).toBeInViewport()
  await expect(node).not.toHaveAttribute('aria-current', 'page')
  await node.press('Enter')
  await expect(heading).toBeFocused()
  await node.press('Enter')
  await expect(heading).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(node).toBeFocused()
  await page.setViewportSize({ width: 375, height: 754 })
  await expect(page.locator('.graph-index a[href="#graph/aps"]')).toBeFocused()
  await page.setViewportSize({ width: 1366, height: 840 })
  await expect(node).toBeFocused()
  await page.setViewportSize({ width: 375, height: 754 })
  await expect(page.locator('.graph-index')).toBeVisible()
  await page.selectOption('#jump-topic', 'aps')
  await expect(heading).toBeFocused()
  await expect(heading).toBeInViewport()
})

test('the small graph starts with named topics and can switch to the complete network', async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await open(page, 'graph')
  const data = await (await page.request.get('./atlas.json')).json()
  const index = page.getByRole('navigation', { name: 'Topics by field' })
  await expect(index).toBeVisible()
  await expect(index.locator('summary')).toHaveCount(Object.keys(data.fields).length)
  await expect(index.locator('a')).toHaveCount(Object.keys(data.topics).length)
  await index.locator('summary').filter({ hasText: 'Medicine' }).click()
  const item = index.locator('a[href="#graph/aps"]')
  await expect(item).toContainText('Antiphospholipid syndrome')
  await item.press('Enter')
  await expect(page.locator('.graph-card h2')).toBeFocused()
  await expect(page.locator('.network .node.active')).toHaveAttribute('href', '#graph/aps')
  await page.keyboard.press('Escape')
  await expect(item).toBeFocused()
  await page.getByRole('button', { name: 'Show network' }).click()
  await expect(index).toBeHidden()
  await expect(page.locator('.network .node')).toHaveCount(Object.keys(data.topics).length)
  await expect(page.locator('.network')).toBeVisible()
  await page.getByRole('button', { name: 'Browse by field' }).click()
  await expect(item).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test('small screens show nearby labels and scroll from the definition to every connection', async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await open(page, 'graph/dataset-documentation')
  const card = page.locator('.graph-card')
  const nodes = page.locator('.network a.node')
  const links = card.locator('.graph-related')
  const count = await links.count()
  for (const width of [320, 768]) {
    await page.setViewportSize({ width, height: 640 })
    await expect(nodes).toHaveCount(count + 1)
    await expect(nodes.locator('text:visible')).toHaveCount(count + 1)
    expect(await card.evaluate((el) => el.clientHeight === el.scrollHeight)).toBe(true)
    const last = links.last()
    await last.scrollIntoViewIfNeeded()
    await expect(last).toBeInViewport()
    expect(await card.evaluate((el) => el.scrollTop)).toBe(0)
  }
  const target = await links.last().getAttribute('href')
  await links.last().click()
  await expect(page.locator('.network a.node.active')).toHaveAttribute('href', target)
  await expect(card.locator('h2')).toBeInViewport()
  await page.setViewportSize({ width: 320, height: 640 })
  await page.evaluate(() => scrollTo(0, 0))
  await page.selectOption('#jump-topic', 'dataset-documentation')
  await expect(page.locator('.network .node.active')).toHaveAttribute(
    'href',
    '#graph/dataset-documentation'
  )
  await expect(page.locator('.graph-frame')).toBeInViewport({ ratio: 0.97 })
  const top = (await page.locator('.topbar').boundingBox()).height
  expect((await page.locator('.graph-frame').boundingBox()).y).toBeGreaterThanOrEqual(top)
  await expect(card.locator('h2')).toBeInViewport()
  const questions = card.locator('.explore-path')
  await questions.click()
  await expect(page.locator('.question-map')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(questions).toBeFocused()
  await expect(questions).toBeInViewport({ ratio: 0.99 })
})

test('laptop layouts use the available width for labels before and after choosing a topic', async ({
  page,
}) => {
  const data = await (await page.request.get('./atlas.json')).json()
  const count = Object.keys(data.topics).length
  await open(page, 'graph')
  const nodes = page.locator('.network a.node')
  for (const [width, height] of [
    [1024, 768],
    [1280, 720],
    [1366, 768],
  ]) {
    await page.setViewportSize({ width, height })
    await expect(nodes.locator('text:visible')).toHaveCount(count)
    await page.locator('.node[href="#graph/aps"]').click()
    await expect(page.locator('.node.active text')).toBeVisible()
    const first = page.locator('.graph-related').first()
    const target = await first.getAttribute('href')
    await first.click()
    await expect(page.locator('.node.active')).toHaveAttribute('href', target)
    await expect(page.locator('.node.active text')).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(nodes.locator('text:visible')).toHaveCount(count)
  }
})

test('finding text and guide terms have one result, separate from cited publications', async ({
  page,
}) => {
  await open(page, 'about')
  await page.keyboard.press('Control+k')
  const query = page.locator('#query')
  const route = '#finding/aps-criteria-purpose'
  for (const text of [
    'specificity',
    'individual diagnosis',
    'fraction a rule',
    'APS-CRITERIA-PURPOSE',
  ]) {
    await query.fill(text)
    const result = page.locator('.result[href="' + route + '"]')
    await expect(result).toHaveCount(1)
    await expect(result.locator('.result-type')).toHaveText('Finding')
    await expect(page.locator('.result[href^="' + route + '/sources/"]')).toHaveCount(0)
  }
  await query.press('Enter')
  await expect(page).toHaveURL(/#finding\/aps-criteria-purpose$/)
})

test('a source in search opens at its numbered citation, including sources in a reader guide', async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await open(page, 'about')
  await page.keyboard.press('Control+k')
  const query = page.locator('#query')
  await query.fill('GW150914 event record')
  const sources = page.locator('.result[href*="/sources/"]').filter({ hasText: 'GW150914 event record' })
  await expect(sources).toHaveCount(2)
  expect(await sources.nth(0).textContent()).not.toEqual(await sources.nth(1).textContent())
  await query.fill('National Heart')
  const result = page.locator('.result.current')
  await expect(result).toHaveAttribute('href', '#finding/aps-criteria-purpose/sources/2')
  await expect(result.locator('.result-type')).toBeVisible()
  await query.press('Enter')
  const citation = page.locator('#source-aps-criteria-purpose-2')
  await expect(citation).toBeFocused()
  await expect(citation).toBeInViewport()
  await expect(citation).toContainText('National Heart')
})

test('quick search exposes one selection to keyboard and assistive technology', async ({ page }) => {
  await open(page, 'about')
  const search = page.locator('.search-button')
  await search.press('Enter')
  const input = page.getByRole('combobox', { name: 'Search the library' })
  const list = page.getByRole('listbox', { name: 'Search results' })
  const rows = list.getByRole('option')
  const current = list.getByRole('option', { selected: true })
  async function selection(index) {
    await expect(input).toBeFocused()
    await expect(input).toHaveAttribute('aria-expanded', 'true')
    await expect(input).toHaveAttribute('aria-controls', await list.getAttribute('id'))
    await expect(current).toHaveCount(1)
    const id = await rows.nth(index).getAttribute('id')
    await expect(input).toHaveAttribute('aria-activedescendant', id)
    await expect(current).toHaveAttribute('id', id)
    await expect(current).toHaveClass(/current/)
    await expect(current).toBeInViewport()
  }
  await expect(input).toBeFocused()
  await input.fill('APS')
  await selection(0)
  await input.press('ArrowUp')
  await selection(-1)
  await input.press('ArrowDown')
  await selection(0)
  await input.fill('unknown pebbles')
  await expect(input).toHaveAttribute('aria-expanded', 'false')
  await expect(input).not.toHaveAttribute('aria-activedescendant')
  await expect(list).toBeHidden()
  await expect(page.getByRole('link', { name: 'Propose a new area' })).toBeVisible()
  await page.getByRole('button', { name: 'Clear search' }).click()
  await expect(input).toHaveValue('')
  await selection(0)
  await input.press('Escape')
  await expect(search).toBeFocused()
  await search.click()
  await input.fill('APS')
  await rows.nth(1).hover()
  await selection(1)
  await input.press('ArrowUp')
  await selection(0)
  await input.press('ArrowDown')
  await selection(1)
  const route = await current.getAttribute('href')
  await input.press('Enter')
  await expect.poll(() => new URL(page.url()).hash).toBe(route)
})

test('short search windows scroll results while keeping the input and controls visible', async ({
  page,
}) => {
  await open(page, 'about')
  await page.keyboard.press('Control+k')
  const query = page.locator('#query')
  for (const [width, height] of [
    [320, 300],
    [667, 320],
    [1024, 400],
  ]) {
    await page.setViewportSize({ width, height })
    await query.fill('')
    await query.fill('APS')
    await query.press('ArrowUp')
    await expect(query).toBeInViewport({ ratio: 0.99 })
    await expect(page.locator('#clear-query')).toBeInViewport({ ratio: 0.99 })
    const active = page.locator('.result.current')
    await expect(active).toBeInViewport({ ratio: 0.95 })
    expect(await page.locator('.lookup').evaluate((el) => el.scrollTop)).toBe(0)
    const label = active.locator('.result-type')
    expect(
      await label.evaluate((el) => el.clientHeight < parseFloat(getComputedStyle(el).lineHeight) * 1.5)
    ).toBe(true)
  }
})
