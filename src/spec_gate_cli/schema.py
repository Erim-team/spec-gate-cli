"""Validated dataclass schema for ``spec-gate.json`` files."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GATE_TYPES = {"command", "files_exist", "forbid_patterns", "json_metric"}


@dataclass(frozen=True)
class Gate:
    """One deterministic verification gate."""

    id: str
    type: str
    config: dict[str, Any]


@dataclass(frozen=True)
class Spec:
    """A complete spec-gate definition."""

    version: int
    gates: tuple[Gate, ...]


class SpecError(ValueError):
    """Raised when a spec file is malformed."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SpecError(message)


def validate_mapping(data: Any) -> Spec:
    """Validate a decoded JSON object and return its dataclass representation."""

    _require(isinstance(data, dict), "spec root must be a JSON object")
    version = data.get("version", 1)
    _require(isinstance(version, int) and version == 1, "spec version must be integer 1")
    raw_gates = data.get("gates")
    _require(isinstance(raw_gates, list) and bool(raw_gates), "spec must contain a non-empty gates array")

    gates: list[Gate] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_gates):
        where = f"gates[{index}]"
        _require(isinstance(raw, dict), f"{where} must be an object")
        gate_id = raw.get("id")
        gate_type = raw.get("type")
        _require(isinstance(gate_id, str) and bool(gate_id.strip()), f"{where}.id must be a non-empty string")
        _require(gate_id not in seen, f"duplicate gate id {gate_id!r}")
        seen.add(gate_id)
        _require(gate_type in GATE_TYPES, f"{where}.type must be one of {sorted(GATE_TYPES)}")
        config = {key: value for key, value in raw.items() if key not in {"id", "type"}}

        if gate_type == "command":
            _require(isinstance(config.get("command"), str) and bool(config["command"].strip()), f"{where}.command is required")
            timeout = config.get("timeout_seconds", 60)
            _require(isinstance(timeout, (int, float)) and timeout > 0, f"{where}.timeout_seconds must be positive")
        elif gate_type == "files_exist":
            paths = config.get("paths")
            _require(isinstance(paths, list) and all(isinstance(p, str) and p for p in paths), f"{where}.paths must be a string array")
            _require(bool(paths), f"{where}.paths must not be empty")
        elif gate_type == "forbid_patterns":
            patterns = config.get("patterns")
            _require(isinstance(patterns, list) and all(isinstance(p, str) and p for p in patterns), f"{where}.patterns must be a string array")
            _require(bool(patterns), f"{where}.patterns must not be empty")
        elif gate_type == "json_metric":
            _require(isinstance(config.get("file"), str) and bool(config["file"]), f"{where}.file is required")
            _require(isinstance(config.get("json_path"), str) and bool(config["json_path"]), f"{where}.json_path is required")
            _require(config.get("op") in {">=", "<=", "=="}, f"{where}.op must be >=, <=, or ==")
            _require(isinstance(config.get("value"), (int, float)) and not isinstance(config.get("value"), bool), f"{where}.value must be numeric")
        gates.append(Gate(id=gate_id.strip(), type=str(gate_type), config=config))
    return Spec(version=version, gates=tuple(gates))


def load_spec(path: str | Path) -> Spec:
    """Load and validate ``spec-gate.json``."""

    spec_path = Path(path)
    try:
        data = json.loads(spec_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SpecError(f"cannot read spec file: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SpecError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    return validate_mapping(data)


def template_spec() -> dict[str, Any]:
    """Return a useful starter spec for ``spec-gate init``."""

    return {
        "version": 1,
        "gates": [
            {
                "id": "tests",
                "type": "command",
                "command": "python -m pytest",
                "timeout_seconds": 120,
                "expected_exit_code": 0,
            },
            {
                "id": "deliverables",
                "type": "files_exist",
                "paths": ["README.md", "pyproject.toml"],
            },
            {
                "id": "hygiene",
                "type": "forbid_patterns",
                "patterns": ["TODO\\s*FIXME", "BEGIN\\s+PRIVATE\\s+KEY"],
                "scan_paths": ["src", "tests"],
                "ignore_globs": ["*.lock"],
            },
        ],
    }
