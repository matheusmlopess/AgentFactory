//! CRAFT conformance fixtures (contracts 0.3.0), vendored in AgentFactory's `src/tests/fixtures/craft/`.

use std::fs;
use std::path::{Path, PathBuf};

fn fixtures() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../src/tests/fixtures/craft")
}

fn files(dir: &str, suffix: &str) -> Vec<PathBuf> {
    let mut out: Vec<PathBuf> = fs::read_dir(fixtures().join(dir))
        .unwrap_or_else(|e| panic!("fixtures dir {dir}: {e}"))
        .map(|e| e.expect("dir entry").path())
        .filter(|p| p.to_string_lossy().ends_with(suffix))
        .collect();
    out.sort();
    assert!(!out.is_empty(), "no fixtures in {dir}");
    out
}

fn expected(path: &Path, suffix: &str) -> String {
    let name = path
        .file_name()
        .unwrap()
        .to_string_lossy()
        .replace(suffix, ".expected.txt");
    fs::read_to_string(path.with_file_name(name))
        .expect("expected.txt")
        .trim()
        .to_string()
}

fn read(path: &Path) -> String {
    fs::read_to_string(path).expect("fixture")
}

#[test]
fn valid_plans_have_no_issues() {
    for p in files("plans/valid", ".plan.json") {
        assert_eq!(
            craft_contracts::validate_plan(&read(&p)),
            Vec::<String>::new(),
            "{}",
            p.display()
        );
    }
}

#[test]
fn invalid_plans_report_the_expected_issue() {
    for p in files("plans/invalid", ".plan.json") {
        let want = expected(&p, ".plan.json");
        let got = craft_contracts::validate_plan(&read(&p));
        assert!(
            got.iter().any(|i| i.contains(&want)),
            "{}: want {want:?}, got {got:?}",
            p.display()
        );
    }
}

#[test]
fn valid_runs_have_no_issues() {
    for p in files("runs/valid", ".run.json") {
        assert_eq!(
            craft_contracts::validate_run(&read(&p)),
            Vec::<String>::new(),
            "{}",
            p.display()
        );
    }
}

#[test]
fn invalid_runs_report_exactly_the_expected_issue() {
    for p in files("runs/invalid", ".run.json") {
        let want = expected(&p, ".run.json");
        assert_eq!(
            craft_contracts::validate_run(&read(&p)),
            vec![want],
            "{}",
            p.display()
        );
    }
}

#[test]
fn legacy_0_5_0_run_misses_only_the_format_tag() {
    for p in files("runs/legacy", ".run.json") {
        assert_eq!(
            craft_contracts::validate_run(&read(&p)),
            vec!["$: missing required 'format'".to_string()]
        );
    }
}

#[test]
fn bad_json_is_reported_not_panicked() {
    assert!(craft_contracts::validate_plan("{")[0].starts_with("invalid JSON"));
    assert!(craft_contracts::validate_run("[]")[0].starts_with("$: expected object"));
}

fn sorted(v: &serde_json::Value) -> Vec<String> {
    let mut out: Vec<String> = v
        .as_array()
        .expect("array")
        .iter()
        .map(|s| s.as_str().expect("string").to_string())
        .collect();
    out.sort();
    out
}

#[test]
fn unit_zips_give_the_expected_gate_report() {
    for zip in files("units", ".zip") {
        let want: serde_json::Value =
            serde_json::from_str(&read(&zip.with_extension("gate.json"))).expect("gate.json");
        let got =
            craft_contracts::inspect_unit(&fs::read(&zip).expect("zip")).expect("readable ZIP");
        let name = zip.display();
        assert_eq!(
            got.has_manifest, want["has_manifest"],
            "{name}: has_manifest"
        );
        assert_eq!(
            got.structure_ok, want["structure_ok"],
            "{name}: structure_ok"
        );
        assert_eq!(serde_json::json!(got.names), want["names"], "{name}: names");
        let mut scripts = got.scripts.clone();
        scripts.sort();
        assert_eq!(scripts, sorted(&want["scripts"]), "{name}: scripts");
        let mut exe = got.executable_files.clone();
        exe.sort();
        assert_eq!(
            exe,
            sorted(&want["executable_files"]),
            "{name}: executable_files"
        );
    }
}

#[test]
fn not_a_zip_is_an_error_not_a_panic() {
    assert!(craft_contracts::inspect_unit(b"PK nope").is_err());
    assert!(craft_contracts::inspect_unit_json(b"").contains("\"error\""));
}

#[test]
fn json_fence_matches_the_python_regex() {
    use craft_contracts::first_json_fence as fence;
    assert_eq!(fence("a\n```json\n{}\n```\n"), Some("{}\n"));
    assert_eq!(fence("```json  \n \n{\"a\":1}```"), Some("{\"a\":1}"));
    assert_eq!(fence("```json {}```"), None); // no newline after the tag
    assert_eq!(fence("```json x\n```json\n[]\n```"), Some("[]\n")); // first tag has text before the newline
    assert_eq!(fence("```json\n{} no close"), None);
    assert_eq!(fence("notes"), None);
}

#[test]
fn shell_steps_follow_agentfactory_050() {
    use craft_contracts::workflow_has_shell_steps as shell;
    assert!(shell(br#"{"steps":[{"id":"a"}]}"#, "x.plan.json")); // type defaults to shell
    assert!(!shell(
        br#"{"steps":[{"id":"a","type":"agent"}]}"#,
        "x.plan.json"
    ));
    assert!(!shell(br#"{"name":"no steps"}"#, "x.plan.json"));
    assert!(shell(b"{bad", "x.plan.json"));
    assert!(shell(b"[1]", "x.plan.json")); // not an object
    assert!(shell(b"\xff", "x.plan.json")); // not UTF-8
    assert!(!shell(b"# notes", "w/workflows/x.md"));
    assert!(shell(b"```json\n{\"steps\":[{}]}\n```", "w/workflows/x.md"));
}
