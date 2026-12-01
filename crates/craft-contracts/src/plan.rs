//! `craft-plan/0.1` (CRAFT ADR 0002). Mirrors AgentFactory `orchestrate/canonical.py` (`canonical_issues`) and
//! `orchestrate/models.py` (`Workflow.validate`, `WorkflowStep.validate`), messages included.

use crate::pyrepr::{list_repr, str_repr};
use serde_json::{Map, Value};
use std::collections::{BTreeSet, HashMap};

pub const PLAN_FORMAT: &str = "craft-plan/0.1";
const ROOT_FIELDS: &[&str] = &["version", "name", "description", "mode", "steps"];
const STEP_FIELDS: &[&str] = &[
    "id",
    "type",
    "description",
    "command",
    "agent",
    "provider",
    "model",
    "prompt",
    "depends_on",
    "expects",
    "remediation",
    "max_retries",
    "timeout_seconds",
    "security_clearance",
    "evidence_capture",
];
const STEP_TYPES: &[&str] = &["shell", "agent", "delegate"];
const PROVIDERS: &[&str] = &["cli", "anthropic", "openai"];
const REMEDIATION: &[&str] = &["retry", "escalate", "skip", "abort"];
const CLEARANCES: &[&str] = &["approved", "conditional", "blocked"];

fn is_ext(key: &str) -> bool {
    key.starts_with("x-")
}

fn is_step_id(s: &str) -> bool {
    !s.is_empty()
        && s.bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_' || b == b'-')
}

fn str_of<'a>(o: &'a Map<String, Value>, key: &str) -> &'a str {
    o.get(key).and_then(Value::as_str).unwrap_or("")
}

/// Every problem in a canonical plan (empty = valid).
pub fn plan_issues(data: &Value) -> Vec<String> {
    let Some(root) = data.as_object() else {
        return vec!["plan root must be a JSON object".into()];
    };
    if let Some(v) = root.get("version").and_then(Value::as_str) {
        if v.starts_with("craft-plan/") && v != PLAN_FORMAT {
            return vec![format!(
                "unsupported version {} (expected {PLAN_FORMAT})",
                str_repr(v)
            )];
        }
    }
    let issues = schema_issues(root);
    if !issues.is_empty() {
        return issues;
    }
    workflow_issues(root)
}

/// `canonical_issues`: the shape of the plan.
fn schema_issues(root: &Map<String, Value>) -> Vec<String> {
    let mut issues = Vec::new();
    if root.get("version").and_then(Value::as_str) != Some(PLAN_FORMAT) {
        issues.push(format!("version must be '{PLAN_FORMAT}'"));
    }
    if str_of(root, "name").is_empty() {
        issues.push("plan requires a non-empty 'name'".into());
    }
    let mut unknown: Vec<&str> = root
        .keys()
        .map(String::as_str)
        .filter(|k| !ROOT_FIELDS.contains(k) && !is_ext(k))
        .collect();
    unknown.sort_unstable();
    if !unknown.is_empty() {
        issues.push(format!(
            "unknown root field(s): {} (extensions must start with 'x-')",
            list_repr(&unknown)
        ));
    }
    let Some(steps) = root.get("steps").and_then(Value::as_array) else {
        issues.push("'steps' must be an array".into());
        return issues;
    };
    for (i, step) in steps.iter().enumerate() {
        let mut place = format!("steps[{i}]");
        let Some(step) = step.as_object() else {
            issues.push(format!("{place}: must be an object"));
            continue;
        };
        match step.get("id").and_then(Value::as_str) {
            Some(id) if is_step_id(id) => place = format!("step '{id}'"),
            Some(id) => issues.push(format!(
                "{place}: id {} must match ^[a-z0-9_-]+$",
                str_repr(id)
            )),
            None => issues.push(format!(
                "{place}: id {} must match ^[a-z0-9_-]+$",
                step.get("id")
                    .map(crate::pyrepr::value_repr)
                    .unwrap_or_else(|| "None".into())
            )),
        }
        if !step
            .get("type")
            .and_then(Value::as_str)
            .is_some_and(|t| STEP_TYPES.contains(&t))
        {
            issues.push(format!(
                "{place}: type must be one of {}",
                list_repr(STEP_TYPES)
            ));
        }
        let mut unknown: Vec<&str> = step
            .keys()
            .map(String::as_str)
            .filter(|k| !STEP_FIELDS.contains(k) && !is_ext(k))
            .collect();
        unknown.sort_unstable();
        if !unknown.is_empty() {
            issues.push(format!("{place}: unknown field(s) {}", list_repr(&unknown)));
        }
        for (key, allowed) in [
            ("provider", PROVIDERS),
            ("remediation", REMEDIATION),
            ("security_clearance", CLEARANCES),
        ] {
            if let Some(v) = step.get(key) {
                if !v.as_str().is_some_and(|s| allowed.contains(&s)) {
                    issues.push(format!(
                        "{place}: {key} must be one of {}",
                        list_repr(allowed)
                    ));
                }
            }
        }
        for key in ["max_retries", "timeout_seconds"] {
            if let Some(v) = step.get(key) {
                if !(v.is_u64()) {
                    issues.push(format!("{place}: {key} must be a non-negative integer"));
                }
            }
        }
        if let Some(deps) = step.get("depends_on") {
            if !deps
                .as_array()
                .is_some_and(|a| a.iter().all(Value::is_string))
            {
                issues.push(format!("{place}: depends_on must be an array of step ids"));
            }
        }
    }
    issues
}

/// `Workflow.validate` + `WorkflowStep.validate`, on a plan whose shape is already valid. AgentFactory stops at
/// the first problem; this reports them in the same order.
fn workflow_issues(root: &Map<String, Value>) -> Vec<String> {
    let steps: Vec<&Map<String, Value>> = root["steps"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_object)
        .collect();
    let ids: Vec<&str> = steps.iter().map(|s| str_of(s, "id")).collect();
    let deps_of = |s: &Map<String, Value>| -> Vec<String> {
        s.get("depends_on")
            .and_then(Value::as_array)
            .map(|a| {
                a.iter()
                    .filter_map(Value::as_str)
                    .map(String::from)
                    .collect()
            })
            .unwrap_or_default()
    };
    let mut issues = Vec::new();
    let mut counts: HashMap<&str, usize> = HashMap::new();
    for id in &ids {
        *counts.entry(id).or_default() += 1;
    }
    let dupes: BTreeSet<&str> = counts
        .iter()
        .filter(|(_, n)| **n > 1)
        .map(|(id, _)| *id)
        .collect();
    if !dupes.is_empty() {
        let d: Vec<&str> = dupes.into_iter().collect();
        issues.push(format!("duplicate step id(s): {}", list_repr(&d)));
        return issues;
    }
    for (s, id) in steps.iter().zip(&ids) {
        for dep in deps_of(s) {
            if !ids.contains(&dep.as_str()) {
                issues.push(format!("step '{id}': depends_on unknown step '{dep}'"));
            }
        }
    }
    if !issues.is_empty() {
        return issues;
    }
    // Kahn's algorithm; whatever never becomes ready is part of (or behind) a cycle.
    let mut indegree: HashMap<&str, usize> = HashMap::new();
    let mut dependents: HashMap<String, Vec<&str>> = HashMap::new();
    for (s, id) in steps.iter().zip(&ids) {
        let deps: BTreeSet<String> = deps_of(s).into_iter().collect();
        indegree.insert(id, deps.len());
        for dep in deps {
            dependents.entry(dep).or_default().push(id);
        }
    }
    let mut ready: Vec<&str> = ids.iter().copied().filter(|id| indegree[id] == 0).collect();
    let mut done = 0;
    while let Some(id) = ready.pop() {
        done += 1;
        for dependent in dependents.get(id).cloned().unwrap_or_default() {
            let n = indegree.get_mut(dependent).expect("known step");
            *n -= 1;
            if *n == 0 {
                ready.push(dependent);
            }
        }
    }
    if done < ids.len() {
        let mut stuck: Vec<&str> = ids.iter().copied().filter(|id| indegree[id] > 0).collect();
        stuck.sort_unstable();
        return vec![format!(
            "depends_on has a cycle among steps {}",
            list_repr(&stuck)
        )];
    }
    for (s, id) in steps.iter().zip(&ids) {
        let kind = str_of(s, "type");
        if kind == "shell" && str_of(s, "command").is_empty() {
            issues.push(format!("step '{id}': shell step requires 'command'"));
        }
        if (kind == "agent" || kind == "delegate") && str_of(s, "prompt").is_empty() {
            issues.push(format!("step '{id}': {kind} step requires 'prompt'"));
        }
        let expects = str_of(s, "expects");
        if !expects.is_empty()
            && expects != "nonempty"
            && expects != "json"
            && !expects.starts_with("regex:")
        {
            issues.push(format!(
                "step '{id}': expects must be nonempty|json|regex:<pattern>"
            ));
        }
    }
    issues
}
