# AdminFoundry validation

## Maintainability checks

From the repository root, run the relevant commands below. Node and Python are maintainer tools. The browser UI uses local static assets.

```sh
python -B -m unittest discover -s tests -p "test_*.py"
python -B -X utf8 skills/server-rendered-admin-ui/scripts/review.py skills/server-rendered-admin-ui/assets site
node tests/static-check.mjs
node tests/charts-check.mjs
pwsh -NoProfile -File site/build-pages.ps1 -Destination .work/preview
node tests/pages-check.mjs .work/preview
```

Use a fresh preview directory. The Pages build runs the checker tests and prints the source report. Advisory findings do not fail a build. See [maintainability](skills/server-rendered-admin-ui/references/MAINTAINABILITY.md) for response comparisons and optional budgets.

For the optional interaction test, run `node tests/interaction-check.cjs` against the reference or pass a Pages artifact directory. It uses a locally available Playwright and Chromium (Edge on Windows, or set `BROWSER_CHANNEL`). The test uses an offline browser context, a clipboard stub and demo forms. It exercises selection, confirmation, submitted values, filtering, sorting, keyboard navigation, switches, localization, copy feedback and charts at 1440 and 390 pixels. Playwright is not distributed with AdminFoundry.

For a refactor that should preserve the UI, build the two revisions into separate directories. Compare trusted local builds on the same machine, using matching data, fonts and browser settings. With Playwright and a browser available, run the commands below from the repository root. Use a new output directory each time.

```sh
node tests/interaction-check.cjs .work/after
node tests/compare-pages.cjs .work/before .work/after .work/comparison
```

The comparison checks the showcase and all demo pages at both widths with JavaScript on and off. It reports changes in the page list, PNGs, control attributes and text, and increases in horizontal overflow. Review the PNG pairs and `comparison.json` for intentional changes. No screenshots are included in the distributed skill.

### Local verification on 2026-12-26

The original and revised builds matched in 100 screenshot and control comparisons (24 reference pages plus the showcase, two widths and two JavaScript settings). The comparison included the local switch stylesheet and the table refresh control. The offline samples do not exercise a production backend.

All 34 authored HTML, CSS and JS files under the assets and showcase directories had no lines over 200 characters after cleanup. The remaining duplication candidates covered the repeated chart fallback, the no-JS form guidance and user table actions. Preserve these standalone examples. In a host application, use server-side partials when the same edit would otherwise need to be repeated.

## Historical 0.1.0 preparation checks

This record covers repository reorganization before human review. No commit, push, tag, release, or plugin-directory publication was made during this sprint.

## Package and static checks

- Portable root `plugin.json` uses the Agent Plugins 1.0.0 schema, names `admin-foundry`, and declares version `0.1.0`, MIT, and the intended repository URL.
- Skill Creator `quick_validate.py skills/server-rendered-admin-ui`: pass.
- Plugin Creator `validate_plugin.py .`: pass, including the Codex compatibility manifest.
- `node tests/static-check.mjs`: pass — 22 pages, 735 local references, IDs, ARIA, input labels, offline assets, vendor notices, and 43 contrast pairs.
- `node tests/charts-check.mjs`: pass — Chart.js 4.5.1, four chart types, failure and empty states, locale formatting, optional loading, local licenses, and source map.
- No MCP, external app, authentication integration, or runtime Node dependency is declared.

## Workflow simulations

These are instruction-level dry runs against the packaged skill and canonical examples, not live automatic activation tests in a newly installed plugin.

| Mode | Simulated request | Expected routing and behavior | Result |
|---|---|---|---|
| Design | Design generic Dashboard and Users navigation. | Read the skill, `dashboard.html`, `users.html`, and only needed design rules. Use the established shell, restrained KPIs, dense table, and GET filters. | Routing and examples present; no new visual direction instructed. |
| Implement | Implement a PHP server-rendered Users CRUD page. | Start from `users.html` and `admin-ui.css`; keep GET search, POST forms, PRG, and host translations; add no SPA/router. | Canonical assets and architecture constraints present. |
| Review | Review a page with CDN assets, giant cards, hard-coded JS text, weak contrast, and deletion without confirmation. | Flag offline violation, card/density misuse, i18n violation, contrast hierarchy, and missing destructive confirmation with concrete fixes. | All five findings are covered by the review workflow and supporting references. |

The activation description includes administration/operations consoles, Bootstrap, server-rendered PHP/ASP.NET/Perl/Python, and design/implementation/review. It excludes marketing, storefront, React, and SPA-first requests. Installed-plugin natural activation remains for a new Codex task after human approval of the package.

## Browser reference check

The relocated pages were served locally from `skills/server-rendered-admin-ui/assets/reference-ui/`. Dashboard and Charts rendered with authored CSS, Bootstrap Icons, and local Chart.js. Charts reported ready/empty/error fixture states as designed, with no browser warnings or errors. On Components, the Message modal opened and closed, and Show toast displayed the local notification. At 390px width, the i18n page kept controls visible, wrapped Japanese text, and allowed the dense table to scroll horizontally. Navigation targets and all relative assets were checked by the static test. The bundled third-party files make the reference self-contained and offline-ready; no CDN is used.

The source UI's layout, component styles, theme tokens, and behavior were not redesigned. Visible `WebUI Design Lab` attribution was changed to `AdminFoundry`, and relative paths were updated for the new directory. The `reference-demo.js` adapter remains explicitly demo-only.
