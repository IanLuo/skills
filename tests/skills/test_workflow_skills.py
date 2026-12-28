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
    "skills/specs/references/regrill.md",
]


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"FAIL {name}: {msg}")


def read(rel: str) -> str:
    return (REPO / rel).read_text()


def collapsed(text: str) -> str:
    return " ".join(text.split())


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
    blob = collapsed(skill + ladder).lower()
    for needle in (
        "fresh-context",
        "no human proofread",
        "rule",
        "pass",
        "reject",
        "recheck and resolution records",
        "claim_id",
        "owner_approval",
        "replaced by",
        "superseded by",
        "build-artifact.py",
        "10×",
        "three non-goals",
        "sha-256",
        "double allowed",
        "commonmark",
        "github-slugger",
        "front matter",
        "unclosed front matter",
        "pointer_after: none",
        "new_sha256: n/a",
        "meaning_unchanged: no",
        "separate `pointer_after: none`",
        "that one record covers the replacement",
    ):
        if needle not in blob:
            fail("specs", f"missing {needle!r}")
    regrill = collapsed(read("skills/specs/references/regrill.md")).lower()
    for needle in (
        "claim id",
        "replaced by",
        "recheck and resolution records",
        "pointer_after: none",
        "new_sha256: n/a",
        "not_found",
        "separate `pointer_after: none`",
        "that one record covers the replacement",
    ):
        if needle not in regrill:
            fail("regrill", f"regrill.md missing {needle!r}")
    if "a **decision is one locked section**" in read("skills/specs/references/regrill.md"):
        fail("regrill_v0", "regrill.md still treats every locked section as the only decision unit")


def case_dev_review_design() -> None:
    dev = read("skills/dev-task/SKILL.md")
    review = read("skills/review-task/SKILL.md")
    design = read("skills/design-task/SKILL.md")
    if "claim id" not in dev.lower() or "base branch" not in dev.lower():
        fail("dev", "dev-task must key by claim id and read the base branch")
    for rel, text in (
        ("dev-task", dev),
        ("review-task", review),
        ("design-task", design),
        ("README.md", read("README.md")),
    ):
        if "git show" not in text:
            fail("git_show", f"{rel} does not instruct git show <base>:<path>")
        if ".md" not in text:
            fail("md_only", f"{rel} does not restrict locked-doc lookup to .md files")
    for needle in (
        "claim block",
        "base branch",
        "working tree",
        "not_run",
        "provisional",
        "--skip",
        "--assume-pass",
        "blocked twice then allow",
        "claim_id",
        "pointer_before",
        "pointer_after",
        "new_sha256",
        "meaning_unchanged",
        "owner_approval",
        "not_found",
        "observe",
        "enforce",
        "supersede",
        "verifier.toml",
        "double allowed",
        "contract check",
        "sha-256",
        "commonmark",
        "github-slugger",
        "front matter",
        "unclosed front matter",
        "baseline lock",
        "owner approval",
        "not a separate tier",
        "human-recorded evidence",
        "when base-branch `verifier.toml` exists",
        "no manifest entry is `not_run`",
        "separate `pointer_after: none`",
        "that one record covers the replacement",
        "../specs/references/spec.md",
    ):
        haystack = collapsed(review)
        if needle not in haystack.lower() and needle not in haystack:
            fail("review", f"missing {needle!r}")
    if "A required `(claim_id, scope)` with no manifest entry is `not_run`." in collapsed(review):
        fail(
            "manifest_unscoped",
            "review-task still treats a missing manifest entry as not_run without requiring base-branch verifier.toml",
        )
    if "never a signed" not in review.lower() and "never a signed receipt" not in review.lower():
        fail("provisional", "review-task does not say provisional is never a signed receipt")
    if "specdoc.py" in review:
        fail("review_specdoc", "review-task still shells out to specdoc.py")
    if "more than one active locked doc shares a `type=`" in review:
        fail("split_type", "review-task still fails closed for every shared type=")
    review_l = review.lower()
    for needle in (
        "all of them must be graded",
        "bare logical name",
        "explicit repo-relative",
    ):
        if needle not in review_l:
            fail("split_docs", f"review-task missing {needle!r}")
    for needle in ("baseline", "viewport", "rendering environment", "base branch"):
        if needle not in design.lower():
            fail("design", f"missing {needle!r}")
    readme = read("README.md")
    if "type=visual-design" not in readme:
        fail("readme_design", "README design lock marker missing type=visual-design")
    task = read("skills/task-agent/SKILL.md")
    if "all active locked specs" not in task.lower() and "every active locked" not in task.lower():
        fail("task_agent", "task-agent does not tell review-task to load all active locked specs")
    if "not_impacted" not in task:
        fail("task_agent_ni", "task-agent does not allow not_impacted for untouched claims")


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
