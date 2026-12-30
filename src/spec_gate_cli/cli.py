"""Command-line interface for spec-gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .diff import cmd_diff
from .report import write_reports, write_junit
from .runner import run_spec
from .schema import SpecError, is_relative, load_spec, template_spec


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.output)
    if not is_relative(args.output) or not path.resolve().is_relative_to(Path.cwd()):
        print("error: choose a relative path inside the project", file=sys.stderr)
        return 2
    if path.exists() and not args.force:
        print(f"error: {path} already exists; use --force to replace it", file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w" if args.force else "x", encoding="utf-8") as stream:
        json.dump(template_spec(args.template), stream, indent=2)
        stream.write("\n")
    print(f"wrote {path}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        print(f"invalid spec: {exc}", file=sys.stderr)
        return 2
    print(f"valid spec: {len(spec.gates)} gates")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    try:
        spec = load_spec(args.spec)
    except SpecError as exc:
        print(f"invalid spec: {exc}", file=sys.stderr)
        return 2
    summary = run_spec(spec, args.spec, root=args.root)
    markdown_path, html_path = write_reports(summary, args.output_dir)
    if args.junit:
        write_junit(summary, Path(args.junit))
    for result in summary.results:
        mark = "PASS" if result.passed else "FAIL"
        print(f"[{mark}] {result.id}: {result.message}")
    print(f"overall: {'PASS' if summary.passed else 'FAIL'} ({summary.passed_count} passed, {summary.failed_count} failed)")
    print(f"reports: {markdown_path.name} {html_path.name} spec-gate-report.json")
    return summary.exit_code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spec-gate", description="Deterministic verification gates for terminal coding-agent workflows")
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="write a starter spec-gate.json")
    init.add_argument("--template", choices=("python", "node", "generic"), default="python")
    init.add_argument("--output", default="spec-gate.json")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    validate = subparsers.add_parser("validate", help="validate a spec without running gates")
    validate.add_argument("--spec", default="spec-gate.json")
    validate.set_defaults(func=cmd_validate)

    run = subparsers.add_parser("run", help="run all gates and write JSON, Markdown and HTML reports")
    run.add_argument("--spec", default="spec-gate.json")
    run.add_argument("--root", help="repository root for relative paths; defaults to the spec directory")
    run.add_argument("--output-dir", default=".")
    run.add_argument("--junit", help="write JUnit XML")
    run.set_defaults(func=cmd_run)

    diff = subparsers.add_parser("diff", help="compare two JSON run reports")
    diff.add_argument("baseline")
    diff.add_argument("candidate")
    diff.add_argument("--markdown-out")
    diff.add_argument("--html-out")
    diff.set_defaults(func=cmd_diff)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, OSError, OverflowError):
        print("error: invalid data or inaccessible file", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
