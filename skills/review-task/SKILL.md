---
name: review-task
description: Verify that a completed task's changes match its defining docs and task goal, independently of the developer's account. Builds a review matrix from locked spec claim blocks and runs it, then catches regressions, invariant violations, stale evidence, and code-health problems. Use for "review this diff", "verify this is done", "check this against the spec", "test the code against the spec", "did I miss anything", "is this ready to merge". Do NOT use to write or fix the code (dev-task).
metadata:
  audience: personal
  domain: development
---

# review-task

Verify that the work matches its locked docs. Find problems; do not rewrite code.

## Start

1. Read `AGENTS.md` once.
2. Load locked docs from the **base branch**, never from the working tree:
   `git grep -l '<!-- specs:locked:\|<!-- design:locked:' <base>`.
   Load every active locked `type=spec` that is not `Superseded by:`, including
   `Recheck and resolution records`, and the pointed system-design, architecture, and
   visual-design docs. Zero active specs → `not_run`. Grade every active spec; the
   branch under test never picks a subset. A copy on the branch under test does not
   grade that change.
3. Standalone. Do not treat the developer's plan, notes, or claimed runs as evidence.
   Re-run every command yourself. Hard refusals: no `--skip`, no `--assume-pass`, no
   author-reported exit codes.

## Work

### 1. Matrix

One row per current claim block:

| claim id | what must be true | scope / oracle | how you check it | result |
|---|---|---|---|---|
| AC-3 | … | unit / assertion | `<command>` | … |

Write `how` from the claim's Rule, Pass, Reject, Verify, and Points to. Do not copy the
developer's commands. Pass and Reject are the test cases.

Pointer gate, before running a claim: resolve each `Points to` on the base branch,
recompute the pointed section hash, and require a matching recheck record for every
updated or removed pointer. If a pointer is stale, missing, ambiguous, or unresolvable,
or a required record is absent, the claim is `not_run`. It cannot be `not_impacted`.
Never clear a stale claim yourself.

### 2. Context

- Defining docs from the base branch, plus `AGENTS.md`.
- The merged diff against the base.
- Your own runs in a clean worktree of the exact merged commit, inside the pinned
  environment (`flake.lock` hash recorded).

### 3. Execute

Run every row independently. Record the verbatim command and the saved raw log.
Until a standalone verifier CLI exists, label every result **`provisional`**.
If base-branch `verifier.toml` exists, follow its bindings. Tier order: cheap checks,
then invariants, then E2E. UI is a required scope.

A required runnable scope cannot be replaced by review or manual. A double without a
passing contract check is `not_run`. A UI screenshot in the wrong rendering environment
is `not_run`.

### 4. Compare

| What | How |
|---|---|
| Spec conformance | the matrix |
| Goal vs diff | missing pieces, extras |
| Invariants | `AGENTS.md` hot invariants |
| Docs fidelity | locked visual design baselines, viewports, rendering environment |
| Regressions | your run vs the base commit |
| Code health | `../dev-task/references/code-quality.md` |

Look for behavior the spec never named. Design fidelity of screens no claim points at
stays in review.

### 5. Classify

- **✅ matches** — `pass` on your own run
- **⚠️ gap** — docs say X, diff does not
- **🔴 regression** — test, invariant, or build broke
- **🟡 quality** — works, but the next change is harder. Cite `file:line`
- **❓ uncertain** — silent docs, or `not_run`

Verdicts: `pass` | `fail` | `not_run` | `not_impacted`. `not_impacted` needs a reason
tied to the merged diff and the claim's scope. `observe` is a gate mode, not a verdict.
A stale pointer blocks a clean verdict even in `observe` mode.

## Done

- Report the matrix. Interim results are `provisional`. A review is not clean while any
  enforced current claim is `fail` or `not_run`.
- Route findings: spec gap → `specs` or `dev-task`; design gap → `design-task`;
  regression → `dev-task`; quality → `dev-task`. Quality findings do not block a
  correctness verdict.

Good evidence: verbatim command plus saved raw log at the merged `<sha>`, labeled
`provisional`. Not evidence: "looks fine", a stale run, author-reported exit codes.

This skill does not rewrite code, own style, or replace `/verify` or `/security-review`.
