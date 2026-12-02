"""The Rust core compiled into agent_gen (agent_gen._contracts, CRAFT ADR 0006 R2) on the CRAFT conformance fixtures."""

import json
import sys
from pathlib import Path

import pytest

from agent_gen.orchestrate import load_workflow, run_workflow, rust_core, validate_workflow_data
from agent_gen.orchestrate.models import RUN_FORMAT

CRAFT = Path(__file__).parent / "fixtures" / "craft"
PLANS = sorted((CRAFT / "plans").glob("*/*.plan.json"))
RUNS = sorted((CRAFT / "runs").glob("*/*.run.json"))


def _expected(path: Path) -> list[str]:
    exp = path.with_name(path.name.split(".")[0] + ".expected.txt")
    return [line for line in exp.read_text().splitlines() if line.strip()] if exp.exists() else []


def test_the_core_is_built_into_the_package():
    core = rust_core.core()
    assert core.__name__ == "agent_gen._contracts"
    assert (core.PLAN_FORMAT, core.RUN_FORMAT) == ("craft-plan/0.1", RUN_FORMAT)


def test_a_missing_core_is_a_clear_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "agent_gen._contracts", None)  # makes the import raise ImportError
    monkeypatch.delattr("agent_gen._contracts", raising=False)
    with pytest.raises(RuntimeError, match="pip install -e"):
        rust_core.plan_issues({})


def test_a_core_for_another_format_is_refused(monkeypatch):
    class Future:
        PLAN_FORMAT = "craft-plan/0.2"

    monkeypatch.setitem(sys.modules, "agent_gen._contracts", Future)
    monkeypatch.delattr("agent_gen._contracts", raising=False)
    with pytest.raises(RuntimeError, match=r"craft-plan/0\.2"):
        rust_core.core()


def test_af_workflow_files_never_go_to_rust(monkeypatch):
    class Boom:
        PLAN_FORMAT = "craft-plan/0.1"

        @staticmethod
        def validate_plan(_):
            raise AssertionError("af-workflow data is checked by Workflow.from_dict")

    monkeypatch.setitem(sys.modules, "agent_gen._contracts", Boom)
    monkeypatch.delattr("agent_gen._contracts", raising=False)
    assert validate_workflow_data({"name": "x", "steps": [{"id": "a", "type": "shell", "command": "true"}]}) == []


@pytest.mark.parametrize("plan", PLANS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_plan_fixtures(plan):
    issues = validate_workflow_data(json.loads(plan.read_text()))
    kind = plan.parent.name
    if kind == "valid":
        assert issues == []
        load_workflow(plan)
    elif kind == "invalid":
        assert issues and all(any(e in i for i in issues) for e in _expected(plan)), (issues, _expected(plan))
        with pytest.raises(ValueError):
            load_workflow(plan)
    else:  # undecided: the contract doesn't say yet (CRAFT contracts 0.3.0); only check it doesn't crash
        assert isinstance(issues, list)


@pytest.mark.parametrize("run", RUNS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_run_fixtures(run):
    issues = rust_core.run_issues(json.loads(run.read_text()))
    if run.parent.name == "valid":
        assert issues == []
    elif run.parent.name == "invalid":
        assert issues and all(any(e in i for i in issues) for e in _expected(run)), (issues, _expected(run))
    else:  # legacy: the untagged 0.5.0 shape, which differs only by the missing format tag
        assert issues == ["$: missing required 'format'"]


def test_the_records_we_write_are_valid_craft_runs(orch_project):
    plan = json.loads((CRAFT / "plans" / "valid" / "release-notes-shell.plan.json").read_text())
    path = orch_project / "notes.plan.json"
    path.write_text(json.dumps(plan))
    result = run_workflow(load_workflow(path), project_root=orch_project)
    assert rust_core.run_issues(result.to_dict()) == []
