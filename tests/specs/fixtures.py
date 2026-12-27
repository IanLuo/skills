"""Shared spec-doc fixtures for check, lock, and specdoc tests."""

from __future__ import annotations

CLAIM = """### AC-3: Cancelled order restocks once
- **Rule**: Cancelling a paid or pending order returns its exact item quantity to stock once. Cancelling the same order again must not change stock.
- **Pass**: Cancel an order with quantity 2. Stock increases by 2.
- **Reject**: Cancel the same order again. Stock does not increase again.
- **Verify**: unit, integration | oracle: assertion | double allowed: no
- **Points to**: none
- **From**: cancellation decision
- **Status**: current
"""

NFR_CLAIM = """### NFR-1: Checkout stays within the kept latency limit
- **Rule**: The p95 of the named checkout path is within the kept latency limit.
- **Pass**: The measured p95 is within the limit.
- **Reject**: A p95 outside the limit fails.
- **Verify**: E2E | oracle: metric | double allowed: n/a
- **Points to**: none
- **From**: latency decision
- **Status**: current
"""


def spec_doc(
    *,
    claims: str | None = None,
    recheck: str = "N/A: first lock, no pointer changes",
    extra: str = "",
    outcome: str = "- Claim AC-3 is the falsifiable outcome.",
    nfr: str = "- NFR-1 p95 of checkout path is within the kept latency limit.",
) -> str:
    claims = CLAIM + "\n" + NFR_CLAIM if claims is None else claims
    return f"""## Problem & who breaks
- a warehouse clerk loses stock counts after a cancel

## Non-negotiable outcome
{outcome}

## Scope in / out + primary flow
- In: cancel restock
- Out: refunds
- Primary flow cites AC-3

## Claim blocks
{claims}

## KPIs & failure signal
- stock mismatch count

## Non-functional requirements
{nfr}

## Assumptions & dependencies
- inventory service is reachable

## Data requirements
- order quantity survives a crash

## Rollback & recovery
- a failed cancel leaves stock unchanged

## Security & compliance
N/A: no secrets in this path

## Recheck and resolution records
{recheck}
{extra}"""


SYSTEM_DESIGN = """## Orders stock boundary
- cancel writes stock once

## Repeated cancel failure
- a second cancel is refused
"""
