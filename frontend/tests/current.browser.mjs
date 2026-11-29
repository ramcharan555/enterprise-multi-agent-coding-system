import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const watchdog = setTimeout(() => {
  console.error('Chromium smoke timed out before completing repository and persisted-run switches.')
  process.exit(2)
}, 120000)

console.log('Chromium smoke: launching browser')
const browser = await chromium.launch({
  executablePath: process.env.P6_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  timeout: 20000,
  args: ['--disable-gpu', '--no-sandbox'],
})

try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  page.setDefaultTimeout(10000)
  console.log('Chromium smoke: loading workspace')
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(process.env.P6_BROWSER_ORIGIN || 'http://127.0.0.1:8000')
  await page.getByText('Index verified', { exact: true }).waitFor({ timeout: 60000 })
  const context = page.locator('.context-block').first()
  const assertWorkspace = async (name, files, chunks) => {
    await page.getByText(`${name} / local workspace`, { exact: true }).waitFor()
    await page.getByText('Index verified', { exact: true }).waitFor()
    await page.waitForFunction(({ files, chunks }) => {
      const block = document.querySelector('.context-block')
      const values = [...(block?.querySelectorAll('dd') ?? [])].map(item => item.textContent?.trim())
      return values[0] === String(files) && values[1] === String(chunks)
    }, { files, chunks })
    assert.match(await context.innerText(), new RegExp(`Indexed files\\s+${files}\\s+Retrieval chunks\\s+${chunks}`))
  }
  await assertWorkspace('Requests', 37, 716)
  const screenshots = process.env.P6_SCREENSHOT_DIR
  if (screenshots) {
    await mkdir(screenshots, { recursive: true })
    await page.screenshot({ path: resolve(screenshots, 'requests-workspace.png'), fullPage: true })
  }
  console.log('Chromium smoke: index verified')
  console.log('Chromium smoke: checking archive availability')
  assert.ok(await page.getByText('Original archive unavailable').count() > 0)
  console.log('Chromium smoke: archive availability verified')
  await page.locator('.resources select').first().selectOption('click', { timeout: 10000 })
  console.log('Chromium smoke: selected Click')
  await page.getByText('Click / local workspace').waitFor()
  await page.getByRole('button', { name: 'Repository', exact: true }).click()
  await page.getByText('Browse the indexed Click snapshot', { exact: false }).waitFor()
  await page.getByRole('textbox', { name: 'Filter paths' }).fill('src/click/core.py')
  await page.getByRole('button', { name: /src\/click\/core\.py/ }).click()
  await page.getByText('class Context:', { exact: true }).first().waitFor()
  if (screenshots) await page.screenshot({ path: resolve(screenshots, 'click-source.png'), fullPage: true })
  await page.getByRole('button', { name: 'Change requests', exact: true }).click()
  await assertWorkspace('Click', 38, 921)
  const requestsRun = page.locator('.run-link').filter({ hasText: 'In HTTPAdapter.cert_verify' })
  const clickRun = page.locator('.run-link').filter({ hasText: 'Make Click command output shorter' })
  await requestsRun.click()
  await page.getByText('Current Requests workspace', { exact: false }).waitFor()
  await page.getByText('completed', { exact: true }).first().waitFor()
  await assertWorkspace('Requests', 37, 716)
  await page.getByRole('button', { name: 'Repository', exact: true }).click()
  await page.getByText('Browse the indexed Requests snapshot', { exact: false }).waitFor()
  await page.getByRole('textbox', { name: 'Filter paths' }).fill('src/requests/adapters.py')
  await page.getByRole('button', { name: /src\/requests\/adapters\.py/ }).click()
  await page.getByText('class HTTPAdapter', { exact: false }).first().waitFor()
  await page.getByRole('button', { name: 'Change requests', exact: true }).click()
  await clickRun.click()
  await page.getByText('Current Click workspace', { exact: false }).waitFor()
  await page.getByText('awaiting human', { exact: true }).first().waitFor()
  await assertWorkspace('Click', 38, 921)
  assert.equal(await page.getByText('Current Requests workspace', { exact: false }).count(), 0)
  if (screenshots) await page.screenshot({ path: resolve(screenshots, 'human-escalation.png'), fullPage: true })
  await page.getByRole('button', { name: 'Repository', exact: true }).click()
  await page.getByRole('textbox', { name: 'Filter paths' }).fill('src/click/core.py')
  await page.getByRole('button', { name: /src\/click\/core\.py/ }).click()
  await page.getByText('class Context:', { exact: true }).first().waitFor()
  await page.getByRole('button', { name: 'Change requests', exact: true }).click()
  await requestsRun.click()
  await assertWorkspace('Requests', 37, 716)
  await clickRun.click()
  await assertWorkspace('Click', 38, 921)
  await page.route('**/api/v1/workflows/workspace?repository=requests', async route => {
    const response = await route.fetch()
    await new Promise(resolve => setTimeout(resolve, 1200))
    await route.fulfill({ response })
  })
  const staleRequest = page.waitForRequest(request => request.url().endsWith('/workspace?repository=requests'))
  await requestsRun.click()
  await staleRequest
  await clickRun.click()
  await assertWorkspace('Click', 38, 921)
  await page.waitForTimeout(1500)
  await assertWorkspace('Click', 38, 921)
  await page.unrouteAll({ behavior: 'ignoreErrors' })
  assert.equal(await page.getByRole('alert').count(), 0, 'Repository switching must not leave a stale source error')
  assert.deepEqual(errors, [])
  console.log('Chromium smoke passed: repository switching, persisted Requests/Click runs, counts, source previews, escalation and page errors.')
} finally {
  clearTimeout(watchdog)
  await Promise.race([browser.close(), new Promise(resolve => setTimeout(resolve, 5000))])
}
process.exit(0)
