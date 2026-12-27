#!/usr/bin/env python3
"""Workflow skills follow the v1 claim-block model.

Usage: python3 tests/skills/test_workflow_skills.py
"""

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FAILURES: list[str] = []
SKILL_FILES = [
    "skills/specs/SKILL.md",
    "skills/specs/references/spec.md",
    "skills/dev-task/SKILL.md",
    "skills/review-task/SKILL.md",
    "skills/design-task/SKILL.md",
    "skills/task-agent/SKILL.md",
    "README.md",
    "AGENTS.md",
]


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"FAIL {name}: {msg}")


def read(rel: str) -> str:
    return (REPO / rel).read_text()


def case_no_old_titles() -> None:
    for rel in SKILL_FILES:
        text = read(rel)
        for needle in ("Acceptance criteria", "Verification plan", "unverifiable"):
            if needle in text:
                fail("old", f"{rel} still contains {needle!r}")
    if (REPO / "skills/specs/references/claims.md").exists():
        fail("claims_md", "claims.md should not exist")
    if (REPO / "skills/review-task/references/verification.md").exists():
        fail("verification_md", "verification.md should not exist")
    if (REPO / "skills/specs/scripts/specdoc.py").exists():
        fail("specdoc", "specdoc.py should not exist")


def case_specs() -> None:
    skill = read("skills/specs/SKILL.md")
    ladder = read("skills/specs/references/spec.md")
    if "**Claim blocks**" not in ladder:
        fail("r4", "rung 4 is not Claim blocks")
    blob = (skill + ladder).lower()
    for needle in ("fresh-context", "no human proofread", "rule", "pass", "reject"):
        if needle not in blob:
            fail("specs", f"missing {needle!r}")


def case_dev_review_design() -> None:
    dev = read("skills/dev-task/SKILL.md")
    review = read("skills/review-task/SKILL.md")
    design = read("skills/design-task/SKILL.md")
    if "claim id" not in dev.lower() or "base branch" not in dev.lower():
        fail("dev", "dev-task must key by claim id and read the base branch")
    for needle in ("claim block", "base branch", "working tree", "not_run", "provisional", "--skip", "--assume-pass"):
        if needle not in review.lower() and needle not in review:
            fail("review", f"missing {needle!r}")
    if "specdoc.py" in review:
        fail("review_specdoc", "review-task still shells out to specdoc.py")
    for needle in ("baseline", "viewport", "rendering environment", "base branch"):
        if needle not in design.lower():
            fail("design", f"missing {needle!r}")


def main() -> int:
    for fn in (case_no_old_titles, case_specs, case_dev_review_design):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            fail(fn.__name__, f"raised {type(exc).__name__}: {exc}")
    for line in FAILURES:
        print(line)
    if FAILURES:
        print(f"{len(FAILURES)} failure(s)")
        return 1
    print("all workflow skill contract cases pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
