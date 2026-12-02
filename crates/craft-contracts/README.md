# craft-contracts

<!-- version: 1.1.0 -->

Rust core for the CRAFT contracts that AgentFactory owns (CRAFT ADR 0006, phase R1):

| Function | Contract | Same messages as |
|---|---|---|
| `validate_plan(json)` | `craft-plan/0.1` (ADR 0002) | `agentfactory-gen orchestrate validate` |
| `validate_run(json)` | `craft-run/0.1` (ADR 0005) | CRAFT's schema validator (`craft.py`) |

Both return every problem found; an empty list means valid.

```bash
cargo test                                            # native, runs the CRAFT conformance fixtures
wasm-pack build --target web -- --features wasm       # pkg/ for the webapp: validatePlan / validateRun / formats
maturin build --release                               # Python wheel: import craft_contracts
```

The fixtures are the copy vendored in `src/tests/fixtures/craft/` (contracts 0.2.0); every implementation must pass the same
files. Wheels for Linux, macOS and Windows are built by `.github/workflows/craft-contracts-wheels.yml` and attached to
each GitHub release (`pip install craft_contracts-*.whl`). PyPI is legacy for this module: the publish job stays off
(`PUBLISH_CRAFT_CONTRACTS` unset).

## Who uses it (R1 done, 2026-12-02)

| Consumer | How | Since |
|---|---|---|
| AgentFactory `orchestrate` | PyO3 module, picked by `AGENTFACTORY_CONTRACTS=auto\|rust\|python` (`src/agent_gen/orchestrate/rust_core.py`) | #234 |
| agentfactory-webapp | WASM package vendored in `vendor/craft-contracts/`, checks plans and run records | webapp #26 |
| agentfactory-harness | not yet: its zod schema reads the canonical plan (harness #32); using the WASM build is optional (CRAFT A-H-9) | — |

Next (R2): the ZIP import gate (`core/safety.py`) and the rest of `orchestrate` move into this crate, and the Python
copies are deleted.
