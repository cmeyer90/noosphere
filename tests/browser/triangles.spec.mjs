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
