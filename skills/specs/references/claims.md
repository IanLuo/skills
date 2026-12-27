# Claim blocks, prose, coverage, and lock-time challenge

Read this when drafting or locking a `--type spec` doc. Rung 4 of [spec.md](spec.md) is
**Claim blocks**. There is no separate verification plan.

## Sync rule

- Do not rewrite the spec to match the code.
- Check every commit against the locked spec loaded from the **base branch**.
- A mismatch is a bug (fix the code) or an intent change (re-open specs, update claim
  blocks, challenge, lock again).
- Intent order: the updated locked spec lands on the base branch, with the owner's
  approval, before code that relies on the new intent is graded.

## Claim block

One block per requirement, and one block per kept non-functional requirement.

```markdown
### <ID>: <short title>
- **Rule**: ...
- **Pass**: ...
- **Reject**: ...
- **Verify**: <scope> | oracle: <oracle> | double allowed: <yes/no or n/a>
- **Points to**: <document#section @ sha256:<hash of that section>, or none>
- **From**: <decision>
- **Status**: current | superseded | open
- **Replaced by**: <id, only when superseded>
```

- ID is stable and never reused, including after supersede.
- Rule is the requirement, written once.
- Pass is the smallest succeeding case, or Gherkin for stateful behavior.
- Reject is the smallest failing or refused case, including boundaries.
- Verify names scope (`unit`, `integration`, `E2E`, `UI`; more than one allowed), oracle
  (`assertion`, `property`, `differential`, `formal`, `aria`, `screenshot`, `metric`,
  `manual`, `review`), and `double allowed` (`yes`/`no` for integration, otherwise `n/a`).
  Omitted `double allowed` means no for integration.
- Points to records the SHA-256 of the pointed **section**, exactly as written. Several
  pointers are separated by `;`.
- From names the signed decision coverage checks against.
- Status is `current`, `superseded`, or `open`. An `open` claim cannot lock. A superseded
  claim lives in a separate archive file, not in the active spec, and names `Replaced by`.

The spec names scope, oracle, and pass condition. It does not name the required test
command. A test name, if present, is a hint.

## Prose writing guide

Write every claim block for an agent that must grade code without guessing.

1. Observable behavior and invariants, not implementation steps.
2. Concrete pass and reject cases, including boundaries.
3. Exact names. Banned words include: properly, correctly, fast, quickly, gracefully,
   reasonable, appropriate, as expected, should work, handle, robust, user-friendly.
4. Background stays short, separate, and non-normative. If it disagrees with a requirement,
   stop and flag it. Each requirement is written once, under one id.

Checklist before lock: every requirement has an id, a rule, a pass case, and a reject or
boundary case; every state, unit, limit, and actor is named exactly as in the source
decision; no vague words; no requirement appears outside its own id; nothing was added
that the source decision does not say.

## Explanation

The explanation may explain. It may not add a requirement. Outcome, when falsifiable,
becomes claim ids; the outcome section names those ids. A primary-flow step that states
behavior is a claim block. Sketches add no requirement.

## Coverage

Checked against: signed decisions named by each block's `From`; the outcome; primary-flow
steps that state behavior; constraining non-goals; data rules; rollback; security; kept
NFRs; and the lock-time challenge.

Every such source that states required behavior is carried by at least one current claim,
and each claim names its source in `From`. A source with no claim, or a claim with no
source, blocks the lock. A normative sentence in explanation is moved into a claim block
or rewritten as non-normative explanation.

No check finds a requirement nobody wrote down. The challenge reduces that risk.

## Lock-time challenge

- **Who.** A fresh-context agent, separate from the agent that wrote the spec.
- **When.** Inside the specs step, before lock. Not a new pipeline step.
- **What.** Coverage; unstated required behavior; agreement between explanation and
  claims; pointed sections whose hash changed or that cannot be found; pointed documents
  that cannot be resolved; the prose-guide checklist.
- **How.** Propose alternatives, not only criticism.
- **Findings.** Findings go to the owner. An unresolved finding blocks the lock. The owner
  still signs the decisions.
- **"Nobody proofreads prose."** This means **no human proofread**. The agent challenge is
  the check. Do not paste the drafted doc to the owner for proofreading; only the
  challenge's findings go to the owner.

If explanation and a claim disagree, the spec cannot lock until the owner resolves it.
Record the resolution in `Recheck and resolution records`. Never resolve a disagreement by
matching the code.

## Pointed documents

Hash the pointed section only: from its heading through the text before the next heading
of the same or higher level. Only top-level CommonMark 0.31.x headings count. YAML front
matter is metadata. Unclosed front matter fails closed. Heading slugs are
`github-slugger` 2.0.0 `slug()` on rendered heading text, evaluated freshly per heading
(no `-1`/`-2` suffixes). A slug that matches more than one heading is not found.

Compute a hash with `scripts/specdoc.py`. Heading slugs use the vendored
`scripts/github-slugger-2.0.0.regex`:

```bash
python3 scripts/specdoc.py hash <doc> <section-slug>
```

Logical names `system-design`, `architecture`, and `visual-design` resolve to the single
active locked document of that `type=` that is not marked `Superseded by:`. Split layouts
use an explicit repo-relative path. Follow `Superseded by:` forward for an explicit path.

A stale pointer (hash changed, section missing, document unresolvable) stays `not_run`
until a recheck updates the pointer on the base branch with the owner's approval and a
matching record. Verification never clears a stale claim itself.

## Recheck and resolution records

Named section inside the locked spec. One record per updated or removed pointer:

```markdown
- **claim_id**: AC-3
- **pointer_before**: system-design#orders-stock-boundary @ sha256:<old>
- **pointer_after**: system-design#orders-stock-boundary
- **new_sha256**: <hash that change recorded>
- **meaning_unchanged**: yes
- **owner_approval**: <owner and date>
```

A removed pointer uses `pointer_after: none` and `new_sha256: n/a`. `not_found` never
clears. `meaning_unchanged: yes` is only for a pointer refresh whose meaning did not
change. If the meaning changed, supersede the old claim id; do not edit it in place.

Records for current claims are append-only. Lock pointers, hashes, and records together.

## Mechanical check

```bash
bash scripts/check.sh <doc> --type spec
python3 scripts/specdoc.py check <doc> --root .
```

`lock.sh --type spec` refuses unless `--challenge-passed` is set and `check.sh` passes.
