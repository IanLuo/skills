#!/usr/bin/env python3
"""Behaviour tests for skills/specs/scripts/lock.sh.

Usage: python3 tests/lock/test_lock.py
"""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "skills/specs/scripts/lock.sh"
PASS, FAILS = 0, []
DOC = "specs/thing.md"

BODY = """## Problem & who breaks
- a clerk loses stock

## Non-negotiable outcome
- claim AC-1 holds

## Scope in / out + primary flow
- in: cancel

## Claim blocks
### AC-1: cancel restocks
- **Rule**: cancel returns stock once
- **Status**: current

## KPIs & failure signal
- mismatch count

## Non-functional requirements
N/A: none kept

## Assumptions & dependencies
- inventory is reachable

## Data requirements
- quantity survives a crash

## Rollback & recovery
- failed cancel leaves stock unchanged

## Security & compliance
N/A: no secrets

## Recheck and resolution records
N/A: first lock, no pointer changes
"""

LOCKED = (
    "<!-- specs:locked:abc1234 2026-01-01 type=spec -->\n\n"
    "## Link contract\n"
    "- **upstream** (this doc relies on): none\n"
    "- **referrers** (must cite this when they change): specs/other.md\n\n"
    + BODY
)


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS
    if cond:
        PASS += 1
        print(f"  ok   {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name}: {detail}")


def git(repo: str, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@e",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@e",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
    }
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, env=env, check=True
    ).stdout.strip()


def write(repo: str, rel: str, text: str) -> pathlib.Path:
    path = pathlib.Path(repo) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def run(repo: str, *args: str) -> tuple[int, str, str]:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    p = subprocess.run(
        ["bash", str(SCRIPT), *args], cwd=repo, capture_output=True, text=True, env=env
    )
    return p.returncode, p.stdout, p.stderr


def new_repo(body: str = LOCKED) -> tuple[str, pathlib.Path]:
    repo = tempfile.mkdtemp(prefix="lock-")
    git(repo, "init", "-q", "-b", "main")
    write(repo, "specs/other.md", "# Other\n")
    doc = write(repo, DOC, body)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    return repo, doc


def main() -> int:
    check("script exists", SCRIPT.is_file(), str(SCRIPT))

    repo, doc = new_repo()
    before = doc.read_text()
    code, _, err = run(repo, DOC, "--type", "spec", "--force", "--referrers", "none", "--challenge-passed")
    check("missing --upstream refuses", code != 0 and "--upstream" in err, err)
    check("missing --upstream leaves doc", doc.read_text() == before)
    shutil.rmtree(repo)

    repo, doc = new_repo()
    code, _, err = run(
        repo, DOC, "--type", "spec", "--force",
        "--upstream", "none", "--referrers", "specs/other.md",
    )
    check("spec lock without challenge refuses", code != 0 and "--challenge-passed" in err, err)
    shutil.rmtree(repo)

    repo, doc = new_repo()
    code, out, err = run(
        repo, DOC, "--type", "spec", "--force",
        "--upstream", "none", "--referrers", "specs/other.md", "--challenge-passed",
    )
    head = git(repo, "rev-parse", "--short", "HEAD")
    text = doc.read_text()
    check("rotation writes", code == 0, out + err)
    check("marker names HEAD", text.startswith(f"<!-- specs:locked:{head} "), text[:80])
    check("contract kept", "- **referrers** (must cite this when they change): specs/other.md" in text, text)
    check("body kept", "### AC-1: cancel restocks" in text, text)
    shutil.rmtree(repo)

    repo, doc = new_repo()
    code, _, err = run(
        repo, DOC, "--type", "spec",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    check("already locked refuses without --force", code != 0 and "already locked" in err, err)
    shutil.rmtree(repo)

    repo, doc = new_repo("# unlocked\n" + BODY)
    code, out, err = run(
        repo, DOC, "--type", "spec",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    check("first lock writes", code == 0, out + err)
    check("first lock stamps type=spec", "type=spec" in doc.read_text(), doc.read_text()[:80])
    shutil.rmtree(repo)

    repo, doc = new_repo("## Problem & who breaks\n- only one section\n")
    code, _, err = run(
        repo, DOC, "--type", "spec",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    check("incomplete spec refuses lock", code != 0, err)
    shutil.rmtree(repo)

    repo, _ = new_repo()
    code, _, err = run(
        repo, "specs/missing-dir/x.md", "--type", "spec",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    check("missing parent refuses", code != 0, err)
    shutil.rmtree(repo)

    repo, doc = new_repo()
    before = doc.read_text()
    code, _, err = run(
        repo, DOC, "--type", "spec", "--force",
        "--upstream", "no-such-doc.md", "--referrers", "none", "--challenge-passed",
    )
    check("missing upstream path refuses", code != 0 and "no-such-doc.md" in err, err)
    check("missing upstream path leaves doc", doc.read_text() == before)
    shutil.rmtree(repo)

    repo, doc = new_repo()
    code, _, err = run(
        repo, DOC, "--type", "spec", "--force",
        "--upstream", "none,specs/other.md", "--referrers", "none", "--challenge-passed",
    )
    check("none mixed with a path refuses", code != 0 and "none" in err, err)
    shutil.rmtree(repo)

    repo, doc = new_repo("<!-- design:locked:640b994 2026-09-28 -->\n\n" + BODY)
    before = doc.read_text()
    code, _, err = run(
        repo, DOC, "--type", "spec",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    check("foreign marker refuses without --force", code != 0 and "design:locked" in err, err)
    check("foreign marker leaves doc", doc.read_text() == before)
    shutil.rmtree(repo)

    repo, doc = new_repo("<!-- design:locked:640b994 2026-09-28 -->\n\n" + BODY)
    code, out, err = run(
        repo, DOC, "--type", "spec", "--force",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    text = doc.read_text()
    check("--force replaces foreign marker", code == 0, out + err)
    check("replaced doc has one lock marker", text.count(":locked:") == 1, text)
    check("replaced doc drops design marker", "design:locked" not in text, text)
    shutil.rmtree(repo)

    repo, doc = new_repo(
        BODY + "\n```\n<!-- specs:locked:aaaa111 2026-01-01 type=spec -->\n```\n"
    )
    code, out, err = run(
        repo, DOC, "--type", "spec",
        "--upstream", "none", "--referrers", "none", "--challenge-passed",
    )
    text = doc.read_text()
    check("fenced example is not already locked", code == 0, out + err)
    check("fenced example survives", "<!-- specs:locked:aaaa111 2026-01-01 type=spec -->" in text, text)
    shutil.rmtree(repo)

    print()
    if FAILS:
        print(f"{len(FAILS)} failed, {PASS} passed")
        return 1
    print(f"{PASS} passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
