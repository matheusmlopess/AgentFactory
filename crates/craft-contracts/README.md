# craft-contracts

<!-- version: 1.2.0 -->

Rust core for the CRAFT contracts that AgentFactory owns (CRAFT ADR 0006, phase R1):

| Function | Contract | Same messages as |
|---|---|---|
| `validate_plan(json)` | `craft-plan/0.1` (ADR 0002) | `agentfactory-gen orchestrate validate` |
| `validate_run(json)` | `craft-run/0.1` (ADR 0005) | CRAFT's schema validator (`craft.py`) |

Both return every problem found; an empty list means valid.

```bash
cargo test                                            # native, runs the CRAFT conformance fixtures
wasm-pack build --target web -- --features wasm       # pkg/ for the webapp: validatePlan / validateRun / formats
pip install -e ../..                                  # from the repo root: agentfactory-gen with agent_gen._contracts
```

The fixtures are the copy vendored in `src/tests/fixtures/craft/` (contracts 0.2.0); every implementation must pass the same
files. The Python extension is not a package of its own: the repo-root `pyproject.toml` (maturin) compiles it into
the agentfactory-gen wheels (`.github/workflows/wheels.yml`: Linux, macOS, Windows), which go to PyPI and the GitHub
release (CRAFT ADR 0006 R2).

## Who uses it (R1 done, 2026-12-02)

| Consumer | How | Since |
|---|---|---|
| AgentFactory `orchestrate` | `agent_gen._contracts`, compiled into the package; the only implementation (`src/agent_gen/orchestrate/rust_core.py`) | #234, R2 |
| agentfactory-webapp | WASM package vendored in `vendor/craft-contracts/`, checks plans and run records | webapp #26 |
| agentfactory-harness | not yet: its zod schema reads the canonical plan (harness #32); using the WASM build is optional (CRAFT A-H-9) | — |

R2 (in progress): the Python copy of the plan checks is deleted and the core ships inside agentfactory-gen. Next: the
ZIP import gate (`core/safety.py`) and the rest of `orchestrate` move into this crate.
