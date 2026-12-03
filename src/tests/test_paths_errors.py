"""Clear errors when a command runs outside a project, or names an agent that isn't there.

User testing (CRAFT docs/user-tests, F-7/F-8): `audit`/`wrap` run one folder too high printed a FileNotFoundError
traceback, and `deploy` there silently created a bare .ai/agents/. Also F-2 (`wrap --out` into a new folder) and F-6
(`import` of a file that isn't a ZIP).
"""

import pytest
from click.testing import CliRunner

from agent_gen.cli import cli


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """~/uat-like: a plain folder with projects p1 (has demo-agent) and p2 (empty) below it."""
    runner = CliRunner()
    for name in ("p1", "p2"):
        (tmp_path / name).mkdir()
        assert runner.invoke(cli, ["init", "--project-root", str(tmp_path / name)]).exit_code == 0
    assert runner.invoke(cli, ["deploy", "demo-agent", "--project-root", str(tmp_path / "p1")]).exit_code == 0
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("command", [["audit", "demo-agent"], ["wrap", "demo-agent"], ["describe", "demo-agent"]])
def test_wrong_folder_names_the_projects_below(workspace, command):
    r = CliRunner().invoke(cli, command)
    assert r.exit_code == 1
    assert isinstance(r.exception, SystemExit)  # a click error, not a crash
    assert "is not an AgentFactory project" in r.output
    assert "p1 (has demo-agent)" in r.output and "p2" in r.output
    assert "cd p1" in r.output and "agentfactory-gen init" in r.output


def test_inside_an_agent_folder_points_at_the_project_above(workspace, monkeypatch):
    monkeypatch.chdir(workspace / "p1" / ".ai" / "agents" / "demo-agent")
    r = CliRunner().invoke(cli, ["audit", "demo-agent"])
    assert r.exit_code == 1
    assert f"You are inside the project at {workspace / 'p1'}" in r.output


def test_deploy_outside_a_project_creates_nothing(workspace):
    r = CliRunner().invoke(cli, ["deploy", "stray"])
    assert r.exit_code == 1 and "is not an AgentFactory project" in r.output
    assert not (workspace / ".ai").exists()


def test_import_outside_a_project_is_refused_before_reading_the_bundle(workspace):
    r = CliRunner().invoke(cli, ["import", str(workspace / "missing.zip")])
    assert r.exit_code == 1 and "is not an AgentFactory project" in r.output
    assert not (workspace / ".ai").exists()


def test_a_misspelled_agent_lists_the_agents_that_exist(workspace, monkeypatch):
    monkeypatch.chdir(workspace / "p1")
    r = CliRunner().invoke(cli, ["audit", "demo-agnet"])
    assert r.exit_code == 1
    assert "no agent 'demo-agnet'" in r.output and "Agents here: demo-agent." in r.output


def test_an_empty_project_says_how_to_create_an_agent(workspace, monkeypatch):
    monkeypatch.chdir(workspace / "p2")
    r = CliRunner().invoke(cli, ["wrap", "demo-agent"])
    assert r.exit_code == 1 and "agentfactory-gen deploy <name>" in r.output


def test_the_legacy_agents_layout_still_resolves(tmp_path, monkeypatch):
    legacy = tmp_path / "agents" / "old"
    legacy.mkdir(parents=True)
    (legacy / "agent-manifest.json").write_text('{"name": "old", "version": "1.0.0", "resources": {}}')
    monkeypatch.chdir(tmp_path)
    r = CliRunner().invoke(cli, ["describe", "old", "--desc", "still works"])
    assert r.exit_code == 0, r.output


def test_wrap_creates_a_new_out_folder(workspace, monkeypatch):
    monkeypatch.chdir(workspace / "p1")
    out = workspace / "new" / "dist"
    r = CliRunner().invoke(cli, ["wrap", "demo-agent", "--out", str(out)])
    assert r.exit_code == 0, r.output
    assert (out / "demo-agent-v1.0.0.zip").is_file()


def test_importing_a_file_that_is_not_a_zip_is_a_clean_error(workspace, monkeypatch):
    fake = workspace / "fake.zip"
    fake.write_text("nope")
    monkeypatch.chdir(workspace / "p2")
    r = CliRunner().invoke(cli, ["import", str(fake)])
    assert r.exit_code == 1
    assert "is not a Portable Unit ZIP" in r.output
    assert isinstance(r.exception, SystemExit)  # a click error, not a crash
