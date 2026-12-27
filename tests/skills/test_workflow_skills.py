#!/usr/bin/env python3
"""Contract tests: workflow skills adopted specs-artifact v1 and verification protocol v1.

Usage: python3 tests/skills/test_workflow_skills.py
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FAILURES: list[str] = []


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"FAIL {name}: {msg}")


def read(rel: str) -> str:
    return (REPO / rel).read_text()


def case_spec_ladder_claim_blocks() -> None:
    text = read("skills/specs/references/spec.md")
    if "**Claim blocks**" not in text:
        fail("ladder_r4", "rung 4 is not Claim blocks")
    if "**Acceptance criteria**" in text:
        fail("ladder_old_r4", "old rung 4 title still present")
    if "**Verification plan**" in text:
        fail("ladder_r11", "rung 11 Verification plan is still required")


def case_specs_skill_challenge_and_prose() -> None:
    skill = read("skills/specs/SKILL.md")
    claims = read("skills/specs/references/claims.md")
    blob = skill + "\n" + claims
    if "fresh-context" not in blob and "fresh context" not in blob:
        fail("challenge", "lock-time challenge is not required")
    if "no human proofread" not in blob.lower() and "nobody proofreads" not in blob.lower():
        fail("proofread", "nobody-proofreads wording is missing")
    if "human" not in blob.lower():
        fail("proofread_human", "proofread clarification does not mention human")
    if "Prose writing guide" not in blob and "prose writing guide" not in blob.lower():
        fail("prose", "prose writing guide is missing")


def case_dev_task_claim_ids_and_base_branch() -> None:
    text = read("skills/dev-task/SKILL.md")
    if "claim" not in text.lower():
        fail("dev_claim", "dev-task is not keyed by claim id")
    if "acceptance criterion" in text.lower() or "acceptance criteria" in text.lower():
        fail("dev_old", "dev-task still keys the plan by acceptance criterion")
    if "base branch" not in text.lower():
        fail("dev_base", "dev-task does not read locked docs from the base branch")


def case_review_task_protocol() -> None:
    text = read("skills/review-task/SKILL.md")
    refs = ""
    ref = REPO / "skills/review-task/references/verification.md"
    if ref.is_file():
        refs = ref.read_text()
    blob = text + "\n" + refs
    if "unverifiable" in blob and "maps to `not_run`" not in blob and "reported as `not_run`" not in blob:
        fail("unverifiable", "review-task still uses unverifiable as a verdict")
    if "claim block" not in blob.lower() and "claim id" not in blob.lower():
        fail("matrix", "review matrix is not built from claim blocks")
    if "base branch" not in blob.lower():
        fail("review_base", "review-task does not load locked docs from the base branch")
    if "working tree" not in blob.lower() and "working-tree" not in blob.lower():
        fail("review_wt", "review-task does not forbid working-tree lock loading")
    for needle in ("not_run", "Recheck and resolution records", "provisional", "--skip", "--assume-pass"):
        if needle not in blob:
            fail("review_proto", f"missing {needle!r}")
    if "observe" not in blob:
        fail("observe", "observe gate mode is missing")


def case_design_task_visual_lock() -> None:
    text = read("skills/design-task/SKILL.md")
    for needle in ("baseline", "viewport", "rendering environment", "base branch"):
        if needle not in text.lower():
            fail("design", f"design-task missing {needle!r}")


def case_no_consumer_requires_old_rungs() -> None:
    skip_parts = {".git", ".agents", "tests/fixtures"}
    for path in REPO.rglob("*"):
        if not path.is_file():
            continue
        rel = str(path.relative_to(REPO))
        if any(part in rel for part in (".git/", ".agents/specs/", "skills/canvas/references/communication-contract.md")):
            continue
        if path.suffix not in {".md", ".sh", ".py"}:
            continue
        if rel.startswith("tests/skills/"):
            continue
        text = path.read_text(errors="ignore")
        if "Verification plan" in text and "skills/specs" in rel:
            fail("old_r11", f"{rel} still names Verification plan")
        if rel.startswith("skills/") and "unverifiable" in text:
            if "not_run" not in text:
                fail("unverifiable_repo", f"{rel} still uses unverifiable")


def main() -> int:
    for fn in (
        case_spec_ladder_claim_blocks,
        case_specs_skill_challenge_and_prose,
        case_dev_task_claim_ids_and_base_branch,
        case_review_task_protocol,
        case_design_task_visual_lock,
        case_no_consumer_requires_old_rungs,
    ):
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
    sys.exit(main())
