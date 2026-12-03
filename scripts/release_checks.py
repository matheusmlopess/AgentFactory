#!/usr/bin/env python3
"""Release gate: a major release must say its user tests were updated (#240, CRAFT ADR 0008).

    python3 scripts/release_checks.py user-tests --tag v0.6.0 [--previous v0.5.0] [--changelog CHANGELOG.md]

"Major" = the first version number changes (1.4.2 → 2.0.0); while the version is 0.x, a minor bump counts too
(0.5.3 → 0.6.0), because that is how 0.x versions signal breaking change. For a major release, the tag's CHANGELOG
section must contain a line starting with "User tests:" that points at the updated guide, e.g.

    User tests: craft-ecosystem docs/user-tests updated for v0.6.0 (<commit or PR link>)

Exit 0 when fine, 1 with the reason otherwise. Standard library only.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)")


def parse(tag: str) -> tuple[int, int, int]:
    m = _VERSION.match(tag.strip())
    if not m:
        raise ValueError(f"not a version tag: {tag!r} (expected vX.Y.Z)")
    return int(m[1]), int(m[2]), int(m[3])


def is_major(previous: str | None, new: str) -> bool:
    """True when *new* is a major release after *previous* (no previous release: the first one is major)."""
    if previous is None:
        return True
    (pa, pb, _), (na, nb, _) = parse(previous), parse(new)
    if na != pa:
        return na > pa
    return na == 0 and nb > pb


def previous_tag(new: str, cwd: str | None = None) -> str | None:
    """The newest v* tag below *new*, from git (None when there is none)."""
    out = subprocess.run(
        ["git", "tag", "--list", "v*", "--sort=-v:refname"], capture_output=True, text=True, cwd=cwd, check=True
    ).stdout.split()
    target = parse(new)
    for tag in out:
        try:
            if parse(tag) < target:
                return tag
        except ValueError:
            continue
    return None


def changelog_section(changelog: str, tag: str) -> str | None:
    """The text of `## [<tag>]` up to the next `## [`; None when the section is missing."""
    m = re.search(rf"^## \[{re.escape(tag)}\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog, flags=re.MULTILINE | re.DOTALL)
    return m[1] if m else None


def check_user_tests(tag: str, previous: str | None, changelog: str) -> str | None:
    """None when the release may proceed, else the reason it may not."""
    if not is_major(previous, tag):
        return None
    section = changelog_section(changelog, tag)
    if section is None:
        return f"CHANGELOG.md has no '## [{tag}]' section."
    if not re.search(r"^\s*[-*]?\s*User tests:\s*\S", section, flags=re.MULTILINE):
        since = f" after {previous}" if previous else ""
        return (
            f"{tag} is a major release{since}: its CHANGELOG section needs a line starting 'User tests:' that points "
            "at the updated user-test guide (craft-ecosystem docs/user-tests, rehearsed for this version), e.g.\n"
            f"  User tests: craft-ecosystem docs/user-tests updated for {tag} (<commit or PR link>)"
        )
    return None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ut = sub.add_parser("user-tests", help="major releases must reference updated user tests")
    ut.add_argument("--tag", required=True)
    ut.add_argument("--previous", default=None, help="previous release tag (default: the newest lower v* git tag)")
    ut.add_argument("--changelog", default="CHANGELOG.md")
    args = ap.parse_args(argv)
    previous = args.previous or previous_tag(args.tag)
    problem = check_user_tests(args.tag, previous, Path(args.changelog).read_text(encoding="utf-8"))
    if problem:
        print(f"::error::{problem}")
        return 1
    kind = "major" if is_major(previous, args.tag) else "minor/patch"
    print(f"{args.tag} ({kind} release after {previous or 'nothing'}): user-test rule satisfied")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
