"""Compare compact JSON reports by stable gate ID."""

import json
import math
from html import escape
from pathlib import Path

HEADERS = ("Gate", "Baseline", "Candidate", "Delta", "Change")


def load_results(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data.get("results") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError
    index = {}
    for row in rows:
        if not isinstance(row, dict) or type(row.get("passed")) is not bool:
            raise ValueError
        name = row.get("id")
        if (not isinstance(name, str) or not name.strip() or not name.isprintable()
                or "/" in name or "\\" in name or name in index):
            raise ValueError
        value = row.get("actual")
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError
        index[name] = row["passed"], value
    return index


def cell(status, value):
    if status is None:
        return "—"
    word = "PASS" if status else "FAIL"
    return word if value is None else f"{word}  {value:.8g}"


def compare(before, after):
    for name in dict.fromkeys([*before, *after]):
        old, a = before.get(name, (None, None))
        new, b = after.get(name, (None, None))
        if new is None:
            change = "Removed"
        elif old is None:
            change = "Added"
        elif old == new:
            change = "Stable"
        else:
            change = "Fixed" if new else "Regression"
        delta = "—"
        if a is not None and b is not None:
            if not math.isfinite(b - a):
                raise ValueError
            delta = f"{b - a:+.8g}"
        yield name, cell(old, a), cell(new, b), delta, change


def markdown(title, rows):
    lines = ["# spec-gate diff", "", title, ""]
    for row in (HEADERS, ("---",) * 5, *rows):
        lines.append("| " + " | ".join(escape(s).replace("|", "&#124;") for s in row) + " |")
    return "\n".join(lines) + "\n"


def html(title, rows):
    headers = "".join(f"<th>{label}</th>" for label in HEADERS)
    body = []
    for row in rows:
        cells = "".join(f"<td>{escape(value)}</td>" for value in row)
        body.append(f'<tr class="{row[-1]}">{cells}</tr>')
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>spec-gate diff</title>
<style>
body {{background:#081522;color:#eff6ff;font:18px system-ui;margin:0;padding:5vw}}
main {{max-width:1100px;margin:auto;overflow:auto}}
header {{font: bold 19px monospace;color:#58d4ed}}
h1 {{font-size:38px;letter-spacing:-1px;margin:16px 0 36px}}
table {{width:100%;border-collapse:collapse;background:#102435}}
th,td {{text-align:left;padding:20px 16px;border-bottom:1px solid #264257}}
th,footer {{color:#a3bbc9;font-size:15px;letter-spacing:1px}}
th {{text-transform:uppercase}}
td {{font:17px monospace;white-space:pre}}
.Regression {{background:#391f2b}}
.Regression td:nth-child(n+3) {{color:#ff9e99}}
.Fixed td:nth-child(n+3) {{color:#67ead0}}
footer {{margin-top:28px}}
</style>
<main><header>$ spec-gate diff</header><h1>{title}</h1>
<table><thead><tr>{headers}</tr></thead><tbody>{''.join(body)}</tbody></table>
<footer>Delta = candidate − baseline &nbsp; / &nbsp; Matched by gate ID</footer></main></html>
"""


def cmd_diff(args):
    rows = list(compare(load_results(args.baseline), load_results(args.candidate)))
    regressions = sum(row[-1] == "Regression" for row in rows)
    fixes = sum(row[-1] == "Fixed" for row in rows)
    title = (f"{regressions} regression{'s' if regressions != 1 else ''} · "
             f"{fixes} fix{'es' if fixes != 1 else ''} · {len(rows)} gates")
    print(title)
    for name, old, new, delta, change in rows:
        print(f"{name}: {old} -> {new}  {delta}  {change}")
    for target, render in [(args.markdown_out, markdown), (args.html_out, html)]:
        if target:
            path = Path(target)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(title, rows), encoding="utf-8")
    return int(regressions > 0)
