---
name: design-task
description: Start and run product/interface design tasks with elicitation, references, style direction, design guide/tokens, component inventory, concept acceptance, and fidelity evidence. Use for "new design task", "design this app/site", "make a UI", "visual direction", "style guide", "design system", "mockup", "prototype", or "redesign". Do NOT use for ordinary backend/dev-only tasks or pure code refactors.
metadata:
  audience: personal
  domain: design
---

# design-task

Visual, product, or interface design whose decisions must survive across sessions.

## Start

1. Read `AGENTS.md` before editing.
2. Load locked docs from the **base branch**, never from the working tree.
   List `.md` paths with `git grep -l '<!-- specs:locked:' <base> -- '*.md'`.
   Ignore a marker that appears only inside a fenced code block. Read each file with
   `git show <base>:<path>`. Never open that path from the working tree.
   If a needed upstream spec or architecture doc is absent, flag it and ask before
   committing a direction.

## Work

Ask only when a missing answer would change the result: audience, category, tone, brand,
references, typography, color, density, accessibility, device targets. Otherwise label
the assumption and continue.

Record decisions in the visual design artifact, usually `design-system.md`:

- design goals and accepted references
- palette, typography, spacing, radius, elevation
- component inventory and states
- screenshot baselines
- viewports those baselines were made at
- rendering environment: browser, fonts, and platform

Accepted concepts are frozen inputs. Point at spec claim ids for behavior; do not restate
product behavior. Put a blank line before any `---` divider.

## Done

- Verified only with a screenshot review, accepted concept, visual regression check, or
  explicit user approval.
- Stamp `<!-- design:locked:<git sha> <date> type=visual-design -->` as the first line.
  Store baselines, viewports, and the rendering environment in this locked visual design.
- House format: [../skill-man/references/doc-format.md](../skill-man/references/doc-format.md).

Good evidence: screenshot at named viewports in the recorded rendering environment.
Not evidence: "looks polished", an unreviewed screenshot, or a comparison in a different
rendering environment.
