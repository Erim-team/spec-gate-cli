"""Command-line interface for spec-gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .report import write_reports
from .runner import run_spec
from .schema import SpecError, load_spec, template_spec


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.output)
    if path.exists() and not args.force:
        print(f"error: {path} already exists; use --force to replace it", file=sys.stderr)
        return 2
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(template_spec(), indent=2) + "\n", encoding="utf-8")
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
    for result in summary.results:
        mark = "PASS" if result.passed else "FAIL"
        print(f"[{mark}] {result.id}: {result.message}")
    print(f"overall: {'PASS' if summary.passed else 'FAIL'} ({summary.passed_count} passed, {summary.failed_count} failed)")
    print(f"reports: {markdown_path} {html_path}")
    return summary.exit_code


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spec-gate", description="Deterministic verification gates for terminal coding-agent workflows")
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="write a starter spec-gate.json")
    init.add_argument("--output", default="spec-gate.json")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)

    validate = subparsers.add_parser("validate", help="validate a spec without running gates")
    validate.add_argument("--spec", default="spec-gate.json")
    validate.set_defaults(func=cmd_validate)

    run = subparsers.add_parser("run", help="run all gates and write Markdown/HTML reports")
    run.add_argument("--spec", default="spec-gate.json")
    run.add_argument("--root", help="repository root for relative paths; defaults to the spec directory")
    run.add_argument("--output-dir", default=".")
    run.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
