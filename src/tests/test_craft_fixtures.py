"""CRAFT conformance fixtures (contracts 0.3.0, vendored in fixtures/craft/): the run record `craft-run/0.1` and the
unit import gate (ADR 0007)."""

import json
import re
from pathlib import Path

import pytest

from agent_gen.orchestrate import run_workflow
from agent_gen.orchestrate.models import RUN_FORMAT, load_workflow

FIX = Path(__file__).parent / "fixtures" / "craft"
RUN_SCHEMA = json.loads((FIX / "orchestration-run.schema.json").read_text())


def schema_errors(value, schema: dict, path: str = "$") -> list[str]:
    """The JSON Schema subset the run-record schema uses (same messages as craft.py's validator)."""
    types = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}
    if "type" in schema:
        allowed = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        is_bool = isinstance(value, bool)
        if not any(isinstance(value, types[t]) and not (is_bool and t == "integer") for t in allowed):
            return [f"{path}: expected {schema['type']}, got {type(value).__name__}"]
    errs = []
    if "const" in schema and value != schema["const"]:
        errs.append(f"{path}: {value!r} is not {schema['const']!r}")
    if isinstance(value, int) and not isinstance(value, bool) and value < schema.get("minimum", value):
        errs.append(f"{path}: {value} is below the minimum {schema['minimum']}")
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
        errs.append(f"{path}: {value!r} does not match {schema['pattern']}")
    if isinstance(value, dict):
        errs += [f"{path}: missing required '{k}'" for k in schema.get("required", []) if k not in value]
        props, extra = schema.get("properties", {}), schema.get("additionalProperties")
        for k, v in value.items():
            if k in props:
                errs += schema_errors(v, props[k], f"{path}.{k}")
            elif isinstance(extra, dict):
                errs += schema_errors(v, extra, f"{path}.{k}")
            elif extra is False:
                errs.append(f"{path}: unexpected property '{k}'")
    if isinstance(value, list) and "items" in schema:
        for i, v in enumerate(value):
            errs += schema_errors(v, schema["items"], f"{path}[{i}]")
    return errs


def test_run_record_is_tagged_and_matches_the_contract(orch_project):
    wf = load_workflow(FIX / "plans" / "valid" / "release-notes-shell.plan.json")
    record = json.loads(json.dumps(run_workflow(wf, project_root=orch_project).to_dict()))
    assert record["format"] == RUN_FORMAT == "craft-run/0.1"
    assert schema_errors(record, RUN_SCHEMA) == []
    assert record["statuses"] == {"collect": "success", "count": "success", "optional-lint": "skipped"}


@pytest.mark.parametrize("path", sorted((FIX / "runs" / "valid").glob("*.json")), ids=lambda p: p.name)
def test_valid_run_fixtures(path):
    assert schema_errors(json.loads(path.read_text()), RUN_SCHEMA) == []


@pytest.mark.parametrize("path", sorted((FIX / "runs" / "invalid").glob("*.run.json")), ids=lambda p: p.name)
def test_invalid_run_fixtures(path):
    expected = path.with_name(path.name.replace(".run.json", ".expected.txt")).read_text().strip()
    assert schema_errors(json.loads(path.read_text()), RUN_SCHEMA) == [expected]


def test_legacy_0_5_0_record_differs_only_by_the_tag():
    legacy = json.loads(next((FIX / "runs" / "legacy").glob("*.json")).read_text())
    assert schema_errors(legacy, RUN_SCHEMA) == ["$: missing required 'format'"]
    assert schema_errors({"format": RUN_FORMAT, **legacy}, RUN_SCHEMA) == []


UNITS = sorted((FIX / "units").glob("*.zip"))


@pytest.mark.parametrize("unit", UNITS, ids=lambda p: p.name)
def test_unit_zips_give_the_expected_gate_report(unit):
    from agent_gen.core.safety import _inspect_zip

    want = json.loads(unit.with_suffix(".gate.json").read_text())
    got = _inspect_zip(unit)
    assert (got["has_manifest"], got["structure_ok"], got["names"]) == (
        want["has_manifest"],
        want["structure_ok"],
        want["names"],
    )
    assert sorted(got["scripts"]) == sorted(want["scripts"])
    assert sorted(got["executable_files"]) == sorted(want["executable_files"])


def test_there_are_unit_fixtures():
    assert len(UNITS) >= 8
