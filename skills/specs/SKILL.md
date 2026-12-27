---
name: specs
description: Interactively elicit decisions as an annotatable decision page — every rung carries a recommended answer in one short line, with the reasoning folded, and every rung is tiered ask/show/infer, so the user answers at most six in one round while the rest is drafted and machine-checked. Locks them into a durable spec, system-design, or architecture doc — the complete requirements contract (IEEE 29148 §9.6 shape). After a session → regrill re-asks only the decisions the evidence strained. Many tasks → batch mode settles shared rungs once. The lock stamps an upstream/referrers contract. Use for "write a spec", "spec this task before building", "lock the requirements", "what are the NFRs / assumptions / data requirements", "update the architecture doc", "what's our system design", "re-open the spec", "regrill the spec", "what did the session disprove". Do NOT use for repo indexing (init-context), one-shot research, visual design (design-task), or doc-vs-code review (review-task).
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
the user signs the decisions, the machine signs the document. "Nobody proofreads prose"
means **no human proofread**: a fresh-context agent runs the lock-time challenge, and only
that challenge's findings go to the owner.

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
assumptions/data/rollback/security/claim blocks" → `spec`, "components/interfaces/data" → `system-design`,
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
assumptions — **once**, as one decision page, then elicit each task's private rungs. If an
upstream doc already freezes the shared answers, cite it, never re-ask. If the batch shares
scope/NFRs and no upstream exists, that is the signal to lock the upstream (architecture /
system-design) before the task specs.

### 2. Ask the decisions

In `regrill` mode the round shape differs — verdicts per locked section, not decisions. Use
[references/regrill.md](references/regrill.md).

Read the ladder for the type. Every rung carries a **tier** — `ask`, `show` or `infer` — and the
tier decides whether the user sees it. The dependency notes in the ladder decide *consistency*,
never the order of questions.

**One round, at most two, and the round is a page.** Build it with `annotate`
(`$ANNOTATE_SKILL_DIR/scripts/build-artifact.py`) — each `ask` rung one rung on that page. The
terminal then carries one line, `page at <path> · 5 open`, and never the decisions themselves:
restating them is the drift this shape exists to remove. Two levels per rung:

- **visible — the short line:** the ladder's plain question, then `➡️ <recommendation>`; ≤25 words,
  one sentence, nothing else. This is all the reader sees until they ask for more.
- **folded — the why:** evidence, the options rejected and what killed them, facts a sub-agent
  gathered, and the diagram when the shape test below passes. Closed by default; it exists so
  nothing important is lost, never so it gets read every time.

Markup: `annotate`'s own rung recipe — anchored heading, `.answers` group, `data-rung`
(`../annotate/SKILL.md` §3) — with the reason in `<details><summary>why</summary>`. Anchor the
paragraphs *inside* the fold, never the `<details>`: the builder refuses a container anchor.

- **`ok` accepts every line; one `Accept` click does the same.** Silence on a line accepts it.
  Only disagreement costs words.
- **Ask the ladder's plain question, not the rung's canonical title.** The title is the doc's
  header; the question is the user's vocabulary. "What breaks today?" — never "R1 Problem & who
  breaks".
- **Every line carries `➡️`**, so answering is yes/no. A sixth decision is the signal the spec is
  too big — split it. Every question is a rung, or it waits: a decision asked in chat instead of on
  the page cannot be recorded, so the reply never ends with a question.
- **Ids (`ac-58`) and noun piles go in the doc or the fold, never in the short line.** A stranger
  must pass or fail the line without opening anything. Measured: five honest lines are ~173 words;
  with the reasoning left on them, 382 — that gap is what the fold removes.
- **The contract rides in the same round** as the last rung — `upstream` and `referrers` are
  knowable before drafting, so they must not arrive as a second question once the doc is written.
  The page ends with it as one more rung; `Accept` settles it.
- After the answers: draft the `show` rungs and put each on the page as its own rung — short line
  plus fold — so the veto is one click each. Fill `infer` silently.
- **The second round exists only for rungs an answer moved** — the ladder's re-check notes. It is
  usually empty. Re-asking a settled rung is the failure this shape exists to prevent.
- **Never paste the drafted doc for proofread.** No human proofread. It is written for the next
  agent; `check.sh` in step 3 verifies structure, claim blocks, coverage, and pointed-section
  hashes. When the user does want to read it, show one section, not the file.
- **Facts are your job, never the user's.** Before a rung that needs the environment — existing
  code, data, behaviour — dispatch a sub-agent (`delegate` / Explore); never ask the user to recite
  their repo. An unresolved fact blocks only the rungs downstream of it; ask the rest now.
- **R3, R8 and R9 carry a sketch in their fold** — scope tree and primary flow, record shape,
  failure path. The ladder says so per rung (*Fold carries:*), so it is an obligation, not a
  judgement: a fold with prose where the ladder asks for a sketch is incomplete, and the lock is early.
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
For `--type spec`, rung 4 is claim blocks: read [references/claims.md](references/claims.md) and
write one block per requirement, plus a `Recheck and resolution records` section. Then check it
mechanically instead of asking the user to read it:

```bash
S="${SPECS_SKILL_DIR:-$HOME/.pi/agent/skills/specs}"   # this skill's folder, not the project's
bash "$S/scripts/check.sh" <doc> --type <spec|system-design|architecture>
```

It reads the ladder — the only definition of required sections — and prints `MISSING` or `EMPTY`
per gap: exit `0` complete, `1` names the gaps, `2` usage or read error (including a ladder parsing
to no rungs — a broken registry, never a complete doc). `--list` prints the sections. For
`--type spec` it then runs `scripts/specdoc.py check` for claim blocks, coverage, pointed-section
SHA-256, and recheck records (`scripts/specdoc.py`).

### 4. Lock-time challenge, then lock

Before lock, a **fresh-context agent**, separate from the agent that wrote the spec, runs the
lock-time challenge in [references/claims.md](references/claims.md). Findings go to the owner.
An unresolved finding blocks the lock. This is not a human proofread.

The contract was settled by the round's `Accept`, so nothing is asked here. When `check.sh` passes
and the challenge is resolved, run:

```bash
bash "$S/scripts/lock.sh" <doc> --type <t> \
    --upstream <comma docs> --referrers <comma docs> [--force] \
    [--challenge-passed]
```

`--challenge-passed` is required for `--type spec`. `lock.sh` re-runs `check.sh` and refuses
an incomplete spec, an open claim, a coverage gap, or a pointed-section hash mismatch.

`--force` rotates an existing lock to the current sha + date, and replaces a lock marker this
script did not write — another regime's (`design:locked:`), or its own shape without the `type=` it
reads. Without it both refuse, so a frozen doc cannot be clobbered by accident.

Then **re-run `check.sh` on the locked file** before reporting: the marker is written above the
body, and headers that survived drafting can still die at the lock — a `1 · ` prefix once cost a
doc eleven sections. Report and stop: `locked at <sha>, <n> sections, 0 gaps`. Do not ask
permission to lock — the user's `Accept` was the permission, and a second turn doubles the round.

### 5. Hand off

Tell the user: the doc is locked at `<sha>`. `review-task` is the skill to check later ("did the
code do what this locked doc asked?"). Consumer skills load locked docs from the **base branch**,
not from the working tree of the change under test.

## Rules

- **Lock = frozen input.** Once `lock.sh` writes the marker, the doc is a decision a fresh agent
  must obey, not re-litigate. Change it only by re-running this skill with `--force` — never
  hand-edit. **One live doc per area:** versions move it forward; `git log` is the list.
- **Contract before body.** The contract rung gates the lock — `upstream` must be `none` or name
  locked docs that exist; `referrers` are confirmed with the user in the round's contract rung,
  never after the doc is drafted.
- **Recommended answer on every line.** Give `➡️` so the user can say yes or no — never an
  open-ended question without a position to push back on.
- **One page, at most two rounds.** The tier, not the dependency graph, decides what is asked.
  Rungs that need no user input are drafted, never interviewed.
- **The user signs decisions; the script signs the document.** `check.sh` is the completeness
  gate. Never ask a human to proofread the doc for coverage. The lock-time challenge is the
  fresh-context agent check; "nobody proofreads prose" means no human proofread.
- **Plain words in the question, canonical titles in the doc.** Controlled English, one idea per
  line; the diagram, when the decision is relational, folds under it.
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
