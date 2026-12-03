"""Project-level commands: init, adapter add, brief.

Split out of cli.py (#190); `agent_gen.cli` is the entry point and re-exports these names."""

from __future__ import annotations

import os
from datetime import UTC
from pathlib import Path

import click

from ..core import adapters as adapters_mod
from ..librarian import (
    CONTEXT_FILE,
    HARNESS_ROOT,
    Librarian,
    _atomic_write_json,
)
from ._group import _echo, cli
from ._paths import _assert_valid_project_root


@cli.command("init")
@click.option(
    "--project-root",
    default=".",
    show_default=True,
    help="Root of the project to initialize (defaults to current directory).",
)
@click.option(
    "--adapters",
    "adapter_names",
    multiple=True,
    metavar="IDS",
    help="AI tools to serve, comma-separated or repeated (e.g. claude,kimi; 'none' for no instructions file). "
    "Default: $AGENTFACTORY_ADAPTERS, else agents-md (the vendor-neutral AGENTS.md). "
    "See `agentfactory-gen adapter list --available`.",
)
@click.option("--primary", default=None, hidden=True, help="Deprecated: use --adapters.")
def init_project(project_root: str, adapter_names: tuple[str, ...], primary: str | None):
    """
    Initialize the AgentFactory harness in a project.

    Creates .ai/ with the harness directories and a single .ai/AgentFactory.md source of truth, then generates the
    instructions file of each requested AI tool from it (default: the vendor-neutral AGENTS.md).

    Safe to run on an existing project — skips items that already exist and keeps its adapters.
    """
    from datetime import datetime

    project_path = Path(project_root).resolve()
    ai_root = project_path / HARNESS_ROOT

    _echo(f"[librarian] Initializing harness at {project_path} ...")

    cat = adapters_mod.catalogue(project_path)
    if primary:
        # Deprecated: --primary never chose anything; init always created the classic four. Keep that for old scripts.
        try:
            adapters_mod.resolve((primary,), cat)
        except adapters_mod.AdapterError as exc:
            raise click.ClickException(str(exc)) from exc
        _echo("  [deprecated] --primary: use --adapters (creating the classic four, as before)", err=True)
        if not adapter_names:
            adapter_names = (",".join(adapters_mod.LEGACY_ADAPTERS),)
    if not adapter_names and os.environ.get("AGENTFACTORY_ADAPTERS"):
        adapter_names = (os.environ["AGENTFACTORY_ADAPTERS"],)  # agents/CI: the same tools in every new project
    try:
        requested = adapters_mod.resolve(adapter_names, cat) if adapter_names else None
    except adapters_mod.AdapterError as exc:
        raise click.ClickException(str(exc)) from exc
    existing = adapters_mod.active(project_path, cat) if (ai_root / "adapters").is_dir() else []
    if requested is None:
        chosen = existing or list(adapters_mod.DEFAULT_ADAPTERS)
    else:
        chosen = list(dict.fromkeys([*existing, *requested]))

    # 1. Create .ai/ directory tree
    dirs = [
        ai_root / "adapters",
        *(ai_root / "adapters" / a for a in chosen),
        ai_root / "rules",
        ai_root / "commands",
        ai_root / "skills",
        ai_root / "agents",
        ai_root / "memory",
    ]
    for d in dirs:
        created = not d.exists()
        d.mkdir(parents=True, exist_ok=True)
        if created:
            (d / ".gitkeep").touch()
        _echo(f"  [ok] {d.relative_to(project_path)}")

    # 2. Scaffold milestones.md traceability matrix in .ai/memory/
    milestones_path = ai_root / "memory" / "milestones.md"
    if not milestones_path.exists():
        milestones_path.write_text(
            "# Milestones\n"
            "<!-- version: 1.0.0 -->\n\n"
            "Traceability matrix for all project issues and work items.\n"
            "Update on every PR merge and release (see git-versioning SKILL.md Step 8.5).\n\n"
            "## Completed\n\n"
            "| # | Title | Type | PR | Commit | Tag |\n"
            "|---|-------|------|----|--------|-----|\n"
            "| — | _No items yet_ | — | — | — | — |\n\n"
            "## Pending\n\n"
            "| # | Title | Type | Status | Phase | Branch | PR | Commit | Tag |\n"
            "|---|-------|------|--------|-------|--------|----|--------|-----|\n"
            "| — | _No items yet_ | — | — | — | — | — | — | — |\n",
            encoding="utf-8",
        )
        _echo("  [created] .ai/memory/milestones.md")
    else:
        _echo("  [skip] .ai/memory/milestones.md (already exists)")

    # 3. Create single AgentFactory.md source of truth
    context_path = ai_root / CONTEXT_FILE
    if not context_path.exists():
        context_path.write_text(
            "# Project Context\n\n"
            "<!-- @agent-registry:start -->\n"
            "_No agents currently imported._\n"
            "<!-- @agent-registry:end -->\n\n"
            "<!-- @skills-registry:start -->\n"
            "_No global skills currently imported._\n"
            "<!-- @skills-registry:end -->\n",
            encoding="utf-8",
        )
        _echo(f"  [created] {context_path.relative_to(project_path)}")
    else:
        _echo(f"  [skip] {context_path.relative_to(project_path)} (already exists)")

    # 3. Create .ai/agent-manifest.json
    global_manifest_path = Librarian._global_manifest_path(str(project_path))
    if not global_manifest_path.exists():
        manifest = {
            "factory": "AgentFactory",
            "created_at": datetime.now(UTC).isoformat(),
            "agents": {},
        }
        _atomic_write_json(global_manifest_path, manifest)
        _echo(f"  [created] {global_manifest_path.relative_to(project_path)}")
    else:
        _echo(f"  [skip] {global_manifest_path.relative_to(project_path)} (already exists)")

    # 4. Record the adapters, write their config files (never clobbers edited ones), wire, compile, link
    adapters_mod.record(project_path, chosen)
    for line in _activate(project_path, chosen, cat):
        _echo(f"  {line}")
    _echo(f"  [adapters] {', '.join(chosen) if chosen else 'none'}")

    _echo("\n[librarian] Harness ready. Run 'agentfactory-gen deploy <name>' to scaffold your first agent.")


def _activate(project_path: Path, names: list[str], cat: dict) -> list[str]:
    """Create each adapter's folder, config files and links, compile every active brief, sync root files."""
    ai_root = project_path / HARNESS_ROOT
    lines: list[str] = []
    for name in names:
        config = cat[name]
        adapter_dir = ai_root / "adapters" / name
        adapter_dir.mkdir(parents=True, exist_ok=True)
        if config.get("config_file") and config.get("config_default"):
            cfg_path = adapter_dir / config["config_file"]
            if not cfg_path.exists():
                cfg_path.write_text(config["config_default"], encoding="utf-8")
                lines.append(f"[created] {cfg_path.relative_to(project_path)}")
        root_cfg = config.get("root_config")
        if root_cfg:
            cfg_path = project_path / root_cfg["path"]
            if cfg_path.exists() or cfg_path.is_symlink():
                lines.append(f"[skip] {root_cfg['path']} (exists — make sure it loads {config['root_files'][0]})")
            else:
                cfg_path.write_text(root_cfg["default"], encoding="utf-8")
                lines.append(f"[created] {root_cfg['path']}")
    Librarian._ensure_adapter_wiring(str(project_path))
    Librarian._compile_adapter_briefs(str(project_path))
    lines.extend(Librarian._sync_root_files(str(project_path)))
    for name in names:
        folder = cat[name].get("folder_symlink")
        if not folder:
            continue
        link_path = project_path / folder
        target = f"{HARNESS_ROOT}/adapters/{name}"
        if link_path.exists() or link_path.is_symlink():
            lines.append(f"[skip] {folder} (already exists)")
            continue
        link_path.symlink_to(target)
        lines.append(f"[linked] {folder} -> {target}")
    lines.extend(
        f"[ok] {rel} ({name})" for name in names for rel in cat[name]["root_files"] if (project_path / rel).exists()
    )
    return lines


@cli.group("adapter")
def adapter_group():
    """Choose which AI tools this project serves (add, remove, list)."""


def _catalogue_or_fail(project_path: Path | None) -> dict:
    try:
        return adapters_mod.catalogue(project_path)
    except adapters_mod.AdapterError as exc:
        raise click.ClickException(str(exc)) from exc


@adapter_group.command("add")
@click.argument("names", nargs=-1, required=True)
@click.option(
    "--project-root",
    default=".",
    show_default=True,
    help="Root of the project to activate the adapter in.",
)
@click.option(
    "--check-completeness",
    is_flag=True,
    default=False,
    help="After compiling, run skill-completeness-check.py on over-budget skills (uses your Claude subscription via Claude Code; ANTHROPIC_API_KEY is an optional fallback).",
)
@click.option(
    "--strict",
    is_flag=True,
    default=False,
    help="With --check-completeness: exit non-zero if any skill scores below the adapter threshold.",
)
def adapter_add(names: tuple[str, ...], project_root: str, check_completeness: bool, strict: bool):
    """
    Serve one or more AI tools in this project (e.g. `adapter add kimi cursor`).

    Records the adapter, creates its folder and config files, compiles its brief from .ai/AgentFactory.md, and
    writes the file the tool reads (AGENTS.md, CLAUDE.md, .cursor/rules/agentfactory.mdc, ...). The adapter you name
    takes over shared files such as AGENTS.md. Idempotent; never overwrites edited configs or your own files.
    """
    project_path = _assert_valid_project_root(project_root)
    ai_root = project_path / HARNESS_ROOT
    cat = _catalogue_or_fail(project_path)
    try:
        added = adapters_mod.resolve(names, cat)
    except adapters_mod.AdapterError as exc:
        raise click.ClickException(str(exc)) from exc
    current = adapters_mod.active(project_path, cat)
    adapters_mod.record(project_path, [*current, *added])
    for line in _activate(project_path, added, cat):
        _echo(f"  {line}")
    # The adapter named here takes over shared files it reads (e.g. AGENTS.md from agents-md); later `brief` runs
    # keep that choice because ownership follows the existing link.
    for name in added:
        config = cat[name]
        if config.get("link_mode") == "copy":
            continue
        brief = project_path / HARNESS_ROOT / "adapters" / name / config["output"]
        for rel in config["root_files"]:
            path = project_path / rel
            if not (path.is_symlink() and brief.exists()):
                continue
            target = os.path.relpath(brief, path.parent)
            if os.readlink(path) != target and f"{HARNESS_ROOT}/adapters/" in os.readlink(path):
                path.unlink()
                path.symlink_to(target)
                _echo(f"  [linked] {rel} -> {target} (now served by '{name}')")
    for name in added:
        _echo(f"\n[librarian] Adapter '{name}' activated.")
        _adapter_completeness_gate(
            name=name,
            config=cat[name],
            project_path=project_path,
            ai_root=ai_root,
            check_completeness=check_completeness,
            strict=strict,
        )


@adapter_group.command("remove")
@click.argument("names", nargs=-1, required=True)
@click.option("--project-root", default=".", show_default=True, help="Root of the project.")
def adapter_remove(names: tuple[str, ...], project_root: str):
    """
    Stop serving an AI tool: removes the files AgentFactory generated for it.

    Keeps edited config files and your own files, and keeps a shared file (AGENTS.md) while another active adapter
    still reads it — that adapter takes it over.
    """
    project_path = _assert_valid_project_root(project_root)
    cat = _catalogue_or_fail(project_path)
    try:
        removed = adapters_mod.resolve(names, cat)
    except adapters_mod.AdapterError as exc:
        raise click.ClickException(str(exc)) from exc
    current = adapters_mod.active(project_path, cat)
    not_active = [n for n in removed if n not in current]
    if not_active:
        raise click.ClickException(f"not active here: {', '.join(not_active)}. Active: {', '.join(current) or 'none'}.")
    remaining = [n for n in current if n not in removed]
    adapters_mod.record(project_path, remaining)
    still_read = {rel for n in remaining for rel in cat[n]["root_files"]}
    for name in removed:
        config = cat[name]
        adapter_dir = project_path / HARNESS_ROOT / "adapters" / name
        for rel in config["root_files"]:
            path = project_path / rel
            if rel in still_read:
                if path.is_symlink() and f"adapters/{name}/" in os.readlink(path):
                    path.unlink()  # re-linked to the remaining owner below
                continue
            if (path.is_symlink() and f"adapters/{name}/" in os.readlink(path)) or (
                path.is_file() and adapters_mod.is_generated(path)
            ):
                path.unlink()
                _echo(f"  [removed] {rel}")
        folder = config.get("folder_symlink")
        if (
            folder
            and (project_path / folder).is_symlink()
            and os.readlink(project_path / folder).endswith(f"adapters/{name}")
        ):
            (project_path / folder).unlink()
            _echo(f"  [removed] {folder}")
        for link in [*config.get("wiring", {}), config["output"]]:
            p = adapter_dir / link
            if p.is_symlink() or p.is_file():
                p.unlink()
        kept = [p.name for p in adapter_dir.iterdir()] if adapter_dir.is_dir() else []
        if adapter_dir.is_dir() and not [k for k in kept if k != ".gitkeep"]:
            for k in kept:
                (adapter_dir / k).unlink()
            adapter_dir.rmdir()
        elif kept:
            _echo(f"  [kept] {adapter_dir.relative_to(project_path)}/ ({', '.join(sorted(kept))})")
        _echo(f"[librarian] Adapter '{name}' removed.")
    if remaining:
        Librarian._compile_adapter_briefs(str(project_path))
        for line in Librarian._sync_root_files(str(project_path)):
            _echo(f"  {line}")
    _echo(f"  [adapters] {', '.join(remaining) or 'none'}")


@adapter_group.command("list")
@click.option("--available", is_flag=True, default=False, help="Show every adapter in the catalogue.")
@click.option("--json", "as_json", is_flag=True, default=False, help="Machine-readable output (for scripts/agents).")
@click.option("--project-root", default=".", show_default=True, help="Root of the project.")
def adapter_list(available: bool, as_json: bool, project_root: str):
    """Active adapters (or, with --available, the whole catalogue: built-in, ~/.agentfactory, .ai/config)."""
    import json as _json

    project_path = Path(project_root).resolve()
    in_project = (project_path / HARNESS_ROOT).is_dir()
    if not available and not in_project:
        _assert_valid_project_root(project_root)
    cat = _catalogue_or_fail(project_path if in_project else None)
    current = adapters_mod.active(project_path, cat) if in_project else []
    names = list(cat) if available else current
    if as_json:
        click.echo(_json.dumps({n: {**cat[n], "active": n in current} for n in names}, indent=2))
        return
    if not names:
        _echo("No adapters active. Add one: agentfactory-gen adapter add <id>  (list: adapter list --available)")
        return
    width = max(len(n) for n in names)
    for n in names:
        mark = "*" if n in current else " "
        files = ", ".join(cat[n]["root_files"])
        _echo(f" {mark} {n:<{width}}  {files:<34} {cat[n].get('label', '')} [{cat[n]['source']}]")
    if available:
        _echo("\n * = active here. Add: agentfactory-gen adapter add <id>. Your own: .ai/config/adapters.json")


def _load_completeness_threshold(adapter: str, ai_root: Path, fallback: int = 90) -> int:
    """Read per-adapter threshold from .ai/config/completeness.json.

    Resolution order: adapter-specific → default key → *fallback* (the adapter catalogue's value, #240).
    Falls back to *fallback* on any read/parse error.
    """
    import json as _json

    config_path = ai_root / "config" / "completeness.json"
    try:
        data = _json.loads(config_path.read_text(encoding="utf-8"))
        block = data.get("completeness", {})
        return int(block.get("thresholds", {}).get(adapter, block.get("default", fallback)))
    except (FileNotFoundError, KeyError, ValueError, _json.JSONDecodeError):
        return fallback


def _adapter_completeness_gate(
    name: str,
    config: dict,
    project_path: Path,
    ai_root: Path,
    check_completeness: bool,
    strict: bool,
) -> None:
    """Warn when skill files exceed the adapter's character budget.

    With check_completeness=True, also runs skill-completeness-check.py on
    each over-budget skill (Claude subscription first, ANTHROPIC_API_KEY optional).  With strict=True,
    exits non-zero if any skill scores below the adapter threshold.
    """
    import subprocess
    import sys

    skills_dir = ai_root / "skills"
    if not skills_dir.exists():
        return

    char_limit: int = config.get("skill_char_limit", 18_000)
    # Config file takes precedence over FORMAT_REGISTRY default
    threshold: int = _load_completeness_threshold(name, ai_root, config.get("completeness_threshold", 90))
    reports_dir = ai_root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    over_budget: list[tuple[str, int]] = []
    for skill_dir in sorted(skills_dir.iterdir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        size = skill_md.stat().st_size
        if size > char_limit:
            over_budget.append((skill_dir.name, size))

    if not over_budget:
        _echo(f"  [ok] all skills within {char_limit:,} byte limit for '{name}'")
        return

    _echo(f"\n  ⚠  {len(over_budget)} skill(s) exceed the '{name}' adapter limit ({char_limit:,} bytes):")
    for skill_name, size in over_budget:
        excess = size - char_limit
        _echo(f"     {skill_name}: {size:,} bytes (+{excess:,} over budget)")
        _echo(f"     → python3 .ai/scripts/skill-completeness-check.py --skill {skill_name} --threshold {threshold}")

    if not check_completeness:
        _echo("\n  Tip: re-run with --check-completeness to score each skill automatically.")
        return

    # Run completeness check for each over-budget skill
    import os

    check_script = project_path / ".ai" / "scripts" / "skill-completeness-check.py"
    if not check_script.exists():
        _echo(f"\n  ⚠  completeness script not found: {check_script}")
        return

    access = subprocess.run(
        [sys.executable, str(check_script), "--check-access"],
        cwd=str(project_path),
        capture_output=True,
        text=True,
    )
    if access.returncode != 0:
        if "--check-access" in access.stderr:  # project has a pre-2.1 oracle script
            if not os.environ.get("ANTHROPIC_API_KEY"):
                _echo("\n  ⚠  --check-completeness: this project's oracle script needs ANTHROPIC_API_KEY.")
                _echo("     Update .ai/scripts/skill-completeness-check.py to v2.1+ to use your Claude subscription.")
                return
        else:
            _echo("\n  ⚠  --check-completeness: no Claude access.")
            _echo("     Run `claude auth login` (subscription), or export ANTHROPIC_API_KEY (optional fallback).")
            return

    _echo("\n  Running completeness checks …")
    any_failed = False
    for skill_name, _ in over_budget:
        report_path = reports_dir / f"skill-{skill_name}-{name}-completeness.json"
        result = subprocess.run(
            [
                sys.executable,
                str(check_script),
                "--skill",
                skill_name,
                "--threshold",
                str(threshold),
                "--out",
                str(report_path),
                "--quiet",
            ],
            cwd=str(project_path),
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            _echo(f"  [pass] {skill_name}")
        elif result.returncode == 1:
            _echo(f"  [warn] {skill_name} — score below {threshold}%")
            if strict:
                any_failed = True
        else:
            _echo(f"  [error] {skill_name} — {result.stderr.strip()[:120]}")

    _echo(f"\n  Reports saved to {reports_dir.relative_to(project_path)}/")
    if any_failed and strict:
        raise click.ClickException(
            f"One or more skills scored below the {threshold}% threshold for '{name}'. "
            "Trim the skill(s) and re-run, or use --no-strict to treat as warning."
        )


@cli.command("brief")
@click.option(
    "--project-root",
    default=".",
    show_default=True,
    help="Root of the project to recompile briefs for.",
)
def brief_cmd(project_root: str):
    """
    Recompile all active adapter briefs and update AgentFactory.md.

    Regenerates brief.md for every adapter directory that exists, using the
    current skills, agents, commands, and rules from .ai/.
    """
    project_path = _assert_valid_project_root(project_root)
    ai_root = project_path / HARNESS_ROOT

    Librarian.update_harness_files(str(project_path))
    for line in Librarian._sync_root_files(str(project_path)):
        _echo(f"  {line}")

    context_path = ai_root / CONTEXT_FILE
    _echo(f"  [ok] {context_path.relative_to(project_path)}")

    adapters_root = ai_root / "adapters"
    cat = _catalogue_or_fail(project_path)
    for adapter_name in adapters_mod.active(project_path, cat):
        config = cat[adapter_name]
        brief_path = adapters_root / adapter_name / config["output"]
        if brief_path.exists():
            root_files_str = ", ".join(config["root_files"])
            _echo(f"  [ok] {brief_path.relative_to(project_path)}  ({root_files_str})")

    _echo("\n[librarian] Briefs regenerated.")
