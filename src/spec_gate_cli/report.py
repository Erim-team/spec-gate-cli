"""Markdown and self-contained HTML report rendering."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from .runner import RunSummary


def _status_word(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _display_spec_path(summary: RunSummary) -> str:
    try:
        return summary.spec_path.relative_to(summary.root).as_posix()
    except ValueError:
        return summary.spec_path.name


def _display_root(summary: RunSummary) -> str:
    return "."


def render_markdown(summary: RunSummary) -> str:
    """Render a GitHub-flavored Markdown report."""

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "# spec-gate report",
        "",
        f"- **Overall:** {'✅ PASS' if summary.passed else '❌ FAIL'}",
        f"- **Generated:** {generated}",
        f"- **Spec:** `{_display_spec_path(summary)}`",
        f"- **Root:** `{_display_root(summary)}`",
        f"- **Duration:** {summary.duration_s:.3f}s",
        f"- **Gates:** {summary.passed_count} passed / {summary.failed_count} failed",
        "",
        "| Gate | Type | Result | Duration | Message |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for result in summary.results:
        message = result.message.replace("|", "\\|")
        lines.append(f"| `{result.id}` | `{result.type}` | **{_status_word(result.passed)}** | {result.duration_s:.3f}s | {message} |")
    lines += ["", "## Diagnostics", ""]
    for result in summary.results:
        lines.append(f"### `{result.id}` — {_status_word(result.passed)}")
        lines.append("")
        if result.exit_code is not None:
            lines.append(f"- Exit code: `{result.exit_code}`")
        if result.details:
            compact = str(result.details)
            if len(compact) > 800:
                compact = compact[:800] + "..."
            lines.append(f"- Details: `{compact}`")
        if result.diagnostic:
            lines.extend(["", "```text", result.diagnostic, "```"])
        else:
            lines.append("No additional diagnostic output.")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_html(summary: RunSummary) -> str:
    """Render a polished, dependency-free dark HTML report."""

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    rows = []
    cards = []
    for result in summary.results:
        cls = "pass" if result.passed else "fail"
        rows.append(
            "<tr>"
            f"<td><code>{escape(result.id)}</code></td>"
            f"<td><code>{escape(result.type)}</code></td>"
            f"<td><span class='badge {cls}'>{_status_word(result.passed)}</span></td>"
            f"<td>{result.duration_s:.3f}s</td>"
            f"<td>{escape(result.message)}</td>"
            "</tr>"
        )
        diagnostic = escape(result.diagnostic) if result.diagnostic else "No additional diagnostic output."
        detail_text = escape(str(result.details)) if result.details else "{}"
        exit_html = f"<p><strong>Exit code:</strong> <code>{result.exit_code}</code></p>" if result.exit_code is not None else ""
        cards.append(
            f"<section class='card {cls}'>"
            f"<h2>{escape(result.id)} <span class='badge {cls}'>{_status_word(result.passed)}</span></h2>"
            f"<p>{escape(result.message)}</p>{exit_html}"
            f"<details><summary>Structured details</summary><pre>{detail_text}</pre></details>"
            f"<details {'open' if not result.passed else ''}><summary>Diagnostic output</summary><pre>{diagnostic}</pre></details>"
            "</section>"
        )
    overall_cls = "pass" if summary.passed else "fail"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>spec-gate report</title>
<style>
:root {{ color-scheme: dark; --bg:#07111c; --panel:#0d1926; --panel2:#101f2f; --text:#e7eef7; --muted:#8fa1b6; --line:#294057; --pass:#42d392; --fail:#ff647c; --accent:#55c1ff; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; padding:36px; background:radial-gradient(circle at top left,#10253a,var(--bg) 45%); color:var(--text); font:15px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif; }}
main {{ max-width:1080px; margin:0 auto; }}
.hero {{ border:1px solid var(--line); border-radius:22px; padding:28px; background:linear-gradient(145deg,rgba(16,31,47,.96),rgba(9,19,31,.96)); box-shadow:0 20px 70px rgba(0,0,0,.28); }}
h1 {{ margin:0 0 8px; font-size:32px; letter-spacing:-.03em; }}
h2 {{ font-size:18px; margin:0 0 10px; }}
.meta {{ color:var(--muted); display:flex; flex-wrap:wrap; gap:14px 24px; }}
.badge {{ display:inline-block; border-radius:999px; padding:3px 10px; font-size:12px; font-weight:800; letter-spacing:.06em; }}
.badge.pass {{ color:#062016; background:var(--pass); }}
.badge.fail {{ color:#330711; background:var(--fail); }}
table {{ width:100%; border-collapse:collapse; margin:24px 0; overflow:hidden; border-radius:14px; background:var(--panel); }}
th,td {{ padding:12px 14px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
th {{ color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.08em; }}
.card {{ margin:16px 0; padding:18px; border-radius:16px; border:1px solid var(--line); background:var(--panel2); }}
.card.pass {{ border-left:4px solid var(--pass); }}
.card.fail {{ border-left:4px solid var(--fail); }}
pre {{ white-space:pre-wrap; overflow-wrap:anywhere; padding:14px; border-radius:12px; background:#07101a; color:#c8d6e6; border:1px solid #1d3044; }}
code {{ color:var(--accent); }}
summary {{ cursor:pointer; color:var(--accent); margin:10px 0; }}
</style>
</head>
<body><main>
<section class="hero">
<h1>spec-gate report <span class="badge {overall_cls}">{_status_word(summary.passed)}</span></h1>
<div class="meta"><span>{escape(generated)}</span><span>{summary.passed_count} passed / {summary.failed_count} failed</span><span>{summary.duration_s:.3f}s</span><span>root <code>{escape(_display_root(summary))}</code></span></div>
</section>
<table><thead><tr><th>Gate</th><th>Type</th><th>Result</th><th>Duration</th><th>Message</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
{''.join(cards)}
</main></body></html>
"""


def write_reports(summary: RunSummary, output_dir: str | Path) -> tuple[Path, Path]:
    """Write ``spec-gate-report.md`` and ``spec-gate-report.html``."""

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    markdown_path = directory / "spec-gate-report.md"
    html_path = directory / "spec-gate-report.html"
    markdown_path.write_text(render_markdown(summary), encoding="utf-8")
    html_path.write_text(render_html(summary), encoding="utf-8")
    rows = [{"id": r.id, "passed": r.passed, "actual": r.details.get("actual")} for r in summary.results]
    (directory / "spec-gate-report.json").write_text(
        json.dumps({"results": rows}, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return markdown_path, html_path


def write_junit(summary: RunSummary, path: Path) -> None:
    counts = dict(tests=str(len(summary.results)), failures=str(summary.failed_count),
                  errors="0", time=f"{summary.duration_s:.6f}")
    root = ET.Element("testsuites", **counts)
    suite = ET.SubElement(root, "testsuite", name="spec-gate", **counts)
    for result in summary.results:
        case = ET.SubElement(suite, "testcase", name=result.id, classname=result.type,
                             time=f"{result.duration_s:.6f}")
        if not result.passed:
            message = "".join(c for c in result.message if c.isprintable())
            ET.SubElement(case, "failure", message=message).text = message
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
