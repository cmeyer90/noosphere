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
