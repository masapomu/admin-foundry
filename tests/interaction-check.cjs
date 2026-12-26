// Optional Playwright checks for the canonical UI or a local Pages artifact.
const { withBrowser, withPage, widths } = require('./browser.cjs');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const assert = require('node:assert/strict');

async function check(page, width) {
  page.setDefaultTimeout(5000);
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      value: {
        writeText: async text => {
          window.lastCopy = text;
        },
      },
    });
    window.submissions = [];
    document.addEventListener('submit', event => {
      if (event.target.method !== 'post') return;
      const info = new FormData(event.target, event.submitter);
      window.submissions.push([...info]);
    });
  });
  const demo = process.argv[2]
    ? path.resolve(process.argv[2], 'demo')
    : path.resolve(__dirname, '../skills/server-rendered-admin-ui/assets/reference-ui');
  const base = pathToFileURL(demo + path.sep);
  const load = name => page.goto(new URL(name, base).href);
  const el = selector => page.locator(selector);
  const screen = { page, load, el };
  await checkUserActions(screen);
  await checkSearch(screen);
  await checkLogin(screen);
  await checkSettings(screen, width);
  await checkComponents(screen);
  console.log(width, 'users, POST, search, login, switches, settings, components and charts passed');
}

async function checkUserActions({ page, load, el }) {
  const focus = selector => el(selector + ':focus').waitFor();
  await load('users.html');
  assert.equal(await el('[data-bulk-action]:disabled').count(), 3);
  assert.ok(await el('.ui-bulk').isVisible());
  await el('[data-row-select]').first().press('Space');
  assert.equal(await el('[data-selected-count]').innerText(), '1');
  for (const op of ['enable', 'disable', 'delete']) {
    const current = `[data-bulk-action][value="${op}"]`;
    const button = el(current);
    assert.ok(await button.isEnabled());
    await button.press('Enter');
    await focus('[data-dialog-cancel]');
    assert.equal(
      await el('[data-dialog-message]').innerText(),
      await button.getAttribute('data-confirm-message')
    );
    assert.equal(
      await el('[data-dialog-accept]').innerText(),
      await button.getAttribute('data-confirm-button')
    );
    assert.equal(await el('[data-dialog-accept].btn-danger').count(), op === 'delete' ? 1 : 0);
    await el('[data-dialog-cancel]').press('Enter');
    await focus(current);
    assert.deepEqual(await page.evaluate(() => window.submissions.at(-1)), [
      ['operation', op],
      ['ids', '1'],
    ]);
  }
  await el('[data-bulk-action][value="enable"]').press('Enter');
  await focus('[data-dialog-cancel]');
  await el('[data-dialog-accept]').press('Enter');
  await el('#ui-toast.show').waitFor();
  // The demo toast appears before Bootstrap finishes returning dialog focus.
  await focus('[data-bulk-action][value="enable"]');
  assert.equal(await page.evaluate(() => window.submissions.length), 5);
  assert.deepEqual(await page.evaluate(() => window.submissions.at(-1)), [
    ['operation', 'enable'],
    ['ids', '1'],
  ]);
  await el('[data-select-all]').press('Space');
  assert.equal(await el('[data-selected-count]').innerText(), '8');
  await el('[data-select-all]').press('Space');
  assert.equal(await el('[data-selected-count]').innerText(), '0');
}

async function checkSearch({ load, el }) {
  await load('users.html?type=operator&sort=active&dir=desc&theme=midnight-slate');
  assert.equal(await el('html').getAttribute('data-bs-theme'), 'dark');
  assert.equal(await el('[data-fixture-row]:visible').count(), 4);
  assert.equal(await el('th[aria-sort]').getAttribute('aria-sort'), 'descending');
  const times = await el('[data-fixture-row]:visible').evaluateAll(rows =>
    rows.map(row => row.dataset.sortActive)
  );
  assert.deepEqual(times, [...times].sort().reverse());
  await el('[data-select-all]').press('Space');
  assert.equal(await el('[data-selected-count]').innerText(), '4');
  assert.ok((await el('[data-demo-sort="active"]').getAttribute('href')).includes('dir=asc'));
  await load('users.html?q=xyz-no-result');
  assert.ok(await el('[data-no-results]').isVisible());
  await load('users.html?q=田中');
  assert.equal(await el('[data-fixture-row]:visible').count(), 1);
}

async function checkLogin({ load, el }) {
  await load('login-ja.html');
  const eye = el('[data-ui-password]');
  for (const type of ['text', 'password']) {
    await eye.press('Space');
    assert.equal(await el('#login-password').getAttribute('type'), type);
    assert.equal(
      await eye.getAttribute('aria-label'),
      type === 'text' ? 'パスワードを隠す' : 'パスワードを表示'
    );
  }
}

async function checkSettings({ page, load, el }, width) {
  await load('logs.html?type=alpha');
  const switcher = el('#logs-auto-refresh');
  assert.ok(await switcher.isChecked());
  await switcher.press('Space');
  assert.equal(await switcher.isChecked(), false);
  assert.ok(
    (await switcher.evaluate(el => getComputedStyle(el).backgroundImage)).includes('radial-gradient')
  );
  await page.reload();
  assert.equal(await switcher.isChecked(), false);
  await switcher.press('Space');
  assert.ok(await switcher.isChecked());
  await el('.ui-account-trigger').press('Enter');
  await page.keyboard.press('Escape');
  await el('.ui-account-trigger:focus').waitFor();
  if (width === 390) {
    await el('[data-ui-sidebar]').press('Enter');
    assert.ok(await el('#ui-sidebar').isVisible());
    await el('[data-ui-sidebar]').press('Enter');
    assert.equal(await el('#ui-sidebar').isVisible(), false);
  }
  await load('forms.html');
  const toggle = el('#enabled');
  const initial = await toggle.isChecked();
  await toggle.press('Space');
  assert.equal(await toggle.isChecked(), !initial);
  await el('[type=reset]').click();
  assert.equal(await toggle.isChecked(), initial);
}

async function checkComponents({ page, load, el }) {
  await load('components.html');
  await el('main [data-ui-message]').first().press('Enter');
  await el('[data-dialog-accept]:focus').waitFor();
  assert.equal(await el('[data-dialog-cancel]').isVisible(), false);
  await el('[data-dialog-accept]').press('Enter');
  await el('#ui-dialog').waitFor({ state: 'hidden' });
  await el('[data-ui-toast]').first().click();
  await el('#ui-toast.show').waitFor();
  await el('[data-ui-copy="#copy-value"]').click();
  assert.equal(await page.evaluate(() => window.lastCopy), (await el('#copy-value').textContent()).trim());
  await el('[data-bs-toggle="popover"]').first().click();
  await el('.popover').first().waitFor();
  await load('charts.html');
  const charts = await el('[data-chart-panel]').evaluateAll(panels =>
    panels.map(p => p.dataset.chartState)
  );
  assert.equal(charts.filter(x => x === 'ready').length, 5);
  assert.ok(charts.includes('empty') && charts.includes('error'));
  await load('i18n.html');
  assert.equal(await el('section[lang=ja]:visible').count(), 2);
}

withBrowser(async browser => {
  for (const width of widths) await withPage(browser, width, true, page => check(page, width));
}).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
