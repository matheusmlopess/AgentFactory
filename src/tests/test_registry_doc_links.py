"""#198: the agent registry links only to docs that exist."""

import json
from pathlib import Path

from agent_gen.core.constants import CONTEXT_FILE, HARNESS_ROOT
from agent_gen.librarian import Librarian


def _project(tmp_path: Path, agents: dict) -> Path:
    ai = tmp_path / HARNESS_ROOT
    ai.mkdir()
    (ai / CONTEXT_FILE).write_text("<!-- @agent-registry:start -->\n<!-- @agent-registry:end -->\n", encoding="utf-8")
    (ai / "agent-manifest.json").write_text(json.dumps({"factory": "AF", "agents": agents}), encoding="utf-8")
    return tmp_path


def _registry(root: Path) -> str:
    return (root / HARNESS_ROOT / CONTEXT_FILE).read_text(encoding="utf-8")


def test_links_the_first_listed_doc_that_exists(tmp_path):
    root = _project(
        tmp_path, {"sec": {"description": "Security", "resources": {"docs": ["docs/GONE.md", "docs/SEC.md"]}}}
    )
    (root / HARNESS_ROOT / "agents" / "sec" / "docs").mkdir(parents=True)
    (root / HARNESS_ROOT / "agents" / "sec" / "docs" / "SEC.md").write_text("x", encoding="utf-8")
    Librarian.update_harness_files(str(root))
    assert f"- **sec**: Security (See: `{HARNESS_ROOT}/agents/sec/docs/SEC.md`)" in _registry(root)
    assert "docs/CLAUDE.md" not in _registry(root)


def test_no_link_when_no_listed_doc_exists(tmp_path):
    root = _project(
        tmp_path,
        {
            "bare": {"description": "No docs"},
            "ghost": {"description": "Missing doc", "resources": {"docs": ["docs/CLAUDE.md", "../escape.md"]}},
        },
    )
    Librarian.update_harness_files(str(root))
    text = _registry(root)
    assert "- **bare**: No docs\n" in text and "- **ghost**: Missing doc\n" in text
    assert "See:" not in text
