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
pointer changes` on a first lock). Records are append-only; a later lock does not drop a
record for a current claim. Each record has `claim_id`, `pointer_before`, `pointer_after`,
`new_sha256`, `meaning_unchanged: yes`, and `owner_approval`. For an added or changed
pointer, `pointer_after` is the exact `document#section` and `new_sha256` is that
section's hash. For a removed pointer (including a claim changed to `Points to: none`),
`pointer_after: none` and `new_sha256: n/a`. When a pointer disappears only because a
matching record names it as `pointer_before` and its replacement as `pointer_after`,
that one record covers the replacement; the disappearance is not also a removal
requiring a separate `pointer_after: none` record. One record covers one changed pointer.
`not_found` never clears a claim, and `meaning_unchanged: no` does not clear one; it is
an intent change: supersede the old claim id with `Replaced by: <new id>`.

**Pointed documents.** `Points to` records the SHA-256 of the pointed section only,
exactly as written on the locked document; no whitespace, line-ending, or other
normalization. The section starts at its heading and runs through the text before the
next heading of the same or higher level, or to the end of the document; a subsection is
part of the section. Only top-level CommonMark 0.31.x headings count as boundaries:
heading-like lines inside fenced code blocks, indented code blocks, HTML blocks, HTML
comments, block quotes, or list items are content. An ATX heading has 0–3 leading spaces
and needs a space, tab, or line end after its `#` marks. A setext heading has an underline
of only `=` (level 1) or only `-` (level 2), with 0–3 leading spaces and optional trailing
spaces or tabs. YAML front matter at the top (line 1 or directly after leading HTML
comment lines such as a lock marker, with only optional blank lines between them) and
closed by `---` or `...` is metadata, never a heading or part of a section;
unclosed front matter fails closed. A table separator row
is not a setext underline. A `---` directly under a paragraph is a level 2 setext
heading, so put a blank line before any `---` divider.

The name after `#` is matched against the exact return of `github-slugger` 2.0.0
`slug()` on each top-level CommonMark heading's rendered text, evaluated freshly per
heading (no stateful `-1`, `-2` duplicate suffixes). Rendered text strips inline Markdown
syntax (keeping visible link text) and closing ATX `#` marks, and joins multi-line setext
headings with one space. Matching ignores heading level. No match, or a name matching
more than one heading, is not found and makes every claim pointing at it `not_run`
("pointed section not found").

A logical name (`system-design`, `architecture`, `visual-design`) resolves to the single
active locked doc of that `type=` (not marked `Superseded by:`). If zero or several
active docs share that type, a bare logical name fails closed (`not_run`); the pointer
must use an explicit repo-relative path. An explicit path marked `Superseded by:` follows
the link forward to a locked, non-superseded target; a loop, `N/A`, missing, or unlocked
target is `not_run`.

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