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
2. **Data model** — `ask` — The persistent state and its shape. Per entity: who writes it, who
   reads it, what happens on a stale read. Edge input: the record with every optional field
   empty — accepted, defaulted, or rejected?
3. **Boundaries & interfaces** — `ask` — The contract between every pair of components. If two
   components share a schema, freeze it here; that is the boundary that keeps them independent.
4. **Failure modes** — `ask` — Per component: behaviour when its dependency is down, slow, or
   returns garbage. Fail-closed vs fail-open is a decision, not a default. Name the one failure
   that would wreck the product.
5. **Scale assumptions** — `ask` — The orders of magnitude the design assumes: simultaneous
   users, write rate, data size. A design silent on scale is a design that breaks at 10×.

## Contract rung (last, before lock)

- **upstream**: the locked spec (name its path)
- **referrers**: architecture, design-system, dev tasks

## What not to bake in

This is the *system-level how*. Do not pull PRD scope re-statements (that is re-reading the
parent, not re-designing the system) and do not pull repo-layout rationale (that is
architecture). Keep this to components + data + edges + failure.
