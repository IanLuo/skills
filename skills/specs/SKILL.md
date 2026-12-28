---
name: specs
description: Interactively elicit decisions as an annotatable decision page — every rung carries a recommended answer in one short line, with the reasoning folded, and every rung is tiered ask/show/infer, so the user answers at most six in one round while the rest is drafted and machine-checked. Locks them into a durable spec, system-design, or architecture doc. After a session → regrill re-asks only the decisions the evidence strained. Many tasks → batch mode settles shared rungs once. Use for "write a spec", "spec this task before building", "lock the requirements", "what are the NFRs / assumptions / data requirements", "update the architecture doc", "what's our system design", "re-open the spec", "regrill the spec", "what did the session disprove". Do NOT use for repo indexing (init-context), one-shot research, visual design (design-task), or doc-vs-code review (review-task).
metadata:
  audience: personal
  domain: specification
---

# specs

Elicit decisions and lock them into durable docs. The user signs the decisions. The script
signs the document. This is no human proofread. A fresh-context agent challenges the draft
before lock; only those findings go to the owner.

| `--type` | ladder | contract defaults |
|---|---|---|
| `spec` | [references/spec.md](references/spec.md) | upstream none; referrers architecture, system-design, design-system |
| `system-design` | [references/system-design.md](references/system-design.md) | upstream spec; referrers architecture, design-system |
| `architecture` | [references/architecture.md](references/architecture.md) | upstream spec + system-design; referrers dev/design tasks |

| mode | fires on | ladder |
|---|---|---|
| **lock** (default) | a doc to write, or a change the user reports | the type's ladder |
| **regrill** | a locked doc plus a session behind it | [references/regrill.md](references/regrill.md) |

## Ritual

### 1. Pick the type

Infer from the request, then confirm. Re-entry: show the locked doc and re-ask only the
rungs the change alters. A session since the lock is `regrill`, not re-entry.

On resume, verify the lock chain before asking: `git log --oneline -5` and a read of the
doc. A batch settles shared rungs once.

### 2. Ask the decisions

Read the ladder. Tiers decide who answers. One annotate page, at most two rounds.
Build it with `annotate` (`$ANNOTATE_SKILL_DIR/scripts/build-artifact.py`): anchored
heading, `.answers` group, `data-rung`. Put the reason in `<details><summary>why</summary>`
and anchor the paragraphs inside the fold, never the `<details>`.
Each `ask` line is the plain question plus `➡️ <recommendation>`, ≤25 words. Reasoning
folds under it. `Accept` takes every line. Ask the question, not the rung title.
The contract (`upstream`, `referrers`) rides in the same round. Never paste the drafted
doc for proofread. Facts are your job: dispatch `delegate` / Explore.
R3, R8, and R9 carry a sketch in the fold: scope tree and primary flow, record shape,
failure path. A fold with prose where the ladder asks for a sketch is incomplete.

Each answer must clear [references/judging.md](references/judging.md). Every rung ends as
a non-empty section or `N/A: <why>`.

### 3. Write, then check

House format: canonical `##` titles, bullets, `N/A:` over absence
([../skill-man/references/doc-format.md](../skill-man/references/doc-format.md)).
For `--type spec`, rung 4 is claim blocks. Follow the prose rules in
[references/spec.md](references/spec.md).

```bash
S="${SPECS_SKILL_DIR:-$HOME/.pi/agent/skills/specs}"
bash "$S/scripts/check.sh" <doc> --type <spec|system-design|architecture>
```

`check.sh` reads the ladder and prints `MISSING` or `EMPTY`. Exit 0 complete, 1 gaps,
2 usage/read error. `--list` prints the sections.

### 4. Challenge, then lock

Before lock, a **fresh-context** agent, separate from the author, challenges coverage,
unnamed required behavior, explanation vs claims, stale pointers, and the prose rules.
Findings go to the owner. An unresolved finding blocks the lock.

```bash
bash "$S/scripts/lock.sh" <doc> --type <t> \
    --upstream <docs> --referrers <docs> [--force] [--challenge-passed]
```

`--challenge-passed` is required for `--type spec`. `lock.sh` re-runs `check.sh` and
refuses an incomplete spec. `--force` rotates an existing lock. Re-run `check.sh` on the
locked file. Report `locked at <sha>` and stop.

### 5. Hand off

The doc is locked. `review-task` grades later work against it. Consumers load locked docs
from the **base branch**.

## Rules

- A lock is a frozen input. Change it only by re-running this skill with `--force`.
- The user signs decisions; `check.sh` is the completeness gate. No human proofread.
- Recommend an answer on every asked line. One page, at most two rounds.
- Facts are your job. Shared rungs are asked once per batch.
- Re-grill only the decisions the session strained.
- This skill owns elicitation and the lock. It does not implement, design visuals, or review code.
