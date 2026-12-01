"""Backend choice for canonical-plan checks (orchestrate/rust_core.py, CRAFT ADR 0006 R1)."""

import json
import sys
from pathlib import Path

import pytest

from agent_gen.orchestrate import load_workflow, rust_core, validate_workflow_data

PLANS = sorted((Path(__file__).parent / "fixtures" / "craft" / "plans").glob("*/*.plan.json"))


@pytest.fixture
def no_rust(monkeypatch):
    monkeypatch.setitem(sys.modules, "craft_contracts", None)  # makes `import craft_contracts` raise ImportError


def test_python_when_asked(monkeypatch):
    monkeypatch.setenv(rust_core.ENV, "python")
    assert rust_core.backend() == "python"
    assert rust_core.plan_issues({"version": "craft-plan/0.1"}) is None


def test_auto_falls_back_to_python_without_the_module(monkeypatch, no_rust):
    monkeypatch.delenv(rust_core.ENV, raising=False)
    assert rust_core.backend() == "python"


def test_rust_required_but_missing_is_an_error(monkeypatch, no_rust):
    monkeypatch.setenv(rust_core.ENV, "rust")
    with pytest.raises(RuntimeError, match="not installed"):
        rust_core.backend()


def test_unknown_choice_is_an_error(monkeypatch):
    monkeypatch.setenv(rust_core.ENV, "go")
    with pytest.raises(ValueError, match="use one of"):
        rust_core.backend()


def test_a_core_for_another_format_is_not_used(monkeypatch):
    class Future:
        PLAN_FORMAT = "craft-plan/0.2"

    monkeypatch.setitem(sys.modules, "craft_contracts", Future)
    monkeypatch.setenv(rust_core.ENV, "auto")
    assert rust_core.backend() == "python"
    monkeypatch.setenv(rust_core.ENV, "rust")
    with pytest.raises(RuntimeError, match=r"craft-plan/0\.2"):
        rust_core.backend()


def test_af_workflow_files_never_go_to_rust(monkeypatch):
    class Boom:
        PLAN_FORMAT = "craft-plan/0.1"

        @staticmethod
        def validate_plan(_):
            raise AssertionError("af-workflow data must stay on the Python checks")

    monkeypatch.setitem(sys.modules, "craft_contracts", Boom)
    monkeypatch.setenv(rust_core.ENV, "rust")
    assert validate_workflow_data({"name": "x", "steps": [{"id": "a", "type": "shell", "command": "true"}]}) == []


@pytest.mark.parametrize("plan", PLANS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_rust_and_python_backends_give_the_same_verdict(plan, monkeypatch):
    pytest.importorskip("craft_contracts")
    data = json.loads(plan.read_text())
    monkeypatch.setenv(rust_core.ENV, "python")
    py = validate_workflow_data(data)
    monkeypatch.setenv(rust_core.ENV, "rust")
    rs = validate_workflow_data(data)
    assert (not py) == (not rs), (py, rs)
    assert plan.parent.name != "valid" or not rs
    if plan.parent.name == "valid":
        load_workflow(plan)  # the load path goes through the Rust core too
    elif plan.parent.name == "invalid":
        with pytest.raises(ValueError):
            load_workflow(plan)
