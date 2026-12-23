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
async function open(page, hash = 'library') {
  await page.goto('./#' + hash)
  await expect(page.locator('#boot')).toBeHidden()
  await expect(page.locator('h1')).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
}
test('a screened proposal is a live question and task only', async ({ page }) => {
  const question = 'Which outcomes did the trial registry specify before enrollment?'
  const proposal = {
    ...fixture,
    number: 880,
    user: { login: 'github-actions[bot]', id: 41898282, type: 'Bot' },
    labels: ['accepted', 'expansion', 'specialist review'].map((name) => ({ name })),
    body: [
      '<!-- noosphere-proposal-v1 17 ' + 'a'.repeat(64) + ' -->',
      'Screened from #17 by [automated review](https://github.com/cmeyer90/noosphere/actions/runs/10).',
      '### Question ID',
      'trial-outcomes/registry',
      '### Field ID',
      'medicine',
      '### Research question',
      question,
      '### Assignment',
      'Map the question.',
      '### Approved path',
      'data/topics/trial-outcomes.json',
    ].join('\r\n\r\n'),
  }
  const impostor = {
    ...proposal,
    number: 881,
    user: { ...proposal.user, id: 123 },
    body: proposal.body.replace(question, 'Who is the impostor?'),
  }
  const outside = { ...impostor, number: 882, user: { login: 'outsider' } }
  const unmapped = { ...proposal, number: 883, labels: [{ name: 'expansion' }] }
  const mismatched = { ...proposal, number: 884, body: proposal.body.replace('from #17', 'from #22') }
  const rows = [outside, impostor, unmapped, mismatched, proposal]
  await page.route('https://api.github.com/**', (route) => route.fulfill({ json: rows }))
  await open(page, 'field/medicine/open')
  await expect(page.locator('.gap-row').filter({ hasText: question })).toContainText('Proposed question')
  await expect(page.locator('.gap-row').filter({ hasText: question })).toContainText(
    'AI methods review'
  )
  await expect(page.getByText('Who is the impostor?')).toHaveCount(0)
  await page.locator('#library-query').fill('registry')
  await expect(page.getByText(question, { exact: true })).toHaveAttribute('href', '#task/880')
  await page.getByText(question, { exact: true }).click()
  await expect(page.locator('h1')).toHaveText(question)
  await expect(page.locator('.notice')).toContainText('GitHub Actions reviews')
  await expect(page.locator('.notice')).toContainText('separate evidence review')
  await expect(page.getByText('Original proposal #17')).toHaveAttribute(
    'href',
    'https://github.com/cmeyer90/noosphere/issues/17'
  )
  await page.getByText('Get agent prompt').first().click()
  await expect(page.locator('#prompt')).toHaveValue(
    /data\/topics\/trial-outcomes\.json.*unanswered.*contributor account.*GitHub Actions/
  )
  await expect(page.locator('#prompt')).toHaveValue(/Leave builds_on absent.*Closes #880/)
  await expect(page.locator('#prompt')).not.toHaveValue(/source registration|Closes #17/)
  await page.keyboard.press('Escape')
  await open(page, 'tasks')
  await page.locator('#filter-level').selectOption('expansion')
  await expect(page.locator('.queue-item')).toHaveCount(1)
  await expect(page.locator('.queue-item')).toContainText(question)
  const state = await page.evaluate(async () => {
    const { catalog, githubRows } = await import('./catalog.js')
    const data = await (await fetch('./atlas.json')).json()
    const db = catalog(data)
    const tasks = await githubRows('issues?state=open', true)
    db.setTasks(tasks)
    db.setTasks(tasks)
    const count = db.proposals.length
    const mapped =
      Object.hasOwn(db.questions, 'trial-outcomes/registry') ||
      Object.hasOwn(db.topics, 'trial-outcomes')
    db.setTasks(tasks.map((t) => ({ ...t, state: 'closed' })))
    return [count, mapped, db.proposals.length, db.tasks.length]
  })
  expect(state).toEqual([1, false, 0, 0])
  // A link can circulate before the new topic has a page of its own.
  await page.goto('./#question/trial-outcomes/registry')
  await page.reload()
  await expect(page.locator('h1')).toHaveText(question)
  await expect(page.locator('.notice')).toContainText('separate evidence review')
  await expect(page).toHaveURL(/#question\/trial-outcomes\/registry$/)
})
test('a screened estimate is available without raising the default spending limit', async ({ page }) => {
  const task = {
    ...fixture,
    user: { login: 'github-actions[bot]', id: 41898282, type: 'Bot' },
    labels: [{ name: 'accepted' }, { name: 'atlas-ready' }],
    body: [
      '<!-- noosphere-proposal-v1 17 ' + 'a'.repeat(64) + ' -->',
      'Screened from #17 by [automated review](https://github.com/cmeyer90/noosphere/actions/runs/10).',
      '### Question ID',
      'the-web/release',
      '### Field ID',
      'computing',
      '### Research question',
      'Which software did CERN make freely available in 1993?',
      '### Time budget',
      '180 minutes',
    ].join('\n\n'),
  }
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [task] }))
  await open(page, 'tasks')
  await expect(page.locator('.queue-item')).toContainText('180 min')
  await page.click('.queue-item')
  await page.click('.task-detail .actions .primary')
  await expect(page.locator('.prompt-target')).toContainText('Estimated 180 min')
  await expect(page.locator('#minutes')).toHaveValue('30')
  await page.selectOption('#minutes', '180')
  await expect(page.locator('#prompt')).toHaveValue(/180 minutes.*#701/)
})

test('home opens with topics and keeps conclusions one tab away', async ({ page }) => {
  const requests = []
  page.on('request', (req) => requests.push(req.url()))
  await open(page)
  const data = await page.evaluate(async () => await (await fetch('./answers.json')).json())
  await expect(page.locator('[data-tab=topics]')).toHaveAttribute('aria-current', 'page')
  await expect(page.locator('.topic-row')).toHaveCount(Object.keys(data.paths).length)
  await expect(page.locator('.answer-text').first()).toContainText('carved block')
  await expect(page.locator('.topic-row .read-link').first()).toHaveAttribute(
    'href',
    '#graph/woodblock-prints/questions'
  )
  await page.click('[data-tab=answers]')
  const n = data.questions.filter((q) => q.status === 'answered').length
  await expect(page.locator('.answer-row')).toHaveCount(n)
  await expect(page.locator('.answer-text').first()).toContainText('designer')
  expect(requests.some((url) => /graph\.js|d3\.js/.test(url))).toBeFalsy()
  await page.click('[data-field=biology]')
  await expect(page.locator('h1')).toHaveText('Biology')
  await expect(page.locator('.answer-row').first()).toContainText('carbon dioxide')
  await page.click('[data-tab=open]')
  await expect(page.locator('.gap-row').first()).toBeVisible()
  await page.click('[data-tab=topics]')
  await expect(page.locator('.topic-row').first()).toBeVisible()
  await page.click('[data-field=""]')
  await expect(page.locator('.topic-row')).toHaveCount(new Set(data.questions.map((q) => q.topic)).size)
  await expect(page.locator('.topic-row h2 a')).toContainText(['Gravitational waves', 'Rosetta Stone'])
})
test('featured search ranks each answer independently of its topic siblings', async ({ page }) => {
  await open(page, 'library/answers')
  const input = page.locator('#library-query')
  const hits = page.locator('#results-list h2 a')
  await input.fill('finite sums')
  await expect(hits.first()).toHaveAttribute('href', '#question/triangular-numbers/ten')
  await expect(hits).toContainText(['first ten rows', '100 rows'])
  await page.selectOption('#sort-library', 'az')
  await expect(hits.first()).toHaveAttribute('href', '#question/triangular-numbers/hundred')
  await page.selectOption('#sort-library', 'featured')
  await input.press('Enter')
  await expect(page.locator('h1')).toContainText('first ten rows')
})

test('the detailed article has context, measured signals, citations and linked explanations', async ({
  page,
}) => {
  await open(page, 'library/answers')
  await page.keyboard.press('/')
  await page.locator('#library-query').fill('GW150914')
  await expect(page.locator('#results-list h2 a').first()).toHaveAttribute(
    'href',
    '#question/gravitational-waves/detectors'
  )
  await page.locator('#library-query').press('Enter')
  await expect(page.locator('h1')).toContainText('GW150914')
  await expect(page.locator('.lede')).toContainText('09:50:45 UTC')
  await expect(page.locator('.glossary')).toContainText('Interferometer')
  await expect(page.getByRole('heading', { name: 'Why it matters' })).toBeVisible()
  const traces = page.locator('.chart-plot polyline')
  await expect(traces).toHaveCount(2)
  const before = await traces.first().getAttribute('points')
  await page.click('[data-view=aligned]')
  await expect(traces.first()).not.toHaveAttribute('points', before)
  await expect(page.locator('.wave-figure figcaption')).toContainText('6.9 milliseconds')
  await page.locator('.contents [data-jump^=sources]').click()
  await expect(page.locator('.reader-sources li').first()).toBeInViewport()
  await page.locator('.related-item[href="#topic/exoplanets"]').click()
  await expect(page.locator('h1')).toHaveText('Exoplanets')
  await page.goBack()
  await expect(page.locator('h1')).toContainText('GW150914')
  await page.goBack()
  await expect(page.locator('#library-query')).toHaveValue('GW150914')
})
test('finding links, open questions and source anchors are reachable', async ({ page }) => {
  await open(page, 'finding/ten-rows')
  await expect(page.locator('.calc')).toContainText('55')
  await page.click('.record summary')
  await expect(page.locator('.claim')).toContainText('55')
  await expect(page.locator('.source-card')).toHaveAttribute('href', /^https:\/\/mathworld/)
  await expect(page.locator('.recheck a').first()).toHaveAttribute('href', /finding=ten-rows/)
  const questions = await page.evaluate(
    async () => (await (await fetch('./answers.json')).json()).questions
  )
  const hundred = questions.find((q) => q.id === 'triangular-numbers/hundred')
  await page.locator('.next-question[href="#question/triangular-numbers/hundred"]').click()
  await expect(page.locator('h1')).toContainText(hundred.question)
  if (hundred.answer) await expect(page.locator('.lede')).toContainText(hundred.answer)
  const gap = questions.find((q) => q.status === 'open')
  if (gap) {
    await page.goto('./#question/' + gap.id)
    await expect(page.locator('h1')).toContainText(gap.question)
    await expect(page.locator('.lede')).toContainText('This question is open.')
  }
  await page.goto('./#question/gravitational-waves/detectors/sources')
  await expect(page.locator('.reader-sources li').first()).toBeInViewport()
})
test('graph fits every actual topic, focuses its neighbors and returns to the library', async ({
  page,
}) => {
  await open(page, 'graph')
  const n = await page.evaluate(
    async () => Object.keys((await (await fetch('./atlas.json')).json()).topics).length
  )
  await expect(page.locator('.node')).toHaveCount(n)
  await page.click('[data-camera=plus]')
  await expect(page.locator('#zoom-readout')).toHaveText('130%')
  await page.keyboard.press('0')
  await expect(page.locator('#zoom-readout')).toHaveText('100%')
  await page.locator('a.node[href="#graph/gravitational-waves"]').click()
  await expect(page.locator('.graph-card h2')).toHaveText('Gravitational waves')
  await expect(page.locator('.graph-edge.connected')).toHaveCount(
    await page.locator('.graph-related').count()
  )
  await page.locator('.graph-card .text-link').click()
  await expect(page.locator('.lede')).toContainText('first direct detection')
  await page.click('.reader-bar .back')
  await expect(page.locator('.graph-card h2')).toHaveText('Gravitational waves')
  await page.keyboard.press('Escape')
  await expect(page.locator('.graph-card')).toBeHidden()
})
test('query by alias, then open a matching task and generate its prompt', async ({ page }) => {
  await open(page)
  await expect(page.locator('[data-task-count]')).toHaveText('1')
  await page.keyboard.press('Control+k')
  await page.locator('#query').fill('APS')
  await page.keyboard.press('Enter')
  await expect(page.locator('h1')).toHaveText('Antiphospholipid syndrome')
  await page.locator('h2 a[href="#question/aps/populations"]').click()
  await page.locator('.task-card').click()
  await expect(page.locator('.task-notes')).toContainText('Report the cohort definitions.')
  await expect(page.locator('.task-notes .text-link')).toHaveAttribute('href', /issues\/701$/)
  await page.locator('.task-detail .actions .primary').click()
  await expect(page.locator('#prompt')).toHaveValue(/AGENTS.md.*45 minutes.*#701.*AI review.*Avoid clinical advice/)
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
  await expect(page.locator('#human-box a[href*="template=area.yml"]')).toBeVisible()
})

test('filter results survive opening and closing a topic', async ({ page }) => {
  await open(page, 'list')
  await page.fill('#library-query', 'Nyaya')
  await expect(page.locator('.topic-row')).toHaveCount(1)
  await page.locator('.topic-row h2 a').click()
  await expect(page.locator('h1')).toContainText('Nyāya')
  await page.click('.reader-bar .back')
  await expect(page.locator('#library-query')).toHaveValue('Nyaya')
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
  await expect(page.locator('#queue-status')).toContainText('GitHub snapshot')
  await page.goto('./#question/aps/populations')
  await expect(page.locator('#research .sync')).toContainText('GitHub snapshot')
  await expect(page.locator('#research .sync')).not.toContainText('Checked on GitHub')
})

test('mobile reading, glossary, graph and navigation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await open(page, 'question/gravitational-waves/detectors')
  await page.click('.term-jump')
  await expect(page.locator('.glossary')).toBeInViewport()
  await page.click('.menu')
  await page.click('.mobile-nav a[href="#graph"]')
  await page.selectOption('#jump-topic', 'gravitational-waves')
  await expect(page.locator('.graph-card')).toContainText('Hanford')
  await expect(page.locator('.node.active text')).toBeVisible()
  await page.click('.menu')
  await page.click('.mobile-nav a[href="#activity"]')
  await expect(page.locator('.event .issues')).toHaveCount(1)
})
test('direct links, missing records, coverage and keyboard escape', async ({ page }) => {
  await open(page, 'finding/aps-criteria-purpose')
  await expect(page.locator('.lede')).toContainText('ACR/EULAR')
  await expect(page.locator('.clinical')).toContainText('AI checks can miss errors')
  await page.click('.search-button')
  await page.fill('#query', 'unknown pebbles query')
  await expect(page.locator('#results')).toContainText('Propose a new area')
  await page.keyboard.press('Escape')
  await expect(page.locator('.prose')).toBeVisible()
  await page.goto('./#topic/unknown-record')
  await expect(page.locator('h1')).toHaveText('Record unavailable')
  await page.locator('#page a[href="#library"]').click()
  await page.locator('.side-note a').click()
  await expect(page.locator('h1')).toHaveText('Library coverage')
  await page.click('.coverage-table [href="#field/medicine"]')
  await expect(page.locator('h1')).toHaveText('Medicine')
})
test('responsive library keeps controls and article text in view', async ({ page }) => {
  await open(page)
  for (const [width, height] of [
    [320, 568],
    [390, 844],
    [568, 320],
    [768, 1024],
    [920, 720],
    [1280, 720],
    [1536, 900],
  ]) {
    await page.setViewportSize({ width, height })
    await page.waitForFunction((w) => innerWidth === w, width)
    const issues = await page.evaluate(() => {
      const els = [
        ...document.querySelectorAll(
          '.field-nav,.library-heading,.answer-meta,.library-search,.result-tools,.result-tabs,.row-copy,.utilities'
        ),
      ].filter((e) => e.offsetWidth > 0)
      return els
        .filter(
          (e) => e.scrollWidth > e.clientWidth + 2 || e.getBoundingClientRect().right > innerWidth + 1
        )
        .map((e) => e.className)
    })
    expect(issues, 'clipping at ' + width).toEqual([])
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
    'library',
    'library/answers',
    'library/open',
    'graph',
    'graph/gravitational-waves',
    'graph/aps/questions',
    'graph/aps/questions/comparison',
    'question/gravitational-waves/detectors',
    'coverage',
    'list',
    'question/aps/purpose',
    'topic/aps',
    'topic/infinity',
    'tasks',
    'activity',
    'about',
    'mobile/topic/aps',
    'mobile/graph/aps/questions',
    'mobile/graph/aps/questions/populations',
    'contribute',
    'search',
  ]) {
    if (route.startsWith('mobile/')) {
      await page.setViewportSize({ width: 360, height: 740 })
      await page.goto('./#' + route.slice(7))
    } else if (route === 'contribute') {
      await page.setViewportSize({ width: 1366, height: 840 })
      await page.goto('./#about')
      await page.click('.contribute')
    } else if (route === 'search') {
      await page.keyboard.press('Escape')
      await page.click('.search-button')
    } else await page.goto('./#' + route)
    await page.waitForTimeout(160)
    const results = await page.evaluate(async () => {
      const result = await window.axe.run(document, {
        runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'],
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
  await expect(page.locator('.article-footer .primary')).toHaveAttribute('href', /pull\/709$/)
  await expect(page.locator('.prose .task-card')).toHaveCount(1)
  await expect(page.locator('.prose')).toContainText('Linked PR #709')
  await expect(page.locator('#research .sync')).toContainText('Checked on GitHub')
  await expect(page.locator('.prose')).not.toContainText('Awaiting review')
  await page.click('[data-page=tasks]')
  await expect(page.locator('.queue-item')).toHaveCount(0)
})

test('a source PR referencing assigned work does not imply review of an answer', async ({ page }) => {
  const pr = {
    ...fixture,
    number: 713,
    pull_request: {},
    draft: true,
    body: 'Refs #701',
    title: 'Register a reading source',
  }
  const assigned = { ...fixture, assignees: [{ login: 'researcher' }] }
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [assigned, pr] }))
  await open(page, 'topic/aps')
  const row = page.locator('.gap-row a[href="#task/701"]')
  await expect(row).toContainText('Linked PR #713')
  await row.click()
  await expect(page.locator('.task-detail .task-card').first()).toContainText('Linked PR #713')
  await expect(page.locator('.task-detail')).not.toContainText('Awaiting review')
  await expect(page.locator('#queue-status .sync.live')).toBeVisible()
})

test('the review policy and public reading copies are accessible', async ({ page }) => {
  await open(page, 'question/biodiversity/levels')
  await expect(page.locator('.reading-copy')).toHaveAttribute(
    'href',
    'https://www.cbd.int/doc/legal/cbd-en.pdf#page=8'
  )
  await expect(page.locator('.reader-sources .source-card').first()).toHaveAttribute(
    'rel',
    /nofollow ugc/
  )
  await page.goto('./#question/aps/purpose')
  await expect(page.locator('.reading-copy')).toHaveAttribute(
    'href',
    'https://pmc.ncbi.nlm.nih.gov/articles/PMC12382538/'
  )
  await page.goto('./#about')
  await expect(page.getByRole('heading', { name: 'Who checks an answer?' })).toBeVisible()
  await expect(page.getByText('Report a security concern privately')).toHaveAttribute(
    'href',
    /\/security\/advisories\/new$/
  )
})
test('a published review shows machine checks separately from a reviewer', async ({ page }) => {
  await page.route('**/atlas.json', async (route) => {
    const json = await (await route.fetch()).json()
    json.github.provenance['gw150914-detection'] = {
      sha: '1'.repeat(40),
      reviews: [
        {
          pr: 501,
          reviewers: ['reviewer'],
          automation: 'https://github.com/cmeyer90/noosphere/actions/runs/12',
        },
      ],
    }
    await route.fulfill({ json })
  })
  await open(page, 'question/gravitational-waves/detectors')
  await page.locator('.record summary').click()
  await expect(page.locator('.record a[href$="/pull/501"]')).toContainText('Reviewed in PR')
  await expect(page.locator('.record a[href$="/actions/runs/12"]')).toContainText('AI and integrity')
})

test('a bot approval links the exact review without crediting a person', async ({ page }) => {
  await page.route('**/atlas.json', async (route) => {
    const json = await (await route.fetch()).json()
    const approval = {
      pr: 502,
      reviewers: [],
      approved_by_ai: true,
      automation: 'https://github.com/cmeyer90/noosphere/actions/runs/14',
    }
    json.github.provenance['gw150914-detection'] = {
      sha: 'a'.repeat(40),
      reviews: [approval],
      guide: { sha: 'b'.repeat(40), reviews: [{ ...approval, pr: 503 }] },
    }
    await route.fulfill({ json })
  })
  await open(page, 'question/gravitational-waves/detectors')
  await expect(page.getByRole('link', { name: 'AI reviewed', exact: true })).toHaveAttribute(
    'href',
    /actions\/runs\/14$/
  )
  await page.locator('.record summary').click()
  await expect(page.locator('.record a[href$="/pull/502"]')).toContainText('AI approved')
  await expect(page.locator('.record a[href$="/pull/503"]')).toContainText('AI approved')
  await expect(page.locator('.record a[href*="/data/findings/"]')).toHaveAttribute(
    'href',
    /\/blob\/a{40}\/data\/findings\/gw150914-detection\.json$/
  )
  await expect(page.locator('.record a[href*="/data/guides/"]')).toHaveAttribute(
    'href',
    /\/blob\/b{40}\/data\/guides\/gw150914-detection\.json$/
  )
  await expect(page.locator('.record')).toContainText('No human approval recorded')
  await expect(page.locator('.record')).not.toContainText('Reviewed in PR')
  await page.goto('./#coverage')
  await expect(page.locator('.coverage-page')).toContainText('have AI approval')
  await expect(page.locator('.coverage-page')).toContainText('have human approval')
})

test('outside PR links prompt an overlap check without reserving the issue', async ({ page }) => {
  const pr = {
    number: 730,
    state: 'open',
    user: { login: 'outside' },
    pull_request: {},
    title: 'Outside text',
    body: 'Closes #701\r\nRefs #701\nOutside text',
  }
  await page.route('https://api.github.com/**', (r) =>
    r.fulfill({ json: [fixture, pr, { ...pr, number: 731, state: 'closed' }] })
  )
  await open(page, 'tasks')
  await expect(page.locator('.queue-item')).toContainText('1 linked PR')
  await page.click('.queue-item')
  await expect(page.getByText('PR #730')).toHaveAttribute('href', /pull\/730$/)
  await expect(page.locator('#page')).not.toContainText('Outside text')
  await page.click('.task-detail .actions .primary')
  await expect(page.locator('#prompt')).toHaveValue(/overlap in #730.*one PR/)
  await page.selectOption('#access', 'local')
  await expect(page.locator('#prompt')).toHaveValue(
    /Do not claim.*#730.*validated patch.*Avoid clinical advice/
  )
  await expect(page.locator('#prompt')).not.toHaveValue(/Outside text|submit|#731/)
  await page.keyboard.press('Escape')
  await page.goto('./#topic/aps')
  await expect(page.locator('.gap-row a[href="#task/701"]')).toHaveText('Check for overlap')
  await page.goto('./#graph/aps/questions/populations')
  await expect(page.locator('.graph-card > small')).toHaveText('Check for overlap')
  await page.goto('./#question/aps/populations')
  await expect(page.locator('.lede')).toContainText('A pull request mentions')
  await expect(page.locator('#research')).toContainText('1 linked PR')
  await expect(page.locator('#research')).not.toContainText('in progress')
  await page.locator('.lede a').click()
  await expect(page.locator('.methods-note')).toContainText('automated')
  await expect(page.getByText('PR #730')).toHaveAttribute('href', /pull\/730$/)
})

test('open questions put context and a checkable next step before the research request', async ({
  page,
}) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'question/aps/populations')
  await expect(page.locator('.lede')).toContainText('about 45 minutes')
  await expect(page.locator('.lede a')).toHaveAttribute('href', '#task/701')
  await expect(page.locator('.context p')).toContainText('autoimmune')
  await expect(page.locator('.context .next-question')).toHaveAttribute('href', '#question/aps/purpose')
  await page.goto('./#question/aps/comparison')
  await expect(page.locator('.lede')).not.toContainText('identify a source')
  await expect(page.locator('.answer-meta [data-jump="reading-leads"]')).toBeVisible()
  await expect(page.locator('.lede')).not.toContainText(data.topics.aps.summary)
  await expect(page.locator('#research')).toContainText(data.fields.medicine.standard)
  await expect(page.locator('#research a').first()).toHaveAttribute('href', /aps%2Fcomparison/)
})

test('agent briefs use a known topic ID, including when a reader changes focus', async ({ page }) => {
  await open(page, 'topic/ren')
  await page.click('.contribute')
  const prompt = page.locator('#prompt')
  await expect(prompt).toHaveValue(/tools.brief ren --minutes 30/)
  await page.fill('#subject', '仁')
  await expect(prompt).toHaveValue(/tools.brief ren --minutes 30/)
  await page.fill('#subject', 'aPL')
  await page.selectOption('#minutes', '15')
  await expect(prompt).toHaveValue(/tools.brief aps --minutes 15.*Avoid clinical advice/)
  await page.fill('#subject', 'maps in history')
  await expect(prompt).toHaveValue(/tools.brief --minutes 15/)
  await expect(prompt).not.toHaveValue(/Avoid clinical advice/)
})
test('prompt distinguishes a recheck proposal and local work on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 })
  await open(page, 'question/graph-theory/bridges')
  await page.click('.contribute')
  await expect(page.locator('#prompt')).toHaveValue(
    /propose a recheck of konigsberg-round-trip and stop/
  )
  await page.selectOption('#access', 'local')
  await page.selectOption('#minutes', '15')
  await expect(page.locator('#prompt')).toHaveValue(/15 minutes.*graph-theory\/bridges.*draft proposal/)
  expect(await page.locator('#dialog').evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0)
})

// Use a small tree for specific transition tests, even when more questions
// and responses have since been published. Leave all other topics intact.
async function earlyTopic(page) {
  const data = await (await page.request.get('./atlas.json')).json()
  // This fixture represents the original three questions, before any task.
  // A build with --github can already have real issues queued for these IDs.
  data.github.tasks = []
  const topic = data.topics.aps
  const path = data.paths.aps
  const keep = ['aps/purpose', 'aps/populations', 'aps/comparison']
  topic.questions = topic.questions.filter((q) => keep.includes(q.id))
  path.roots = [keep[0]]
  for (const [id, node] of Object.entries(path.questions)) {
    if (!keep.includes(id)) {
      delete path.questions[id]
      delete data.knowledge[id]
    } else node.branches = node.branches.filter((q) => keep.includes(q))
  }
  // Other topics can point to a newer question, such as the definition.
  for (const neighbor of Object.values(data.paths)) {
    for (const node of [neighbor, ...Object.values(neighbor.questions)]) {
      for (const edge of node.related || [])
        if (edge.topic === 'aps' && !keep.includes(edge.question)) edge.question = keep[0]
    }
  }
  const { guide, credit, text } = require('../../tools/introductions.json').aps
  for (const [id, record] of Object.entries(data.findings)) {
    if (record.question.startsWith('aps/') && id !== guide) delete data.findings[id]
  }
  const g = data.guides[guide]
  const refs = [...data.findings[guide].sources, ...(g.sources || [])]
  const source = refs.find((s) => s.author === credit)
  path.introduction = { kind: 'guide', text, source, finding: guide }
  data.knowledge[keep[0]] = { status: 'answered', lead: guide, answer: g.answer, findings: [guide] }
  for (const id of keep.slice(1))
    data.knowledge[id] = { status: 'open', answer: null, lead: null, findings: [] }
  return data
}

test('the live topic and question map both follow the exported reading order', async ({ page }) => {
  const data = await (await page.request.get('./atlas.json')).json()
  const path = data.paths.aps
  await open(page, 'topic/aps')
  await expect(page.locator('.topic-summary')).toHaveText(path.introduction.text)
  const links = page.locator('.question-tree h2 a')
  const ordered = (id) => [id, ...path.questions[id].branches.flatMap(ordered)]
  const expected = path.roots.flatMap(ordered)
  expect(await links.evaluateAll((els) => els.map((el) => el.hash))).toEqual(expected.map((id) => '#question/' + id))
  await page.locator('.topic-meta a[href$="/questions"]').click()
  await expect(page.locator('.graph-card p').first()).toHaveText(path.introduction.text)
  await expect(page.locator('.map-intro')).toBeHidden()
  await page.setViewportSize({ width: 360, height: 740 })
  const intro = page.locator('.map-intro p')
  await expect(intro).toHaveText(path.introduction.text)
  await expect(intro).toBeInViewport()
  await expect(page.locator('.map-intro a')).toHaveAttribute('href', '#topic/aps')
  await expect(page.locator('.graph-card p')).toBeHidden()
  expect((await intro.boundingBox()).y).toBeLessThan(
    (await page.locator('.question-map').boundingBox()).y
  )
  const first = '#graph/aps/questions/' + expected[0].split('/')[1]
  await page.locator(`.question-map a[href="${first}"]`).click()
  await expect(intro).toHaveCount(0)
  await expect(page.locator('.question-map [aria-current]')).toHaveAttribute('href', first)
  await expect(page.locator('.graph-card a[href="#question/' + expected[0] + '"]')).toBeVisible()
})

test('APS starts with an attributed introduction and branches into specific research', async ({
  page,
}) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'topic/aps')
  await expect(page.locator('.topic-summary')).toContainText('autoimmune')
  await expect(page.locator('.origin a').first()).toHaveAttribute('href', /nhlbi\.nih\.gov/)
  const sections = page.locator('.primer')
  await sections.first().locator('summary').click()
  await expect(sections.first().locator('p')).toContainText('Clinical assessment')
  await expect(page.locator('.origin')).toContainText('Editorial introduction')
  await expect(sections.first().locator('a')).toHaveCount(2)
  const source = sections.first().locator('a').last()
  await expect(source).toHaveAttribute('href', '#finding/aps-criteria-purpose/sources/3')
  await source.click()
  await expect(page.locator('#source-aps-criteria-purpose-3')).toBeFocused()
  await page.goBack()
  await expect(source).toBeFocused()
  const branch = page
    .locator('.question-tree > ol > li')
    .filter({ has: page.locator('[href="#question/aps/purpose"]') })
  await expect(branch.locator('ol h2 a')).toContainText(['populations', '2006'])
  await expect(branch.locator('ol a[href="#task/701"]')).toBeVisible()
  await page.click('.neighbor [href="#question/clinical-trials/timing"]')
  await expect(page.locator('h1')).toContainText('clinical trial')
  await page.goBack()
  await expect(page.locator('h1')).toContainText('Antiphospholipid')
})

test('reading order can start with an open question and still lead to an answer', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 })
  await open(page, 'topic/infinity')
  const titles = page.locator('.question-tree h2 a')
  await expect(titles.first()).toHaveAttribute('href', '#question/infinity/fractions')
  await expect(titles.nth(1)).toHaveAttribute('href', '#question/infinity/sizes')
  await expect(page.locator('.origin')).toContainText('Key terms')
  await page.locator('.origin button').click()
  await expect(page.locator('#terms')).toBeFocused()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360)
})

test('map a branch, return to its parent and cross to a related problem', async ({ page }) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'topic/aps')
  await page.locator('.topic-meta a[href$="/questions"]').click()
  const card = page.locator('.graph-card')
  const current = page.locator('.question-map [aria-current]')
  await expect(current).toContainText('Start here')
  await expect(card).toContainText('autoimmune')
  await page.locator('.path-nodes a[href$="/comparison"]').click()
  await expect(current).toBeFocused()
  await expect(card.locator('h2')).toContainText('2006')
  await page.getByRole('link', { name: 'Parent question' }).click()
  await expect(current).toHaveAttribute('href', '#graph/aps/questions/purpose')
  await card.locator('.graph-related[href*="clinical-trials"]').click()
  await expect(current).toContainText('registered')
  await page.keyboard.press('Escape')
  await expect(page.locator('.explore-path')).toBeFocused()
  await expect(page.locator('.node.active')).toHaveAttribute('href', '#graph/clinical-trials')
})

test('search and direct links give beginners a route back to the topic', async ({ page }) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page)
  const input = page.locator('#library-query')
  await input.fill('APS')
  await expect(page.locator('.topic-row').first()).toContainText('abnormal blood clots')
  await page.click('[data-tab=answers]')
  await expect(page.locator('#topic-match')).toContainText('abnormal blood clots')
  await page.click('[data-tab=topics]')
  await expect(input).toHaveValue('APS')
  await input.press('Enter')
  await expect(page.locator('h1')).toHaveText('Antiphospholipid syndrome')
  await page.click('.branch h2 a[href="#question/aps/populations"]')
  await expect(page.locator('.topic-meta [href$="/questions/populations"]')).toBeVisible()
  const parent = page.locator('.context a.next-question')
  await expect(parent).toHaveAttribute('href', '#question/aps/purpose')
  await parent.click()
  await expect(page.locator('#related-questions')).toContainText('Go deeper')
  await expect(page.locator('.context')).toContainText('autoimmune')
  await page.goto('./#library?q=YouTube')
  await expect(page.locator('#topic-match')).toContainText('video recommendation')
  await expect(page.locator('.empty-state')).toHaveCount(0)
  await input.press('Enter')
  await expect(page).toHaveURL(/#topic\/youtube$/)
})

async function largeTopic(page) {
  const data = await earlyTopic(page)
  const path = data.paths.aps.questions
  const list = data.topics.aps.questions
  let parent = 'aps/purpose'
  for (let i = list.length + 1; i <= 64; i++) {
    const id = 'aps/branch-' + i
    const text = 'How was comparison group ' + i + ' defined in this study?'
    list.push({ id, text, builds_on: parent })
    data.knowledge[id] = { status: 'open', answer: null, findings: [], lead: null }
    path[parent].branches.push(id)
    path[id] = { builds_on: parent, branches: [], depth: path[parent].depth + 1 }
    if (i >= 32) parent = id
  }
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
}
test('a large question map keeps a branch in view and allows direct jumps', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 })
  await largeTopic(page)
  await open(page, 'graph/aps/questions')
  const map = page.locator('.question-map')
  const active = map.locator('[aria-current]')
  const checkWidth = async () =>
    expect(await map.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1)
  await expect(active).toContainText('Start here')
  await expect(map.locator('#jump-question option')).toHaveCount(65)
  await checkWidth()
  await map.locator('[href$="/purpose"]').press('Enter')
  await expect(active).toContainText('2023')
  await expect(map.locator('li')).toHaveCount(31)
  await checkWidth()
  await map.locator('select').selectOption('#graph/aps/questions/branch-64')
  await expect(active).toContainText('group 64')
  await expect(active).toBeFocused()
  await expect(active).toBeInViewport()
  await page.locator('.graph-card .read-first summary').click()
  const before = page.locator('.graph-card .read-first a')
  await expect(before).toHaveCount(33)
  await expect(before.first()).toHaveAttribute('href', '#graph/aps/questions/purpose')
  await expect(before.last()).toHaveAttribute('href', '#graph/aps/questions/branch-63')
  await map.locator('select').selectOption('#graph/aps/questions/branch-64')
  await expect(map.locator('select')).toHaveValue('')
  await expect(map.locator('li')).toHaveCount(0)
  await checkWidth()
  await map.locator('[href$="/branch-63"]').press('Enter')
  await expect(active).toContainText('group 63')
  await expect(map.locator('li')).toContainText('group 64')
  await page.goBack()
  await expect(active).toContainText('group 64')
  await page.setViewportSize({ width: 1320, height: 850 })
  await checkWidth()
  await map.getByRole('link', { name: 'Start here' }).click()
  await expect(active).toContainText('Start here')
})

test('long reading paths open progressively and keep the branch on return', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 })
  await largeTopic(page)
  await open(page, 'topic/aps')
  const tree = page.locator('.question-tree')
  await expect(tree.locator('.branch')).toHaveCount(64)
  await expect(tree.locator('.branch:visible')).toHaveCount(4)
  await tree.locator('summary').first().press('Enter')
  const end = tree.locator('.read-link[href$="/branch-64"]')
  await expect(end).toBeHidden()
  await tree.locator('summary').last().press('Enter')
  await expect(end).toBeVisible()
  await end.click()
  await expect(page.locator('h1')).toContainText('group 64')
  await page.goBack()
  await expect(end).toBeFocused()
  await expect(end).toBeInViewport()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
  await tree.locator('h2 [href$="/branch-30"]').click()
  const more = page.locator('#related-questions')
  await expect(more.locator('.next-question:visible')).toHaveCount(4)
  await more.locator('summary').click()
  await expect(more.locator('.next-question:visible')).toHaveCount(31)
})

test('topic search includes unanswered questions and keeps its mode on reload', async ({ page }) => {
  await open(page, 'field/medicine')
  await expect(page.locator('[data-tab=topics]')).toHaveAttribute('aria-current', 'page')
  await page.fill('#library-query', 'validate 2023 classification')
  await expect(page.locator('.topic-row h2').first()).toContainText('Antiphospholipid')
  await page.reload()
  await expect(page.locator('[data-tab=topics]')).toHaveAttribute('aria-current', 'page')
  await expect(page.locator('#library-query')).toHaveValue('validate 2023 classification')
  await page.locator('.topic-row .read-link').first().click()
  await expect(page.locator('.question-map [aria-current]')).toContainText('Start here')
})

test('a question carries its own related problems between map and article', async ({ page }) => {
  await open(page, 'graph/timbuktu/questions/astronomy')
  const card = page.locator('.graph-card')
  await expect(card.locator('[href="#graph/orbits/questions/areas"]')).toBeVisible()
  await expect(card.locator('[href*="testimony"]')).toHaveCount(0)
  await page.locator('.question-map [href$="/commerce"]').click()
  await expect(card.locator('[href*="orbits"]')).toHaveCount(0)
  await expect(card.locator('[href*="testimony"]')).toHaveCount(1)
  await card.locator('[href="#question/timbuktu/commerce"]').click()
  const links = page.locator('#connections')
  await expect(links.locator('[href*="orbits"]')).toHaveCount(0)
  await links.locator('[href="#question/testimony/reductionism"]').click()
  await expect(page).toHaveURL(/#question\/testimony\/reductionism$/)
})

test('a study population suggestion follows its guide to the narrower question', async ({ page }) => {
  const data = await earlyTopic(page)
  const finding = 'trial-registration-timing'
  const { topic, reason } = data.guides[finding].connections.find((edge) => edge.topic === 'aps')
  data.paths['clinical-trials'].questions['clinical-trials/timing'].related = [
    { topic, reason, finding, question: 'aps/populations', suggestion: 'editorial' },
  ]
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'graph/clinical-trials/questions/timing')
  const link = page.locator('.graph-card [href="#graph/aps/questions/populations"]')
  await expect(link).toContainText(reason)
  await link.click()
  await expect(page.locator('.graph-card [href="#question/aps/populations"]')).toBeVisible()
})

function screenedBranch() {
  return {
    ...fixture,
    user: { login: 'github-actions[bot]', id: 41898282, type: 'Bot' },
    labels: ['accepted', 'expansion', 'specialist review'].map((name) => ({ name })),
    body: [
      '<!-- noosphere-proposal-v1 17 ' + 'a'.repeat(64) + ' -->',
      'Screened from #17 by [automated review](https://github.com/cmeyer90/noosphere/actions/runs/10).',
      '### Question ID',
      'aps/fixture',
      '### Field ID',
      'medicine',
      '### Research question',
      'How were the comparison groups selected?',
      '### Builds on',
      'aps/populations',
      '### Approved path',
      'data/topics/aps.json',
    ].join('\n\n'),
  }
}
test('exact question IDs in search lead to a question, a task or the introduction', async ({ page }) => {
  const data = await earlyTopic(page)
  const id = 'aps/definitions'
  data.topics.aps.questions.push({ id, text: 'Which definitions were used for this study?' })
  data.paths.aps.roots.push(id)
  data.paths.aps.questions[id] = { depth: 0, branches: [] }
  data.knowledge[id] = { status: 'open', answer: null, lead: null, findings: [] }
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [screenedBranch()] }))
  await page.setViewportSize({ width: 320, height: 720 })
  await open(page)
  const input = page.locator('#library-query')
  const exact = page.locator('#topic-match [data-exact]')
  await input.fill('ACR/EULAR')
  await expect(page.locator('[href="#topic/aps"]').first()).toBeVisible()
  await input.fill('APS/definition')
  await expect(page.locator('#topic-match')).toContainText('No question mapped to aps/definition')
  await expect(page.locator('[data-tab=open] span')).toHaveText('0')
  await input.press('Enter')
  await expect(page).toHaveURL(/#topic\/aps$/)
  await page.keyboard.press('Control+k')
  const query = page.locator('#query')
  await query.fill('aps/definition')
  const result = page.locator('.result')
  await expect(result).toHaveAttribute('href', '#topic/aps')
  await expect(result).toContainText('No question mapped')
  await query.fill('aps/populations')
  await expect(result).toHaveAttribute('href', '#question/aps/populations')
  await query.press('Enter')
  await expect(page).toHaveURL(/#question\/aps\/populations$/)
  await page.goto('./#library?q=aps%2Fdefinition')
  await expect(exact).toHaveAttribute('href', '#topic/aps')
  await expect(page.locator('#topic-match')).toContainText('abnormal blood clots')
  await input.fill('aps/' + 'x'.repeat(72))
  expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(320)
  await input.fill('aps/populations')
  await expect(exact).toHaveAttribute('href', '#question/aps/populations')
  await page.click('[data-tab=topics]')
  await input.fill('aps/fixture')
  await expect(exact).toHaveAttribute('href', '#task/701')
  await input.press('Enter')
  await expect(page).toHaveURL(/#task\/701$/)
})
test('unmapped question links keep the introduction and any current proposal', async ({ page }) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [screenedBranch()] }))
  await page.setViewportSize({ width: 320, height: 700 })
  await open(page, 'question/aps/definition')
  const note = page.locator('.topic .match-intro')
  await expect(note).toContainText('aps/definition')
  await expect(page.locator('.topic-summary')).toContainText('abnormal blood clots')
  await expect(page.locator('.question-tree .branch')).toHaveCount(3)
  await expect(page).toHaveURL(/#question\/aps\/definition$/)
  await note.locator('a').click()
  await expect(page).toHaveURL(/#topic\/aps$/)
  await expect(note).toHaveCount(0)
  await page.goto('./#graph/aps/questions/fixture')
  await expect(note.locator('a')).toHaveAttribute('href', '#task/701')
  await expect(page.locator('.question-tree .branch')).toHaveCount(3)
  expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(320)
  await note.locator('a').click()
  await expect(page).toHaveURL(/#task\/701$/)
  await page.goBack()
  await expect(note).toContainText('aps/fixture')
  await page.goto('./#question/aps/fixture')
  await expect(note.locator('a')).toHaveAttribute('href', '#task/701')
  await page.goto('./#question/unknown-fixture/definition')
  await expect(page.locator('h1')).toHaveText('Record unavailable')
  await page.goto('./#question/aps/purpose')
  await expect(note).toHaveCount(0)
  await expect(page.locator('.lede')).toContainText('ACR/EULAR')
  await page.goto('./#graph/APS/questions/PURPOSE')
  await expect(page.locator('.question-map [aria-current]')).toHaveAttribute(
    'href',
    '#graph/aps/questions/purpose'
  )
})
test('new branches carry only a screened parent into the prompt', async ({ page }) => {
  const task = screenedBranch()
  const other = { ...task, number: 702, body: task.body.replace('aps/populations', 'the-web/proposal') }
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [other, task] }))
  await open(page, 'tasks')
  await expect(page.locator('.queue-item')).toHaveCount(1)
  await page.click('.queue-item')
  await page.click('.task-detail .actions .primary')
  await expect(page.locator('#prompt')).toHaveValue(/builds_on to aps\/populations.*unanswered/)
  await expect(page.locator('#prompt')).toHaveValue(
    /specialist review.*validate --base FETCH_HEAD --github --issue 701.*Closes #701/
  )
  await page.selectOption('#access', 'local')
  await expect(page.locator('#prompt')).toHaveValue(/Do not claim.*aps\.json.*Return the topic patch/)
  await expect(page.locator('#prompt')).not.toHaveValue(/source registration|Closes|Submit the map/)
  await page.keyboard.press('Escape')
  await page.click('.next-question')
  const link = await page.getByText('Propose a follow-up question').getAttribute('href')
  expect(new URL(link).searchParams.get('parent')).toBe('aps/populations')
})

test('a definition and every earlier step stay in order across map, task and question', async ({ page }) => {
  const data = await earlyTopic(page)
  const id = 'aps/definition'
  const path = data.paths.aps
  const topic = data.topics.aps
  topic.questions.push({ id, text: 'What does APS mean?' })
  data.knowledge[id] = { status: 'open', lead: null, answer: null, findings: [] }
  path.roots.unshift(id)
  path.questions[id] = { builds_on: null, branches: [], depth: 1 }
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [screenedBranch()] }))
  await page.setViewportSize({ width: 320, height: 690 })
  await open(page, 'task/701')
  const before = page.locator('.read-first')
  await before.locator('summary').press('Enter')
  await expect(before.locator('a')).toContainText(['What does APS mean?', 'ACR/EULAR', 'populations'])
  await expect(before.locator('small')).toHaveText(['Open question', 'Answered', 'Open question'])
  await before.locator('a').last().click()
  await before.locator('summary').click()
  await expect(before.locator('a')).toHaveCount(2)
  await expect(before.locator('a').first()).toHaveAttribute('href', '#question/aps/definition')
  await page.locator('.topic-meta [href$="/questions/populations"]').click()
  await before.locator('summary').click()
  await expect(before.locator('a')).toHaveCount(2)
  await before.locator('a').last().click()
  await expect(before.locator('a')).toHaveAttribute('href', '#graph/aps/questions/definition')
  await before.locator('a').click()
  await expect(page.locator('.question-map [aria-current]')).toContainText('What does APS mean?')
  await expect(before).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320)
})

test('a saved task leaves the map when the queue closes it without an answer', async ({ page }) => {
  const data = await earlyTopic(page)
  data.github.tasks = [fixture]
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  let release
  const ready = new Promise((resolve) => (release = resolve))
  await page.route('https://api.github.com/**', async (r) => {
    await ready
    await r.fulfill({ json: [] })
  })
  await open(page, 'graph/aps/questions/populations')
  const selected = page.locator('.question-map [aria-current]')
  await expect(selected).toContainText('Open task')
  await expect(page.locator('.graph-card > small')).toHaveText('Open task')
  release()
  await expect(selected).toContainText('Open question')
  await expect(page.locator('.graph-card > small')).toHaveText('Open question')
  await expect(selected).toBeFocused()
  await page.locator('.graph-card a[href="#question/aps/populations"]').click()
  await expect(page.locator('.task-card')).toHaveCount(0)
})

test('a screened follow-up is visible beside its parent until the task closes', async ({ page }) => {
  const task = screenedBranch()
  task.assignees = [{ login: 'someone' }]
  const held = {
    ...task,
    number: 703,
    labels: [...task.labels, { name: 'hold' }],
    body: task.body.replace('aps/fixture', 'aps/delayed').replace('How were', 'Where were'),
  }
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  let release
  const ready = new Promise((resolve) => (release = resolve))
  await page.route('https://api.github.com/**', async (r) => {
    await ready
    const assigned = { ...fixture, number: 705, labels: [{ name: 'in-progress' }] }
    await r.fulfill({ json: [held, task, assigned] })
  })
  await page.setViewportSize({ width: 360, height: 740 })
  await open(page, 'graph/aps/questions/populations')
  const selected = page.locator('.question-map [aria-current]')
  await expect(selected).toBeFocused()
  await expect(selected).toContainText('Open question')
  await expect(page.locator('.proposals')).toHaveCount(0)
  release()
  const offer = page.locator('.proposals a')
  await expect(offer).toHaveCount(1)
  await expect(offer).toContainText('In progress')
  await expect(selected).toContainText('In progress')
  await expect(page.locator('.graph-card > small')).toHaveText('In progress')
  await expect(selected).toBeFocused()
  await expect(page.locator('.question-map')).not.toContainText('comparison groups')
  await page.locator('.question-map [href$="/comparison"]').click()
  await expect(page.locator('.proposals')).toHaveCount(0)
  await page.locator('.question-map [href$="/populations"]').click()
  await page.locator('.graph-card a[href="#question/aps/populations"]').click()
  await expect(offer).toContainText('comparison groups')
  await expect(offer).toHaveAttribute('href', '#task/701')
  await page.goto('./#topic/aps')
  await expect(page.locator('.question-tree h2 a')).toHaveCount(3)
  await expect(offer).toContainText('Builds on Which study populations')
  await offer.click()
  await expect(page.locator('h1')).toContainText('comparison groups')
  await page.goto('./#graph/aps/questions')
  await expect(offer).toBeVisible()
  task.state = 'closed'
  data.github.tasks = [{ ...task, state: 'open', proposal: 17 }]
  await page.reload()
  await expect(page.locator('.question-map')).toBeVisible()
  await expect(page.locator('.proposals')).toHaveCount(0)
})

test('a challenged guide keeps its own links and sources outside the current map', async ({ page }) => {
  const data = await earlyTopic(page)
  const id = 'aps-criteria-purpose'
  const qid = 'aps/purpose'
  const path = data.paths.aps
  const reason = 'The older guide suggested a comparison across translations.'
  data.guides[id].connections = [{ topic: 'rosetta-stone', reason }]
  data.findings.response = {
    ...data.findings[id],
    id: 'response',
    kind: 'disagreement',
    responds_to: id,
  }
  data.knowledge[qid] = { lead: null, status: 'contested', answer: null, findings: [id, 'response'] }
  path.introduction = { kind: 'scope', text: data.topics.aps.summary }
  delete path.questions[qid].related
  path.related = path.related.filter((edge) => edge.finding !== id)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'graph/aps/questions/purpose')
  await expect(page.locator('.question-map [aria-current]')).toContainText('Conflicting findings')
  await expect(page.locator('.graph-card')).not.toContainText(reason)
  await page.getByRole('link', { name: 'Compare findings' }).click()
  await expect(page.locator('#other-results .response')).toHaveCount(2)
  await expect(page.locator('#connections')).not.toContainText(reason)
  await page.goto('./#question/aps/purpose/sources')
  await expect(page.locator('#other-results')).toBeFocused()
  await page.goto('./#finding/aps-criteria-purpose/sources')
  await expect(page.locator('#sources-aps-criteria-purpose')).toBeFocused()
  await expect(page.locator('#connections')).toContainText('Connections in this guide')
  await expect(page.locator('#connections a[href="#topic/rosetta-stone"]')).toContainText(reason)
  await page.goto('./#question/aps/populations')
  await expect(page.locator('#related-questions')).toContainText('Conflicting findings')
})

test('a dedicated definition has one answer and a direct evidence path', async ({ page }) => {
  const data = await earlyTopic(page)
  const topic = data.topics.aps
  const path = data.paths.aps
  const id = 'aps/definition'
  const finding = 'example-definition'
  const text = 'A definition from a separate finding.'
  topic.questions.push({ id, text: 'What is antiphospholipid syndrome?' })
  path.roots.unshift(id)
  path.questions[id] = { builds_on: null, branches: [], depth: 1 }
  path.introduction = { kind: 'answer', text, finding }
  data.findings[finding] = {
    ...data.findings['aps-criteria-purpose'],
    id: finding,
    question: id,
    claim: text,
  }
  data.knowledge[id] = { status: 'answered', answer: text, lead: finding, findings: [finding] }
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'topic/aps')
  await expect(page.getByText(text, { exact: true })).toHaveCount(1)
  await expect(page.locator('.origin')).toContainText('Definition from the current finding')
  await page.locator('.topic [data-do=contribute]').click()
  await expect(page.locator('#definition-focus')).toBeHidden()
  await page.click('#human-mode')
  await expect(page.locator('#human-box [href="#question/aps/definition"]')).toBeVisible()
  await expect(page.getByText('Propose a definition question')).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(page.locator('.question-tree h2 a').first()).toHaveAttribute(
    'href',
    '#question/aps/definition'
  )
  await page.getByRole('link', { name: 'Check the evidence' }).click()
  await expect(page.locator('#sources-example-definition')).toBeFocused()
  await page.goto('./#finding/example-definition/sources/99')
  await expect(page.locator('#sources-example-definition')).toBeFocused()
  await page.goto('./#topic/warp-drive')
  await expect(page.locator('.origin')).toContainText('Research scope')
  await page.goto('./#topic/rett-syndrome')
  await expect(page.locator('.origin')).toContainText('Reading lead')
  await page.goto('./#topic/the-web')
  await page.locator('.primer summary').first().click()
  await expect(page.locator('.primer a').first()).toHaveAttribute('href', '#finding/web-cern')
})

test('agents can propose a missing definition separately from its answer', async ({ page }) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await page.setViewportSize({ width: 320, height: 740 })
  await open(page, 'topic/aps')
  await page.locator('.topic [data-do=contribute]').click()
  const option = page.locator('#definition-focus')
  const prompt = page.locator('#prompt')
  await page.selectOption('#access', 'local')
  await option.click()
  await expect(page.locator('#subject')).toHaveValue('aps/definition')
  await expect(prompt).toHaveValue(/tools.brief aps\/definition.*tools.brief aps\./)
  await expect(prompt).toHaveValue(/Builds on blank.*two public sources.*specialist review/)
  await expect(prompt).toHaveValue(/Do not claim, post, push or open a PR/)
  await expect(prompt).not.toHaveValue(/submit|Claim one task/)
  await option.click()
  await expect(prompt).toHaveValue(/earliest unanswered/)
  await expect(page.locator('#access')).toHaveValue('local')
  await page.fill('#subject', 'graph-theory/open-walk')
  await expect(option).toBeHidden()
  await expect(prompt).toHaveValue(/tools.brief graph-theory\/open-walk.*graph-theory\/bridges/)
  await page.fill('#subject', 'aps/new-study')
  await expect(prompt).toHaveValue(/name the parent question.*local area proposal/)
  await page.keyboard.press('Escape')
  await page.goto('./#question/aps/definition')
  await page.locator('.topic [data-do=contribute]').click()
  await expect(prompt).toHaveValue(/explicit posting permission.*one area proposal.*Stop before/)
  await expect(page.locator('#permission')).toContainText('separate reviews')
})
test('definition proposals and agent prompts follow the selected branch', async ({ page }) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  const example = screenedBranch()
  const invalid = example.body
    .replace('aps/fixture', 'aps/definition')
    .replace('How were the comparison groups selected?', 'What is antiphospholipid syndrome?')
  const body = invalid.replace('### Builds on\n\naps/populations\n\n', '')
  const showOption = async () => {
    await open(page, 'topic/aps')
    await page.locator('.topic [data-do=contribute]').click()
    await expect(page.locator('#prompt')).toHaveValue(/earliest unanswered/)
    await page.click('#human-mode')
  }
  await page.route('https://api.github.com/**', (r) =>
    r.fulfill({ json: [{ ...example, body: invalid }] })
  )
  await showOption()
  const offer = page.locator('#human-box').getByText('Propose a definition question')
  const fields = new URL(await offer.getAttribute('href')).searchParams
  expect(fields.get('question')).toBe('aps/definition')
  expect(fields.get('field')).toBe('medicine')
  expect(fields.has('parent')).toBe(false)
  await page.keyboard.press('Escape')
  await page.route('https://api.github.com/**', (r) => r.fulfill({ json: [{ ...example, body }] }))
  await page.reload()
  await expect(page.locator('#page h1')).toBeVisible()
  await expect(page.locator('[data-task-count]').first()).toContainText('1')
  await showOption()
  await expect(offer).toHaveCount(0)
  await expect(page.locator('#definition-focus')).toHaveAttribute('hidden', '')
  await page.click('#agent-mode')
  await page.fill('#subject', 'aps/definition')
  await expect(page.locator('#prompt')).toHaveValue(/--issue 701.*proposal already exists.*Do not claim/)
  await page.click('#human-mode')
  await page.getByText('View the definition proposal').click()
  await expect(page).toHaveURL(/#task\/701$/)
  await page.goto('./#graph/aps/questions/comparison')
  await page.click('.contribute')
  await expect(page.locator('#prompt')).toHaveValue(/tools.brief aps\/comparison.*aps\/purpose/)
})

test('an open handoff stays with its selected task when the queue changes', async ({ page }) => {
  const data = await earlyTopic(page)
  data.github.tasks = [fixture]
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  const assigned = { ...fixture, assignees: [{ login: 'someone' }] }
  const replacement = { ...fixture, number: 777 }
  const redirected = { ...fixture, body: fixture.body.replace('aps/populations', 'aps/comparison') }
  const amended = { ...fixture, body: fixture.body.replace('Read the paper.', 'Compare two papers.') }
  const pull = { ...fixture, number: 791, pull_request: {}, body: 'Refs #701' }
  for (const rows of [[assigned], [], [replacement], [redirected], [amended], [fixture, pull]]) {
    let release
    const ready = new Promise((resolve) => (release = resolve))
    await page.route('https://api.github.com/**', async (r) => {
      await ready
      await r.fulfill({ json: rows })
    })
    await open(page, 'task/701')
    await page.locator('.task-detail .actions .primary').click()
    const prompt = page.locator('#prompt')
    await page.selectOption('#minutes', '15')
    await expect(prompt).toHaveValue(/15 minutes.*issue #701.*Claim one task/)
    if (rows.includes(pull)) await page.selectOption('#access', 'local')
    release()
    if (rows.includes(pull)) {
      await expect(prompt).toHaveValue(/15 minutes.*issue #701.*Work locally.*overlap in #791/)
      await expect(page.locator('#access')).toHaveValue('local')
    } else {
      await expect(prompt).toHaveValue(/15 minutes.*--issue 701.*Do not claim, post, push or open a PR/)
      await expect(prompt).not.toHaveValue(/#777|Claim one task|submit one PR/)
      await expect(page.locator('#access')).toBeHidden()
      await expect(page.locator('#permission')).toContainText('progress only')
      await page.click('#human-mode')
      await expect(page.locator('#human-box a').first()).toContainText('Check issue #701')
      if (rows.includes(amended)) {
        await page.keyboard.press('Escape')
        await expect(page.locator('.task-detail')).toContainText('Compare two papers.')
        await page.locator('.task-detail .actions .primary').click()
        await expect(prompt).toHaveValue(/issue #701.*Claim one task/)
      }
      if (rows.includes(assigned)) {
        await page.keyboard.press('Escape')
        await expect(page.locator('.task-detail')).toContainText('already in progress')
        await page.click('.contribute')
        await expect(prompt).toHaveValue(/--issue 701.*Do not claim/)
        await page.keyboard.press('Escape')
        await page.goto('./#topic/aps')
        await page.locator('.topic [data-do=contribute]').click()
        await page.fill('#subject', 'aps/populations')
        await expect(prompt).toHaveValue(/--issue 701.*Do not claim/)
        await page.fill('#subject', 'aps/comparison')
        await expect(page.locator('#access')).toBeVisible()
      }
    }
    await page.goto('about:blank')
  }
})

test('a late proposal updates an open draft and search without making a claim', async ({ page }) => {
  const data = await earlyTopic(page)
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  const example = screenedBranch()
  const body = example.body
    .replace('aps/fixture', 'aps/definition')
    .replace('### Builds on\n\naps/populations\n\n', '')
    .replace('How were the comparison groups selected?', 'What is antiphospholipid syndrome?')
  for (const dialog of ['draft', 'search']) {
    let release
    const ready = new Promise((resolve) => (release = resolve))
    await page.route('https://api.github.com/**', async (r) => {
      await ready
      await r.fulfill({ json: [{ ...example, body }] })
    })
    await open(page, 'topic/aps')
    if (dialog === 'search') {
      await page.keyboard.press('Control+k')
      await page.fill('#query', 'aps/definition')
      await expect(page.locator('.result')).toHaveAttribute('href', '#topic/aps')
      release()
      await expect(page.locator('.result')).toHaveAttribute('href', '#task/701')
      await expect(page.locator('#query')).toBeFocused()
      break
    }
    await page.locator('.topic [data-do=contribute]').click()
    await page.selectOption('#access', 'local')
    await page.selectOption('#minutes', '15')
    await page.locator('#definition-focus').press('Enter')
    await expect(page.locator('#prompt')).toHaveValue(/local area proposal/)
    release()
    await expect(page.locator('#focus-proposal')).toHaveAttribute('href', '#task/701')
    await expect(page.locator('#focus-proposal')).toBeFocused()
    await expect(page.locator('#access')).toBeHidden()
    await expect(page.locator('#prompt')).toHaveValue(/15 minutes.*--issue 701.*Do not claim/)
    await expect(page.locator('#prompt')).not.toHaveValue(/one area proposal|submit/)
    await page.fill('#subject', 'ren')
    await expect(page.locator('#access')).toHaveValue('local')
    await page.click('#human-mode')
    await expect(page.locator('#definition-choice a')).toHaveAttribute('href', '#task/701')
    await page.keyboard.press('Escape')
    await page.goto('about:blank')
  }
})
test('named questions can be followed both ways without implying an answer', async ({ page }) => {
  const data = await earlyTopic(page)
  const topic = 'clinical-trials'
  const question = topic + '/outcomes'
  const finding = 'aps-criteria-purpose'
  const reason = 'Read the study population and then the planned details of the primary outcome.'
  const forward = { topic, question, finding, reason, direct: true }
  const reverse = {
    topic: 'aps',
    question: 'aps/purpose',
    finding,
    reason,
    direct: true,
    incoming: true,
  }
  data.paths.aps.questions['aps/purpose'].related = [forward]
  data.paths[topic].questions[question].related = [reverse]
  await page.route('**/atlas.json', (r) => r.fulfill({ json: data }))
  await open(page, 'question/aps/purpose')
  await expect(page.locator('#connections .connection-meta')).toHaveText('Linked question')
  await page.click('#connections [href="#question/clinical-trials/outcomes"]')
  await expect(page.locator('#connections .connection-meta')).toContainText('Links here from')
  await expect(page.locator('#connections .connection-meta a')).toHaveAttribute(
    'href',
    '#finding/' + finding
  )
  await page.click('.topic-meta [href$="/questions/outcomes"]')
  await expect(page.locator('.graph-related')).toContainText('Links here from')
  await page.click('.graph-related')
  await expect(page).toHaveURL(/#graph\/aps\/questions\/purpose$/)
  await expect(page.locator('.graph-related')).toContainText('Linked question')
  await page.goto('./#graph/aps/questions/populations')
  await expect(page.locator('.graph-card p a')).toHaveAttribute('href', '#graph/aps/questions/purpose')
  await expect(page.locator('.graph-card')).toContainText('Investigate this question')
  await expect(page.locator('.graph-card .graph-related').first()).toContainText('Suggested question')
})
