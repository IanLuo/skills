---
name: specs
description: Interactively elicit decisions as a short decision sheet — every line carries a recommended answer and every rung is tiered ask/show/infer, so the user answers at most six in one round while the rest is drafted and machine-checked. Locks them into a durable spec, system-design, or architecture doc — the complete requirements contract (IEEE 29148 §9.6 shape). After a session → regrill re-asks only the decisions the evidence strained. Many tasks → batch mode settles shared rungs once. The lock stamps an upstream/referrers contract. Use for "write a spec", "spec this task before building", "lock the requirements", "what are the NFRs / assumptions / data requirements", "update the architecture doc", "what's our system design", "re-open the spec", "regrill the spec", "what did the session disprove". Do NOT use for repo indexing (init-context), one-shot research, visual design (design-task), or doc-vs-code review (review-task).
metadata:
  audience: personal
  domain: specification
---

# specs

An interactive elicitation skill. The `grill` skill provides the critical-thinking pressure;
this skill structures the answers into locked durable docs. Contents survive as frozen inputs
until the user re-opens one with this skill.

The document is written for the **next agent**. The user is asked only for the decisions an
agent cannot recover from the repo — a handful, in plain words, each with a recommended answer.
Everything else is drafted, and a script checks the document. That split is the whole design:
the user signs the decisions, the machine signs the document, nobody proofreads prose.

Three doc types, one skill. Pick or infer the type:

| `--type` | question ladder | contract defaults |
|---|---|---|
| `spec` | [references/spec.md](references/spec.md) | upstream none; referrers architecture, system-design, design-system |
| `system-design` | [references/system-design.md](references/system-design.md) | upstream spec; referrers architecture, design-system |
| `architecture` | [references/architecture.md](references/architecture.md) | upstream spec + system-design; referrers dev/design tasks |

Two modes, one ritual. The type picks the ladder; the mode picks whether the session came before
or after the lock.

| mode | fires on | ladder |
|---|---|---|
| **lock** (default) | a doc to write, or a change the user reports | the type's ladder |
| **regrill** | a locked doc **plus a session behind it** — "regrill the spec", "what did the session disprove" | [references/regrill.md](references/regrill.md) |

## Ritual

### 1. Pick or infer the type

Explicit `--type` arg, or infer from the request: "requirements/scope/acceptance/NFR/
assumptions/data/rollback/security" → `spec`, "components/interfaces/data" → `system-design`,
"structure/layers/repo tree" → architecture. Confirm the inferred type with the user before
starting.

**Re-entry has two shapes.** The user reports a change → show the locked doc, say "locked at
`<sha>` on `<date>`," and re-elicit **only** the rungs the change alters. If nothing changed,
stop. A session ran since the lock → that is `regrill`, not re-entry: evidence in, a verdict per
decision, one page, re-lock. Read [references/regrill.md](references/regrill.md) before you ask
anything.

**On a resume where your own context is older than the repo, verify the chain on disk before
asking the first decision.** `git log --oneline -5`, `grep -rn "locked:"` over the doc root, and a
read of the doc you intend to resume. The contract may have moved: a different doc at a different
level, a different lock family (`specs:locked` where you expect `prd:locked`), and the rungs you
were about to ask already frozen inside it. Grepping only the marker name you expect returns
nothing and reads as "unlocked" while the work is frozen — so you reconstruct a decision the user
has already made and spend their attention on it. Same check when a skill name in the request no
longer exists (a rename): load the successor and read *its* ladder, because rungs, question format
and lock marker all move with it.

**Many tasks (a batch) → batch mode.** Settle the rungs the tasks share — scope, NFRs, data
assumptions — **once**, as one decision sheet, then elicit each task's private rungs. If an
upstream doc already freezes the shared answers, cite it, never re-ask. If the batch shares
scope/NFRs and no upstream exists, that is the signal to lock the upstream (architecture /
system-design) before the task specs.

### 2. Ask the decisions

In `regrill` mode the round shape differs — verdicts per locked section, not decisions. Use
[references/regrill.md](references/regrill.md).

Read the ladder for the type. Every rung carries a **tier** — `ask`, `show` or `infer` — and the
tier decides whether the user sees it. The dependency notes in the ladder decide *consistency*,
never the order of questions.

**One round, at most two.** Put every `ask` rung in a single decision sheet and send it once:

```text
Round 1 · 5 decisions + contract · ~2 min   reply "ok", or name what you change
1. What breaks today, and for whom?               ➡️ <recommendation, 25 words>
2. What must be true, or the release failed?      ➡️ <recommendation, 25 words>
3. What are we deliberately not doing?            ➡️ <recommendation, 25 words>
4. What must never be slow, unsafe, or lost?      ➡️ <recommendation, 25 words>
5. If a step fails destructively, what survives?  ➡️ <recommendation, 25 words>
Contract: upstream <none|locked docs> · referrers <comma paths>
```

- **`ok` accepts every line.** Silence on a line accepts it. Only disagreement costs words.
- **Ask the ladder's plain question, not the rung's canonical title.** The title is the doc's
  header; the question is the user's vocabulary. "What breaks today?" — never "R1 Problem & who
  breaks".
- **Every line carries `➡️`**, so answering is yes/no, and one screen holds the whole round. A
  sixth decision is the signal the spec is too big — split it.
- **One line per decision — question and recommendation together, ≤25 words, and a sentence.** Ids
  (`ac-58`) and noun piles go in the doc: a stranger must pass or fail the line without asking.
  Five decisions is one screen and about a minute — measured at 173 words, against 382 when
  reasoning sat on the lines. Recount before sending; a line over 25 words is cut, not explained.
  Reasoning belongs in the doc; a line needing a paragraph is two questions wearing one number.
- **The contract rides in the same sheet** as its last line — `upstream` and `referrers` are
  knowable before drafting, so they must not arrive as a second question once the doc is
  written. `ok` accepts them; naming them corrects them.
- After the answers: draft the `show` rungs, list them **one line each** for veto, and fill
  `infer` silently. The user is vetoing, not review-typing.
- **The second round exists only for rungs an answer moved** — the ladder's re-check notes. It is
  usually empty. Re-asking a settled rung is the failure this shape exists to prevent.
- **Never paste the drafted doc for proofread.** It is written for the next agent; `check.sh` in
  step 3 verifies it. Show a line, not a section. When the user does want to read it, show one
  section at a time, not the file.
- **Facts are your job, never the user's.** Before a decision that needs the environment (what the
  codebase already does, existing data, current behaviour), dispatch a sub-agent (`delegate` /
  Explore) — never ask the user to recite their repo. An unresolved fact blocks only the rungs
  downstream of it; ask the rest now.
- **A picture only when relation is the decision:** branching (failure vs success), order (before
  what), containment or count (inside what, how many per whom). Fits one sentence with no "then",
  "before", "inside", "each"? Skip it — R3/R8/R9 often need one, R1/R2/R5/R10 rarely. A page only
  when the reader must point at a part (`../annotate/scripts/build-artifact.py`); five lines need none.
- **Advise once, when it earns it** — the user asks, or a line carries a real tradeoff. Load
  `advisor`, give one view on the round above the decisions. It informs; it never settles a line.
  Only the user's answer settles one.

Each answer must clear the gate in [references/judging.md](references/judging.md) — not
recoverable by one command/read, something a fresh agent would get *wrong* (not slow) without,
edge cases handled or parked. That gate is **yours to apply**, once, before the lock. It is not a
document the user reads.

**Completeness is the ladder, not the round.** The tiers decide who answers; they excuse no rung.
Every rung ends as a non-empty section or an explicit `N/A: <why>`.

### 3. Write the doc, then check it

Write the doc to the house format — every rung's canonical title as a `## ` header, bullets only,
`N/A:` over absence ([../skill-man/references/doc-format.md](../skill-man/references/doc-format.md)).
Then check it mechanically instead of asking the user to read it:

```bash
S="${SPECS_SKILL_DIR:-$HOME/.pi/agent/skills/specs}"   # this skill's folder, not the project's
bash "$S/scripts/check.sh" <doc> --type <spec|system-design|architecture>
```

It reads the ladder — the only definition of the required sections — and prints `MISSING` or
`EMPTY` per gap. Exit `0` means every section is present and non-empty, `1` names the gaps, and
`2` is a usage or read error — including a ladder that parses to no rungs, which is a broken
registry and never a complete doc. `--list` prints the required sections.

### 4. Lock

The contract was settled by the sheet's `ok`, so nothing is asked here. When `check.sh` passes,
run:

```bash
bash "$S/scripts/lock.sh" <doc> --type <t> \
    --upstream <comma docs> --referrers <comma docs> [--force]
```

`--force` rotates an existing lock to the current sha + date, and replaces a lock marker this
script did not write — another regime's (`design:locked:`), or its own shape without the `type=`
it reads. Without it both refuse, so you can't clobber a frozen doc by accident.

Then report and stop — `locked at <sha>, <n> sections, 0 gaps`. Do not ask permission to lock: the
user's `ok` was the permission, and a second turn doubles the round for a lock `--force` can rotate
anyway.

### 5. Hand off

Tell the user: the doc is locked at `<sha>`. `review-task` is the skill to check later ("did the
code do what this locked doc asked?"). Consumer skills discover this doc by grepping
`<!-- specs:locked:` on disk.

## Rules

- **Lock = frozen input.** Once `lock.sh` writes the marker, the doc is a decision a fresh agent
  must obey, not re-litigate. Change it only by re-running this skill with `--force` — never
  hand-edit. **One live doc per area:** versions move it forward; `git log` is the list.
- **Contract before body.** The contract rung gates the lock — `upstream` must be `none` or name
  locked docs that exist; `referrers` are confirmed with the user in the sheet's contract line,
  never after the doc is drafted.
- **Recommended answer on every line.** Give `➡️` so the user can say yes or no — never an
  open-ended question without a position to push back on.
- **One sheet, one screen, at most two rounds.** The tier, not the dependency graph, decides what
  is asked. Rungs that need no user input are drafted, never interviewed.
- **The user signs decisions; the script signs the document.** `check.sh` is the completeness
  gate. Never ask a human to proofread the doc for coverage.
- **Plain words in the question, canonical titles in the doc.** Controlled English, one idea per
  line, diagrams as inline SVG when structure helps.
- **Facts are your job.** Dispatch `delegate`/Explore for anything lookup-able; never ask the user
  to recite their own codebase.
- **Tier order, ladder completeness.** The tiers decide *who* answers; the ladder decides *that*
  all rungs are settled. Neither excuses a skip.
- **Once per batch, not per task.** Shared rungs are asked once and locked where they belong; task
  rungs are asked per task. Re-asking a frozen answer — in another task or another session — is
  the fail this rule exists to prevent.
- **A session's evidence re-opens the doc, not the user's mood.** Re-grill asks only the decisions
  the evidence strained; a decision the session never touched stays locked. Facts first, then
  verdicts, then questions.
- Add only what a fresh agent can't derive — concrete frozen decisions, not recoverable
  boilerplate. Prefer pointers to existing docs over restating them.
- **What this skill owns:** the elicitation ritual + the lock. **Not:** the index (init-context),
  the implementation (dev-task), the visual artifact (design-task), or the drift-vs-code review
  (review-task). Task-level breakdown is dev-task's job — this skill stops at the complete
  requirements spec.
