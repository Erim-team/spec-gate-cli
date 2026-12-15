import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from spec_gate_cli.cli import main
from spec_gate_cli.schema import load_spec


@pytest.mark.parametrize("template,command", [
    ("python", ["python -m pytest"]), ("node", ["npm test"]), ("generic", [])
])
def test_template(tmp_path, monkeypatch, template, command):
    monkeypatch.chdir(tmp_path)
    args = ["init", "--template", template]
    assert main(args) == 0
    path = Path("spec-gate.json")
    assert [g.config["command"] for g in load_spec(path).gates if g.type == "command"] == command
    path.write_text("keep")
    assert main(args) == 2
    assert path.read_text() == "keep"
    assert main(args + ["--force"]) == 0
    assert main(args + ["--output", "sub/contract.json"]) == 0
    assert Path("sub/contract.json").read_bytes() == path.read_bytes()


def test_relative_only(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    for path in (str(tmp_path / "absolute"), "../escape", r"C:\example\file"):
        assert main(["init", "--output", path]) == 2
        Path("bad.json").write_text(json.dumps({"gates": [
            {"id": "file", "type": "files_exist", "paths": [path]}]}))
        assert main(["validate", "--spec", "bad.json"]) == 2
    assert str(tmp_path) not in capsys.readouterr().err


def test_junit_and_privacy(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("spec-gate.json").write_text(json.dumps({"gates": [
        {"id": "pwd", "type": "command", "command": "pwd"},
        {"id": "a&b", "type": "files_exist", "paths": ["absent"]},
        {"id": "metric", "type": "json_metric", "file": "absent",
         "json_path": "score", "op": ">=", "value": 1}]}))
    assert main(["run", "--output-dir", str(tmp_path), "--junit", "ci/gates.xml"]) == 1
    root = ET.parse("ci/gates.xml").getroot()
    assert root.tag == "testsuites"
    assert root.find("testsuite").get("tests") == "3"
    assert len(root.findall(".//failure")) == 2
    assert root.findall(".//testcase")[1].get("name") == "a&b"
    assert str(tmp_path) not in capsys.readouterr().out
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert str(tmp_path) not in path.read_text()


@pytest.mark.parametrize("a,b,code,label", [
    (9, 6, 1, "Regression"), (6, 9, 0, "Fixed"), (9, 9, 0, "Stable"), (5, 6, 0, "Stable")
])
def test_round_trip(tmp_path, monkeypatch, a, b, code, label):
    monkeypatch.chdir(tmp_path)
    Path("spec-gate.json").write_text(json.dumps({"gates": [
        {"id": "<score>", "type": "json_metric", "file": "metrics.json",
         "json_path": "score", "op": ">=", "value": 8}]}))
    for name, value in [("base", a), ("next", b)]:
        Path("metrics.json").write_text(json.dumps({"score": value}))
        assert main(["run", "--output-dir", name]) == int(value < 8)
    assert main(["diff", "base/spec-gate-report.json", "next/spec-gate-report.json",
                 "--markdown-out", "diff/d.md", "--html-out", "diff/d.html"]) == code
    for path in Path("diff").iterdir():
        text = path.read_text()
        assert label in text and f"{b-a:+}" in text
        assert "&lt;score&gt;" in text and str(tmp_path) not in text


@pytest.mark.parametrize("rows", [[], [{"id": "a", "passed": "false"}],
                                  [{"id": "a", "passed": True}] * 2,
                                  [{"id": "a", "passed": True, "actual": float("inf")}]])
def test_invalid_report(tmp_path, rows):
    path = tmp_path / "input.json"
    path.write_text(json.dumps({"results": rows}))
    assert main(["diff", str(path), str(path)]) == 2


def test_matches_by_id_and_reports_membership_changes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    for name, ids in [("base", ["old", "first", "second"]), ("next", ["second", "first", "new"])]:
        rows = [{"id": key, "passed": key == "first"} for key in ids]
        Path(name).write_text(json.dumps({"results": rows}))
    assert main(["diff", "base", "next"]) == 0
    log = capsys.readouterr().out
    assert "Added" in log and "Removed" in log and log.count("Stable") == 2
