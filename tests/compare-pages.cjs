// Compare two builds when a refactor should preserve every page and control.
const { withBrowser, withPage, widths } = require('./browser.cjs');
const { pathToFileURL } = require('node:url');
const { isDeepStrictEqual } = require('node:util');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

function pageList(build) {
  const pages = fs.readdirSync(path.join(build, 'demo')).filter(name => name.endsWith('.html'));
  assert.ok(pages.length, 'Missing demo pages');
  return ['index.html', ...pages.sort().map(name => 'demo/' + name)];
}

// Runs in the page. Compare text and form semantics independently of indentation.
function readControls(js) {
  const selector = 'a, button, input, textarea, select, option, form, label, summary, h1, h2, h3, [role]';
  const attributes = [
    'id',
    'role',
    'type',
    'href',
    'name',
    'action',
    'method',
    'value',
    'for',
    'formaction',
    'formmethod',
    'aria-label',
    'aria-labelledby',
    'aria-describedby',
  ];
  const directory = new URL('./', location.href).href;

  function textNodes(element) {
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    const texts = [];
    while (walker.nextNode()) {
      // With JS enabled, noscript holds inactive markup as a raw string.
      if (js && walker.currentNode.parentElement.closest('noscript')) continue;
      const text = walker.currentNode.data.replace(/\s+/g, ' ').trim();
      if (text) texts.push(text);
    }
    return texts;
  }

  return {
    controls: Array.from(document.querySelectorAll(selector), el => [
      el.localName,
      ...attributes.map(name => el.getAttribute(name)?.replace(directory, './')),
      el.checked,
      el.disabled,
      el.selected,
      textNodes(el),
    ]),
    overflow: Math.max(0, document.documentElement.scrollWidth - innerWidth),
  };
}

async function capture(page, file, imagePath, js) {
  await page.goto(pathToFileURL(file).href);
  await page.evaluate(() => document.fonts.ready);
  const image = await page.screenshot({ path: imagePath, fullPage: true, animations: 'disabled' });
  const data = await page.evaluate(readControls, js);
  return { image, ...data };
}

async function compare(page, builds, width, js) {
  const { before, after, files, output } = builds;
  const name = `${width}-${js ? 'js' : 'nojs'}`;
  const dir = path.join(output, name);
  fs.mkdirSync(dir);
  const results = [];
  for (const relative of files) {
    const base = path.join(dir, relative.replace('/', '-').replace(/\.html$/, ''));
    const a = await capture(page, path.join(before, relative), base + '-before.png', js);
    const b = await capture(page, path.join(after, relative), base + '-after.png', js);
    results.push({
      name,
      relative,
      identical: a.image.equals(b.image),
      controls: isDeepStrictEqual(a.controls, b.controls),
      overflowBefore: a.overflow,
      overflowAfter: b.overflow,
    });
  }
  return results;
}

function inputs() {
  const [before, after, output] = process.argv.slice(2);
  assert.ok(before && after && output, 'Usage: node tests/compare-pages.cjs BEFORE AFTER NEW_OUTPUT');
  const files = pageList(before);
  assert.deepEqual(pageList(after), files, 'The two builds have different demo pages');
  fs.mkdirSync(output);
  return { before, after, files, output };
}

const builds = inputs();
withBrowser(async browser => {
  const checks = widths.flatMap(width =>
    [true, false].map(js => withPage(browser, width, js, page => compare(page, builds, width, js)))
  );
  const results = (await Promise.all(checks)).flat();
  const changes = results.filter(r => !r.identical || !r.controls || r.overflowAfter > r.overflowBefore);
  fs.writeFileSync(path.join(builds.output, 'comparison.json'), JSON.stringify(results, null, 2));
  console.log(results.length, 'comparisons completed');
  assert.deepEqual(changes, [], 'Inspect changed screens in comparison.json and the paired PNGs');
}).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
