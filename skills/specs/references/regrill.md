# Re-grill ladder — a locked doc meets a session

Read this when a locked doc has a session behind it. The lock froze a set of decisions;
the session produced evidence about them. Re-grill finds the decisions the evidence
changed and re-asks **only those**. It is not a second full elicitation and not a drift
review — `review-task` asks "did the code do what the doc said?", this asks "was the doc
right?".

## When it fires

- Explicit: `--regrill <doc>`, "regrill the spec", "the session changed the spec", "what
  did the session disprove".
- Never automatic. A doc with no session behind it has nothing to grill.

## Gate — before the first question

- **Marker vs HEAD.** `git log --oneline <lock-sha>..HEAD`. Nothing since the lock → say
  so and stop. A re-grill with no evidence invents doubt, which is worse than silence.
- **Chain on disk.** The doc's upstream and referrers must still exist. A contract that
  moved invalidates the comparison, and `lock.sh` will refuse the rotation anyway.
- **Already recorded.** For `--type spec`, if `## Recheck and resolution records` already
  carries this session's findings, stop. For other types, if `## Session corrections`
  already carries them, stop.

## Evidence pack — facts first

1. The diff: `git diff <lock-sha>..HEAD --stat`, then the files the doc names.
2. The session's failures: checks that did not pass, errors that changed a plan.
3. One line from the user: **"what surprised you?"** Only they have it; it is not in any
   diff. Ask for one line, not an interview.

## Verdict — per decision

For `--type spec`, a **decision is one current claim id**. Explanation rungs stay
non-normative. For system-design and architecture, a decision is one locked section.

| verdict | when | what happens |
|---|---|---|
| `holds` | the evidence fits | no question; the claim or section stays verbatim |
| `strained` | not disproved, but doubtful or incomplete | asked, with the doubt named |
| `broken` | the evidence contradicts it | asked, with the evidence quoted |

Silence is not doubt. A decision the session never touched `holds`.

A stale pointer is a recheck, not a claim status. If the pointed section changed and the
claim still means the same thing, refresh the pointer and append a
`## Recheck and resolution records` entry. If the meaning changed, supersede the old
claim id: move it to the archive with `Status: superseded` and `Replaced by: <new id>`.
Never edit the old claim in place. Never reuse an id. A pointer that cannot be resolved
stays `not_run`; a `not_found` record never clears it.

## The round

One annotate page, built with `../annotate/scripts/build-artifact.py`, using the rung
markup (`.rung` / `data-rung` / `.answers[data-for]`).

- One row per `strained` or `broken` decision. Order by blast radius.
- Each row carries three lines, each its own anchor: the **locked answer**, **what the
  session showed**, and the **proposal** with `➡️`.
- Buttons: `Accept →` · `Keep locked` · `Option B` · `Other…`.
- `holds` decisions collapse to one line at the bottom.

`data-status="changed"` on a rewritten line; `data-status="new"` on a decision the lock
never had.

## Rotate or supersede — decide, do not drift

- **Rotate in place** (`lock.sh --force`) when the outcome holds and fewer than half the
  decisions change. Same type, same upstream, same referrers.
- **Supersede** a claim by archive + `Replaced by: <new id>` when that claim's meaning
  changed. **Supersede** the doc with `Superseded by: <path or doc>` when the outcome,
  the scope, or the contract changed. Keep the old doc locked.

The contract rung is re-elicited only if the session changed the contract itself.
Otherwise reuse the recorded one.

## Record — the part that outlives the session

For `--type spec`, append pointer refreshes and agreement resolutions under
`## Recheck and resolution records`. Records are append-only. Each entry has
`claim_id`, `pointer_before`, `pointer_after`, `new_sha256`, `meaning_unchanged: yes`,
and `owner_approval`. For a changed pointer, `pointer_after` is the exact
`document#section` and `new_sha256` its recomputed SHA-256. For a removed pointer
(including `Points to: none`), `pointer_after: none` and `new_sha256: n/a`. When a
pointer disappears only because a matching record names it as `pointer_before` and
its replacement as `pointer_after`, that one record covers the replacement; the
disappearance is not also a removal requiring a separate `pointer_after: none`
record. One record covers one pointer; `not_found` never clears.

For other types, append one line per changed section under `## Session corrections`,
newest first, capped at 10:

```
- <YYYY-MM-DD> · <section> · was: <old> · now: <new> · evidence: <the observation>
```

Written by this skill, never by hand. A correction with no evidence line is a preference
change, not a session finding.

## Checklist before the lock rotates

- [ ] every decision has a verdict (`holds` / `strained` / `broken`)
- [ ] every `strained`/`broken` decision was asked, not assumed
- [ ] every changed spec claim is updated, superseded, or recorded
- [ ] no current claim id was reused
- [ ] the round's pasted answers resolved back to their anchors
