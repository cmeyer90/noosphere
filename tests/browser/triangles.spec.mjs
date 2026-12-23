import { expect, test } from '@playwright/test'
import { createRequire } from 'node:module'

test.beforeEach(async ({ page }) => {
  await page.route('https://api.github.com/**', (route) => route.fulfill({ json: [] }))
})

test('grow the opening example and reverse the rectangle construction', async ({ page }) => {
  await page.goto('./#topic/triangular-numbers')
  const box = page.getByRole('region', { name: 'Count the dots' })
  const slider = box.getByRole('slider')
  const proof = box.getByRole('status')
  await expect(proof).toContainText('1 + 2 + 3 = 6')
  await slider.press('ArrowRight')
  await box.getByRole('button', { name: 'Double up' }).click()
  await expect(box.getByRole('img')).toHaveAccessibleName(/4 high and 5 across/)
  await expect(proof).toContainText('20 ÷ 2 = 10')
  await box.getByRole('button', { name: 'Add rows' }).click()
  await expect(proof).toContainText('1 + 2 + 3 + 4 = 10')
})

test('the two published examples retain their own calculations', async ({ page }) => {
  await page.goto('./#question/triangular-numbers/ten')
  const box = page.locator('.triangles')
  await expect(box.getByRole('slider')).toHaveValue('10')
  await expect(box.getByRole('status')).toContainText('10 = 55')
  await box.getByText('100 rows', { exact: true }).click()
  await expect(page).toHaveURL(/#finding\/hundred-row-pairing$/)
  await expect(box.getByRole('slider')).toHaveValue('100')
  await expect(box.getByRole('status')).toContainText('100 = 5,050')
  await box.getByRole('slider').press('Home')
  await expect(box.getByRole('status')).toContainText('1 = 1')
  await expect(page.locator('.calc')).toContainText(/5,?050/)
  await box.getByText('10 rows', { exact: true }).click()
  await expect(page).toHaveURL(/#finding\/ten-rows$/)
})

test('Back to topic restores the working example after opening a record and citation', async ({
  page,
}) => {
  await page.goto('./#topic/triangular-numbers')
  const box = page.locator('.triangles')
  const pair = box.getByRole('button', { name: 'Pair rows' })
  const slider = box.getByRole('slider')
  await pair.click()
  await slider.press('ArrowRight')
  const ten = box.getByText('10 rows', { exact: true })
  await ten.click()
  await page.locator('.reader-sources a[href="#finding/ten-rows/sources/1"]').click()
  await expect(page).toHaveURL(/#finding\/ten-rows\/sources\/1$/)
  await page.locator('.reader-bar .back').click()
  await expect(page).toHaveURL(/#topic\/triangular-numbers$/)
  await expect(ten).toBeFocused()
  await expect(slider).toHaveValue('4')
  await expect(pair).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('.reader-bar .back')).toHaveAttribute('href', '#field/mathematics')
})

test('the large example fits on a narrow screen and exposes its controls', async ({ page }) => {
  const require = createRequire(import.meta.url)
  await page.setViewportSize({ width: 320, height: 700 })
  await page.addInitScript({ path: require.resolve('axe-core/axe.min.js') })
  await page.goto('./#question/triangular-numbers/hundred')
  const box = page.locator('.triangles')
  await expect(box.getByRole('slider', { name: 'Rows' })).toHaveValue('100')
  const double = box.getByRole('button', { name: 'Double up' })
  await double.press('Space')
  await expect(double).toHaveAttribute('aria-pressed', 'true')
  await expect(box.getByRole('status')).toContainText('10,100 ÷ 2 = 5,050')
  expect(
    await box.evaluate(
      (el) => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().right <= innerWidth
    )
  ).toBe(true)
  const issues = await box.evaluate(
    async (el) =>
      (await window.axe.run(el, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] })).violations
  )
  expect(issues).toEqual([])
})

test('pairing covers even, odd and single row counts without changing the finding', async ({ page }) => {
  await page.goto('./#finding/hundred-row-pairing')
  const box = page.locator('.triangles')
  const rows = box.getByRole('slider')
  const proof = box.getByRole('status')
  await box.getByRole('button', { name: 'Pair rows' }).click()
  await expect(proof).toContainText('50 × 101 = 5,050')
  await rows.press('ArrowRight')
  await expect(proof).toContainText('50 × 102 + 51 = 5,151')
  await expect(box.getByRole('img')).toHaveAccessibleName(/50 pairs of rows, with row 51 on its own/)
  await expect(page.locator('.lede')).toContainText('5,050')
  await rows.press('Home')
  await expect(proof).toContainText('1 = 1')
  await expect(proof).toContainText('no partner')
})

test('open and contested questions keep their status without an illustration', async ({ page }) => {
  const data = await (await page.request.get('./atlas.json')).json()
  data.knowledge['triangular-numbers/ten'] = {
    status: 'contested',
    lead: null,
    answer: null,
    findings: ['ten-rows'],
  }
  data.knowledge['triangular-numbers/hundred'] = {
    status: 'open',
    lead: null,
    answer: null,
    findings: [],
  }
  delete data.findings['hundred-row-pairing']
  await page.route('**/atlas.json', (route) => route.fulfill({ json: data }))
  await page.goto('./#finding/ten-rows')
  await expect(page.locator('.response-warning')).toContainText('contested')
  await expect(page.locator('.triangles')).toHaveCount(0)
  await page.goto('./#question/triangular-numbers/hundred')
  await expect(page.locator('.lede')).toContainText('This question is open.')
  await expect(page.locator('.triangles')).toHaveCount(0)
  await page.goto('./#topic/triangular-numbers')
  await expect(page.locator('.question-tree')).toBeVisible()
  await expect(page.locator('.triangles')).toHaveCount(0)
})

test('each method agrees with direct addition across the whole slider', async ({ page }) => {
  await page.goto('./#topic/triangular-numbers')
  const box = page.locator('.triangles')
  const totals = await box.evaluate((el) => {
    const input = el.querySelector('input')
    return Array.from(el.querySelectorAll('.mode-tabs button'), (method) => {
      method.click()
      return Array.from({ length: 101 }, (_, i) => {
        input.value = i + 1
        input.dispatchEvent(new Event('input'))
        return el.querySelector('strong').textContent.split(' = ').at(-1)
      })
    })
  })
  let sum = 0
  const expected = Array.from({ length: 101 }, (_, i) => {
    sum += i + 1
    return sum.toLocaleString('en-US')
  })
  expect(totals).toEqual([expected, expected, expected])
})

test('one-row controls, Back and Reset keep the examples separate on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 740 })
  await page.goto('./#question/triangular-numbers/hundred')
  const box = page.locator('.triangles')
  const more = box.getByRole('button', { name: 'Add one row' })
  const less = box.getByRole('button', { name: 'Remove one row' })
  const pair = box.getByRole('button', { name: 'Pair rows' })
  const rows = box.getByRole('slider')
  await pair.click()
  await more.click()
  await expect(more).toBeDisabled()
  await expect(box.getByRole('status')).toContainText('5,151')
  const link = box.getByRole('link', { name: '10 rows' })
  await link.click()
  await expect(rows).toHaveValue('10')
  await expect(pair).toHaveAttribute('aria-pressed', 'false')
  await page.goBack()
  await expect(link).toBeFocused()
  await expect(rows).toHaveValue('101')
  await expect(pair).toHaveAttribute('aria-pressed', 'true')
  await less.click()
  await expect(rows).toHaveValue('100')
  await rows.press('Home')
  await expect(less).toBeDisabled()
  await box.getByRole('button', { name: 'Reset example' }).click()
  await expect(rows).toHaveValue('100')
  await expect(box.getByRole('button', { name: 'Add rows' })).toHaveAttribute('aria-pressed', 'true')
})

test('a delayed queue refresh preserves the current example and slider focus', async ({ page }) => {
  const data = await (await page.request.get('./atlas.json')).json()
  data.github.tasks = []
  await page.route('**/atlas.json', (route) => route.fulfill({ json: data }))
  const task = {
    number: 721,
    user: { login: 'cmeyer90' },
    state: 'open',
    title: 'Check the sum of ten rows',
    labels: [{ name: 'atlas-ready' }],
    body: '### Question ID\n\ntriangular-numbers/ten',
  }
  let release
  const delayed = new Promise((resolve) => {
    release = resolve
  })
  await page.route('https://api.github.com/**', async (route) => {
    await delayed
    await route.fulfill({ json: [task] })
  })
  await page.goto('./#topic/triangular-numbers')
  const box = page.locator('.triangles')
  const rows = box.getByRole('slider')
  await box.getByRole('button', { name: 'Double up' }).click()
  await rows.press('ArrowRight')
  release()
  await expect(page.locator('[data-task-count]')).toHaveText('1')
  await expect(rows).toBeFocused()
  await expect(rows).toHaveValue('4')
  await expect(box.getByRole('status')).toContainText('20 ÷ 2 = 10')
})

test('a challenged finding drops out of the example while the other remains available', async ({
  page,
}) => {
  const data = await (await page.request.get('./atlas.json')).json()
  data.knowledge['triangular-numbers/ten'] = {
    status: 'contested',
    lead: null,
    answer: null,
    findings: ['ten-rows'],
  }
  await page.route('**/atlas.json', (route) => route.fulfill({ json: data }))
  await page.goto('./#topic/triangular-numbers')
  const box = page.locator('.triangles')
  await expect(box.getByRole('link')).toHaveAttribute('href', '#finding/hundred-row-pairing')
  await page.goto('./#finding/ten-rows')
  await expect(page.locator('.response-warning')).toContainText('contested')
  await expect(box).toHaveCount(0)
  await page.goto('./#question/triangular-numbers/hundred')
  await expect(box.getByRole('slider')).toHaveValue('100')
  await expect(box.getByRole('link')).toHaveCount(1)
})
