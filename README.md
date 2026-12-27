# skills

Personal skills repo — a deploy script that symlinks skills into the global
skills folders of 12 coding agents, plus the skills themselves.

## Design

A **5-skill pipeline** for structured software work, plus cross-cutting and auxiliary skills.

```

grill ── cross-cutting critical thinking (applies to every turn)

init-context → specs → design-task → dev-task → review-task
   │            │          │            │            │
   │            │          │            │            └── verify against locked docs;
   │            │          │            │               route ⚠️/🔴/🟡 back to owning skill
   │            │          │            │
   │            │          │            └── implement one deliverable with TDD/BDD
   │            │          │
   │            │          └── lock design-system.md (frozen tokens, components, concepts)
   │            │
   │            └── lock spec/system-design/architecture docs (elicit + freeze decisions)
   │
   └── bootstrap AGENTS.md for a project
```

**Lock markers** freeze decisions so fresh agents don't re-litigate:
- `<!-- specs:locked:<sha> <date> -->` on spec docs
- `<!-- design:locked:<sha> <date> type=visual-design -->` on design-system.md

Consumer skills that grade a change load locked docs from the base-branch tip.
List `.md` paths with `git grep -l '<!-- specs:locked:\|<!-- design:locked:' <base> -- '*.md'`,
ignore fenced examples, and read each file with `git show <base>:<path>`.

**review-task** closes the loop — ⚠️ gaps, 🔴 regressions, and 🟡 quality findings route
back to the owning skill (specs, dev-task, or design-task) for follow-up. `dev-task`
writes to the bar in `skills/dev-task/references/code-quality.md`; `review-task` holds
the diff to it.

## Skills

| Skill | What it does |
|---|---|
| **[grill](skills/grill/SKILL.md)** | Cross-cutting critical thinking — pressure-test ideas, offer alternatives, cite sources. Applies to every turn. |
| **[init-context](skills/init-context/SKILL.md)** | One-shot bootstrap of agent working context. Writes `AGENTS.md` (a compact index: Intent, run/build/test, hot invariants, architecture elevator, deeper docs). Rerunnable — re-derives from a fresh survey. |
| **[specs](skills/specs/SKILL.md)** | Interactive elicitation — one rung at a time — that locks decisions into a durable formal spec (problem/who, scope+flow, claim blocks, KPIs, NFRs, assumptions, data, rollback/recovery, security), plus system-design and architecture docs. On re-entry, shows the locked doc and re-elicits only what changed. |
| **[design-task](skills/design-task/SKILL.md)** | Visual/product/interface design with elicitation, tokens, component inventory, concept acceptance, and fidelity evidence. Locks `design-system.md` when verified. |
| **[dev-task](skills/dev-task/SKILL.md)** | Software development with TDD/BDD, the code-health bar (`references/code-quality.md`), implementation, and verification. One dev-task = one deliverable. Checks for locked upstream docs before starting. |
| **[review-task](skills/review-task/SKILL.md)** | Code-health gate — verify that a completed task's changes match locked claim blocks loaded from the base branch, and that their structure clears the house bar. Catch regressions, invariant violations, stale evidence, and quality problems. Routes findings back to the owning skill. |
| **[handoff](skills/handoff/SKILL.md)** | Extract a verified, facts-only session summary so a fresh session can resume without guessing. Chains across multi-session work streams; archives prior handoffs to `.agents/handoff-history/`. |
| **[herdr](skills/herdr/SKILL.md)** | Control the herdr terminal workspace manager — spawn agents in panes, submit prompts, wait for results, read output, clean up. Agent-agnostic. External agents in panes. |
| **[herdr-layout](skills/herdr-layout/SKILL.md)** | Shape the Herdr **desktop app** window — spaces, tabs and panes; split, zoom, swap, settle, move, rename, close; the layout files; and the `hc` calls that find and free the terminals behind them. `herdr-app ls/status/commands/shot`. Not the old TUI. |
| **[delegate](skills/delegate/SKILL.md)** | Move self-contained or noisy work into an in-process subagent to keep the parent context lean. Delegability gate + spawn→wait→read→report; files are escalation only. |
| **[task-agent](skills/task-agent/SKILL.md)** | Hand a task to a new agent on its own git worktree, then collect and merge. `start` (worktree + task card + spawn via herdr) and manual `end` (verify → review-task → merge → clean up). Coordinator-only. |
| **[canvas](skills/canvas/SKILL.md)** | One live page per topic the user and the agent edit together — a localhost daemon hot-swaps only the sections that changed, stores the user's click-to-annotate notes as typed, and writes them straight to disk. Graphics-first; the page is the reply, chat stays near-silent. The round runs in the session when the user asks; nothing wakes an agent in the background. |
| **[annotate](skills/annotate/SKILL.md)** | Render context/AI response as a self-contained interactive HTML page the user can annotate; feedback is copy-pasted back and resolved to the exact `data-anchor` it points at. No server. |
| **[librarian](skills/librarian/SKILL.md)** | Personal research library — fan out self-scoring subagents, then curate verified results into `~/Documents/librarian/library/`. Query-first, research on cache miss. |
| **[jev](skills/jev/SKILL.md)** | Ask TypeSafe's System One model for a scored second opinion about a piece of state, through `cred`. Advisory only — it never gates. Carries the rubrics for the real gates and a protocol for finding out whether it helps: ask at each gate, log whether it changed the answer, review after ten. |
| **[codebase-status](skills/codebase-status/SKILL.md)** | Status of a project as diagrams and tables — implementation, architecture (module graph), deployment (CI pipeline), test coverage, and spec consistency (locked docs, spec IDs linked to code and tests). Reads files and existing coverage reports; runs nothing. |
| **[skill-man](skills/skill-man/SKILL.md)** | Meta-skill with explicit modes — create/revise, validate (spec), evaluate (ranked quality audit), deploy, sync, upstream update, study. Carries the spec, the evaluation rubric, best-practices, and the popular-skills catalog. |
| **[skill-template](skills/skill-template/SKILL.md)** | Minimal valid skill skeleton — use as a starting point for new skills. |

## Layout

Each skill is a directory under `skills/` containing at minimum a `SKILL.md`
with YAML frontmatter:

```yaml
---
name: my-skill
description: What it does and WHEN to use it. This is what agents match on.
metadata:
  audience: personal
  domain: general
---
```

Optional subdirs: `scripts/`, `references/`, `assets/`. No README, CHANGELOG, or
install docs — skills are for agents, not humans.

## Deploy

Symlink every skill into every detected agent's global skills folder:

```bash
./bin/deploy-skills.sh
```

Symlinking means edits in this repo are **instantly live** — no re-deploy needed.
If you move the repo, re-run `./bin/deploy-skills.sh` (or `--doctor` to check symlinks).

### Options

```bash
./bin/deploy-skills.sh --list               # show skills + agents, deploy nothing
./bin/deploy-skills.sh --skill my-skill      # deploy only named skill(s)
./bin/deploy-skills.sh --agent claude        # deploy only to named agent(s)
./bin/deploy-skills.sh --doctor             # health-check deployed symlinks
./bin/deploy-skills.sh --prune              # remove symlinks to skills deleted from the repo
./bin/deploy-skills.sh --dry-run             # show what would happen, change nothing
./bin/deploy-skills.sh --no-skip-system      # also overwrite system-managed skills
```

Multiple `--skill` / `--agent` flags are allowed.

**Global agent instructions** — one canonical `global/AGENTS.md` (currently Karpathy's
core rules) symlinked into every agent's global instruction file (`~/.claude/CLAUDE.md`,
`~/.agents/AGENTS.md`, opencode/codex `AGENTS.md`, `~/.gemini/GEMINI.md`):

```bash
./bin/deploy-instructions.sh                # link global/AGENTS.md to all supported agents
./bin/deploy-instructions.sh --list         # show agents + their global instruction files
./bin/deploy-instructions.sh --agent claude # link only to named agent(s)
./bin/deploy-instructions.sh --doctor       # verify links point at the repo source
./bin/deploy-instructions.sh --dry-run      # show what would happen, change nothing
./bin/deploy-instructions.sh --force        # overwrite a real file (backs it up to .bak)
```

### Keeping deployed skills in sync

Because deploy uses **symlinks** (not copies), changes propagate automatically:

- **Edit a skill** → live immediately in every agent. No re-deploy; just edit and commit.
- **Add a skill** → run `./bin/deploy-skills.sh --skill <name>` once to create the symlink, then it's live forever.
- **Delete a skill** → `rm -rf skills/<name>`, then `./bin/deploy-skills.sh --prune` to remove the now-dangling symlinks.
- **Move the repo** → re-run `./bin/deploy-skills.sh` to repoint all symlinks (`--doctor` detects broken ones).

`--prune` only removes symlinks that point *into this repo* — it never touches real
files (nix-managed skills) or third-party symlinks.

### Supported agents

| Agent    | Global skills dir            |
|----------|------------------------------|
| claude   | `~/.claude/skills`           |
| opencode | `~/.config/opencode/skills`  |
| codex    | `~/.codex/skills`            |
| agents   | `~/.agents/skills`           |
| pi       | `~/.pi/agent/skills`         |
| cursor   | `~/.cursor/skills`           |
| gemini   | `~/.gemini/skills`           |
| hermes   | `~/.hermes/skills`           |
| windsurf | `~/.codeium/skills`          |
| zed      | `~/.config/zed/skills`       |
| aider    | `~/.aider/skills`            |
| cline    | `~/.cline/skills`            |

Agents whose top-level config dir isn't present are skipped automatically —
use `--agent <name>` to force-deploy to one that isn't detected.

### Safety

- **Never overwrites real files/dirs.** Existing entries that aren't symlinks
  (e.g. nix-managed skills like `grill`, `handoff`, `nix-config`) are skipped.
  Pass `--no-skip-system` to overwrite them.
- **Existing symlinks are refreshed** (repointed to this repo).
- **Nothing is deleted** that wasn't created by this script.

## Workflow

```bash
# 1. Create a skill (scaffolds valid frontmatter + optional resource dirs)
bash skills/skill-man/scripts/new-skill.sh my-skill --resources scripts,references
$EDITOR skills/my-skill/SKILL.md          # fill in the description (the trigger) + body

# 2. Validate it against the spec
python3 skills/skill-man/scripts/validate.py skills/my-skill

# 3. Deploy it
./bin/deploy-skills.sh --skill my-skill

# 4. Iterate — edits in the repo are live immediately (symlinked)

# 5. Commit
git add skills/my-skill && git commit -m "feat: my-skill"
```

Restart the target agent after the first deploy so it picks up the new skill.

## Repo context

This repo dogfoods its own `init-context` skill. [`AGENTS.md`](AGENTS.md) holds
the stable context (Intent, run/build/test, hot invariants, architecture elevator,
deeper docs). git history IS the work-history record.
