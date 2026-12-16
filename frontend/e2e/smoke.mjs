// Smoke test for the full customer journey against a live stack (docker compose up).
// Registers a fresh account, designs a suit, generates AI previews, places an order,
// confirms the quote and the orders list reflect the seeded prices, then confirms a
// signed-out visitor is kept out of the admin stats.
//
// Usage: CHROME_PATH=/usr/bin/google-chrome BASE_URL=http://localhost:15001 node e2e/smoke.mjs
import { chromium } from 'playwright-core'

const BASE_URL = process.env.BASE_URL || 'http://localhost:15001'
const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome'
const MINUS = '−' // the Unicode minus sign the UI renders before a credit amount

// A valid 1x1 transparent PNG (the backend decodes uploads with Pillow, so this must
// be real image bytes, not just an arbitrary file).
const PNG_BYTES = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
  'base64',
)

let failed = false

function fail(message) {
  failed = true
  console.error(`FAIL: ${message}`)
}

function ok(message) {
  console.log(`ok - ${message}`)
}

function assertEqual(actual, expected, label) {
  if (actual === expected) ok(`${label}: ${actual}`)
  else fail(`${label}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`)
}

function assert(cond, label) {
  if (cond) ok(label)
  else fail(label)
}

async function main() {
  const browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true })
  const page = await browser.newContext().then((ctx) => ctx.newPage())

  page.on('pageerror', (err) => fail(`uncaught page error: ${err.stack || err.message}`))
  page.on('console', (msg) => {
    if (msg.type() !== 'error') return
    const text = msg.text()
    const url = msg.location()?.url || ''
    // The app checks login state with GET /api/auth/me on every page load, which the
    // browser logs as a "Failed to load resource" console error whenever it 401s for a
    // signed-out visitor. That is expected behaviour (see backend/app/auth.py), not a bug.
    // Scoped tightly to that one endpoint + status so a genuine 401 elsewhere (e.g. an
    // order or generate call unexpectedly failing auth) still fails the test.
    if (url.endsWith('/api/auth/me') && text.includes('401 (Unauthorized)')) return
    fail(`console error: ${text} (${url})`)
  })

  const email = `smoke+${Date.now()}@example.test`
  const password = 'correct-horse-battery'

  // --- Register a fresh account ---
  await page.goto(`${BASE_URL}/#/login`)
  await page.click('.chips button:has-text("Create account")')
  await page.fill('form input:not([type="email"]):not([type="password"])', 'Smoke Test')
  await page.fill('input[type="email"]', email)
  await page.fill('input[type="password"]', password)
  await page.click('button.btn.primary:has-text("Create account")')

  await page.waitForFunction(() => location.hash === '#/design', null, { timeout: 10_000 })
  ok('registered and redirected to #/design')

  // --- Pick the Sport Jacket ---
  await page.waitForSelector('button.category-card')
  await page.click('button.category-card:has-text("Sport Jacket")')
  await page.click('.step-nav button.primary')

  // --- Pick a fabric with a premium (Prince of Wales, +$320) ---
  await page.waitForSelector('button.fabric-card')
  await page.click('button.fabric-card:has-text("Prince of Wales")')
  await page.click('.step-nav button.primary')

  // --- Details: keep the defaults ---
  await page.waitForSelector('.option-group')
  await page.click('.step-nav button.primary')

  // --- Photo: upload a real PNG ---
  const photoInput = page.locator('input[type="file"]')
  await photoInput.waitFor({ state: 'attached' })
  // The input is visually hidden (a styled dropzone button triggers its click); remove
  // that so Playwright's actionability check for setInputFiles is satisfied.
  await photoInput.evaluate((el) => el.removeAttribute('hidden'))
  await photoInput.setInputFiles({ name: 'photo.png', mimeType: 'image/png', buffer: PNG_BYTES })
  await page.waitForSelector('.dropzone img', { timeout: 10_000 })
  ok('photo uploaded')
  await page.click('.step-nav button.primary')

  // --- Generate previews ---
  await page.waitForSelector('button:has-text("Generate previews")')
  await page.click('button:has-text("Generate previews")')
  await page.waitForSelector('.results .result', { timeout: 20_000 })
  ok('AI previews generated')

  // --- Pick a variation and go to order ---
  await page.click('.results .result')
  await page.click('.step-nav button.primary:has-text("Order this design")')

  // --- Order step: check the quote math against the seeded prices ---
  await page.waitForSelector('.summary.quote', { timeout: 10_000 })
  const creditText = await page.textContent('.summary.quote .credit dd')
  const totalText = await page.textContent('.summary.quote .total dd')
  assertEqual(creditText.trim(), `${MINUS}$1`, 'order page shows the AI preview credit')
  assertEqual(totalText.trim(), '$1,014', 'order page shows the expected total ($695 + $320 − $1)')

  await page.click('button.btn.primary.wide:has-text("Confirm order")')
  await page.waitForSelector('.confirm', { timeout: 10_000 })
  const confirmText = await page.textContent('.confirm')
  assert(confirmText.includes('Thank you'), 'order confirmation page shown')
  assert(confirmText.includes('$1'), 'confirmation mentions the $1 AI credit')

  // --- Orders list shows the new order ---
  await page.click('a:has-text("View my orders")')
  await page.waitForFunction(() => location.hash === '#/orders', null, { timeout: 10_000 })
  await page.waitForSelector('.order-list .order-card', { timeout: 10_000 })
  const orderCount = await page.locator('.order-list .order-card').count()
  assert(orderCount >= 1, '#/orders lists the new order')
  const ordersTotalText = await page.textContent('.order-list .order-card .total dd')
  assertEqual(ordersTotalText.trim(), '$1,014', 'orders list shows the same total')

  // --- Sign out, then confirm #/admin is gated ---
  await page.click('button:has-text("Sign out")')
  await page.waitForFunction(() => location.hash !== '#/orders', null, { timeout: 10_000 })
  await page.click('nav a:has-text("Admin")')
  await page.waitForFunction(() => location.hash.startsWith('#/login'), null, { timeout: 10_000 })
  const adminGateText = await page.textContent('body')
  assert(!adminGateText.includes('AI generations'), 'signed-out #/admin does not show the stats tiles')
  assert(adminGateText.includes('Sign in') || adminGateText.includes('Create account'),
    'signed-out #/admin shows a login prompt')

  await browser.close()
}

main()
  .then(() => {
    if (failed) {
      console.error('\nSMOKE TEST FAILED')
      process.exit(1)
    }
    console.log('\nSMOKE TEST PASSED')
    process.exit(0)
  })
  .catch((err) => {
    console.error('SMOKE TEST ERRORED')
    console.error(err)
    process.exit(1)
  })
