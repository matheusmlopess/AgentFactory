//! Python extension `agent_gen._contracts`, compiled into the agentfactory-gen wheel (root `pyproject.toml`,
//! maturin, feature `python`; CRAFT ADR 0006 R2).

use pyo3::prelude::*;

/// Problems in a canonical plan (`craft-plan/0.1`) given as JSON text; empty = valid.
#[pyfunction]
fn validate_plan(json: &str) -> Vec<String> {
    crate::validate_plan(json)
}

/// Problems in a run record (`craft-run/0.1`) given as JSON text; empty = valid.
#[pyfunction]
fn validate_run(json: &str) -> Vec<String> {
    crate::validate_run(json)
}

/// The import gate's report for a unit ZIP, as JSON text (`{"error": ...}` when it is not a ZIP).
#[pyfunction]
fn inspect_unit(zip_bytes: &[u8]) -> String {
    crate::inspect_unit_json(zip_bytes)
}

/// True when a workflow file declares a shell step or can't be parsed (`name` decides .md vs JSON).
#[pyfunction]
fn workflow_has_shell_steps(raw: &[u8], name: &str) -> bool {
    crate::workflow_has_shell_steps(raw, name)
}

#[pymodule]
#[pyo3(name = "_contracts")]
fn contracts_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(validate_plan, m)?)?;
    m.add_function(wrap_pyfunction!(validate_run, m)?)?;
    m.add_function(wrap_pyfunction!(inspect_unit, m)?)?;
    m.add_function(wrap_pyfunction!(workflow_has_shell_steps, m)?)?;
    m.add("PLAN_FORMAT", crate::PLAN_FORMAT)?;
    m.add("RUN_FORMAT", crate::RUN_FORMAT)?;
    Ok(())
}
