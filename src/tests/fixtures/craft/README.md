# Conformance fixtures
<!-- version: 0.3.0 -->

Test vectors every implementation of the CRAFT contracts loads in its own tests (ADR 0005, proposal 0003 R0). Version follows
`contracts/VERSION`. Members copy this folder at a pinned version; CRAFT never pushes it into members (ADR 0001).

| Folder | Contract | Expected result |
|---|---|---|
| `plans/valid/` | `craft-plan/0.1` | validates (AgentFactory may warn about the `anthropic` step) |
| `plans/invalid/*.plan.json` | `craft-plan/0.1` | rejected; the message contains the line in `*.expected.txt` (AgentFactory 0.5.0 wording) |
| `plans/undecided/` | `craft-plan/0.1` | the contract is silent (unknown mode, no steps, `dag` + `delegate`); AgentFactory 0.5.0 accepts them. Owner decides (A-AF-24) |
| `runs/valid/` | `craft-run/0.1` | validates; real AgentFactory 0.5.0 records with the `format` tag added (one finished, one paused) |
| `runs/legacy/` | AgentFactory 0.5.0 | the untagged shape readers accept for one release; differs from `runs/valid/…finished` only by `format` |
| `runs/invalid/` | `craft-run/0.1` | rejected with exactly the error in `*.expected.txt` (craft's schema validator wording) |
| `manifests/valid/`, `manifests/invalid/` | `portable-unit` | as for runs |
| `units/<case>.zip` | `portable-unit` import gate (ADR 0007) | gives the `has_manifest`, `structure_ok`, `names`, `scripts` and `executable_files` in `<case>.gate.json` (lists as sets). Built by `units/make_units.py` |

Checks: `python3 -m pytest tests/` (runs and manifests against the schemas; unit ZIPs rebuild byte for byte), and
hypotheses H-FX-1 (`scripts/check_plan_fixtures.py`) and H-FX-2 (`scripts/check_unit_fixtures.py`), which run
AgentFactory's validator and import gate in a scratch clone.

The run records came from `agentfactory-gen orchestrate run plans/valid/release-notes-shell.plan.json --json` (plain and
`--mode checkpoint`) in a scratch project, AgentFactory at `307533b`, on 2026-11-30.
