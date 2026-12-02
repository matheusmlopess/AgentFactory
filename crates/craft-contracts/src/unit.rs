//! The Portable Unit import gate (CRAFT ADR 0007): what in a unit ZIP could run, read before installing it.
//! Same rules as AgentFactory 0.5.0's `agent_gen.core.safety._inspect_zip`, which now calls this.

use std::io::{Cursor, Read};

use serde_json::{json, Value};

/// Folders whose files are gated by their content (`#!`, or a workflow with shell steps).
const CONTENT_DIRS: [&str; 2] = ["commands", "orchestration"];
/// A unit's structure is ok when it has a manifest and a member under one of these.
const TRACKED_DIRS: [&str; 5] = ["skills", "commands", "docs", "scripts", "orchestration"];
const WORKFLOW_SUFFIXES: [&str; 2] = [".workflow.json", ".plan.json"];

/// What the import gate reports for one unit ZIP.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct UnitGate {
    /// `agent-manifest.json` is at the root.
    pub has_manifest: bool,
    /// Every member name, in archive order.
    pub names: Vec<String>,
    /// Files (not directories) under `scripts/`.
    pub scripts: Vec<String>,
    /// `scripts` plus gated files under `commands/` and `orchestration/`, in archive order.
    pub executable_files: Vec<String>,
    /// `has_manifest` and at least one member under a tracked folder.
    pub structure_ok: bool,
}

impl UnitGate {
    pub fn to_json(&self) -> Value {
        json!({
            "has_manifest": self.has_manifest,
            "names": self.names,
            "scripts": self.scripts,
            "executable_files": self.executable_files,
            "structure_ok": self.structure_ok,
        })
    }
}

/// True when a member name is a workflow file: `*.workflow.json`, `*.plan.json`, or a `.md` under a `workflows/` folder.
pub fn is_workflow_member(name: &str) -> bool {
    WORKFLOW_SUFFIXES.iter().any(|s| name.ends_with(s))
        || (name.contains("/workflows/") && name.ends_with(".md"))
}

/// The body of the first ```` ```json ```` block, like Python's `re.search(r"```json\s*\n(.*?)```", text, re.DOTALL)`.
pub fn first_json_fence(text: &str) -> Option<&str> {
    let mut from = 0;
    while let Some(rel) = text[from..].find("```json") {
        let after = from + rel + "```json".len();
        let ws_len = text[after..]
            .char_indices()
            .find(|(_, c)| !c.is_whitespace())
            .map_or(text.len() - after, |(i, _)| i);
        // `\s*\n`: the block starts after the last newline in the whitespace run.
        if let Some(nl) = text[after..after + ws_len].rfind('\n') {
            let start = after + nl + 1;
            return text[start..]
                .find("```")
                .map(|end| &text[start..start + end]);
        }
        from = after;
    }
    None
}

/// True when a workflow declares a shell step (a step whose `type` is `shell` or missing), or can't be parsed.
/// A `.md` without a ```` ```json ```` block is not a workflow (false).
pub fn workflow_has_shell_steps(raw: &[u8], name: &str) -> bool {
    let Ok(text) = std::str::from_utf8(raw) else {
        return true;
    };
    let body = if name.ends_with(".md") {
        match first_json_fence(text) {
            Some(block) => block,
            None => return false,
        }
    } else {
        text
    };
    let Ok(data) = serde_json::from_str::<Value>(body) else {
        return true;
    };
    let Some(obj) = data.as_object() else {
        return true;
    };
    match obj.get("steps") {
        None => false,
        Some(Value::Array(steps)) => steps.iter().any(|s| {
            s.as_object()
                .is_some_and(|m| m.get("type").is_none_or(|t| t.as_str() == Some("shell")))
        }),
        // A string or an object iterates to non-steps in AgentFactory 0.5.0; anything else could not be read.
        Some(Value::String(_)) | Some(Value::Object(_)) => false,
        Some(_) => true,
    }
}

fn top_dir(name: &str) -> &str {
    name.split('/').next().unwrap_or("")
}

/// Inspect a unit ZIP without extracting it. Err when the bytes are not a readable ZIP archive.
pub fn inspect_unit(zip_bytes: &[u8]) -> Result<UnitGate, String> {
    let mut archive = zip::ZipArchive::new(Cursor::new(zip_bytes))
        .map_err(|e| format!("not a ZIP archive: {e}"))?;
    let mut names = Vec::with_capacity(archive.len());
    for i in 0..archive.len() {
        let name = archive
            .name_for_index(i)
            .ok_or_else(|| format!("ZIP entry {i} has no name"))?
            .to_string();
        names.push(name);
    }
    let mut gated = Vec::new();
    for (i, name) in names.iter().enumerate() {
        if name.ends_with('/') || !CONTENT_DIRS.contains(&top_dir(name)) {
            continue;
        }
        let mut content = Vec::new();
        let readable = archive
            .by_index(i)
            .map_err(|e| e.to_string())
            .and_then(|mut f| f.read_to_end(&mut content).map_err(|e| e.to_string()))
            .is_ok();
        // A member we cannot read cannot be shown to be harmless: gate it like a script.
        if !readable
            || content.starts_with(b"#!")
            || (is_workflow_member(name) && workflow_has_shell_steps(&content, name))
        {
            gated.push(name.clone());
        }
    }
    let scripts: Vec<String> = names
        .iter()
        .filter(|n| n.starts_with("scripts/") && !n.ends_with('/'))
        .cloned()
        .collect();
    let has_manifest = names.iter().any(|n| n == "agent-manifest.json");
    let tracked = TRACKED_DIRS
        .iter()
        .any(|d| names.iter().any(|n| n.starts_with(&format!("{d}/"))));
    let mut executable_files = scripts.clone();
    executable_files.extend(gated);
    Ok(UnitGate {
        has_manifest,
        structure_ok: has_manifest && tracked,
        names,
        scripts,
        executable_files,
    })
}

/// [`inspect_unit`] as JSON text: the report object, or `{"error": "..."}`.
pub fn inspect_unit_json(zip_bytes: &[u8]) -> String {
    match inspect_unit(zip_bytes) {
        Ok(gate) => gate.to_json().to_string(),
        Err(e) => json!({ "error": e }).to_string(),
    }
}
