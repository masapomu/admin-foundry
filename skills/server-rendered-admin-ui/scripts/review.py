"""Measure UTF-8 frontend files and flag locations worth a human review."""

import argparse
import gzip
import json
import sys
from pathlib import Path

from markup import inspect_markup


HTML = {".html", ".htm"}
STYLES = {".css", ".scss", ".sass", ".less"}
SCRIPTS = {".js", ".mjs", ".cjs", ".ts", ".jsx", ".tsx"}
SOURCES = HTML | STYLES | SCRIPTS | {
    ".cshtml", ".razor", ".php", ".erb", ".jinja", ".vue", ".svelte", ".astro",
}
SKIP = {".git", ".work", "vendor", "node_modules", "dist", "build", "coverage"}
MEASURES = ("bytes", "gzip_bytes", "elements", "source_depth", "max_line_chars")


def source_files(targets):
    """Skip build products in recursive scans. Direct paths remain usable."""
    for target in targets:
        if target.is_file():
            if target.suffix.lower() not in SOURCES:
                raise ValueError(f"対象外の拡張子です: {target}")
            yield target
        elif target.is_dir():
            for path in sorted(target.iterdir()):
                if path.name in SKIP or path.is_symlink() or ".min." in path.name:
                    continue
                if path.is_dir() or path.suffix.lower() in SOURCES:
                    yield from source_files([path])
        else:
            raise ValueError(f"ファイルが見つかりません: {target}")


def repeated_block(lines):
    """Show the first substantial copy in one file, ignoring blank lines and indentation."""
    indexed = [(i, s.strip()) for i, s in enumerate(lines, 1) if s.strip()]
    body = [s for _, s in indexed]
    first = {}
    width = 6
    for i in range(len(body) - width + 1):
        window = tuple(body[i:i + width])
        j = first.setdefault(window, i)
        if i - j < width or sum(map(len, window)) < 100:
            continue
        size = width
        while i + size < len(body) and j + size < i and body[i + size] == body[j + size]:
            size += 1
        return {"lines": [indexed[j][0], indexed[i][0]], "nonblank": size}
    return None


def inspect_file(path, rendered):
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    report = {
        "file": str(path),
        "bytes": len(raw),
        "gzip_bytes": len(gzip.compress(raw, compresslevel=6, mtime=0)),
    }
    if path.suffix.lower() in HTML:
        report.update(inspect_markup(text))
    if not rendered:
        lines = text.splitlines()
        lengths = [len(line) for line in lines]
        report.update(
            max_line_chars=max(lengths, default=0),
            long_lines=[i for i, size in enumerate(lengths, 1) if size > 200],
            repeated_block=repeated_block(lines),
        )
    return report


def findings(report):
    """Advisory only. Do not include source text, attribute values or user data."""
    if report.get("long_lines"):
        yield "長い行を確認。操作や属性のまとまりで改行", report["long_lines"]
    if copy := report.get("repeated_block"):
        yield f'{copy["nonblank"]}行の重複候補。同時に変わるか確認', copy["lines"]
    if "elements" not in report:
        return
    if report["source_depth"] is None:
        yield "省略タグなどで対応を追えず、深さ・ラッパー・IDの判定を保留", []
    if report["wrappers"]:
        yield "属性なしのdivが3重以上。CSSとJSの参照を確認", report["wrappers"]
    if report["inline_events"]:
        yield "イベント属性。振る舞いの定義場所を確認", report["inline_events"]
    for lines in report["duplicate_ids"]:
        yield "IDの重複。ラベルやリンクの参照先を確認", lines
    for lines in report["repeated_styles"]:
        yield "同じstyle属性が3回以上。既存のクラスを検討", lines
    for item in report["repeated_payloads"]:
        label = f'{item["name"]} に同じ値が反復（展開後 {item["value_bytes"]} B/件）'
        yield label, item["lines"]


def compare(current, previous):
    return {
        name: current[name] - previous[name]
        for name in MEASURES
        if current.get(name) is not None and previous.get(name) is not None
    }


def check_budget(report, args):
    if "elements" not in report:
        return []
    limits = {"bytes": args.max_html_bytes, "gzip_bytes": args.max_gzip_bytes}
    return [
        f"{name}: {report[name]} > {limit}"
        for name, limit in limits.items()
        if limit is not None and report[name] > limit
    ]


def print_report(report):
    summary = [f'{report["bytes"]:,} B', f'gzip推定 {report["gzip_bytes"]:,} B']
    if "elements" in report:
        depth = report["source_depth"]
        summary += [f'{report["elements"]} 要素', f'深さ {depth if depth is not None else "–"}']
    if "max_line_chars" in report:
        summary.append(f'最長 {report["max_line_chars"]} 字')
    print(f'{report["file"]}  {" / ".join(summary)}')
    if "delta" in report:
        print("  差分  " + "  ".join(f"{k} {v:+d}" for k, v in report["delta"].items()))
    for reason, lines in findings(report):
        where = ", ".join(map(str, lines[:4]))
        if len(lines) > 4:
            where += f" … 計{len(lines)}件"
        print(f"  L{where}  {reason}" if where else f"  {reason}")
    for issue in report["exceeded"]:
        print(f"  予算超過  {issue}")


class ReviewParser(argparse.ArgumentParser):
    def error(self, message):
        # Exit status 2 is reserved for an explicit, exceeded HTML budget.
        self.print_usage(sys.stderr)
        raise ValueError(message)


def arguments():
    parser = ReviewParser(description=__doc__)
    parser.add_argument("targets", type=Path, nargs="+", help="UTF-8 file or directory")
    parser.add_argument("--rendered", action="store_true",
                        help="measure HTML responses without source readability checks")
    parser.add_argument("--before", type=Path, help="compare one file with a previous file")
    parser.add_argument("--max-html-bytes", type=int, help="raw budget per HTML file")
    parser.add_argument("--max-gzip-bytes", type=int, help="gzip-6 budget per HTML file")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def main():
    args = arguments()
    budgets = [v for v in (args.max_html_bytes, args.max_gzip_bytes) if v is not None]
    if any(value < 0 for value in budgets):
        raise ValueError("容量の上限には0以上のバイト数を指定してください")
    files = list(dict.fromkeys(source_files(args.targets)))
    if args.rendered:
        files = [path for path in files if path.suffix.lower() in HTML]
    if not files:
        raise ValueError("検査対象がありません")
    if budgets and not any(path.suffix.lower() in HTML for path in files):
        raise ValueError("容量の判定にはHTMLが必要です")
    if args.before and (len(files) != 1 or args.before.suffix.lower() != files[0].suffix.lower()):
        raise ValueError("--before は同じ拡張子のファイル1組に指定してください")

    results = []
    for path in files:
        report = inspect_file(path, args.rendered)
        report["exceeded"] = check_budget(report, args)
        if args.before:
            report["delta"] = compare(report, inspect_file(args.before, args.rendered))
        results.append(report)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for result in results:
            print_report(result)
    return 2 if any(r["exceeded"] for r in results) else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
