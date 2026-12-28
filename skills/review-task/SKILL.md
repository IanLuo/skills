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
2. Load locked docs from the **base branch**, never from the working tree.
   List `.md` paths with `git grep -l '<!-- specs:locked:\|<!-- design:locked:' <base> -- '*.md'`.
   Ignore a marker that appears only inside a fenced code block. Read each file with
   `git show <base>:<path>`. Never open that path from the working tree.
   Load every active locked `type=spec` that is not `Superseded by:`, including
   `Recheck and resolution records`, and the pointed system-design, architecture, and
   visual-design docs. Zero active specs → `not_run`. Multiple active locked
   `type=spec` docs are valid and all of them must be graded. Multiple active locked
   docs sharing a pointed `type=` (`system-design`, `architecture`, `visual-design`)
   fail closed (`not_run`) only when a pointer uses a bare logical name.
   Explicit repo-relative file paths remain valid. The branch under test never picks a subset.
3. Standalone. Do not treat the developer's plan, notes, or claimed runs as evidence.
   Re-run every command yourself. Hard refusals: no `--skip`, no `--assume-pass`, no
   "blocked twice then allow", and no author-reported exit codes.
   Sync rule: never rewrite the spec to match code. A mismatch is a bug, or an intent
   change that re-opens `specs` and supersedes the old claim id.

## Work

### 1. Matrix

One row per current `(claim_id, scope)`:

| claim id | scope | what must be true | oracle | how you check it | result |
|---|---|---|---|---|---|
| AC-3 | unit | … | assertion | `<command>` | … |

Write `how` from the claim's Rule, Pass, Reject, Verify, and Points to. Do not copy the
developer's commands. Pass and Reject are the test cases.

Pointer gate, before running a claim: walk every locked spec version in base-branch
history from that claim's baseline lock to the base-branch tip. Resolve each `Points to`
on the tip. The pointed section starts at its heading and runs through the text before
the next heading of the same or higher level. Recompute SHA-256 of that section exactly
as written, with no normalization. Require a matching recheck record for every updated
or removed pointer. A matching record has `claim_id`, `pointer_before`,
`pointer_after`, `new_sha256`, `meaning_unchanged: yes`, and `owner_approval`.
`not_found` never clears. If a pointer is stale, missing, ambiguous, or unresolvable,
or a required record is absent, the claim is `not_run`. It cannot be `not_impacted`.
Never clear a stale claim yourself. Until a standalone verifier CLI exists, do this
gate yourself from the base-branch files; a hash you cannot recompute is `not_run`.

### 2. Context

- Defining docs from the base branch, plus `AGENTS.md`.
- The merged diff against the base.
- Your own runs in a clean worktree of the exact merged commit, inside the pinned
  environment (`flake.lock` hash recorded).

### 3. Execute

Run every row independently. Grade per `(claim_id, scope)`. Continue later tiers after
an earlier failure so every failure is reported. Tier order: cheap checks, then
invariants, then E2E. UI is a required scope.
Interim gate mode is `enforce` unless a base-branch policy file marks that
`(claim_id, scope)` `observe`. If base-branch `verifier.toml` exists at the repo root,
each entry names `claim_id`, `scope`, `oracle`, `command`, `tier`, and `gate`
(`observe` or `enforce`), plus the backend or environment the check requires. A UI
screenshot entry names the locked visual design that owns browser, fonts, and platform.

Until a standalone verifier CLI exists, label every result **`provisional`**.
Record, per check: claim id, scope, oracle, `double allowed` and contract-check
evidence if yes, base-branch tip SHA, merged commit SHA, pinned environment
(`flake.lock` hash; plus browser, fonts, and platform for a UI screenshot), verbatim
command, exit code, saved raw log path, and counterexample/diff path on `fail`.
A `provisional` result is never a signed receipt, never a verifier `pass`, and never
satisfies an automated merge gate.

A required runnable scope cannot be replaced by review or manual. `double allowed`
defaults to no for integration. If it is `no`, a mock does not satisfy the claim. If it
is `yes`, a separate contract check must show the double matches the real dependency;
without that check the claim is `not_run`. A UI screenshot in the wrong rendering
environment is `not_run`.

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
tied to the merged diff and the claim's scope. Per-claim rollup: `fail` if any required
scope failed; else `not_run` if any required scope is `not_run`; else `not_impacted`
only if every required scope is valid `not_impacted`; else `pass`.
`observe` is a gate mode, not a verdict. An observed `fail` or `not_run` does not block
a clean verdict. A stale pointer blocks a clean verdict even in `observe` mode.

## Done

- Report the matrix. Interim results are `provisional`. A review is not clean while any
  enforced current claim is `fail` or `not_run`.
- Route findings: spec gap → `specs` or `dev-task`; design gap → `design-task`;
  regression → `dev-task`; quality → `dev-task`. Quality findings do not block a
  correctness verdict.

Good evidence: verbatim command, exit code, and saved raw log at the merged `<sha>`,
labeled `provisional`. Not evidence: "looks fine", a stale run, author-reported exit
codes.

This skill does not rewrite code, own style, or replace `/verify` or `/security-review`.
