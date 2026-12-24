import { test, expect } from '@playwright/test'

const task = {
  number: 981,
  user: { login: 'cmeyer90' },
  state: 'open',
  title: 'Read two descriptions from the exhibition',
  comments: 0,
  labels: [{ name: 'atlas-ready' }],
  body: '### Question ID\n\ntimbuktu/astronomy\n\n### Assignment\n\nCheck the caption.',
}

test('a recheck keeps separate passages on the same source page', async ({ page }) => {
  const data = await (await page.request.get('./atlas.json')).json()
  const original = data.findings['timbuktu-seasons'].sources[0]
  const related = { ...original, locator: 'Laws of Commerce in Verse, object description' }
  data.starting = [related, original, original].map((source) => ({ source, task: task.number }))
  const prior = { ...task, body: task.body + '\n\n### Finding ID\n\ntimbuktu-seasons' }
  data.github.tasks = [prior]
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [prior] }))
  await page.goto('./#task/981')
  const rows = page.locator('.source-leads li')
  await expect(rows).toHaveCount(2)
  await expect(rows.first()).toContainText('finding to recheck')
  await expect(rows.first()).toContainText(original.locator)
  await expect(rows.last()).toContainText(related.locator)
  for (const link of await rows.locator('.source-card').all())
    await expect(link).toHaveAttribute('href', original.url)
})

test('unanswered questions offer context without borrowing a contested answer', async ({ page }) => {
  const data = await (await page.request.get('./atlas.json')).json()
  const id = 'aps/comparison'
  const key = 'aps-criteria-purpose'
  data.github.tasks = []
  data.knowledge[id] = { answer: null, lead: null, status: 'open', findings: [] }
  for (const [fid, f] of Object.entries(data.findings)) if (f.question === id) delete data.findings[fid]
  data.paths.aps.introduction = { text: 'An overview of the research.', kind: 'scope' }
  data.paths.aps.questions[id].builds_on = 'aps/purpose'
  data.knowledge['aps/purpose'].lead = key
  let disputed = false
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [] }))
  await page.route('**/atlas.json', (r) => {
    if (disputed) data.knowledge['aps/purpose'] = { status: 'contested', answer: null, lead: null }
    return r.fulfill({ json: data })
  })
  await page.goto('./#question/' + id)
  const leads = page.locator('.reading-leads')
  await expect(leads).toContainText('From an earlier question')
  await expect(leads.locator('.source-card').first()).toHaveAttribute(
    'href',
    data.findings[key].sources[0].url
  )
  await expect(page.locator('.record')).toHaveCount(0)
  await leads.locator('summary').click()
  await expect(leads.locator('.source-card').last()).toBeVisible()
  disputed = true
  await page.reload()
  await expect(page.locator('.lede')).toContainText('This question is open')
  await expect(page.locator('.lede')).toContainText('identify a source')
  await expect(page.locator('[data-jump="reading-leads"]')).toHaveCount(0)
  await expect(leads).toHaveCount(0)
})

test('an open definition puts the credited introduction and source shortcuts first', async ({
  page,
}) => {
  const data = await (await page.request.get('./atlas.json')).json()
  const key = 'aps/definition'
  const intro = { kind: 'guide', text: 'An editorial introduction to the topic.' }
  data.github.tasks = []
  data.paths.aps.introduction = { ...intro, source: data.findings['aps-criteria-purpose'].sources[0] }
  data.knowledge[key] = { status: 'open', lead: null, findings: [], answer: null }
  for (const [id, f] of Object.entries(data.findings)) if (f.question === key) delete data.findings[id]
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [] }))
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.goto('./#question/' + key)
  const rail = page.locator('.reader-aside .contents')
  await expect(rail.locator('button')).toHaveText([
    'Question',
    'Where to look',
    'Help answer',
    'Related questions',
    'Connections',
  ])
  await rail.getByText('Help answer').click()
  await expect(page.locator('#research')).toBeFocused()
  await page.setViewportSize({ width: 320, height: 640 })
  await page.reload()
  const text = page.locator('.lede')
  await expect(text).toContainText('Editorial introduction')
  await expect(text).toContainText(intro.text)
  await expect(text).toContainText('No finding has been published yet')
  await expect(page.locator('.context')).toHaveCount(0)
  await expect(page.locator('.intro-credit')).toBeInViewport()
  await page.locator('.answer-meta [data-jump="reading-leads"]').click()
  await expect(page.locator('#reading-leads')).toBeFocused()
  await expect(page.locator('.reading-leads h2')).toBeInViewport()
  await expect(page.locator('.clinical')).toBeVisible()
})
