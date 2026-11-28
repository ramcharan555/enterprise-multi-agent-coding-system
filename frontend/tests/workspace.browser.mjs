import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const origin = process.env.P6_BROWSER_ORIGIN || 'http://127.0.0.1:8000'
const screenshots = process.env.P6_SCREENSHOT_DIR
const browser = await chromium.launch({
  executablePath: process.env.P6_CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  args: ['--disable-gpu'],
})

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1060 }, acceptDownloads: true })
  const pageErrors = []
  page.on('pageerror', error => pageErrors.push(error.message))
  await page.goto(origin)
  await page.getByText('Index verified', { exact: true }).waitFor()
  const open = async (title) => {
    await page.getByRole('button', { name: 'Change Workspace home' }).click()
    await page.getByRole('button', { name: new RegExp(title) }).last().click()
    await page.getByText('Adaptive decision', { exact: true }).waitFor()
  }
  const tab = (name) => page.getByRole('button', { name, exact: true }).click()
  const capture = async (name) => {
    if (!screenshots) return
    await mkdir(screenshots, { recursive: true })
    await page.screenshot({ path: resolve(screenshots, name + '.png'), fullPage: true })
  }
  await capture('workspace')
  await open('Localized docstring change')
  await tab('Plan')
  await page.getByText('Detailed planning was skipped.', { exact: false }).waitFor()
  await tab('Patch')
  await page.getByRole('region', { name: 'Original and proposed source changes' }).waitFor()
  const downloaded = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download patch' }).click()
  assert.match((await downloaded).suggestedFilename(), /\.patch$/)
  await open('Behavioral acceptance')
  await tab('Evidence')
  await page.getByText('TP-1', { exact: false }).first().waitFor()
  await tab('Verification')
  await page.getByRole('heading', { name: 'Baseline tests' }).waitFor()
  await page.getByRole('heading', { name: 'Patched tests' }).waitFor()
  await capture('behavioral-verification')
  await open('Conditional planning')
  await tab('Plan')
  await page.getByRole('heading', { name: 'Implementation steps' }).waitFor()
  await capture('planned-change')
  await open('Policy escalation')
  await page.getByRole('heading', { name: 'Human intervention required' }).waitFor()
  assert.equal(await page.getByRole('link', { name: 'Verified patch' }).count(), 0)
  await tab('Evidence')
  await capture('policy-escalation')
  await open('Regression and repair')
  await tab('Verification')
  await page.getByRole('heading', { name: 'Automated repair' }).waitFor()
  await open('Execution safety')
  await tab('Verification')
  await page.getByText('timeout', { exact: false }).first().waitFor()
  await page.getByRole('button', { name: 'Repository', exact: true }).click()
  await page.getByRole('textbox', { name: 'Filter paths' }).fill('sessions.py')
  await page.getByRole('button', { name: /src\/requests\/sessions\.py/ }).click()
  await page.getByText('def resolve_redirects(', { exact: false }).first().waitFor()
  await page.getByRole('button', { name: 'Policy corpus', exact: true }).click()
  await page.getByRole('button', { name: 'redirect-security-policy.md' }).click()
  await page.getByText('RS-1.', { exact: false }).first().waitFor()
  await page.getByRole('button', { name: 'Change Workspace home' }).click()
  await page.getByLabel('Developer request').fill('Clarify documentation scope for a custom change.')
  await page.getByRole('button', { name: 'Run workflow' }).click()
  await page.getByRole('heading', { name: 'Human intervention required' }).waitFor({ timeout: 45000 })
  await page.getByLabel('Clarify as an exact supported request').waitFor()
  await page.getByRole('button', { name: 'Cancel workflow' }).click()
  await page.getByText('cancelled', { exact: true }).first().waitFor()
  assert.deepEqual(pageErrors, [])
  console.log('Chromium smoke passed for six archives, verified patch download, source, policies, live escalation and cancellation.')
} finally {
  await browser.close()
}
