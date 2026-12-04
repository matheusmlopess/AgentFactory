//! WebAssembly bindings for the webapp (`wasm-pack build --target web -- --features wasm`).
//! Each function takes JSON text and returns a JSON array of problem strings (empty = valid).

use wasm_bindgen::prelude::*;

fn as_json(issues: Vec<String>) -> String {
    serde_json::to_string(&issues).expect("a list of strings serializes")
}

/// Problems in a canonical plan (`craft-plan/0.1`), as a JSON array of strings.
#[wasm_bindgen(js_name = validatePlan)]
pub fn validate_plan(json: &str) -> String {
    as_json(crate::validate_plan(json))
}

/// Problems in a run record (`craft-run/0.1`), as a JSON array of strings.
#[wasm_bindgen(js_name = validateRun)]
pub fn validate_run(json: &str) -> String {
    as_json(crate::validate_run(json))
}

/// The import gate's report for a unit ZIP (ADR 0007), as JSON text (`{"error": ...}` when it is not a ZIP).
#[wasm_bindgen(js_name = inspectUnit)]
pub fn inspect_unit(zip_bytes: &[u8]) -> String {
    crate::inspect_unit_json(zip_bytes)
}

/// True when a member name is a workflow file (`*.workflow.json`, `*.plan.json`, or a `.md` under `workflows/`).
#[wasm_bindgen(js_name = isWorkflowMember)]
pub fn is_workflow_member(name: &str) -> bool {
    crate::is_workflow_member(name)
}

/// The contract formats this build implements.
#[wasm_bindgen(js_name = formats)]
pub fn formats() -> String {
    as_json(vec![crate::PLAN_FORMAT.into(), crate::RUN_FORMAT.into()])
}
