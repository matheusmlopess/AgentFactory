//! CRAFT contract validation shared by every implementation (CRAFT ADR 0006, phase R1).
//!
//! - [`validate_plan`]: a canonical orchestration plan, `craft-plan/0.1` (ADR 0002). Same rules and messages as
//!   AgentFactory's `orchestrate validate` (`canonical_issues` + `Workflow.validate`).
//! - [`validate_run`]: an orchestration run record, `craft-run/0.1` (ADR 0005). Same messages as CRAFT's schema
//!   validator.
//!
//! - [`inspect_unit`]: the Portable Unit import gate (ADR 0007): what in a unit ZIP could run.
//!
//! The validators return every problem found (empty = valid). Builds: native (`cargo test`), WebAssembly for the webapp
//! (`--features wasm`, see `wasm.rs`) and a Python module for AgentFactory (`--features python`, maturin).
//! Conformance: `tests/fixtures.rs` runs the CRAFT fixtures vendored in `src/tests/fixtures/craft/`.

mod plan;
mod pyrepr;
mod run;
mod unit;

#[cfg(feature = "python")]
mod python;
#[cfg(feature = "wasm")]
mod wasm;

pub use plan::{plan_issues, PLAN_FORMAT};
pub use run::{run_issues, RUN_FORMAT};
pub use unit::{
    first_json_fence, inspect_unit, inspect_unit_json, is_workflow_member,
    workflow_has_shell_steps, UnitGate,
};

/// Problems in a canonical plan given as JSON text (empty = valid).
pub fn validate_plan(json: &str) -> Vec<String> {
    match serde_json::from_str(json) {
        Ok(value) => plan_issues(&value),
        Err(e) => vec![format!("invalid JSON: {e}")],
    }
}

/// Problems in a run record given as JSON text (empty = valid).
pub fn validate_run(json: &str) -> Vec<String> {
    match serde_json::from_str(json) {
        Ok(value) => run_issues(&value),
        Err(e) => vec![format!("invalid JSON: {e}")],
    }
}
