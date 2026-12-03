"""Agent and project path resolution with traversal guards.

Split out of cli.py (#190); `agent_gen.cli` is the entry point and re-exports these names."""

from __future__ import annotations

from pathlib import Path

import click

from ..librarian import (
    HARNESS_ROOT,
    validate_name,
)


def _agent_root(name: str, project_root: str = ".") -> Path:
    """Directory of agent *name* inside the project at *project_root* (validated; legacy layout fallback).

    The project is always checked, also for the default "." (the current folder): a command run in the wrong folder
    says so and points at nearby projects, and `deploy` never creates a stray .ai/ outside a project.
    """
    try:
        validate_name(name, "agent")
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    _assert_valid_project_root(project_root, agent=name, allow_legacy=True)  # #143
    base = Path(project_root).resolve()
    new = base / HARNESS_ROOT / "agents" / name
    legacy = base / "agents" / name
    # Backward-compat: fall back to legacy path if .ai/agents/ doesn't exist yet
    if not new.parent.exists() and legacy.parent.exists():
        return legacy
    return new


def _existing_agent_root(name: str, project_root: str = ".") -> Path:
    """Like `_agent_root`, but the agent must exist: otherwise a one-line error listing the agents that do."""
    root = _agent_root(name, project_root)
    if not (root / "agent-manifest.json").is_file():
        agents = sorted(p.name for p in root.parent.glob("*") if (p / "agent-manifest.json").is_file())
        here = Path(project_root).resolve()
        listed = ", ".join(agents) if agents else "none yet (create one with 'agentfactory-gen deploy <name>')"
        raise click.ClickException(f"no agent '{name}' in {here}. Agents here: {listed}.")
    return root


def _assert_within_root(rel_path: str, root: Path) -> None:
    """Raise ClickException if rel_path resolves outside root (path traversal guard, #59/#S3)."""
    resolved = (root / rel_path).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise click.ClickException(f"Path '{rel_path}' resolves outside the agent root — possible path traversal.")


_SKIP_DIRS = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", "target", "dist"})
_SHOWN = 6  # projects named in the message
_SCAN_LIMIT = 200  # directories looked at below the current folder, so a hint never stalls on a big tree


def _is_project(path: Path, allow_legacy: bool = False) -> bool:
    """An initialised harness (.ai/); with *allow_legacy*, also the old layout (a top-level agents/ folder)."""
    return (path / HARNESS_ROOT).is_dir() or (allow_legacy and (path / "agents").is_dir())


def _nearby_projects(path: Path, agent: str | None = None) -> tuple[Path | None, list[str]]:
    """(the project above *path*, if any; projects up to two levels below, marked when they have *agent*)."""
    above = next((p for p in path.parents if (p / HARNESS_ROOT).is_dir()), None)
    below: list[str] = []
    seen = 0
    level = [path]
    for _depth in range(2):
        nxt = []
        for folder in level:
            try:
                children = sorted(c for c in folder.iterdir() if c.is_dir() and not c.is_symlink())
            except OSError:
                continue
            for child in children:
                if child.name in _SKIP_DIRS or child.name.startswith(".") or seen >= _SCAN_LIMIT:
                    continue
                seen += 1
                if (child / HARNESS_ROOT).is_dir():
                    rel = child.relative_to(path).as_posix()
                    has = agent and (child / HARNESS_ROOT / "agents" / agent / "agent-manifest.json").is_file()
                    below.append(f"{rel} (has {agent})" if has else rel)
                else:
                    nxt.append(child)
        level = nxt
    return above, below


def _assert_valid_project_root(project_root: str, agent: str | None = None, allow_legacy: bool = False) -> Path:
    """Resolve project_root and assert it contains an initialised AgentFactory harness (#143).

    Raises ClickException when the resolved path has no .ai/ subdirectory (with *allow_legacy*: nor agents/). The
    message says where the nearest projects are: the one above (when run inside .ai/ or an agent folder) and the
    ones up to two levels below, marking those that contain *agent*.
    """
    path = Path(project_root).resolve()
    if _is_project(path, allow_legacy):
        return path
    lines = [f"'{project_root}' ({path}) is not an AgentFactory project (no {HARNESS_ROOT}/ folder here)."]
    above, below = _nearby_projects(path, agent)
    if above is not None:
        lines.append(f"  You are inside the project at {above}: run the command there, or pass --project-root {above}.")
    with_agent = [b for b in below if "(has " in b]
    if below:
        shown = (with_agent + [b for b in below if b not in with_agent])[:_SHOWN]
        more = f" (+{len(below) - len(shown)} more)" if len(below) > len(shown) else ""
        lines.append(f"  Projects below this folder: {', '.join(shown)}{more}.")
    if with_agent:
        first = with_agent[0].split(" ")[0]
        lines.append(f"  Run it inside one (cd {first}) or pass --project-root {first}.")
    if above is None:
        lines.append("  To make this folder a project, run 'agentfactory-gen init' here.")
    raise click.ClickException("\n".join(lines))
