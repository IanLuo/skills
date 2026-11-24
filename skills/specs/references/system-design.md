# System-design question ladder

Read this when grilling a `--type system-design` doc. A system-design doc is **not** the PRD
and **not** the architecture — it holds the *component-level how* (components, data, interfaces,
failure) that the architecture layer loads on.

Contract defaults: `upstream: spec`; `referrers: architecture, design-system`.

Tiers are defined once, in [spec.md](spec.md) § Tiers. Same budget: **≤ 6 `ask`, one round.**

## Rungs

The bold title is the canonical section title — keep it verbatim as the doc's header.

1. **Components & ownership** — `show` — Every component with a one-line job and an owner (a
   system area, a team-size-1, a boundary). A component with no owner is a leak. Ask: what does
   this component *refuse* to do?
2. **Data model** — `ask` — What is the persistent state, and who may write each part of it?
   Then per entity: who reads it, what a stale read returns, and whether the record with every
   optional field empty is accepted, defaulted, or rejected.
3. **Boundaries & interfaces** — `ask` — Which pairs of components share a schema that must be
   frozen here? That shared schema is the boundary keeping them independent.
4. **Failure modes** — `ask` — What does each component do when its dependency is down, slow, or
   returns garbage? Fail-closed vs fail-open is a decision, not a default. Which single failure
   would wreck the product?
5. **Scale assumptions** — `ask` — What orders of magnitude does this design assume: simultaneous
   users, write rate, data size? A design silent on scale breaks at 10×.

## Contract rung (last, before lock)

- **upstream**: the locked spec (name its path)
- **referrers**: architecture, design-system, dev tasks

## What not to bake in

This is the *system-level how*. Do not pull PRD scope re-statements (that is re-reading the
parent, not re-designing the system) and do not pull repo-layout rationale (that is
architecture). Keep this to components + data + edges + failure.
