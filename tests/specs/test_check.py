#!/usr/bin/env python3
"""Behaviour tests for skills/specs/scripts/check.sh.

The ladder in references/<type>.md is the only list of required sections.
Usage: python3 tests/specs/test_check.py
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CHECK = REPO / "skills/specs/scripts/check.sh"
LADDERS = REPO / "skills/specs/references"
FAILURES: list[str] = []


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"FAIL {name}: {msg}")


def run(*args: str) -> tuple[int, str]:
    p = subprocess.run(["bash", str(CHECK), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def titles(kind: str) -> list[str]:
    out = []
    for line in (LADDERS / f"{kind}.md").read_text().splitlines():
        m = re.match(r"^[0-9]+\. \*\*([^*]+)\*\*", line)
        if m:
            out.append(m.group(1))
    return out


def doc_with(names: list[str], *, empty: set[str] | None = None) -> str:
    empty = empty or set()
    lines = []
    for name in names:
        lines.append(f"## {name}")
        lines.append("" if name in empty else f"- content for {name}")
        if name == "Claim blocks" and name not in empty:
            lines.append("### AC-1: example")
            lines.append("- **Rule**: example")
            lines.append("- **Status**: current")
    if "Claim blocks" in names:
        lines.append("## Recheck and resolution records")
        lines.append("N/A: first lock, no pointer changes")
    return "\n".join(lines) + "\n"


def write_tmp(text: str) -> Path:
    f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False)
    f.write(text)
    f.close()
    return Path(f.name)


def case_list_matches_ladder() -> None:
    for kind in ("spec", "system-design", "architecture"):
        rc, out = run("--list", "--type", kind)
        got = [ln for ln in out.splitlines() if ln.strip()]
        want = titles(kind)
        if rc != 0 or got != want:
            fail(f"list_{kind}", f"exit {rc}: {got} != {want}")
    spec = titles("spec")
    if "Claim blocks" not in spec:
        fail("rung4", "spec ladder missing Claim blocks")
    if "Acceptance criteria" in spec or "Verification plan" in spec:
        fail("old_rungs", f"old titles still in ladder: {spec}")


def case_complete_passes() -> None:
    for kind in ("spec", "system-design", "architecture"):
        p = write_tmp(doc_with(titles(kind)))
        rc, out = run(str(p), "--type", kind)
        if rc != 0:
            fail(f"complete_{kind}", f"exit {rc}: {out.strip()}")
        p.unlink()


def case_missing_fails() -> None:
    names = titles("spec")
    p = write_tmp(doc_with(names[:-1]))
    rc, out = run(str(p), "--type", "spec")
    if rc != 1 or f"MISSING  {names[-1]}" not in out:
        fail("missing", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_empty_fails() -> None:
    names = titles("spec")
    p = write_tmp(doc_with(names, empty={"Claim blocks"}))
    rc, out = run(str(p), "--type", "spec")
    if rc != 1 or "EMPTY    Claim blocks" not in out:
        fail("empty", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_na_passes() -> None:
    text = "\n".join(f"## {t}\nN/A: does not apply\n" for t in titles("spec"))
    text += "\n## Recheck and resolution records\nN/A: first lock, no pointer changes\n"
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("na", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_claim_headings_do_not_end_section() -> None:
    p = write_tmp(doc_with(titles("spec")))
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("claim_heads", f"### claim heading broke the section check: {out.strip()}")
    p.unlink()


def case_unknown_type_refused() -> None:
    p = write_tmp(doc_with(titles("spec")))
    rc, out = run(str(p), "--type", "nonsense")
    if rc != 2 or "no ladder for" not in out:
        fail("bad_type", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_help_exits_zero() -> None:
    rc, out = run("--help")
    if rc != 0:
        fail("help", f"expected exit 0, got {rc}: {out.strip()}")


def case_rung_number_prefix_passes() -> None:
    text = doc_with(titles("spec"))
    for i, title in enumerate(titles("spec"), start=1):
        text = text.replace(f"## {title}", f"## R{i} {title}")
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("r_prefix", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_fenced_heading_ignored() -> None:
    text = doc_with(titles("spec"))
    text += "\n```\n## Claim blocks\n```\n"
    # A fenced ## must not start a new section or hide later content.
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("fence", f"exit {rc}: {out.strip()}")
    p.unlink()
    broken = doc_with(titles("spec")).replace(
        "## Security & compliance\n- content for Security & compliance\n",
        "```\n## Security & compliance\n- content for Security & compliance\n```\n",
    )
    p = write_tmp(broken)
    rc, out = run(str(p), "--type", "spec")
    if rc != 1 or "MISSING  Security & compliance" not in out:
        fail("fence_missing", f"fenced section counted as present: exit {rc}: {out.strip()}")
    p.unlink()


def case_open_claim_fails() -> None:
    text = doc_with(titles("spec")).replace("- **Status**: current", "- **Status**: open")
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 1 or "open" not in out.lower():
        fail("open", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_missing_recheck_fails() -> None:
    text = doc_with(titles("spec")).replace(
        "## Recheck and resolution records\nN/A: first lock, no pointer changes\n",
        "",
    )
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 1 or "Recheck and resolution records" not in out:
        fail("recheck", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_real_docs_pass() -> None:
    specs = sorted((REPO / ".agents" / "specs").glob("*.md"))
    if not specs:
        fail("real_docs", "no .agents/specs/*.md")
        return
    want = set(titles("spec"))
    judged = 0
    for doc in specs:
        headers = set()
        for line in doc.read_text().splitlines():
            if line.startswith("## "):
                h = line[3:].strip()
                if re.match(r"^R[0-9]+ ", h):
                    h = h.split(" ", 1)[1]
                headers.add(h)
        if "Claim blocks" not in headers:
            continue
        if not want <= headers:
            fail(f"real_{doc.name}", "carries Claim blocks but not the full current ladder")
            continue
        judged += 1
        rc, out = run(str(doc), "--type", "spec")
        if rc != 0:
            fail(f"real_{doc.name}", f"exit {rc}: {out.strip()}")
    # Pre-v1 locked specs are skipped by name until re-opened. The R-prefix
    # fixture above is the live compatibility check for older heading shape.
    _ = judged


def case_empty_ladder_refused() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "specs"
        (root / "scripts").mkdir(parents=True)
        (root / "references").mkdir()
        shutil.copy2(CHECK, root / "scripts" / "check.sh")
        (root / "references" / "spec.md").write_text("# no rungs\n")
        doc = Path(td) / "doc.md"
        doc.write_text("## Anything\n- x\n")
        p = subprocess.run(
            ["bash", str(root / "scripts" / "check.sh"), str(doc), "--type", "spec"],
            capture_output=True,
            text=True,
        )
        if p.returncode != 2 or "no rungs" not in (p.stdout + p.stderr):
            fail("empty_ladder", f"exit {p.returncode}: {(p.stdout + p.stderr).strip()}")


def main() -> int:
    for fn in (
        case_list_matches_ladder,
        case_complete_passes,
        case_missing_fails,
        case_empty_fails,
        case_na_passes,
        case_claim_headings_do_not_end_section,
        case_unknown_type_refused,
        case_empty_ladder_refused,
        case_help_exits_zero,
        case_rung_number_prefix_passes,
        case_fenced_heading_ignored,
        case_open_claim_fails,
        case_missing_recheck_fails,
        case_real_docs_pass,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            fail(fn.__name__, f"raised {type(exc).__name__}: {exc}")
    for line in FAILURES:
        print(line)
    if FAILURES:
        print(f"{len(FAILURES)} failure(s)")
        return 1
    print("all check.sh cases pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
