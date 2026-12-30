# spec-gate-cli

Part of [ERIM Team Open Source](https://erim-team.github.io) · [Repository](https://github.com/erim-team/spec-gate-cli) · [Discussions](https://github.com/erim-team/spec-gate-cli/discussions)

A zero-runtime-dependency verification gate for terminal coding-agent workflows. Define the evidence a change must produce, run deterministic gates, and return a strict exit code that automation can trust.

Built by [ERIM Team](https://www.erim-team.com). Learn about our commercial product, [SpecGuard by ERIM Team](https://specguard.erim-team.com), or email [contact@erim-team.com](mailto:contact@erim-team.com).

## Why terminal agents need a gate

Terminal coding agents can edit quickly, but speed is only useful when the verification loop is explicit. `spec-gate` turns project-specific acceptance checks into a compact contract:

1. run the tests or build command and preserve its exact exit code;
2. verify required deliverables exist and are non-empty;
3. scan for forbidden hygiene or leak patterns before they leave the workspace;
4. assert numeric metrics written by a benchmark or evaluation job.

Run the same checks after each edit by a terminal coding agent and in CI. Both workflows use the same spec and exit codes.

## Install

```bash
python -m pip install -e .
```

No third-party runtime dependencies are installed. For development:

```bash
python -m pip install -e '.[dev]'
pytest
```

## Quick start

```bash
# Create a starter contract.
spec-gate init

# Validate without executing commands.
spec-gate validate --spec spec-gate.json

# Run every gate and write Markdown + HTML reports.
spec-gate run --spec spec-gate.json --output-dir artifacts
```

The exit code is strict:

- `0` — every gate passed;
- `1` — at least one gate failed;
- `2` — the spec itself is invalid or a CLI input error occurred.

## Gate types

### `command`

Runs a shell command synchronously with a timeout. The report records stdout/stderr tails and the exact process exit code. Free-form lines containing slashes or backslashes are withheld to avoid publishing host paths.

```json
{
  "id": "tests",
  "type": "command",
  "command": "python -m pytest",
  "timeout_seconds": 120,
  "expected_exit_code": 0
}
```

### `files_exist`

Checks that required deliverables are files and non-empty.

```json
{
  "id": "deliverables",
  "type": "files_exist",
  "paths": ["README.md", "dist/report.html"]
}
```

### `forbid_patterns`

Scans text files with regular expressions. Use it for secrets, private endpoints, debug leftovers, or project-specific hygiene rules.

```json
{
  "id": "hygiene",
  "type": "forbid_patterns",
  "patterns": ["BEGIN\\s+PRIVATE\\s+KEY", "debugger\\s*;"],
  "scan_paths": ["src", "scripts"],
  "ignore_globs": ["*.lock", "fixtures/**"]
}
```

### `json_metric`

Reads a numeric value from a JSON file using a dotted path and compares it with `>=`, `<=`, or `==`.

```json
{
  "id": "coverage",
  "type": "json_metric",
  "file": "artifacts/metrics.json",
  "json_path": "coverage.percent",
  "op": ">=",
  "value": 90
}
```

## Reports

In v0.2.0, choose a starter with `spec-gate init --template python|node|generic`.
Python is the default. Node runs `npm test`. Generic skips the test command.
Use a relative `--output` inside the project and `--force` to replace an existing file.
Review shell commands before running a spec. Use relative paths for gate inputs and working directories.

Each run writes three files:

- `spec-gate-report.json` for comparisons, with one `id`, boolean `passed`, and optional numeric `actual` per entry in `results`;
- `spec-gate-report.md` for pull requests and issue comments;
- `spec-gate-report.html` as a self-contained dark report with structured details and bounded diagnostics.

A dogfooded example report is kept at [`docs/examples/sample-report.md`](docs/examples/sample-report.md).

### Compare two runs

```bash
spec-gate run --output-dir before
# Make a change and refresh any benchmark fixtures.
spec-gate run --output-dir after --junit after/gates.xml
# Run this step even if the candidate failed.
spec-gate diff before/spec-gate-report.json after/spec-gate-report.json \
  --markdown-out change.md --html-out change.html
```

JUnit XML includes one test case per gate. Keep the run exit code for CI.
The diff matches by gate ID and returns 1 on PASS → FAIL, 2 on input errors,
and 0 otherwise. Added, removed and already failing gates appear separately.
Deltas are candidate minus baseline. Keep IDs and metric units consistent.

[Sample comparison](docs/examples/sample-diff.md) · [Standalone HTML](docs/examples/sample-diff.html)

## Dogfood the repository

```bash
spec-gate run --spec examples/spec-gate.json --root . --output-dir docs/examples
```

The example validates repository files, scans source and tests for a deliberately uncommon forbidden token, checks a metric fixture, and runs a portable Python smoke command.

## Design constraints

- Python standard library only at runtime;
- deterministic, synchronous execution;
- bounded diagnostic tails rather than hidden failures;
- no network access and no implicit repository mutation;
- machine-friendly exit codes plus human-friendly reports.

## License

MIT © 2026 ERIM Team / Jerry Li
