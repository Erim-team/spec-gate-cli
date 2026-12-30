# Changelog

## v0.2.1 — 2026-12-30

- Aligned the package version and CLI `--version` output with the release tag.

## v0.2.0

- Added Python, Node and generic starters, JSON run reports, and optional JUnit XML.
- Added gate-by-gate diffs with metric deltas, Markdown and HTML output, and exit code 1 on regressions.
- Restricted starter destinations and configured gate paths to relative paths.

## v0.1.0 — 2026-12-06

### Added
- Zero-runtime-dependency deterministic verification gate CLI (`spec-gate`) for terminal coding agents and CI pipelines.
- Four deterministic gate types: `command` (exact exit-code preservation with timeout & bounded tail capture), `files_exist`, `forbid_patterns` (regex hygiene/leak scan with ignore globs), and `json_metric` threshold assertions.
- Relative-path Markdown (`spec-gate-report.md`) and self-contained dark HTML (`spec-gate-report.html`) evidence reporters that never leak host absolute paths.
- `spec-gate` CLI with `init`, `validate`, `run`, and `-V/--version`.
- Comprehensive pytest suite, dogfooding example spec, and GitHub Actions CI workflow.
