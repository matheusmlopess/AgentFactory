"""Rust core (crates/craft-contracts) vs this package: same verdicts and messages on every CRAFT plan fixture.

Skipped unless the `craft_contracts` module is installed (`maturin develop -m crates/craft-contracts/Cargo.toml`);
CI's rust workflow builds and runs it.
"""

import json
from pathlib import Path

import pytest

from agent_gen.orchestrate.models import validate_workflow_data

cc = pytest.importorskip("craft_contracts")
PLANS = sorted((Path(__file__).parent / "fixtures" / "craft" / "plans").glob("*/*.plan.json"))


@pytest.mark.parametrize("plan", PLANS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_rust_and_python_agree(plan):
    data = json.loads(plan.read_text())
    py, rs = validate_workflow_data(data), cc.validate_plan(json.dumps(data))
    assert (not py) == (not rs), (py, rs)
    assert all(any(p in r or r in p for r in rs) for p in py), (py, rs)


def test_formats():
    assert (cc.PLAN_FORMAT, cc.RUN_FORMAT) == ("craft-plan/0.1", "craft-run/0.1")
