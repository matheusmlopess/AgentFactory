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

#[pymodule]
#[pyo3(name = "_contracts")]
fn contracts_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(validate_plan, m)?)?;
    m.add_function(wrap_pyfunction!(validate_run, m)?)?;
    m.add("PLAN_FORMAT", crate::PLAN_FORMAT)?;
    m.add("RUN_FORMAT", crate::RUN_FORMAT)?;
    Ok(())
}
