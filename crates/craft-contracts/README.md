# craft-contracts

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
each GitHub release (`pip install craft_contracts-*.whl`); PyPI publishing waits for `PUBLISH_CRAFT_CONTRACTS=true`.
Next in R1: AgentFactory calls the Python module from its loader, the webapp replaces its hand-kept copies
(`plan.ts`, `inspect.ts`, `runs.ts`) with the WASM package, and release CI builds the wheel matrix.
