"""The Rust core that checks canonical plans (CRAFT ADR 0006).

`agent_gen._contracts` is compiled from `crates/craft-contracts` into the agentfactory-gen wheel (maturin), so
AgentFactory, the webapp (the same crate as WebAssembly) and the CRAFT conformance fixtures share one implementation.
There is no Python copy of these checks any more (R2); a source checkout needs `pip install -e .` (Rust toolchain).
"""

from __future__ import annotations

import json
from types import ModuleType
from typing import Any

PLAN_FORMAT = "craft-plan/0.1"
BUILD_HINT = "reinstall agentfactory-gen, or in a source checkout run `pip install -e .` (needs a Rust toolchain)"


def core() -> ModuleType:
    """The compiled `agent_gen._contracts` module; RuntimeError with a fix when it is missing or out of date."""
    try:
        from agent_gen import _contracts
    except ImportError as exc:
        raise RuntimeError(f"the Rust core agent_gen._contracts is not built ({BUILD_HINT})") from exc
    if getattr(_contracts, "PLAN_FORMAT", None) != PLAN_FORMAT:
        raise RuntimeError(
            f"agent_gen._contracts implements {getattr(_contracts, 'PLAN_FORMAT', '?')}, this release reads "
            f"{PLAN_FORMAT} ({BUILD_HINT})"
        )
    return _contracts


def plan_issues(data: Any) -> list[str]:
    """Every problem in a canonical plan (empty = valid)."""
    return list(core().validate_plan(json.dumps(data)))


def run_issues(data: Any) -> list[str]:
    """Every problem in a run record (`craft-run/0.1`, CRAFT ADR 0005; empty = valid)."""
    return list(core().validate_run(json.dumps(data)))
