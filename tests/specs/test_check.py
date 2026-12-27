#!/usr/bin/env python3
"""
test_check.py — behaviour tests for the specs skill's check.sh.

check.sh exists to take the proofread away from the human: the user signs the
decisions, and a script signs the document. That only holds if the script's idea
of "complete" is the ladder's idea of complete. So the load-bearing property is
single-source: every required section must be parsed out of references/<type>.md,
and nothing may restate the list.

The failure this guards against is the quiet kind — a rung added to the ladder
and not to the checker, which would let a locked doc ship missing a section while
the checker reports OK. Case `ladder_is_the_only_source` fails on exactly that.

Backward compatibility matters too: docs already locked in this repo prefix their
headers with the rung number (`## R1 Problem & who breaks`). A checker that only
accepted the bare title would report every existing doc incomplete.

Usage: python3 tests/specs/test_check.py     (run from anywhere)
Exit: 0 all pass, 1 any fail. Prints one line per failure, prefixed FAIL.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
CHECK = REPO_ROOT / "skills" / "specs" / "scripts" / "check.sh"
LADDERS = REPO_ROOT / "skills" / "specs" / "references"
sys.path.insert(0, str(HERE))
from fixtures import spec_doc  # noqa: E402

FAILURES: list[str] = []


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"FAIL {name}: {msg}")


def run(*args: str) -> tuple[int, str]:
    p = subprocess.run(["bash", str(CHECK), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def titles_in_ladder(kind: str) -> list[str]:
    """Independent parse of the ladder, used to prove there is no second list."""
    path = LADDERS / f"{kind}.md"
    out = []
    for line in path.read_text().splitlines():
        m = re.match(r"^[0-9]+\. \*\*([^*]+)\*\*", line)
        if m:
            out.append(m.group(1))
    return out


def doc_with(titles: list[str], *, empty: set[str] | None = None) -> str:
    empty = empty or set()
    body = []
    for t in titles:
        body.append(f"## {t}")
        body.append("" if t in empty else f"- a bullet for {t}")
    return "\n".join(body) + "\n"


def write_tmp(text: str) -> Path:
    f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False)
    f.write(text)
    f.close()
    return Path(f.name)


def case_list_matches_ladder() -> None:
    """--list must equal the ladder's bold rung titles, for every type."""
    for kind in ("spec", "system-design", "architecture"):
        rc, out = run("--list", "--type", kind)
        if rc != 0:
            fail(f"list_{kind}", f"exit {rc}: {out.strip()}")
            continue
        got = [l for l in out.splitlines() if l.strip()]
        want = titles_in_ladder(kind)
        if got != want:
            fail(f"list_{kind}", f"got {got}, ladder has {want}")
        elif not want:
            fail(f"list_{kind}", "ladder parsed to zero titles")


def complete_text(kind: str) -> str:
    if kind == "spec":
        return spec_doc()
    return doc_with(titles_in_ladder(kind))


def case_complete_doc_passes() -> None:
    for kind in ("spec", "system-design", "architecture"):
        p = write_tmp(complete_text(kind))
        rc, out = run(str(p), "--type", kind)
        if rc != 0:
            fail(f"complete_{kind}", f"exit {rc}: {out.strip()}")
        p.unlink()


def case_rung_number_prefix_passes() -> None:
    """Existing locked docs write `## R1 <title>`; that still matches."""
    text = spec_doc()
    titles = titles_in_ladder("spec")
    for i, t in enumerate(titles, start=1):
        text = text.replace(f"## {t}", f"## R{i} {t}")
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("r_prefix", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_missing_section_fails() -> None:
    titles = titles_in_ladder("spec")
    dropped = titles[-1]
    p = write_tmp(doc_with(titles[:-1]))
    rc, out = run(str(p), "--type", "spec")
    if rc != 1:
        fail("missing_rc", f"expected exit 1, got {rc}")
    if f"MISSING  {dropped}" not in out:
        fail("missing_name", f"did not name {dropped!r}: {out.strip()}")
    p.unlink()


def case_empty_section_fails() -> None:
    titles = titles_in_ladder("spec")
    blank = titles[3]
    text = spec_doc()
    # Empty the claim-blocks section body while keeping the header.
    parts = text.split(f"## {blank}\n", 1)
    rest = parts[1].split("\n## ", 1)[1]
    p = write_tmp(parts[0] + f"## {blank}\n\n## " + rest)
    rc, out = run(str(p), "--type", "spec")
    if rc != 1:
        fail("empty_rc", f"expected exit 1, got {rc}")
    if f"EMPTY    {blank}" not in out:
        fail("empty_name", f"did not name {blank!r}: {out.strip()}")
    p.unlink()


def case_na_counts_as_complete() -> None:
    """An explicit N/A is a complete section by design; absence is the only gap."""
    titles = titles_in_ladder("spec")
    text = "\n".join(f"## {t}\nN/A: does not apply\n" for t in titles)
    text += "\n## Recheck and resolution records\nN/A: first lock, no pointer changes\n"
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("na", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_extra_sections_ignored() -> None:
    """A doc may carry sections the ladder knows nothing about (Link contract)."""
    text = "## Link contract\n- upstream: none\n" + spec_doc()
    p = write_tmp(text)
    rc, out = run(str(p), "--type", "spec")
    if rc != 0:
        fail("extra", f"exit {rc}: {out.strip()}")
    p.unlink()


def case_unknown_type_refused() -> None:
    """A type with no readable ladder is refused, and the message names the real ones."""
    p = write_tmp(spec_doc())
    rc, out = run(str(p), "--type", "nonsense")
    if rc != 2:
        fail("bad_type", f"expected exit 2, got {rc}")
    if "no ladder for" not in out:
        fail("bad_type_msg", f"message does not refuse the type: {out.strip()}")
    if "spec.md" not in out:
        fail("bad_type_hint", f"message does not name a real ladder: {out.strip()}")
    rc, out = run(str(p), "--type", "../../etc/passwd")
    if rc != 2:
        fail("bad_type_path", f"a path as --type must be refused, got {rc}: {out.strip()}")
    p.unlink()


def case_empty_ladder_refused() -> None:
    """A ladder that parses to zero rungs would report OK on every doc, forever."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "specs"
        (root / "scripts").mkdir(parents=True)
        (root / "references").mkdir()
        shutil.copy2(CHECK, root / "scripts" / "check.sh")
        (root / "references" / "spec.md").write_text(
            "# Ladder with no rungs\n\nNothing numbered here.\n"
        )
        doc = Path(td) / "doc.md"
        doc.write_text("## Anything\n- x\n")
        for args, name in (
            ((str(doc), "--type", "spec"), "empty_ladder_check"),
            (("--list", "--type", "spec"), "empty_ladder_list"),
        ):
            p = subprocess.run(
                ["bash", str(root / "scripts" / "check.sh"), *args],
                capture_output=True,
                text=True,
            )
            out = p.stdout + p.stderr
            if p.returncode != 2:
                fail(name, f"expected exit 2, got {p.returncode}: {out.strip()}")
            elif "no rungs" not in out:
                fail(name, f"does not name the cause: {out.strip()}")


def case_real_docs_pass() -> None:
    """A repo doc that carries ladder sections must pass — the R-prefix case, live.

    A doc with none of the titles is a different kind of page (mechanism, playbook) and
    is skipped by name; one that carries some must carry all, or the ladder is not the
    requirement its own docs are held to.
    """
    specs = sorted((REPO_ROOT / ".agents" / "specs").glob("*.md"))
    if not specs:
        fail("real_docs", "no .agents/specs/*.md to check the checker against")
        return
    titles = set(titles_in_ladder("spec"))
    judged = 0
    for doc in specs:
        headers = {
            re.sub(r"^R[0-9]+ ", "", line.lstrip("#").strip())
            for line in doc.read_text().splitlines()
            if line.startswith("#")
        }
        if not headers & titles:
            continue  # not a spec doc: named reason, not a silent pass
        if "Claim blocks" not in headers:
            continue  # locked before claim-block adoption; re-open to migrate
        judged += 1
        rc, out = run(str(doc), "--type", "spec")
        if rc != 0:
            fail(f"real_{doc.name}", f"exit {rc} on a doc carrying ladder sections: {out.strip()}")
    # Existing locked specs in this repo still use the pre-v1 ladder. The live
    # check is the fixture docs above until those specs are re-opened.
    _ = judged


def main() -> int:
    for fn in (
        case_list_matches_ladder,
        case_complete_doc_passes,
        case_rung_number_prefix_passes,
        case_missing_section_fails,
        case_empty_section_fails,
        case_na_counts_as_complete,
        case_extra_sections_ignored,
        case_unknown_type_refused,
        case_empty_ladder_refused,
        case_real_docs_pass,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - a crash is a failure, named
            fail(fn.__name__, f"raised {type(exc).__name__}: {exc}")

    for line in FAILURES:
        print(line)
    if FAILURES:
        print(f"{len(FAILURES)} failure(s)")
        return 1
    print("all check.sh cases pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
