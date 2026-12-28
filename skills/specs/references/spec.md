# Spec question ladder

Read this when grilling a `--type spec` doc. The spec is a root doc: `upstream: none`.
Referrers are architecture, system-design, design-system, and any task that touches the scope.

## Tiers

| tier | meaning | what the user does |
|---|---|---|
| `ask` | only the user can answer it | one short line, with `➡️` |
| `show` | the agent drafts it from settled answers | vetoes a line |
| `infer` | the agent fills it; recorded, not discussed | nothing |

Budget: **≤ 6 `ask` rungs, one round, at most one follow-up round.** Five of the ten rungs
below are `ask`.

## Rungs

The bold title is the canonical section title. `check.sh` greps for it.

1. **Problem & who breaks** — `ask` — What breaks today, and for whom?
2. **Non-negotiable outcome** — `ask` — What must be true, or the release failed? Name the claim ids.
3. **Scope in / out + primary flow** — `ask` — What is out, and the one path a user takes. At least three non-goals. Primary-flow steps that state behavior are claim blocks. *Fold carries:* scope tree and numbered path.
4. **Claim blocks** — `show` — One block per requirement and per kept NFR. This replaces acceptance criteria and any separate verification plan.

```markdown
### <ID>: <short title>
- **Rule**: ...
- **Pass**: ...
- **Reject**: ...
- **Verify**: <scope> | oracle: <oracle> | double allowed: <yes/no or n/a>
- **Points to**: <document#section @ sha256:<hash>, or none>
- **From**: <decision>
- **Status**: current | superseded | open
- **Replaced by**: <id, only when superseded>
```

Prose rules: observable behavior, not implementation steps; concrete pass and reject cases;
exact names; no vague words (properly, correctly, fast, quickly, gracefully, reasonable,
appropriate, as expected, should work, handle, robust, user-friendly). Each requirement is
written once, under one id. An `open` claim cannot lock. IDs are never reused.

A superseded claim moves to an archive file with `Status: superseded` and
`Replaced by: <new id>`. Do not edit the old claim in place. A replaced document keeps
its lock marker and carries `Superseded by: <path or doc>`.

The locked spec also carries `## Recheck and resolution records` (`N/A: first lock, no
pointer changes` on a first lock). Each record is append-only and has:
`claim_id`, `pointer_before`, `pointer_after`, `new_sha256`, `meaning_unchanged: yes`,
`owner_approval`. `not_found` never clears a claim. A later lock does not drop a record
for a current claim.

`Points to` records the SHA-256 of the pointed section only, exactly as written on the
locked document. The section starts at its heading and runs through the text before the
next heading of the same or higher level. No whitespace normalization. A logical name
(`system-design`, `architecture`, `visual-design`) resolves to the single active locked
doc of that `type=`. If several active docs share that type, the pointer must use an
explicit repo-relative path.

`double allowed` is `yes` or `no` for integration, otherwise `n/a`. Default is no.
A double is usable only with a separate contract check that the double matches the real
dependency.

5. **KPIs & failure signal** — `show` — What "good" looks like in production, measured.
6. **Non-functional requirements** — `ask` — Only the numbers this product cannot ignore, each quantified. Test each: "what happens if it is 10× worse?" If nothing changes, cut it. Each kept NFR is a claim block.
7. **Assumptions & dependencies** — `show` — Each with the fact that would invalidate it.
8. **Data requirements** — `show` — Inputs, outputs, what survives a crash. *Fold carries:* the record shape.
9. **Rollback & recovery** — `ask` — What "reverted" means. Fail-closed vs fail-open is a decision. *Fold carries:* the failure path.
10. **Security & compliance** — `show` — Secrets, confirmation, provenance. If none apply, `N/A: <why>`.

## Re-check when an answer moves

| rung | re-check when this moves |
|---|---|
| R2, R3 | R1 |
| R4, R5, R6 | R2, R3 |
| R8, R10 | R3, R4 |
| R9 | R3, R8 |

## Contract rung

- **upstream**: none
- **referrers**: architecture, system-design, design-system, dev/design tasks

This doc is the *what* and *why*, never the *how*.