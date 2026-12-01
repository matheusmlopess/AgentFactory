//! CRAFT conformance fixtures (contracts 0.2.0), vendored in AgentFactory's `src/tests/fixtures/craft/`.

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
