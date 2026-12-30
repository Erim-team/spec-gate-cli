import json
import sys
from pathlib import Path
import pytest

from spec_gate_cli import __version__
from spec_gate_cli.cli import main
from spec_gate_cli.report import render_html, render_markdown, write_reports
from spec_gate_cli.runner import run_spec
from spec_gate_cli.schema import load_spec, validate_mapping


def make_summary(tmp_path):
    spec = validate_mapping(
        {
            "version": 1,
            "gates": [
                {"id": "ok", "type": "command", "command": f"{sys.executable} -c \"print('done')\""},
                {"id": "artifact", "type": "files_exist", "paths": ["artifact.txt"]},
            ],
        }
    )
    (tmp_path / "artifact.txt").write_text("artifact", encoding="utf-8")
    spec_path = tmp_path / "spec-gate.json"
    spec_path.write_text(json.dumps({"version": 1}), encoding="utf-8")
    return run_spec(spec, spec_path, root=tmp_path)


def test_markdown_and_html_reports(tmp_path):
    summary = make_summary(tmp_path)
    markdown = render_markdown(summary)
    html = render_html(summary)
    assert "# spec-gate report" in markdown
    assert "`ok`" in markdown
    assert "✅ PASS" in markdown
    assert "<!doctype html>" in html
    assert "spec-gate report" in html
    assert "PASS" in html
    assert str(tmp_path) not in markdown
    assert str(tmp_path) not in html

    md_path, html_path = write_reports(summary, tmp_path / "reports")
    assert md_path.name == "spec-gate-report.md"
    assert html_path.name == "spec-gate-report.html"
    assert md_path.stat().st_size > 200
    assert html_path.stat().st_size > 1_000


def test_cli_init_validate_and_run(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    spec_path = tmp_path / "spec-gate.json"
    assert main(["init", "--output", spec_path.name]) == 0
    assert spec_path.exists()
    assert main(["validate", "--spec", str(spec_path)]) == 0
    assert "valid spec" in capsys.readouterr().out

    (tmp_path / "README.md").write_text("fixture", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    output_dir = tmp_path / "out"
    assert main(["run", "--spec", str(spec_path), "--root", str(tmp_path), "--output-dir", str(output_dir)]) in {0, 1}
    assert (output_dir / "spec-gate-report.md").exists()
    assert (output_dir / "spec-gate-report.html").exists()


def test_cli_returns_one_for_failed_gate(tmp_path):
    spec_path = tmp_path / "spec-gate.json"
    spec_path.write_text(
        json.dumps({"version": 1, "gates": [{"id": "missing", "type": "files_exist", "paths": ["missing"]}]}),
        encoding="utf-8",
    )
    assert main(["run", "--spec", str(spec_path), "--output-dir", str(tmp_path)]) == 1


def test_cli_returns_two_for_invalid_spec(tmp_path):
    spec_path = tmp_path / "bad.json"
    spec_path.write_text("{}", encoding="utf-8")
    assert main(["validate", "--spec", str(spec_path)]) == 2


def test_cli_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_repository_dogfood_spec_passes(tmp_path):
    repo = Path(__file__).resolve().parents[1]
    spec = load_spec(repo / "examples" / "spec-gate.json")
    summary = run_spec(spec, repo / "examples" / "spec-gate.json", root=repo)
    assert summary.exit_code == 0, [result.message for result in summary.results]
    markdown_path, html_path = write_reports(summary, tmp_path)
    assert "✅ PASS" in markdown_path.read_text(encoding="utf-8")
    assert html_path.exists()
