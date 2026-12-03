"""Adapter catalogue: which AI coding tools a project serves, and where each one reads its instructions (#240).

An *adapter* turns the shared harness (`.ai/`, with `.ai/AgentFactory.md` as the single source of truth) into the file
a given tool reads: `AGENTS.md` (the vendor-neutral open standard), `CLAUDE.md`, `GEMINI.md`, `QWEN.md`,
`.cursor/rules/agentfactory.mdc`, `.github/copilot-instructions.md`, ...

The catalogue is data, not code paths:

1. built-ins (`BUILTIN_ADAPTERS` below),
2. then `~/.agentfactory/adapters.json` (per user),
3. then `<project>/.ai/config/adapters.json` (per project),

later files adding or overriding entries by id. So a new tool needs no AgentFactory release. Which adapters a project
uses is recorded in `.ai/agent-manifest.json` (`"adapters"`); `init` defaults to the vendor-neutral `agents-md`.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

from .constants import HARNESS_ROOT

DEFAULT_ADAPTERS = ["agents-md"]
GENERATED_MARK = "<!-- @compiled-by: agentfactory-gen -->"

# Every field an entry may set; a user entry only needs `instructions` (or `root_files`) and a header.
_TEMPLATE: dict[str, Any] = {
    "label": "",
    "aliases": [],
    "output": "brief.md",
    "header": "",
    "root_files": [],  # files the tool reads, relative to the project root (may be nested)
    "link_mode": "symlink",  # symlink → .ai/adapters/<id>/brief.md, or copy (for tools/hosts that don't follow links)
    "front_matter": "",  # prepended verbatim (e.g. Cursor .mdc, Windsurf rule triggers)
    "folder_symlink": None,  # e.g. ".claude" → .ai/adapters/claude (tool settings folder)
    "wiring": {},  # links inside .ai/adapters/<id>/ (e.g. skills → ../../skills)
    "config_file": "",  # created once inside .ai/adapters/<id>/ when missing
    "config_default": "",
    "root_config": None,  # {"path": ..., "default": ...}: created once at the project root when missing
    "skill_path_template": ".ai/skills/{name}/SKILL.md",
    "command_prefix": "",
    "sections": {
        "skills": "_fmt_skills_table",
        "commands": None,
        "agents": "_fmt_agents_list",
        "rules": "_fmt_rules_list",
    },
    "section_order": ["skills", "agents", "rules"],
    "skill_char_limit": 18_000,
    "completeness_threshold": 90,
    "context_char_limit": 4_000,
}


def _entry(**fields: Any) -> dict[str, Any]:
    entry = copy.deepcopy(_TEMPLATE)
    entry.update(fields)
    return entry


_GENERIC_SECTIONS = {
    "skills": "_fmt_skills_table",
    "commands": "_fmt_commands_list",
    "agents": "_fmt_agents_list",
    "rules": "_fmt_rules_list",
}
_GENERIC_ORDER = ["skills", "commands", "agents", "rules"]

# Order matters: when several active adapters read the same file (AGENTS.md), the first one here owns it.
BUILTIN_ADAPTERS: dict[str, dict[str, Any]] = {
    "agents-md": _entry(
        label="AGENTS.md (vendor-neutral open standard: Codex, Kimi, OpenCode, Copilot, Cursor, Windsurf, ...)",
        aliases=["agents", "generic"],
        header="# AgentFactory Intelligence Brief",
        root_files=["AGENTS.md"],
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "claude": _entry(
        label="Claude Code",
        aliases=["claude-code"],
        header="# AgentFactory Intelligence Brief — Claude Code",
        root_files=["CLAUDE.md"],
        folder_symlink=".claude",
        wiring={"skills": "../../skills", "commands": "../../commands"},
        config_file="settings.json",
        config_default="{}",
        skill_path_template=".claude/skills/{name}/SKILL.md",
        command_prefix="/",
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "codex": _entry(
        label="OpenAI Codex CLI",
        aliases=["openai-codex"],
        header="# AgentFactory Intelligence Brief — Codex CLI",
        root_files=["AGENTS.md", "CODEX.md"],
        folder_symlink=".codex",
        wiring={"skills": "../../skills", "prompts": "../../commands"},
        config_file="config.toml",
        config_default='model = "gpt-5.4"\n',
        skill_path_template=".codex/skills/{name}/SKILL.md",
        sections={**_TEMPLATE["sections"], "skills": "_fmt_skills_blocks"},
        # Codex has a tighter context window — stricter per-skill budget.
        skill_char_limit=10_000,
        completeness_threshold=95,
        context_char_limit=2_000,
    ),
    "gemini": _entry(
        label="Google Gemini CLI",
        aliases=["gemini-cli"],
        header="# AgentFactory Intelligence Brief — Gemini CLI",
        root_files=["GEMINI.md"],
        folder_symlink=".gemini",
        wiring={"skills": "../../skills"},
        config_file="config.json",
        config_default="{}",
        skill_path_template=".gemini/skills/{name}/SKILL.md",
        sections={**_TEMPLATE["sections"], "skills": "_fmt_skills_tools"},
    ),
    "antigravity": _entry(
        label="Google Antigravity (agy)",
        aliases=["agy"],
        header="# AgentFactory Intelligence Brief — Antigravity CLI",
        # Antigravity reads AGENTS.md and GEMINI.md; it claims AGENTS.md when no earlier active adapter does.
        root_files=["AGENTS.md"],
        folder_symlink=".agents",
        wiring={"skills": "../../skills", "rules": "../../rules"},
        config_file="mcp_config.json",
        config_default='{\n  "mcpServers": {}\n}\n',
        skill_path_template=".agents/skills/{name}/SKILL.md",
        sections={**_TEMPLATE["sections"], "skills": "_fmt_skills_tools"},
    ),
    "kimi": _entry(
        label="Kimi Code CLI (Moonshot AI) — reads AGENTS.md",
        aliases=["kimi-cli", "kimi-code"],
        header="# AgentFactory Intelligence Brief — Kimi Code CLI",
        root_files=["AGENTS.md"],
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "opencode": _entry(
        label="OpenCode — reads AGENTS.md",
        header="# AgentFactory Intelligence Brief — OpenCode",
        root_files=["AGENTS.md"],
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "qwen": _entry(
        label="Qwen Code — reads QWEN.md",
        aliases=["qwen-code"],
        header="# AgentFactory Intelligence Brief — Qwen Code",
        root_files=["QWEN.md"],
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "cursor": _entry(
        label="Cursor — project rule .cursor/rules/agentfactory.mdc (always applied)",
        header="# AgentFactory Intelligence Brief — Cursor",
        root_files=[".cursor/rules/agentfactory.mdc"],
        link_mode="copy",
        front_matter="---\ndescription: AgentFactory project brief (generated by agentfactory-gen brief)\n"
        "alwaysApply: true\n---\n",
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "copilot": _entry(
        label="GitHub Copilot — .github/copilot-instructions.md",
        aliases=["github-copilot"],
        header="# AgentFactory Intelligence Brief — GitHub Copilot",
        root_files=[".github/copilot-instructions.md"],
        link_mode="copy",
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "windsurf": _entry(
        label="Windsurf — workspace rule .windsurf/rules/agentfactory.md (always on)",
        header="# AgentFactory Intelligence Brief — Windsurf",
        root_files=[".windsurf/rules/agentfactory.md"],
        link_mode="copy",
        front_matter="---\ntrigger: always_on\n---\n",
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
        # Windsurf caps rule files (about 6,000 characters each).
        skill_char_limit=6_000,
        context_char_limit=2_000,
    ),
    "cline": _entry(
        label="Cline — .clinerules/agentfactory.md",
        header="# AgentFactory Intelligence Brief — Cline",
        root_files=[".clinerules/agentfactory.md"],
        link_mode="copy",
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
    "aider": _entry(
        label="Aider — CONVENTIONS.md, loaded via read: in .aider.conf.yml",
        header="# AgentFactory Intelligence Brief — Aider",
        root_files=["CONVENTIONS.md"],
        root_config={"path": ".aider.conf.yml", "default": "read: CONVENTIONS.md\n"},
        sections=_GENERIC_SECTIONS,
        section_order=_GENERIC_ORDER,
    ),
}

# The four adapters every project got before #240; projects without an "adapters" record keep them.
LEGACY_ADAPTERS = ["claude", "codex", "gemini", "antigravity"]


class AdapterError(ValueError):
    """A bad adapter id or catalogue file; the message is safe to show to the user."""


def _user_catalogue_path() -> Path:
    return Path(os.path.expanduser("~")) / ".agentfactory" / "adapters.json"


def project_catalogue_path(project_root: str | Path) -> Path:
    return Path(project_root) / HARNESS_ROOT / "config" / "adapters.json"


def _load_file(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdapterError(f"{path}: not valid JSON ({exc})") from exc
    entries = data.get("adapters", data) if isinstance(data, dict) else None
    if not isinstance(entries, dict):
        raise AdapterError(f'{path}: expected {{"adapters": {{"<id>": {{...}}}}}}')
    return entries


def catalogue(project_root: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Built-ins, then the user file, then the project file; later entries merge over earlier ones by id."""
    result = {k: copy.deepcopy(v) for k, v in BUILTIN_ADAPTERS.items()}
    sources = dict.fromkeys(result, "built-in")
    layers = [(_user_catalogue_path(), "user")]
    if project_root is not None:
        layers.append((project_catalogue_path(project_root), "project"))
    for path, source in layers:
        for adapter_id, fields in _load_file(path).items():
            if not isinstance(fields, dict):
                raise AdapterError(f"{path}: adapter '{adapter_id}' must be an object")
            if "instructions" in fields and "root_files" not in fields:
                fields = {**fields, "root_files": fields["instructions"]}
            base = result.get(adapter_id) or _entry(header=f"# AgentFactory Intelligence Brief — {adapter_id}")
            result[adapter_id] = {**base, **fields}
            sources[adapter_id] = source
            if not result[adapter_id]["root_files"]:
                raise AdapterError(f"{path}: adapter '{adapter_id}' needs \"instructions\" (the file(s) it reads)")
    for adapter_id, entry in result.items():
        entry["source"] = sources[adapter_id]
    return result


def resolve(names: list[str] | tuple[str, ...], cat: dict[str, dict]) -> list[str]:
    """Adapter ids for *names* (comma lists, aliases and "none" accepted), in the order given, without duplicates."""
    wanted: list[str] = []
    for raw in names:
        for name in (p.strip() for p in raw.split(",")):
            if not name:
                continue
            if name == "none":
                continue
            found = next((k for k, v in cat.items() if name == k or name in v.get("aliases", [])), None)
            if found is None:
                raise AdapterError(f"unknown adapter '{name}'. Available: {', '.join(cat)} (or 'none').")
            if found not in wanted:
                wanted.append(found)
    return wanted


def _manifest_path(project_root: str | Path) -> Path:
    return Path(project_root) / HARNESS_ROOT / "agent-manifest.json"


def recorded(project_root: str | Path) -> list[str] | None:
    """The project's recorded adapters, or None when it predates the record (#240)."""
    try:
        data = json.loads(_manifest_path(project_root).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    value = data.get("adapters") if isinstance(data, dict) else None
    return list(value) if isinstance(value, list) else None


def active(project_root: str | Path, cat: dict[str, dict] | None = None) -> list[str]:
    """Active adapters in catalogue order: the manifest record, else (older projects) every existing adapter folder."""
    cat = cat if cat is not None else catalogue(project_root)
    names = recorded(project_root)
    if names is None:
        adapters_dir = Path(project_root) / HARNESS_ROOT / "adapters"
        names = [k for k in cat if (adapters_dir / k).is_dir()]
    return [k for k in cat if k in names]


def record(project_root: str | Path, names: list[str]) -> None:
    """Write the active adapter list into .ai/agent-manifest.json (atomic, keeps every other key)."""
    from .safety import _atomic_write_json

    path = _manifest_path(project_root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        data = {}
    data["adapters"] = list(dict.fromkeys(names))
    _atomic_write_json(path, data)


def owners(project_root: str | Path, names: list[str], cat: dict[str, dict]) -> dict[str, str]:
    """Which active adapter writes each root file.

    A file several adapters read (AGENTS.md) has one owner: the adapter its existing link already points to, if
    that adapter is active and reads the file; otherwise the first active adapter in catalogue order.
    """
    root = Path(project_root)
    result: dict[str, str] = {}
    for adapter_id in [k for k in cat if k in names]:
        for rel in cat[adapter_id]["root_files"]:
            if rel in result:
                continue
            path = root / rel
            current = None
            if path.is_symlink():
                parts = Path(os.readlink(path)).parts
                if len(parts) >= 3 and parts[0] == HARNESS_ROOT and parts[1] == "adapters":
                    current = parts[2]
            claimers = [k for k in cat if k in names and rel in cat[k]["root_files"]]
            result[rel] = current if current in claimers else claimers[0]
    return result


def is_generated(path: Path) -> bool:
    """True for a file AgentFactory wrote (copy mode), so it may be refreshed or removed."""
    try:
        head = path.read_text(encoding="utf-8")[:2000]
    except (OSError, UnicodeDecodeError):
        return False
    return GENERATED_MARK in head
