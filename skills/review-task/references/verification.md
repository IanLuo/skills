# Verification protocol v1 — review-task

Read this when grading a change against locked specs. The spec owns claim ids, rules,
pass/reject, scope, oracle, doubles, and pointers. This file owns loading, staleness,
interim evidence, and verdicts.

## Load from the base branch

Load every policy input from the **base-branch tip**, never from the working tree of the
change under test:

```bash
BASE=$(git rev-parse --abbrev-ref origin/HEAD 2>/dev/null | sed 's#^origin/##')
BASE=${BASE:-main}
git grep -l '<!-- specs:locked:' "$BASE"
python3 ../specs/scripts/specdoc.py claims --base "$BASE" --root .
python3 ../specs/scripts/specdoc.py pointers --base "$BASE" --root .
```

- Load every active locked `type=spec` document at the tip that is not marked
  `Superseded by:`. Zero active specs fails closed (`not_run`). More than one: grade all
  of them. The branch under test never picks a subset.
- Load `Recheck and resolution records` from those locked specs.
- Load pointed system-design, architecture, and visual-design documents from the same tip,
  including screenshot baselines, viewports, and rendering environment.
- A copy of any of those documents on the branch under test does not grade the change.

The subject under test is the exact merged result, checked out in a clean worktree inside
the repository's pinned environment (`flake.lock` hash recorded).

## Pointer and staleness gate

Before running checks for a claim, `specdoc.py pointers` walks pointer history from the
claim's baseline lock to the base-branch tip, resolves pointed docs, recomputes
pointed-section SHA-256, and verifies a matching recheck record for every updated or
removed pointer.

Report `not_run` (never `not_impacted`, never `unverifiable`) when:

- a pointed document cannot be resolved
- a pointed section is missing or matches more than one heading
- a recomputed hash differs from the recorded hash
- an updated or removed pointer lacks a matching record
- a record uses `not_found` or `meaning_unchanged: no`

A stale claim cannot be `not_impacted`. Observe mode does not let it through a clean
verdict. Review never clears a stale claim itself.

## Scope and oracle

Grade every current claim per required scope. One runnable scope cannot stand in for
another. `review` and `manual` cannot replace a required runnable scope.

- `unit`: one rule inside one component, pinned environment.
- `integration`: real persistence/boundaries. `double allowed` defaults to no. A double
  without a passing contract check is `not_run`.
- `E2E`: a full user path named by claim ids.
- `UI`: behavior uses `aria` or `assertion`. Appearance uses `screenshot` only in the
  visual design's rendering environment against the base-branch baseline. A rendering
  environment mismatch is `not_run`.

Runnable oracles must execute a real command. No bound check, a command that cannot run,
or an oracle mismatch is `not_run`.

## Target mode

When `verifier.toml` exists at the repository root on the base branch, it binds
`claim_id`, `scope`, `oracle`, `command`, `tier`, and `gate` (`observe` or `enforce`).
Tier order is `VP-DES-08`: cheap checks, then invariants (property, differential, formal),
then E2E. UI is a required scope, not a separate tier. A UI screenshot entry names the
locked visual design that owns its rendering environment.

## Interim mode

Until the standalone verifier CLI exists, an independent reviewer runs verification in a
clean worktree of the exact merged commit inside the pinned environment.

Every check is `enforce` unless a base-branch policy file marks it `observe`.

The reviewer writes and reruns the command itself. Record, per `(claim_id, scope)`:

1. Claim ID, required scope, required oracle, `double allowed` (and contract-check
   evidence if yes).
2. Base-branch tip SHA and exact merged commit SHA.
3. Pinned environment identifier (`flake.lock` SHA-256; plus browser, fonts, and platform
   for UI screenshots).
4. Exact command executed, verbatim.
5. Saved raw log/output path (and counterexample/diff path on `fail`).
6. Explicit status label: **`provisional` (not a signed machine receipt)**.

A `provisional` result is never a signed machine receipt, never a verifier `pass`, and
never satisfies an automated merge gate.

## Hard refusals

No `--skip`, no `--assume-pass`, no "blocked twice then allow", and no author- or
agent-reported exit codes as evidence. A test name in a spec or PR is a hint, never
evidence. "Tests pass" without reproducible logs is not evidence.

## Verdicts

Per `(claim_id, scope)`: `pass` | `fail` | `not_run` | `not_impacted`.

- `not_impacted` needs a stated reason tied to both the merged diff and the claim's scope.
  Missing or invalid reason becomes `not_run`. Never allowed for stale claims.
- Per-claim rollup: `fail` if any required scope failed; else `not_run` if any required
  scope is `not_run`; else `not_impacted` only if every required scope is valid
  `not_impacted`; else `pass`.
- A clean verdict requires every enforced `(claim_id, scope)` check to be `pass` or valid
  `not_impacted`. Observed `fail` or `not_run` does not block, except a stale or
  unresolvable pointer always blocks, whether the claim is enforced or observed.
- `observe` is a gate mode, not a verdict.

The old review word `unverifiable` is reported as `not_run`.
