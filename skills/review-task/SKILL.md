---
name: review-task
description: Verify that a completed task's changes match its defining docs and task goal, independently of the developer's account. Builds a review matrix from locked spec claim blocks and runs it, then catches regressions, invariant violations, stale evidence, and code-health problems. Use for "review this diff", "verify this is done", "check this against the spec", "test the code against the spec", "did I miss anything", "is this ready to merge". Do NOT use to write or fix the code (dev-task).
metadata:
  audience: personal
  domain: development
---

# review-task

Use this to verify that completed or in-progress work matches its defining docs and
task goals, and that its structure clears the house bar. It finds problems; it does not
rewrite code.

Read [references/verification.md](references/verification.md) before grading. It is the
verification protocol: base-branch loading, the pointer and staleness gate, scope and
oracle rules, interim `provisional` evidence, and verdict rollup.

## Start

1. Read `AGENTS.md` once — invariants, commands, test/build commands. Reference it in
   every check; don't re-read per check.
2. Load locked docs from the **base-branch tip**, never from the working tree:
   `git grep -l '<!-- specs:locked:\|<!-- design:locked:' <base>`. Then
   `python3 ../specs/scripts/specdoc.py claims --base <base>` and
   `python3 ../specs/scripts/specdoc.py pointers --base <base>`. If zero active locked
   specs exist, report `not_run`. If a defining doc the diff touches is absent, report
   "no locked doc for `<area>`; can't verify fidelity, only invariants." Don't guess a
   path. A copy of a locked doc on the branch under test does not grade that change.
3. **Standalone.** You test the spec against the code, not the developer's account of it.
   - Do not read the dev's plan, notes, report, or transcript as evidence. The spec and the
     diff are your inputs.
   - A claimed passing run is not evidence. Re-run every command you rely on, yourself.
   - If the only way to check a row is the dev's own test, run that test in a clean state
     and treat it as one row among many, not proof of the whole.
   - Hard refusals: no `--skip`, no `--assume-pass`, no author-reported exit codes.

## Work

### 1. Build the matrix from claim blocks

Before running anything, derive the checks. One row per **current claim block** in every
active locked spec (kept NFRs are claim blocks too):

| claim id | what must be true | scope / oracle | how you check it | result |
|---|---|---|---|---|
| AC-3 | … | unit, integration / assertion | `<command>` | … |

- Write the `how` yourself from the claim's Rule, Pass, Reject, Verify, and Points to.
  Do not copy the dev's commands.
- Run the pointer gate first. A stale, ambiguous, or unresolvable pointer, or an updated
  or removed pointer with no matching recheck record, is `not_run`. Never report that
  claim `not_impacted`. Never clear a stale claim yourself.
- A required check that did not run is `not_run`. Say why. The old word `unverifiable`
  maps to `not_run`.
- Pass and Reject (or Gherkin) in the claim block become the test cases directly.

### 2. Gather context

Three inputs every review needs:
- **Defining docs** — locked docs loaded from the base branch, plus `AGENTS.md`.
- **Actual changes** — the merged diff against the base. Capture file list, line-level
  diffs, untracked files. On a merge, judge `not_impacted` against the merged diff.
- **Your own runs** — the project's test/build commands from `AGENTS.md`, fresh, plus each
  row's `how` check, in a clean worktree of the exact merged commit inside the pinned
  environment. If the diff has no runtime surface (docs/config-only), skip the run and
  say so.

### 3. Execute the matrix

Run every row independently. A row passes on its own output, not because a neighbouring
row passed. Record the verbatim command and the saved raw log for each runnable row.
Until a standalone verifier CLI exists, label every result **`provisional`**.

If base-branch `verifier.toml` exists, follow its bindings and the `VP-DES-08` tier order
(cheap checks, then invariants, then E2E). UI is a required scope, not a separate tier.

### 4. Compare

| What to check | How |
|---|---|
| Spec conformance | The matrix above. This is the primary result, not one row among many. |
| Goal vs diff | Does the diff implement what was intended? Missing pieces? Extras? |
| Invariants | Did any change touch a hot-invariant boundary from `AGENTS.md`? Is it preserved? |
| Docs fidelity | Design: does output match the locked visual design's tokens, viewports, baselines, and rendering environment? Dev: does the implementation follow the spec? |
| Regressions | Did your own run break anything new — vs. the base commit, not vs. the dev's claimed run? |
| Code health | Run every check in `../dev-task/references/code-quality.md` over the same diff. Structure only — the file names its own scope limits. |

Review still looks for behavior the spec never named. The claim blocks are not the whole
review. Design fidelity of screens that no claim points at stays in review.

### 5. Classify

- **✅ matches** — claim checked, and the check passed on your own run (`pass`).
- **⚠️ gap** — docs say X but diff doesn't implement it (or differs with no recorded decision).
- **🔴 regression** — test broke, invariant violated, or build fails.
- **🟡 quality** — works and matches docs, but the structure makes the next change harder
  (change amplification, speculation, orphan, swallowed error, wrong seam). Cite `file:line`.
- **❓ uncertain** — docs are silent, change is ambiguous, or the check is `not_run`.

Run the matrix and all six comparison rows in this one context over the gathered inputs —
do not fan out per dimension. Every dimension needs the same full diff and docs, so
subagents would only re-gather what you already hold. Only for a very large diff, delegate
**file slices** (each slice runs the matrix and comparisons on its files) to subagents;
hand each slice its diff and doc paths — never let a subagent re-run the suite or
re-discover docs. Synthesize the verdicts.

## Done

- **Report the matrix.** Every row gets `pass`, `fail`, `not_run`, or `not_impacted` with
  a valid reason. Interim results are labeled `provisional`. A review is not clean while
  any enforced current claim is `fail` or `not_run`. A stale pointer blocks a clean
  verdict even in `observe` mode.
- Every claim checked against actual diff and your own fresh runs, with a verdict per
  finding.
- **Route non-clean findings back to the owning skill:**
  - ⚠️ gap in spec/PRD/architecture fidelity → re-run `specs` on the relevant rung, or `dev-task` to close the gap.
  - ⚠️ gap in design fidelity → re-run `design-task` to reconcile the artifact.
  - 🔴 regression or invariant violation → re-run `dev-task` to fix.
  - 🟡 quality finding → re-run `dev-task` to restructure, behavior-preserving with tests
    staying green. Quality findings never block a correctness verdict — report both.
  - Tell the user which skill to re-run and why.

### Verification evidence

Good: verbatim command plus saved raw log at the merged `<sha>`, labeled `provisional`
until a signed verifier receipt exists. `git diff <base>...<merged> --stat` shows files
within goal scope. Locked visual design baselines match rendered output in the recorded
rendering environment.

Not evidence: "I read the diff and it looks fine." A stale test run from before the
change. Author-reported exit codes. Design fidelity assertions without comparing actual
rendered output against the base-branch artifact.

## What this skill does NOT cover

- **Rewriting the code** — this skill reports 🟡 quality findings; fixing them is a
  `dev-task`. It does not restructure anything itself.
- **Style and formatting** — the repo's linter/formatter and `AGENTS.md` own that.
- **Correctness bugs the docs don't name, and performance work** — separate tasks with
  their own gates.
- **Running the app to see it work** — use `/verify`.
- **Security review** — use `/security-review`.
- **Design critique** (does it look good?) — part of `/design-task`'s own verification;
  this skill only checks fidelity to the artifact.
