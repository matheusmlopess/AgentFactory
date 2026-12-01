"""Which implementation checks canonical plans: the Rust core or this package (CRAFT ADR 0006, phase R1).

The `craft_contracts` module is built from `crates/craft-contracts` (maturin) and ships as its own wheel. When it is
installed, canonical plans (`craft-plan/*`) are validated by it, so AgentFactory, the webapp (WASM) and the CRAFT
fixtures share one implementation. Without it, `canonical.py` and `models.py` do the same checks in Python.

`AGENTFACTORY_CONTRACTS` picks the backend: `auto` (default: Rust when installed), `rust` (fail when it is missing)
or `python`.
"""

from __future__ import annotations

import json
import os
from types import ModuleType
from typing import Any

ENV = "AGENTFACTORY_CONTRACTS"
CHOICES = ("auto", "rust", "python")
PLAN_FORMAT = "craft-plan/0.1"
INSTALL_HINT = "pip install craft-contracts (wheel from the AgentFactory GitHub release) or maturin develop -m crates/craft-contracts/Cargo.toml"


def _module() -> ModuleType | None:
    choice = os.environ.get(ENV, "auto").strip().lower() or "auto"
    if choice not in CHOICES:
        raise ValueError(f"{ENV}={choice!r}: use one of {list(CHOICES)}")
    if choice == "python":
        return None
    try:
        import craft_contracts
    except ImportError:
        if choice == "rust":
            raise RuntimeError(f"{ENV}=rust but the craft_contracts module is not installed ({INSTALL_HINT})") from None
        return None
    if getattr(craft_contracts, "PLAN_FORMAT", None) != PLAN_FORMAT:
        if choice == "rust":
            raise RuntimeError(
                f"craft_contracts implements {craft_contracts.PLAN_FORMAT}, this release reads {PLAN_FORMAT}"
            )
        return None  # an older or newer core than this release: keep the Python checks
    return craft_contracts


def backend() -> str:
    """'rust' when canonical plans are checked by the craft_contracts module, else 'python'."""
    return "rust" if _module() is not None else "python"


def plan_issues(data: Any) -> list[str] | None:
    """Every problem in a canonical plan according to the Rust core, or None when the Python checks apply."""
    core = _module()
    if core is None:
        return None
    return list(core.validate_plan(json.dumps(data)))
