"""FormatSwitch: per-adapter brief formats (_FORMAT_REGISTRY) and the formatters that render each section.

Split out of librarian.py (#189); `agent_gen.librarian` re-exports the public names."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from .adapters import BUILTIN_ADAPTERS, LEGACY_ADAPTERS
from .constants import CONTEXT_FILE, HARNESS_ROOT
from .oracle import _run_preamble_oracle

logger = logging.getLogger(__name__)

# The built-in adapter catalogue (#240). Per-project views, with user and project adapter files merged in, come from
# `agent_gen.core.adapters.catalogue(project_root)`; this name stays for existing callers.
_FORMAT_REGISTRY: dict[str, dict] = BUILTIN_ADAPTERS


def _fmt_skills_table(skills: list, config: dict) -> str:
    if not skills:
        return "## Available Skills\n\nNo skills imported yet."
    template = config["skill_path_template"]
    header = "## Available Skills\n\n| Skill | When to invoke | Path |\n|-------|----------------|------|"
    rows = []
    for s in skills:
        path = template.replace("{name}", s["name"])
        rows.append(f"| {s['name']} | {s.get('triggers', '')} | `{path}` |")
    return header + "\n" + "\n".join(rows)


def _fmt_skills_blocks(skills: list, config: dict) -> str:
    if not skills:
        return "## Available Skills\n\nNo skills imported yet."
    template = config["skill_path_template"]
    blocks = ["## Available Skills"]
    for s in skills:
        path = template.replace("{name}", s["name"])
        block = (
            f"### {s['name']}\n"
            f"- Description: {s.get('description', 'No description')}\n"
            f"- See: {path}\n"
            f"- Use when: {s.get('triggers', 'see skill documentation')}"
        )
        blocks.append(block)
    return "\n\n".join(blocks)


def _fmt_skills_tools(skills: list, config: dict) -> str:
    if not skills:
        return "## Available Skills\n\nNo skills imported yet."
    template = config["skill_path_template"]
    blocks = ["## Available Skills"]
    for s in skills:
        path = template.replace("{name}", s["name"])
        trigger_val = s.get("triggers") or s.get("input_hint") or "see skill documentation"
        block = (
            f"### {s['name']}\n"
            f"- Description: {s.get('description', 'No description')}\n"
            f"- Use when: {trigger_val}\n"
            f"- See: {path}"
        )
        blocks.append(block)
    return "\n\n".join(blocks)


def _fmt_commands_list(commands: list, config: dict) -> str:
    if not commands:
        return "## Commands\n\nNo commands registered."
    prefix = config.get("command_prefix", "")
    lines = ["## Commands", *(f"- `{prefix}{c['name']}` — {c.get('description', 'No description')}" for c in commands)]
    return "\n".join(lines)


def _fmt_agents_list(agents: list, config: dict) -> str:
    if not agents:
        return "## Registered Agents\n\nNo agents registered."
    lines = ["## Registered Agents", *(f"- **{a['name']}**: {a.get('description', 'No description')}" for a in agents)]
    return "\n".join(lines)


def _fmt_rules_list(rules: list, config: dict) -> str:
    if not rules:
        return "## Behavior Rules\n\nNo rules defined."
    return "\n".join(["## Behavior Rules", *(f"- {r['summary']}" for r in rules)])


def _fmt_harness_identity(adapter_name: str, adapters: dict[str, dict] | None = None) -> str:
    """Universal harness identity block — injected into every adapter brief.

    Tells any AI agent (regardless of which CLI it is running in) that this
    is an AgentFactory project, where the canonical context lives, and how to
    find the briefs for all other adapters. This is the cross-adapter navigation
    header that survives a CLI swap.
    """
    lines = [
        "## Harness",
        "",
        "AgentFactory project. All adapters share the same harness context.",
        "",
        "```",
        f"  Harness root : {HARNESS_ROOT}/",
        f"  This adapter : {adapter_name}",
        "  Recompile    : agentfactory-gen brief",
        "```",
        "",
        "Shared context (read these to understand the project):",
        "",
        f"  {HARNESS_ROOT}/{CONTEXT_FILE:<23} ← project overview + master compiled brief",
        f"  {HARNESS_ROOT}/skills/               ← skill specs (symlinked per adapter)",
        f"  {HARNESS_ROOT}/rules/                ← behavior rules compiled into this brief",
        f"  {HARNESS_ROOT}/agent-manifest.json   ← global agent registry",
        f"  {HARNESS_ROOT}/memory/milestones.md  ← issue and milestone tracking",
        "",
        "Active adapters (same project, different tools):",
        "",
    ]
    if adapters is None:  # callers without a project: the classic four
        adapters = {k: BUILTIN_ADAPTERS[k] for k in LEGACY_ADAPTERS}
    width = max((len(n) for n in adapters), default=8)
    for name, cfg in adapters.items():
        root_files = cfg.get("root_files", [])
        root_display = " / ".join(root_files) if root_files else cfg["output"]
        marker = " ← YOU ARE HERE" if name == adapter_name else ""
        lines.append(f"  {name:<{width}} {root_display:<20} → {HARNESS_ROOT}/adapters/{name}/{cfg['output']}{marker}")
    lines += [
        "",
        "Using another tool: `agentfactory-gen adapter add <id>` (see `agentfactory-gen adapter list --available`).",
    ]
    return "\n".join(lines)


def _collect_project_context(project_root: str) -> str:
    """Extract the human-written preamble from .ai/AgentFactory.md.

    Returns everything before the first <!-- @ registry marker, with the H1
    title line stripped (it duplicates the adapter brief header).
    """
    af_path = Path(project_root) / HARNESS_ROOT / CONTEXT_FILE
    if not af_path.exists():
        return ""
    content = af_path.read_text(encoding="utf-8")
    marker = content.find("<!-- @")
    preamble = content[:marker].strip() if marker > 0 else content.strip()
    lines = preamble.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip()


def _fit_context_to_budget(context: str, adapter_config: dict, project_root: str | None = None) -> str:
    """Truncate preamble to adapter's context_char_limit.

    Truncates at the last paragraph break before the limit. Appends an HTML
    comment warning if truncated. When AGENTFACTORY_LICENSE_KEY is set and
    project_root is provided, runs the completeness oracle and prints the
    delta to stderr (pro gate advisory, non-blocking).
    """
    limit = adapter_config.get("context_char_limit", 4_000)
    if len(context) <= limit:
        return context
    window = context[:limit]
    cut = window.rfind("\n\n")
    if cut < limit // 2:
        cut = limit
    truncated = context[:cut].rstrip()
    original_len = len(context)
    has_key = bool(os.environ.get("AGENTFACTORY_LICENSE_KEY"))
    if has_key and project_root:
        try:
            _run_preamble_oracle(context, truncated, project_root)
        except Exception:  # advisory oracle: a failure must never block a brief
            logger.debug("preamble completeness oracle failed", exc_info=True)
    completeness_hint = " Run: python3 .ai/scripts/skill-completeness-check.py --context to verify." if has_key else ""
    warning = (
        f"\n\n<!-- ⚠ context truncated: {original_len} → {limit} chars "
        f"for {adapter_config.get('completeness_threshold', 90)}% budget.{completeness_hint} -->"
    )
    return truncated + warning


_FORMATTER_DISPATCH: dict = {
    "_fmt_skills_table": _fmt_skills_table,
    "_fmt_skills_blocks": _fmt_skills_blocks,
    "_fmt_skills_tools": _fmt_skills_tools,
    "_fmt_commands_list": _fmt_commands_list,
    "_fmt_agents_list": _fmt_agents_list,
    "_fmt_rules_list": _fmt_rules_list,
}
