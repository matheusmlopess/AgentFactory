"""Vendor-neutral adapters (#240): the catalogue, `init --adapters`, `adapter add/remove/list`, shared files.

conftest's AGENTFACTORY_ADAPTERS is cleared for this module, so `init` here shows the real default.
"""

import json
import os
from pathlib import Path

import pytest
from click.testing import CliRunner

from agent_gen.cli import cli
from agent_gen.core import adapters


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))  # no user catalogue unless a test writes one
    return tmp_path


def run(*args):
    r = CliRunner().invoke(cli, list(args))
    assert r.exit_code == 0, r.output
    return r


def recorded():
    return json.loads(Path(".ai/agent-manifest.json").read_text())["adapters"]


def test_init_default_is_only_the_vendor_neutral_agents_md(project):
    run("init")
    assert recorded() == ["agents-md"]
    assert os.readlink("AGENTS.md") == ".ai/adapters/agents-md/brief.md"
    for absent in ("CLAUDE.md", "GEMINI.md", "CODEX.md", ".claude", ".codex", ".gemini", ".agents"):
        assert not Path(absent).exists() and not Path(absent).is_symlink(), absent
    assert sorted(p.name for p in Path(".ai/adapters").iterdir() if p.is_dir()) == ["agents-md"]


def test_the_brief_is_compiled_from_agentfactory_md(project):
    run("init")
    Path(".ai/AgentFactory.md").write_text("# Project\n\nWe ship widgets.\n\n<!-- @agent-registry:start -->\n")
    run("brief")
    assert "We ship widgets." in Path("AGENTS.md").read_text()


def test_init_with_named_adapters_creates_exactly_those(project):
    run("init", "--adapters", "claude,kimi")
    assert recorded() == ["claude", "kimi"]
    assert os.readlink("CLAUDE.md") == ".ai/adapters/claude/brief.md"
    assert os.readlink("AGENTS.md") == ".ai/adapters/kimi/brief.md"
    assert os.readlink(".claude") == ".ai/adapters/claude"
    assert not Path("GEMINI.md").exists()


def test_init_none_and_env_default(project, monkeypatch):
    run("init", "--adapters", "none")
    assert recorded() == [] and not Path("AGENTS.md").exists()
    other = project / "other"
    other.mkdir()
    monkeypatch.setenv("AGENTFACTORY_ADAPTERS", "qwen")
    run("init", "--project-root", str(other))
    assert (other / "QWEN.md").is_symlink()


def test_unknown_adapter_lists_the_catalogue(project):
    r = CliRunner().invoke(cli, ["init", "--adapters", "nope"])
    assert r.exit_code == 1
    assert "unknown adapter 'nope'" in r.output and "agents-md" in r.output and "kimi" in r.output


def test_aliases_resolve(project):
    run("init", "--adapters", "claude-code,kimi-cli,agy")
    assert recorded() == ["claude", "kimi", "antigravity"]  # as given; `active()` returns catalogue order


@pytest.mark.parametrize(
    ("adapter", "path", "front"),
    [
        ("cursor", ".cursor/rules/agentfactory.mdc", "alwaysApply: true"),
        ("windsurf", ".windsurf/rules/agentfactory.md", "trigger: always_on"),
        ("copilot", ".github/copilot-instructions.md", None),
        ("cline", ".clinerules/agentfactory.md", None),
    ],
)
def test_copy_mode_tools_get_a_generated_file(project, adapter, path, front):
    run("init")
    run("adapter", "add", adapter)
    target = Path(path)
    assert target.is_file() and not target.is_symlink()
    text = target.read_text()
    assert adapters.GENERATED_MARK in text
    if front:
        assert text.startswith("---\n") and front in text.split("---\n")[1]


def test_aider_gets_its_conventions_file_and_config(project):
    run("init", "--adapters", "aider")
    assert os.readlink("CONVENTIONS.md") == ".ai/adapters/aider/brief.md"
    assert Path(".aider.conf.yml").read_text() == "read: CONVENTIONS.md\n"


def test_your_own_files_are_never_clobbered(project):
    Path("CLAUDE.md").write_text("mine\n")
    Path(".github").mkdir()
    Path(".github/copilot-instructions.md").write_text("mine too\n")
    run("init", "--adapters", "claude,copilot")
    assert Path("CLAUDE.md").read_text() == "mine\n"
    assert Path(".github/copilot-instructions.md").read_text() == "mine too\n"


def test_the_named_adapter_takes_over_agents_md_and_gives_it_back(project):
    run("init")
    r = run("adapter", "add", "codex")
    assert "now served by 'codex'" in r.output
    assert os.readlink("AGENTS.md") == ".ai/adapters/codex/brief.md"
    run("brief")  # ownership follows the existing link
    assert os.readlink("AGENTS.md") == ".ai/adapters/codex/brief.md"
    run("adapter", "remove", "codex")
    assert os.readlink("AGENTS.md") == ".ai/adapters/agents-md/brief.md"
    assert recorded() == ["agents-md"]
    assert Path(".ai/adapters/codex/config.toml").is_file()  # an editable config is kept
    assert not Path(".codex").exists()


def test_removing_the_last_reader_removes_generated_files(project):
    run("init", "--adapters", "cursor")
    run("adapter", "remove", "cursor")
    assert not Path(".cursor/rules/agentfactory.mdc").exists()
    assert recorded() == []


def test_remove_rejects_an_inactive_adapter(project):
    run("init")
    r = CliRunner().invoke(cli, ["adapter", "remove", "gemini"])
    assert r.exit_code == 1 and "not active here: gemini" in r.output


def test_a_project_can_define_its_own_tool(project):
    run("init")
    Path(".ai/config").mkdir(parents=True, exist_ok=True)
    Path(".ai/config/adapters.json").write_text(
        json.dumps({"adapters": {"acme": {"label": "ACME Coder", "instructions": [".acme/RULES.md"]}}})
    )
    listing = run("adapter", "list", "--available").output
    assert "acme" in listing and "[project]" in listing
    run("adapter", "add", "acme")
    assert os.readlink(".acme/RULES.md") == "../.ai/adapters/acme/brief.md"
    assert "AgentFactory Intelligence Brief — acme" in Path(".acme/RULES.md").read_text()


def test_a_user_file_overrides_a_built_in(project):
    user = project / "home" / ".agentfactory"
    user.mkdir(parents=True)
    (user / "adapters.json").write_text(json.dumps({"adapters": {"qwen": {"root_files": [".qwen/QWEN.md"]}}}))
    cat = adapters.catalogue(project)
    assert cat["qwen"]["root_files"] == [".qwen/QWEN.md"] and cat["qwen"]["source"] == "user"


def test_a_broken_catalogue_file_is_a_clear_error(project):
    run("init")
    Path(".ai/config").mkdir(parents=True, exist_ok=True)
    Path(".ai/config/adapters.json").write_text("{not json")
    r = CliRunner().invoke(cli, ["adapter", "list"])
    assert r.exit_code == 1 and "adapters.json: not valid JSON" in r.output


def test_list_json_for_agents(project):
    run("init", "--adapters", "claude")
    data = json.loads(run("adapter", "list", "--available", "--json").output)
    assert data["claude"]["active"] is True and data["kimi"]["active"] is False
    assert data["claude"]["skill_char_limit"] == 18_000


def test_projects_from_before_the_record_keep_their_four_adapters(project):
    run("init", "--adapters", "claude,codex,gemini,antigravity")
    manifest = json.loads(Path(".ai/agent-manifest.json").read_text())
    del manifest["adapters"]
    Path(".ai/agent-manifest.json").write_text(json.dumps(manifest))
    os.unlink("AGENTS.md")
    os.symlink(".ai/adapters/antigravity/brief.md", "AGENTS.md")  # an explicit choice made earlier
    run("brief")
    assert adapters.active(project) == ["claude", "codex", "gemini", "antigravity"]
    assert os.readlink("AGENTS.md") == ".ai/adapters/antigravity/brief.md"


def test_deprecated_primary_keeps_the_classic_four(project):
    r = run("init", "--primary", "codex")
    assert "deprecated" in r.output
    assert recorded() == ["claude", "codex", "gemini", "antigravity"]


def test_the_identity_table_lists_only_active_adapters(project):
    run("init", "--adapters", "claude,kimi")
    brief = Path("CLAUDE.md").read_text()
    assert "kimi" in brief and "AGENTS.md" in brief
    assert "gemini" not in brief.split("## Project Context")[0].split("Active adapters")[1]
