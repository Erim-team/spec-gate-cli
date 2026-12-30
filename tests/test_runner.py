import json
import sys

from spec_gate_cli.runner import run_gate, run_spec
from spec_gate_cli.schema import validate_mapping


def gate(gate_id, gate_type, **config):
    data = {"version": 1, "gates": [{"id": gate_id, "type": gate_type, **config}]}
    return validate_mapping(data).gates[0]


def test_command_gate_passes_and_preserves_exact_exit_code(tmp_path):
    command = f"{sys.executable} -c \"import sys; sys.exit(7)\""
    result = run_gate(gate("seven", "command", command=command, expected_exit_code=7), tmp_path)
    assert result.passed is True
    assert result.exit_code == 7
    assert "exit code 7" in result.message


def test_command_gate_fails_on_unexpected_exit_code_and_keeps_output(tmp_path):
    command = f"{sys.executable} -c \"import sys; print('visible-tail'); sys.exit(3)\""
    result = run_gate(gate("three", "command", command=command), tmp_path)
    assert result.passed is False
    assert result.exit_code == 3
    assert "visible-tail" in result.diagnostic


def test_command_gate_timeout_is_failure(tmp_path):
    command = f"{sys.executable} -c \"import time; time.sleep(2)\""
    result = run_gate(gate("slow", "command", command=command, timeout_seconds=0.2), tmp_path)
    assert result.passed is False
    assert result.exit_code is None
    assert "timed out" in result.message


def test_files_exist_pass_and_fail(tmp_path):
    (tmp_path / "present.txt").write_text("content", encoding="utf-8")
    passing = run_gate(gate("files", "files_exist", paths=["present.txt"]), tmp_path)
    failing = run_gate(gate("files", "files_exist", paths=["present.txt", "absent.txt"]), tmp_path)
    assert passing.passed is True
    assert failing.passed is False
    assert "absent.txt" in failing.message


def test_forbid_patterns_detects_match_and_honors_ignore_globs(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "bad.py").write_text("marker = 'SAMPLE_MARKER'\n", encoding="utf-8")
    (source / "ignored.txt").write_text("SAMPLE_MARKER\n", encoding="utf-8")
    scan = gate(
        "scan",
        "forbid_patterns",
        patterns=["SAMPLE_MARKER"],
        scan_paths=["src"],
        ignore_globs=["ignored.txt"],
    )
    result = run_gate(scan, tmp_path)
    assert result.passed is False
    assert "bad.py:1" in result.diagnostic
    assert "ignored.txt" not in result.diagnostic


def test_forbid_patterns_passes_clean_tree(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "clean.py").write_text("value = 1\n", encoding="utf-8")
    result = run_gate(gate("scan", "forbid_patterns", patterns=["SAMPLE_MARKER"], scan_paths=["src"]), tmp_path)
    assert result.passed is True
    assert result.details["scanned_files"] == 1


def test_json_metric_thresholds(tmp_path):
    (tmp_path / "metrics.json").write_text(json.dumps({"coverage": {"percent": 91.5}}), encoding="utf-8")
    common = {"file": "metrics.json", "json_path": "coverage.percent", "value": 90}
    assert run_gate(gate("metric", "json_metric", **common, op=">="), tmp_path).passed is True
    assert run_gate(gate("metric", "json_metric", **common, op="<="), tmp_path).passed is False
    assert run_gate(gate("metric", "json_metric", **{**common, "value": 91.5}, op="=="), tmp_path).passed is True


def test_run_spec_overall_exit_code(tmp_path):
    spec = validate_mapping(
        {
            "version": 1,
            "gates": [
                {"id": "ok", "type": "command", "command": f"{sys.executable} -c \"pass\""},
                {"id": "missing", "type": "files_exist", "paths": ["missing.txt"]},
            ],
        }
    )
    spec_path = tmp_path / "spec-gate.json"
    spec_path.write_text("{}", encoding="utf-8")
    summary = run_spec(spec, spec_path, root=tmp_path)
    assert summary.passed_count == 1
    assert summary.failed_count == 1
    assert summary.exit_code == 1
