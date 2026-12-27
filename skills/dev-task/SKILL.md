---
name: dev-task
description: Start and run software development tasks with TDD/BDD, the house code-quality bar, implementation, and verification. Plans against the locked spec and works that plan without re-asking settled decisions. Use for "new dev task", "implement", "implement the spec", "work the plan", "fix bug", "add feature", "refactor", "write tests", "make this code change", "clean up this code", "improve the structure", "remove duplication", or any coding task expected to modify a repo. Do NOT use for visual/product design tasks without code changes or pure research summaries.
metadata:
  audience: personal
  domain: development
---

# dev-task

## Start

1. Read `AGENTS.md` before editing.
2. Load locked docs from the **base branch**, never from the working tree.
   List `.md` paths with `git grep -l '<!-- specs:locked:\|<!-- design:locked:' <base> -- '*.md'`.
   Ignore a marker that appears only inside a fenced code block. Read each file with
   `git show <base>:<path>`. Never open that path from the working tree.
   If a visual design on the base branch has no `<!-- design:locked:` marker, flag
   "design not frozen; run design-task first."
3. The locked spec is the decision record. Do not re-ask a settled claim. Ask only when
   no locked spec covers the request, the spec is silent on a decision you must make, or
   two deliverables exist and the request names neither. Otherwise state the smallest
   reversible assumption and proceed.
4. Scope from the spec. If the request names no slice, take the smallest slice that
   completes at least one current claim id.

## Plan

Write the plan before the first code edit. One row per current claim block:

| claim id | what changes | files | proof |
|---|---|---|---|
| AC-3 | … | … | `<command>` |

- Kept NFRs are claim blocks. A rung marked `N/A:` gets a row saying so, or no row.
- Show the table, then work it. No approval round.
- A claim that cannot be implemented as written is a spec problem: mark the row
  `blocked` and route it to `specs`.
- Re-plan when a row uncovers a dependency. Do not reopen the spec.

## Work

- Work the plan row by row. Each row: smallest failing test → implement → run the proof.
- Do not pause for approval between rows.
- If a row needs a decision the spec does not contain, mark it `blocked` and continue.
- Keep edits scoped to the request and existing project style.
- Noisy work: `delegate` in-process, `task-agent` for a worktree.

### Code conduct

Read `references/code-quality.md` before writing. Baseline:

- Import a stable library for general functions; do not hand-roll them.
- Smallest structure that works. No speculative config.
- One reason to change per unit. Handle the failure paths you add.
- Remove your own orphans. Refactor as its own step, tests green before and after.

### TDD/BDD loop

1. Characterize current behavior with a focused test or command.
2. Write the smallest failing test when the expected behavior is clear.
3. Implement the narrowest change that makes it pass.
4. Run the focused check, then broader verification when shared behavior changed.

For user-visible behavior: **Given** the state, **When** the user does X, **Then** Y.

Skip a new failing test only for a mechanical rename, no harness, an existing failing
test, or exploratory work. Record why.

### Verification evidence

Good: a fresh command, CI status, or equivalent executable check at `<sha>`.
Not evidence: "Looks right." "I inspected the code." "Should work."

## Done

- Walk the table. Every row has fresh proof or a stated `blocked` reason.
- Re-read the diff against `references/code-quality.md`.
- If the project uses `fs`, record the work and add the review task:
  `fs add --review-of <task>`, then `fs dispatch` after `dev-done`. Details:
  `../flagship/SKILL.md`.
- If review returns `fail`, implement the feedback and report `dev-done` again.
- If verification cannot run, record the blocker and leave the task unverified.
