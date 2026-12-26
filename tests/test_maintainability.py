import gzip
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/server-rendered-admin-ui"
SCRIPT = SKILL / "scripts/review.py"


class ReviewTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def save(self, name, source):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(source.encode("utf-8"))
        return path

    def run_cli(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", SCRIPT, "--json", *args],
            cwd=self.root, capture_output=True, encoding="utf-8", check=False,
        )
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
        if expected == 1:
            self.assertTrue(result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            return
        return json.loads(result.stdout)

    def test_actual_utf8_and_crlf_bytes_budget_boundary(self):
        page = self.save("東京.html", "\ufeff<h1>利用者</h1>\r\n")
        raw = page.read_bytes()
        zipped = len(gzip.compress(raw, compresslevel=6, mtime=0))
        item, = self.run_cli(page, "--max-html-bytes", str(len(raw)), "--max-gzip-bytes", str(zipped))
        self.assertEqual(item["bytes"], len(raw))
        self.assertEqual(item["gzip_bytes"], zipped)
        item, = self.run_cli(page, "--max-html-bytes", "1", "--max-gzip-bytes", "1", expected=2)
        self.assertEqual(len(item["exceeded"]), 2)
        self.assertEqual(page.read_bytes(), raw)

    def test_explicit_tags_not_comments_strings_or_raw_text(self):
        page = self.save("raw.html", """
            <main>
              <!-- <p>not a paragraph</p> -->
              <input value=">">
              <textarea><div>example</div></textarea>
              <script>const label = '<a id="id">';</script>
              <svg><path d="M0 0"/></svg>
            </main>""")
        item, = self.run_cli(page)
        self.assertEqual((item["elements"], item["source_depth"]), (6, 3))

    def test_advisories_have_locations_but_no_attribute_values(self):
        row = '<button style="color:red" onclick="run()" data-tip="' + "秘密" * 24 + '">適用</button>\n'
        page = self.save("events.html", row * 3)
        item, = self.run_cli(page)
        self.assertEqual(item["inline_events"], [1, 2, 3])
        self.assertEqual(item["repeated_styles"], [[1, 2, 3]])
        self.assertEqual(item["repeated_payloads"][0]["value_bytes"], 144)
        self.assertNotIn("秘密", json.dumps(item, ensure_ascii=False))

    def test_single_child_wrapper_vs_purposeful_markup(self):
        chain = "<div><div><div><span>名前</span></div></div></div>"
        page = self.save("wrap.html", "\n".join([
            chain, chain.replace("<div>", '<div class="grid">', 1),
            chain.replace("<div>", "<div>説明", 1), chain.replace("<div>", "<div><br>", 1),
        ]))
        item, = self.run_cli(page)
        self.assertEqual(item["wrappers"], [1])

    def test_template_id_is_not_in_live_document(self):
        page = self.save("ids.html", '<i id="x"></i>\n<template><i id="x"></i></template>\n<b id="x"></b>')
        item, = self.run_cli(page)
        self.assertEqual(item["duplicate_ids"], [[1, 3]])

    def test_optional_tags_skip_depth(self):
        page = self.save("list.html", "<ul><li>A<li>B</ul>")
        item, = self.run_cli(page)
        self.assertIsNone(item["source_depth"])
        self.assertEqual(item["elements"], 3)

    def test_generated_output_skips_line_and_copy_hints(self):
        buttons = [f'<button type="submit" value="{i}">操作 {i}</button>' for i in range(8)]
        a = self.save("before.html", "".join(buttons))
        b = self.save("after.html", "\n".join(buttons))
        source, = self.run_cli(a)
        self.assertEqual(source["long_lines"], [1])
        rendered, = self.run_cli("--rendered", "--before", a, b)
        self.assertNotIn("max_line_chars", rendered)
        self.assertNotIn("repeated_block", rendered)
        self.assertEqual(rendered["delta"]["bytes"], b.stat().st_size - a.stat().st_size)
        self.assertEqual(rendered["delta"]["elements"], 0)

    def test_bundled_reference_scan(self):
        assets = SKILL / "assets"
        reports = self.run_cli(assets)
        paths = {Path(item["file"]) for item in reports}
        self.assertFalse(any("vendor" in path.parts for path in paths))
        for file in (assets / "reference-ui").glob("*.html"):
            self.assertIn(file, paths)
        self.assertIn(assets / "css/admin-ui.css", paths)
        self.assertIn(assets / "js/admin-ui.js", paths)
        users = next(item for item in reports if Path(item["file"]).name == "users.html")
        self.assertGreater(users["elements"], 0)
        self.assertEqual(users["duplicate_ids"], [])
        self.assertIsNotNone(users["source_depth"])

    def test_repeated_rows_are_advisory(self):
        message = "確認してください。" * 4
        button = f'<button data-message="{message}">反映</button>'
        snapshot = self.save("render.html", button * 5)
        report, = self.run_cli("--rendered", snapshot)
        self.assertEqual(len(report["repeated_payloads"]), 1)
        self.assertEqual(report["exceeded"], [])

    def test_javascript_duplicate_and_excluded_artifacts(self):
        block = "\n".join(f"  view.renderStep({i}, data);" for i in range(7))
        self.save("src/view.js", block + "\n\n" + block)
        self.save("src/views.cshtml", "<div>@Model.Title</div>")
        self.save("src/dist/preview.html", "x")
        self.save("src/vendor/theme.css", "x")
        self.save("src/app.min.js", "x")
        js, template = self.run_cli("src")
        self.assertEqual(js["repeated_block"], {"lines": [1, 9], "nonblank": 7})
        self.assertNotIn("elements", template)

    def test_invalid_targets_cannot_pass(self):
        css = self.save("ui.css", "h1 { color: red; }")
        self.run_cli(css, "--max-html-bytes", "12k", expected=1)
        self.run_cli(css, "--max-html-bytes", "600", expected=1)
        self.run_cli("missing.html", expected=1)
        self.run_cli(css, "--rendered", expected=1)
        self.run_cli(css, "--before", "old.html", expected=1)
        self.run_cli(css, "--max-gzip-bytes", "-1", expected=1)


if __name__ == "__main__":
    unittest.main()
