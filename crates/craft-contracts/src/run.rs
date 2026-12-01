//! `craft-run/0.1` (CRAFT ADR 0005, `contracts/orchestration-run.schema.json`). Messages match craft.py's schema
//! validator, so the fixtures' `*.expected.txt` files hold for every implementation.

use crate::pyrepr::{list_repr, str_repr, type_name, value_repr};
use serde_json::{Map, Value};

pub const RUN_FORMAT: &str = "craft-run/0.1";
const REQUIRED: &[&str] = &[
    "format",
    "run_id",
    "workflow_name",
    "mode",
    "ok",
    "started_at",
    "statuses",
    "evidence",
];
const MODES: &[&str] = &["sequential", "dag", "checkpoint"];
const STATUSES: &[&str] = &["pending", "success", "failed", "skipped", "blocked"];
const EVIDENCE_REQUIRED: &[&str] = &[
    "step_id",
    "command",
    "exit_code",
    "stdout",
    "stderr",
    "timestamp",
    "attempt",
];

#[derive(Clone, Copy)]
enum Kind {
    Str,
    Int,
    Bool,
    Obj,
    Arr,
    StrOrNull,
}

impl Kind {
    fn accepts(self, v: &Value) -> bool {
        match self {
            Kind::Str => v.is_string(),
            Kind::Int => v.is_i64() || v.is_u64(),
            Kind::Bool => v.is_boolean(),
            Kind::Obj => v.is_object(),
            Kind::Arr => v.is_array(),
            Kind::StrOrNull => v.is_string() || v.is_null(),
        }
    }
    fn name(self) -> &'static str {
        match self {
            Kind::Str => "string",
            Kind::Int => "integer",
            Kind::Bool => "boolean",
            Kind::Obj => "object",
            Kind::Arr => "array",
            Kind::StrOrNull => "['string', 'null']",
        }
    }
}

fn type_ok(v: &Value, kind: Kind, path: &str, errs: &mut Vec<String>) -> bool {
    if kind.accepts(v) {
        true
    } else {
        errs.push(format!(
            "{path}: expected {}, got {}",
            kind.name(),
            type_name(v)
        ));
        false
    }
}

fn is_iso_date_time(s: &str) -> bool {
    let b = s.as_bytes();
    b.len() >= 11
        && b[..4].iter().all(u8::is_ascii_digit)
        && b[4] == b'-'
        && b[5..7].iter().all(u8::is_ascii_digit)
        && b[7] == b'-'
        && b[8..10].iter().all(u8::is_ascii_digit)
        && b[10] == b'T'
}

fn pattern(v: &Value, ok: fn(&str) -> bool, regex: &str, path: &str, errs: &mut Vec<String>) {
    if let Some(s) = v.as_str() {
        if !ok(s) {
            errs.push(format!("{path}: {} does not match {regex}", str_repr(s)));
        }
    }
}

fn enum_of(v: &Value, allowed: &[&str], path: &str, errs: &mut Vec<String>) {
    if !v.as_str().is_some_and(|s| allowed.contains(&s)) {
        errs.push(format!(
            "{path}: {} not in {}",
            value_repr(v),
            list_repr(allowed)
        ));
    }
}

/// Every problem in a run record (empty = valid).
pub fn run_issues(data: &Value) -> Vec<String> {
    let mut errs = Vec::new();
    let Some(root) = data.as_object() else {
        return vec![format!("$: expected object, got {}", type_name(data))];
    };
    errs.extend(
        REQUIRED
            .iter()
            .filter(|k| !root.contains_key(**k))
            .map(|k| format!("$: missing required '{k}'")),
    );
    for (key, v) in root {
        let path = format!("$.{key}");
        match key.as_str() {
            "format" => {
                if type_ok(v, Kind::Str, &path, &mut errs) && v != RUN_FORMAT {
                    errs.push(format!("{path}: {} is not '{RUN_FORMAT}'", value_repr(v)));
                }
            }
            "run_id" => {
                if type_ok(v, Kind::Str, &path, &mut errs) {
                    pattern(
                        v,
                        |s| {
                            s.len() >= 10
                                && s.starts_with("run-")
                                && s[4..]
                                    .bytes()
                                    .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
                        },
                        "^run-[0-9a-f]{6,}$",
                        &path,
                        &mut errs,
                    );
                }
            }
            "workflow_name" | "workflow_id" => {
                type_ok(v, Kind::Str, &path, &mut errs);
            }
            "mode" => {
                if type_ok(v, Kind::Str, &path, &mut errs) {
                    enum_of(v, MODES, &path, &mut errs);
                }
            }
            "ok" => {
                type_ok(v, Kind::Bool, &path, &mut errs);
            }
            "started_at" => {
                if type_ok(v, Kind::Str, &path, &mut errs) {
                    pattern(
                        v,
                        is_iso_date_time,
                        "^\\d{4}-\\d{2}-\\d{2}T",
                        &path,
                        &mut errs,
                    );
                }
            }
            "finished_at" | "paused_at" => {
                type_ok(v, Kind::StrOrNull, &path, &mut errs);
            }
            "statuses" => {
                if type_ok(v, Kind::Obj, &path, &mut errs) {
                    for (step, status) in v.as_object().into_iter().flatten() {
                        let p = format!("{path}.{step}");
                        if type_ok(status, Kind::Str, &p, &mut errs) {
                            enum_of(status, STATUSES, &p, &mut errs);
                        }
                    }
                }
            }
            "evidence" => {
                if type_ok(v, Kind::Arr, &path, &mut errs) {
                    for (i, item) in v.as_array().into_iter().flatten().enumerate() {
                        evidence_issues(item, &format!("{path}[{i}]"), &mut errs);
                    }
                }
            }
            "workflow_snapshot" => {
                type_ok(v, Kind::Obj, &path, &mut errs);
            }
            _ => errs.push(format!("$: unexpected property '{key}'")),
        }
    }
    errs
}

fn evidence_issues(item: &Value, path: &str, errs: &mut Vec<String>) {
    if !type_ok(item, Kind::Obj, path, errs) {
        return;
    }
    let item: &Map<String, Value> = item.as_object().expect("checked");
    errs.extend(
        EVIDENCE_REQUIRED
            .iter()
            .filter(|k| !item.contains_key(**k))
            .map(|k| format!("{path}: missing required '{k}'")),
    );
    for (key, v) in item {
        let p = format!("{path}.{key}");
        match key.as_str() {
            "step_id" | "command" | "stdout" | "stderr" => {
                type_ok(v, Kind::Str, &p, errs);
            }
            "exit_code" => {
                type_ok(v, Kind::Int, &p, errs);
            }
            "attempt" => {
                if type_ok(v, Kind::Int, &p, errs) && v.as_i64().is_some_and(|n| n < 1) {
                    errs.push(format!("{p}: {} is below the minimum 1", value_repr(v)));
                }
            }
            "timestamp" => {
                if type_ok(v, Kind::Str, &p, errs) {
                    pattern(v, is_iso_date_time, "^\\d{4}-\\d{2}-\\d{2}T", &p, errs);
                }
            }
            _ => errs.push(format!("{path}: unexpected property '{key}'")),
        }
    }
}
