"""Deterministic gate execution engine."""

from __future__ import annotations

import fnmatch
import json
import math
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .schema import Gate, Spec

DEFAULT_EXCLUDES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
    "dist",
    "build",
}


@dataclass
class GateResult:
    id: str
    type: str
    passed: bool
    duration_s: float
    message: str
    exit_code: int | None = None
    diagnostic: str = ""
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunSummary:
    spec_path: Path
    root: Path
    results: list[GateResult]
    duration_s: float

    @property
    def passed_count(self) -> int:
        return sum(1 for result in self.results if result.passed)

    @property
    def failed_count(self) -> int:
        return len(self.results) - self.passed_count

    @property
    def passed(self) -> bool:
        return self.failed_count == 0

    @property
    def exit_code(self) -> int:
        return 0 if self.passed else 1


def bounded_tail(text: str, limit: int = 4_000) -> str:
    if len(text) <= limit:
        return text
    omitted = len(text) - limit
    return f"[... {omitted} characters omitted ...]\n" + text[-limit:]


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    return path if path.is_absolute() else root / path


def _run_command(gate: Gate, root: Path) -> GateResult:
    command = gate.config["command"]
    timeout = float(gate.config.get("timeout_seconds", 60))
    expected = int(gate.config.get("expected_exit_code", 0))
    workdir = _resolve(root, str(gate.config.get("workdir", "."))).resolve()
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=workdir,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = ""
        if exc.stdout:
            output += exc.stdout if isinstance(exc.stdout, str) else exc.stdout.decode(errors="replace")
        if exc.stderr:
            output += exc.stderr if isinstance(exc.stderr, str) else exc.stderr.decode(errors="replace")
        return GateResult(
            id=gate.id,
            type=gate.type,
            passed=False,
            duration_s=time.monotonic() - started,
            message=f"timed out after {timeout:g}s",
            diagnostic=bounded_tail(output),
            details={"timeout_seconds": timeout},
        )
    output = ""
    if completed.stdout:
        output += "STDOUT:\n" + completed.stdout
    if completed.stderr:
        output += "\nSTDERR:\n" + completed.stderr
    passed = completed.returncode == expected
    try:
        rel_workdir = workdir.relative_to(root).as_posix() or "."
    except ValueError:
        rel_workdir = str(gate.config.get("workdir", "."))
    return GateResult(
        id=gate.id,
        type=gate.type,
        passed=passed,
        duration_s=time.monotonic() - started,
        message=f"exit code {completed.returncode} (expected {expected})",
        exit_code=completed.returncode,
        diagnostic=bounded_tail(output.strip()),
        details={"expected_exit_code": expected, "workdir": rel_workdir},
    )


def _run_files_exist(gate: Gate, root: Path) -> GateResult:
    missing: list[str] = []
    checked: list[str] = []
    for configured in gate.config["paths"]:
        path = _resolve(root, configured)
        checked.append(configured)
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(configured)
    passed = not missing
    return GateResult(
        id=gate.id,
        type=gate.type,
        passed=passed,
        duration_s=0.0,
        message="all required files exist and are non-empty" if passed else f"missing or empty: {', '.join(missing)}",
        details={"paths": checked, "missing": missing},
    )


def _ignored(relative: str, ignore_globs: list[str]) -> bool:
    return any(fnmatch.fnmatch(relative, pattern) or fnmatch.fnmatch(Path(relative).name, pattern) for pattern in ignore_globs)


def _iter_files(root: Path, scan_paths: list[str], ignore_globs: list[str]) -> list[Path]:
    files: list[Path] = []
    for configured in scan_paths:
        base = _resolve(root, configured)
        if base.is_file():
            candidates = [base]
        elif base.is_dir():
            candidates = [p for p in base.rglob("*") if p.is_file()]
        else:
            continue
        for path in candidates:
            try:
                relative = path.relative_to(root).as_posix()
            except ValueError:
                relative = path.as_posix()
            parts = set(Path(relative).parts)
            if parts.intersection(DEFAULT_EXCLUDES) or _ignored(relative, ignore_globs):
                continue
            files.append(path)
    return files


def _run_forbid_patterns(gate: Gate, root: Path) -> GateResult:
    patterns = [re.compile(pattern) for pattern in gate.config["patterns"]]
    scan_paths = [str(p) for p in gate.config.get("scan_paths", ["."])]
    ignore_globs = [str(p) for p in gate.config.get("ignore_globs", [])]
    max_file_bytes = int(gate.config.get("max_file_bytes", 2_000_000))
    matches: list[dict[str, object]] = []
    scanned = 0
    for path in _iter_files(root, scan_paths, ignore_globs):
        try:
            if path.stat().st_size > max_file_bytes:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned += 1
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:
            relative = path.as_posix()
        for line_number, line in enumerate(text.splitlines(), start=1):
            for pattern in patterns:
                if pattern.search(line):
                    matches.append(
                        {
                            "file": relative,
                            "line": line_number,
                            "pattern": pattern.pattern,
                            "snippet": line.strip()[:240],
                        }
                    )
    passed = not matches
    diagnostic = "\n".join(f"{m['file']}:{m['line']}: {m['snippet']}" for m in matches[:30])
    return GateResult(
        id=gate.id,
        type=gate.type,
        passed=passed,
        duration_s=0.0,
        message=f"scanned {scanned} files; {len(matches)} forbidden matches" if not passed else f"scanned {scanned} files; no forbidden matches",
        diagnostic=bounded_tail(diagnostic),
        details={"matches": matches[:100], "scanned_files": scanned},
    )


def _json_path_value(data: Any, dotted: str) -> Any:
    value = data
    for part in dotted.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            raise KeyError(dotted)
    return value


def _run_json_metric(gate: Gate, root: Path) -> GateResult:
    path = _resolve(root, gate.config["file"])
    dotted = gate.config["json_path"]
    op = gate.config["op"]
    threshold = float(gate.config["value"])
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        actual = float(_json_path_value(data, dotted))
        if not math.isfinite(actual):
            raise ValueError
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return GateResult(
            id=gate.id,
            type=gate.type,
            passed=False,
            duration_s=0.0,
            message="metric unavailable",
            details={"file": gate.config["file"], "json_path": dotted},
        )
    if op == ">=":
        passed = actual >= threshold
    elif op == "<=":
        passed = actual <= threshold
    else:
        passed = actual == threshold
    return GateResult(
        id=gate.id,
        type=gate.type,
        passed=passed,
        duration_s=0.0,
        message=f"{dotted}={actual:g}; required {op} {threshold:g}",
        details={"actual": actual, "op": op, "threshold": threshold, "file": gate.config["file"]},
    )


def run_gate(gate: Gate, root: str | Path) -> GateResult:
    root_path = Path(root).resolve()
    started = time.monotonic()
    if gate.type == "command":
        return _run_command(gate, root_path)
    if gate.type == "files_exist":
        result = _run_files_exist(gate, root_path)
    elif gate.type == "forbid_patterns":
        result = _run_forbid_patterns(gate, root_path)
    elif gate.type == "json_metric":
        result = _run_json_metric(gate, root_path)
    else:
        raise ValueError(f"unsupported gate type {gate.type!r}")
    result.duration_s = time.monotonic() - started
    return result


def public_text(text: str, *, free_form: bool = False) -> str:
    """Withhold lines containing host paths, including paths with spaces."""
    # A command can print a path immediately after a flag or arbitrary prefix.
    pattern = r"[/\\]" if free_form else r"(?<![\w.])(?:[A-Za-z]:)?[/\\]"
    return "\n".join(
        "[path omitted]" if re.search(pattern, line) else line
        for line in text.splitlines()
    )


def run_spec(spec: Spec, spec_path: str | Path, root: str | Path | None = None) -> RunSummary:
    path = Path(spec_path).resolve()
    root_path = Path(root).resolve() if root else path.parent
    started = time.monotonic()
    results = [run_gate(gate, root_path) for gate in spec.gates]
    for result in results:
        result.message = public_text(result.message)
        result.diagnostic = public_text(result.diagnostic, free_form=True)
        for match in result.details.get("matches", []):
            for key in ("pattern", "snippet"):
                match[key] = public_text(match[key], free_form=True)
    return RunSummary(spec_path=path, root=root_path, results=results, duration_s=time.monotonic() - started)
