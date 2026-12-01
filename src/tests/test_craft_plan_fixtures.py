"""CRAFT conformance fixtures (contracts 0.2.0, vendored in fixtures/craft/): plans `craft-plan/0.1`.

`orchestrate validate` accepts every plans/valid/* and rejects every plans/invalid/* with the message in its
*.expected.txt. plans/undecided/* are cases the contract does not settle yet and are not asserted here.
"""

from pathlib import Path

import pytest
from click.testing import CliRunner

from agent_gen.cli import cli

PLANS = Path(__file__).parent / "fixtures" / "craft" / "plans"


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()
    for args in (["--quiet", "init"], ["--quiet", "orchestrate", "init"]):
        r = runner.invoke(cli, args)
        assert r.exit_code == 0, r.output
    return runner


def _validate(runner, plan: Path):
    return runner.invoke(cli, ["orchestrate", "validate", str(plan.resolve())])


@pytest.mark.parametrize("plan", sorted((PLANS / "valid").glob("*.plan.json")), ids=lambda p: p.name)
def test_valid_plans_validate(project, plan):
    r = _validate(project, plan)
    assert r.exit_code == 0, r.output


@pytest.mark.parametrize("plan", sorted((PLANS / "invalid").glob("*.plan.json")), ids=lambda p: p.name)
def test_invalid_plans_are_rejected_with_the_expected_message(project, plan):
    expected = plan.with_name(plan.name.replace(".plan.json", ".expected.txt")).read_text().strip()
    r = _validate(project, plan)
    assert r.exit_code != 0, r.output
    assert expected in r.output
