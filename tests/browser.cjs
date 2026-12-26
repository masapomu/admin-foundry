// Optional maintainer checks. Run only on local, trusted reference builds.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');

async function withBrowser(run) {
  const browser = await chromium.launch({
    channel: process.env.BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
    chromiumSandbox: true,
    headless: true,
    args: ['--disable-gpu'],
  });
  try {
    console.log('Browser', browser.version());
    await run(browser);
  } finally {
    await browser.close();
  }
}

async function withPage(browser, width, javaScriptEnabled, run) {
  const page = await browser.newPage({
    viewport: { width, height: 900 },
    reducedMotion: 'reduce',
    offline: true,
    javaScriptEnabled,
  });
  const errors = [];
  page.on('pageerror', err => errors.push(err.message));
  page.on('requestfailed', req => errors.push(req.url()));
  try {
    const result = await run(page);
    assert.deepEqual(errors, []);
    return result;
  } finally {
    await page.close();
  }
}

module.exports = { withBrowser, withPage, widths: [1440, 390] };
