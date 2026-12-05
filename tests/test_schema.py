import json

import pytest

from spec_gate_cli.schema import SpecError, load_spec, validate_mapping


def valid_spec():
    return {
        "version": 1,
        "gates": [
            {"id": "smoke", "type": "command", "command": "printf ok"},
            {"id": "files", "type": "files_exist", "paths": ["README.md"]},
            {"id": "scan", "type": "forbid_patterns", "patterns": ["abc"]},
            {"id": "metric", "type": "json_metric", "file": "m.json", "json_path": "a.b", "op": ">=", "value": 1},
        ],
    }


def test_validate_accepts_all_four_gate_types():
    spec = validate_mapping(valid_spec())
    assert spec.version == 1
    assert [gate.type for gate in spec.gates] == ["command", "files_exist", "forbid_patterns", "json_metric"]


def test_load_spec_from_disk(tmp_path):
    path = tmp_path / "spec-gate.json"
    path.write_text(json.dumps(valid_spec()), encoding="utf-8")
    assert len(load_spec(path).gates) == 4


@pytest.mark.parametrize(
    "mutation,message",
    [
        (lambda d: d.update({"version": 2}), "version"),
        (lambda d: d["gates"][0].update({"type": "unknown"}), "type"),
        (lambda d: d["gates"][0].pop("command"), "command"),
        (lambda d: d["gates"][1].update({"paths": []}), "paths"),
        (lambda d: d["gates"][2].update({"patterns": []}), "patterns"),
        (lambda d: d["gates"][3].update({"op": "!="}), "op"),
    ],
)
def test_validate_rejects_malformed_specs(mutation, message):
    data = valid_spec()
    mutation(data)
    with pytest.raises(SpecError, match=message):
        validate_mapping(data)


def test_duplicate_gate_ids_are_rejected():
    data = valid_spec()
    data["gates"][1]["id"] = "smoke"
    with pytest.raises(SpecError, match="duplicate"):
        validate_mapping(data)
