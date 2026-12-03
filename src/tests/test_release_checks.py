"""Release gate: major releases must reference updated user tests (scripts/release_checks.py, #240)."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "release_checks", Path(__file__).resolve().parents[2] / "scripts" / "release_checks.py"
)
rc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rc)

CHANGELOG = """# Changelog

## [v0.6.0] - 2027-01-10

### Changed
- Vendor-neutral adapters.

{line}

## [v0.5.1] - 2026-12-20
- fix
"""


@pytest.mark.parametrize(
    ("previous", "new", "major"),
    [
        ("v0.5.0", "v0.5.1", False),
        ("v0.5.3", "v0.6.0", True),
        ("v0.9.0", "v1.0.0", True),
        ("v1.4.2", "v1.5.0", False),
        ("v1.4.2", "v2.0.0", True),
        (None, "v0.1.0", True),
    ],
)
def test_what_counts_as_major(previous, new, major):
    assert rc.is_major(previous, new) is major


def test_a_patch_release_needs_nothing():
    assert rc.check_user_tests("v0.5.1", "v0.5.0", CHANGELOG.format(line="")) is None


def test_a_major_release_without_the_line_is_refused():
    problem = rc.check_user_tests("v0.6.0", "v0.5.1", CHANGELOG.format(line=""))
    assert problem and "User tests:" in problem and "major release after v0.5.1" in problem


def test_a_major_release_with_the_line_passes():
    line = "User tests: craft-ecosystem docs/user-tests updated for v0.6.0 (abc1234)"
    assert rc.check_user_tests("v0.6.0", "v0.5.1", CHANGELOG.format(line=line)) is None
    assert rc.check_user_tests("v0.6.0", "v0.5.1", CHANGELOG.format(line="- " + line)) is None


def test_the_line_must_be_in_the_tag_section():
    text = CHANGELOG.format(line="").replace("- fix", "- fix\nUser tests: wrong section")
    assert rc.check_user_tests("v0.6.0", "v0.5.1", text) is not None


def test_previous_tag_comes_from_git(tmp_path):
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x")
    for tag in ("v0.4.0", "v0.5.0", "v0.5.1", "not-a-version"):
        git("tag", tag)
    assert rc.previous_tag("v0.6.0", cwd=str(tmp_path)) == "v0.5.1"
    assert rc.previous_tag("v0.5.1", cwd=str(tmp_path)) == "v0.5.0"
    assert rc.previous_tag("v0.4.0", cwd=str(tmp_path)) is None


def test_cli_exit_codes(tmp_path, capsys):
    log = tmp_path / "CHANGELOG.md"
    log.write_text(CHANGELOG.format(line=""))
    assert rc.main(["user-tests", "--tag", "v0.6.0", "--previous", "v0.5.1", "--changelog", str(log)]) == 1
    assert "::error::" in capsys.readouterr().out
    assert rc.main(["user-tests", "--tag", "v0.5.1", "--previous", "v0.5.0", "--changelog", str(log)]) == 0
