# spec-gate report

- **Overall:** ✅ PASS
- **Generated:** 2026-12-05 01:37:36 UTC
- **Spec:** `examples/spec-gate.json`
- **Root:** `spec-gate-cli`
- **Duration:** 0.027s
- **Gates:** 4 passed / 0 failed

| Gate | Type | Result | Duration | Message |
| --- | --- | --- | ---: | --- |
| `python-smoke` | `command` | **PASS** | 0.026s | exit code 0 (expected 0) |
| `repository-deliverables` | `files_exist` | **PASS** | 0.000s | all required files exist and are non-empty |
| `debug-leak-scan` | `forbid_patterns` | **PASS** | 0.002s | scanned 14 files; no forbidden matches |
| `benchmark-accuracy` | `json_metric` | **PASS** | 0.000s | benchmark.accuracy=0.975; required >= 0.95 |

## Diagnostics

### `python-smoke` — PASS

- Exit code: `0`
- Details: `{'expected_exit_code': 0, 'workdir': '.'}`

```text
STDOUT:
{"smoke": true}
```

### `repository-deliverables` — PASS

- Details: `{'paths': ['README.md', 'pyproject.toml', 'LICENSE', 'examples/spec-gate.json'], 'missing': []}`
No additional diagnostic output.

### `debug-leak-scan` — PASS

- Details: `{'matches': [], 'scanned_files': 14}`
No additional diagnostic output.

### `benchmark-accuracy` — PASS

- Details: `{'actual': 0.975, 'op': '>=', 'threshold': 0.95, 'file': 'examples/metrics.json'}`
No additional diagnostic output.
