# Architecture question ladder

Read this when grilling a `--type architecture` doc (usually `ARCHITECTURE.md`). The
architecture doc is the **load-bearing structure** — layers, ownership, repo tree, cross-cutting
concerns. It is *not* a duplicate of AGENTS.md's architecture-elevator (that is the index) and
*not* a duplicate of system-design (that is component-level how). This doc holds the elevator
plus the rationale for *why these choices*, which init-context deliberately leaves to a pointer.

Contract defaults: `upstream: spec, system-design`; `referrers: dev/design tasks`.

Tiers are defined once, in [spec.md](spec.md) § Tiers. This ladder is small: **one round.**

## Rungs

The bold title is the canonical section title — keep it verbatim as the doc's header.

1. **Load-bearing structure** — `ask` — Which 3–5 decisions, if changed, would make large parts
   of the repo wrong? Per decision: the choice, the constraint that forced it, and the one
   alternative rejected (and why). "Because it works" is not a reason.
2. **Layers & ownership** — `show` — A one-level view of the structural layers and which owns
   what. The boundary rule between them: who depends on whom, one direction.
3. **Repo tree** — `show` — One line per top-level dir: its single responsibility. Deeper
   nesting only where a subdir owns an invariant the rest of the repo assumes.
4. **Cross-cutting concerns** — `ask` — Where do the few global conventions live (logging, auth,
   error model, state) that belong to no single layer? Per concern: the one place it lives, and
   how a new component obeys it in one line, not a manual.
5. **Pointers** — `infer` — The ADRs (`docs/adr/*`), CONVENTIONS.md, and system-design doc that
   exist on disk. Find them; list only the ones whose *choice* matters.

## Contract rung (last, before lock)

- **upstream**: the locked spec + locked system-design (name both paths)
- **referrers**: dev tasks, design tasks

## What not to bake in

No runtime commands (AGENTS.md owns verified run/build/test). No component-level data schemas
(system-design owns them). No UI/visual guidance (design-task / design-system owns those). If a
rung starts re-stating something a sibling doc already holds, stop and point to it instead —
pointers-over-contents is the discipline.
