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

Pointer gate, before running a claim:
- **Resolve.** Resolve each `Points to` document on the base-branch tip. A bare logical
  name resolves to the single active locked doc of that `type=`; zero or several active
  candidates is `not_run`. An explicit repo-relative path marked `Superseded by:` follows
  the link forward to a locked, non-superseded target; a loop, `N/A`, missing, or
  unlocked target is `not_run`.
- **Locate and hash.** The pointed section starts at its heading and runs through the
  text before the next heading of the same or higher level (or document end). Only
  top-level CommonMark 0.31.x headings count: headings inside fenced or indented code
  blocks, HTML blocks or comments, block quotes, or list items are content. ATX headings
  allow 0–3 leading spaces and need a space, tab, or line end after `#`; setext headings
  have an underline of only `=` or only `-` (0–3 leading spaces, trailing spaces or tabs
  allowed). YAML front matter at the top (line 1 or after leading HTML comment lines) is
  metadata, not section content; front matter closes with `---` or `...`;
  unclosed front matter is `not_run`. A table separator row is not a setext underline,
  and `---` directly under a paragraph is a level 2 setext heading. Match the name after
  `#` against `github-slugger` 2.0.0 `slug()` of each top-level heading's rendered text
  as defined in [spec.md](../specs/references/spec.md), evaluated per heading with no
  duplicate `-1`/`-2` suffixes; matching ignores heading level, and no match or more than
  one match is `not_run`. Recompute SHA-256 of the section exactly as written, with no
  normalization.
- **Walk history.** Walk every locked spec version in base-branch history from the
  claim's baseline lock to the tip. The baseline is the lock that first introduced the
  claim, or the baseline lock that introduced `Recheck and resolution records`,
  whichever is later. The baseline lock and a new claim's initial pointers are not
  pointer changes. A step compares one locked version with the one before it.
- **Match records.** Every pointer added, changed, or removed in any step needs its own
  matching record in `Recheck and resolution records` on the tip: `claim_id`,
  `pointer_before` (`none` if added), `pointer_after` (removed: `none`), `new_sha256`
  (removed: `n/a`), `meaning_unchanged: yes`, and `owner_approval`. Changing `Points to:`
  to `none` removes every pointer. When a pointer disappears only because a matching
  record names it as `pointer_before` and its replacement as `pointer_after`,
  that one record covers the replacement; the disappearance is not also a removal
  requiring a separate `pointer_after: none` record. A changed pointer's
  `pointer_after` must still be the current pointer unless a later recorded change
  replaced it; the latest record for the current pointer matches the recomputed hash.
  `not_found` never clears, and one record covers one pointer.
- **Fail closed.** If a pointer is stale, missing, ambiguous, or unresolvable, or any
  updated or removed pointer lacks its matching record, the claim is `not_run`. It
  cannot be `not_impacted`. Never clear a stale claim yourself. Run the gate with
  `nix run github:IanLuo/spec-gate/37f78d42fc668a80d6bc4fe491e9595b36268850 -- pointers --base <ref>`
  (add `--repo <path>` when not in the repo root; `--json` for schema
  `spec-gate/pointers/v1`). Exit 0 is clean, 1 not clean, 2 could not run. A hash you
  cannot recompute is `not_run`.

### 2. Context

- Defining docs from the base branch, plus `AGENTS.md`.
- The merged diff against the base.
- Your own runs in a clean worktree of the exact merged commit, inside the pinned
  environment (`flake.lock` hash recorded).

### 3. Execute

Run every row independently. Grade per `(claim_id, scope)`. Continue later tiers after
an earlier failure so every failure is reported. Tier order: cheap checks, then
invariants, then E2E. UI is a required scope, not a separate tier.
The CLI reads base-branch `verifier.toml`. If base-branch `verifier.toml` is absent the
reviewer writes and runs the command for each required runnable `(claim_id, scope)`
itself; manual review does not replace a required runnable scope. Interim gate mode
is `enforce` unless a base-branch policy file marks that `(claim_id, scope)` `observe`. If base-branch `verifier.toml` exists at the repo root,
each entry names `claim_id`, `scope`, `oracle`, `command`, `tier`, and `gate`
(`observe` or `enforce`), plus the backend or environment the check requires. A UI
screenshot entry names the locked visual design that owns browser, fonts, and platform.
Grade manifest and policy edits against the copy already on the base branch; an edit
takes effect only after it lands on the base branch with owner approval. When
base-branch `verifier.toml` exists, a required `(claim_id, scope)` with no
manifest entry is `not_run`.

Run the verifier in a fresh checkout or merged worktree:
`nix run github:IanLuo/spec-gate/37f78d42fc668a80d6bc4fe491e9595b36268850 -- verify --base <base> --head <head> --out <dir>`.
It writes `run.json` plus per-check logs for schema `verification-run/v1` and exits 0
clean, 1 not clean, 2 could not run. Label every result **`provisional`**: the record
has no signed receipt yet. Publishing evidence pushes to the append-only
`verification-records` branch with
`nix run github:IanLuo/spec-gate/37f78d42fc668a80d6bc4fe491e9595b36268850 -- publish --out <dir>`,
at record path `verification/runs/<merged_commit>/run.json`.
The same CLI's `matrix --base <base> --head <head>` lists claims and bound/unbound
checks (schema `spec-gate/matrix/v1`).

Record, per check: claim id, scope, oracle, `double allowed` and contract-check
evidence if yes, base-branch tip SHA, merged commit SHA, pinned environment
(`flake.lock` hash; plus browser, fonts, and platform for a UI screenshot), verbatim
command, exit code, saved raw log path, and counterexample/diff path on `fail`.
A `provisional` result is never a signed receipt, never a verifier `pass`, and never
satisfies an automated merge gate.

A required runnable scope cannot be replaced by review or manual. `review` is valid only
when an independent reviewer checks that claim against this exact merged commit; `manual`
only with human-recorded evidence tied to this exact merged commit. `double allowed`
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

Verdicts: `pass` | `fail` | `not_run` | `not_impacted`. `not_impacted` needs a valid
reason tied to both the merged diff and the claim's scope; a missing or invalid reason
is `not_run`. Per-claim rollup: `fail` if any required scope failed; else `not_run` if
any required scope is `not_run`; else `not_impacted` only if every required scope is
valid `not_impacted`; else `pass`.
`observe` is a gate mode, not a verdict. An observed `fail` or `not_run` does not block
a clean verdict. A verdict is clean only when every enforced `(claim_id, scope)` check
is `pass` or valid `not_impacted`; a stale or unresolvable pointer blocks a clean
verdict whether its check is `enforce` or `observe`.

## Done

- Report the matrix. Interim results are `provisional`. A review is not clean while any
  enforced `(claim_id, scope)` check is `fail` or `not_run`, or while a pointer is stale
  or unresolvable.
- Route findings: spec gap → `specs` or `dev-task`; design gap → `design-task`;
  regression → `dev-task`; quality → `dev-task`. Quality findings do not block a
  correctness verdict.

Good evidence: verbatim command, exit code, and saved raw log at the merged `<sha>`,
labeled `provisional`. Not evidence: "looks fine", a stale run, author-reported exit
codes.

This skill does not rewrite code, own style, or replace `/verify` or `/security-review`.
