# Spec question ladder

Read this when grilling a `--type spec` doc. The spec is a **root** doc — `upstream: none` in
the contract. Its `referrers` are architecture, system-design, design-system, and any dev/design
task that touches the scope. The structure follows the IEEE 29148 §9.6 SRS outline — a PRD is
only the *what/why* layer; this is the complete requirements contract.

## Tiers — what the human is asked, shown, or spared

Every rung carries a tier. The tier decides the cost, not the dependency graph.

| tier | meaning | what the user does |
|---|---|---|
| `ask` | only the user can answer it | one short line on the decision page, with `➡️`, reason folded under it |
| `show` | the agent drafts it from settled answers | vetoes a line; never asked as a question |
| `infer` | the agent fills it; recorded, not discussed | nothing |

Budget: **≤ 6 `ask` rungs, one round, at most one follow-up round.** A spec that needs more is
too big — split it. Five of the eleven rungs below are `ask`; the other six are drafted.

## Rungs

The bold title is the **canonical section title**: keep it verbatim as the doc's header, because
`check.sh` and every consumer skill grep for it. The question after it is the tier and the plain
words to ask in — ask the question, not the title.

1. **Problem & who breaks** — `ask` — What breaks today, and for whom? Demand a concrete *who*
   (a persona, not "users") and a concrete *break* (a failure, not "pain"). If neither can be
   named, the build is premature.
2. **Non-negotiable outcome** — `ask` — What must be true, or the release failed? Falsifiable:
   would a tester pass or fail it without arguing?
3. **Scope in / out + primary flow** — `ask` — What are we deliberately *not* doing, and what
   keeps it out? At least three non-goals. Then the one path a user takes, step by step, that a
   fresh agent could follow without asking. Two primary flows means two products — make the user
   pick. *Fold carries:* the scope as a tree, and the primary flow as a numbered path.
4. **Acceptance criteria** — `show` — 3–8 testable bullets per outcome, checkable by someone who
   did not write it. Gherkin where behaviour is stateful. Name the smallest input that should
   succeed and the smallest that must be rejected.
5. **KPIs & failure signal** — `show` — What "good" looks like in production, measured; plus the
   one metric that says the whole bet was wrong. If neither can be named, the outcome is not
   load-bearing yet.
6. **Non-functional requirements** — `ask` — Ask only for the numbers this product cannot
   ignore, each quantified ("p95 < 200ms", "RPO = 0", "no secrets in logs"): performance,
   security, privacy, reliability, usability, observability, cost, compatibility, operations.
   Test each: "what happens if it is 10× worse than this number?" If the answer is "nothing
   changes", the NFR is decorative — cut it.
7. **Assumptions & dependencies** — `show` — What we take for granted, each with the fact that
   would invalidate it. A dependency without an invalidation trigger is a guess.
8. **Data requirements** — `show` — Required inputs, expected outputs, and what must survive a
   crash or redeploy. The empty record: accepted, defaulted, or rejected? *Fold carries:* the record
   shape — fields, key, and what is absent.
9. **Rollback & recovery** — `ask` — What happens when a step fails destructively, and what does
   "reverted" mean for data and state? Fail-closed vs fail-open is a decision, not a default. *Fold
   carries:* the failure path as states — what retries, what parks, what is gone.
10. **Security & compliance** — `show` — Secrets redaction, destructive-action confirmation,
    provenance, and the legal obligations that actually apply. If none apply, write
    `N/A: <why>` — never invent a compliance section.
11. **Verification plan** — `show` — For each acceptance criterion and each kept NFR: how it is
    proven — automated test, manual check, code review, observability metric. Traceable: every
    requirement maps to a case. This is the bridge to review-task.

## Dependency notes — a re-check list, not a queue

The rungs constrain each other; that is what keeps the doc consistent. It is **not** a schedule
for the human, and it does not order the round: ask all `ask` rungs at once, then use this table
only when an answer moves — re-check the rungs below the one that moved.

| rung | re-check when this moves |
|---|---|
| R2 outcome, R3 scope | R1 problem |
| R4 acceptance, R5 KPIs, R6 NFRs | R2 outcome, R3 scope |
| R8 data, R10 security | R3 scope, R4 acceptance |
| R9 rollback | R3 scope, R8 data |
| R11 verification | R4 acceptance, R6 NFRs |

Facts are your job: before a rung that needs the environment (existing code, data, behaviour),
dispatch a sub-agent (`delegate` / Explore) — never ask the user to recite their repo.

## Contract rung (last, before lock)

- **upstream**: none (root)
- **referrers**: architecture, system-design, design-system, (and dev/design tasks)

## What not to bake in

This doc is the *what* and *why*, never the *how*. If a rung's answer is turning into an
implementation choice ("we'll use Postgres"), stop — that belongs in system-design, and its
*acceptance* belongs here, not its mechanism. Component data schemas, repo layout, and runtime
commands live in system-design / architecture / AGENTS.md, not here.

## Document format

The locked doc follows the house agent-oriented format — bullets only, completeness via
checklist (each rung's canonical title becomes a required non-empty section header; explicit
`N/A:` beats absence), stable machine-greppable anchors, explicit states, freshness stamp. See
the canonical standard:
[`../skill-man/references/doc-format.md`](../skill-man/references/doc-format.md).

## Against the standard

IEEE 29148 §9.6 is the floor, not the whole ladder. Map a rung back to it when a reviewer or an
auditor asks where a section comes from:

| rung | 29148 §9.6 |
|---|---|
| R1 problem & who breaks | 1.1 purpose, 1.2 scope |
| R2 non-negotiable outcome | 1.3 product overview |
| R3 scope in/out + flow | 1.2 scope, 3.1 external interfaces, 3.2 functions |
| R4 acceptance criteria | 3.2 functions, §9.5 *verifiable* |
| R5 KPIs & failure signal | **none** — the standard stops at release |
| R6 NFRs | 3.3 usability, 3.4 performance, 3.7 system attributes |
| R7 assumptions & dependencies | 5.1 assumptions and dependencies |
| R8 data requirements | 3.5 logical database |
| R9 rollback & recovery | 3.7 reliability — partial |
| R10 security & compliance | 3.6 design constraints, 3.7 attributes |
| R11 verification plan | 4 verification, 5.3 traceability |

Two rungs have no home in the standard, and both are deliberate: R5 measures the product *after*
release, and the link contract is §2 references. That is why R5 gets called optional — it is not;
the standard simply never asks.
