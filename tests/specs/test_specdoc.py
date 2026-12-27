#!/usr/bin/env python3
"""Behaviour tests for specs/scripts/specdoc.py — claim blocks, hashing, coverage, pointers.

Usage: python3 tests/specs/test_specdoc.py
Exit: 0 all pass, 1 any fail.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SPECDOC = REPO / "skills" / "specs" / "scripts" / "specdoc.py"
sys.path.insert(0, str(HERE))
from fixtures import CLAIM, NFR_CLAIM, SYSTEM_DESIGN, spec_doc  # noqa: E402

FAILURES: list[str] = []


def fail(name: str, msg: str) -> None:
    FAILURES.append(f"FAIL {name}: {msg}")


def run(*args: str, cwd: str | None = None) -> tuple[int, str]:
    p = subprocess.run(
        [sys.executable, str(SPECDOC), *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )
    return p.returncode, p.stdout + p.stderr


def write(dirpath: Path, rel: str, text: str) -> Path:
    p = dirpath / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@e",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@e",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
    }
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, env=env, check=True
    ).stdout.strip()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def case_script_exists() -> None:
    if not SPECDOC.is_file():
        fail("exists", f"{SPECDOC} is missing")


def case_slug_github_slugger_2() -> None:
    cases = {
        "Hello World": "hello-world",
        "Orders stock boundary": "orders-stock-boundary",
        "AC-3: Cancelled order restocks once": "ac-3-cancelled-order-restocks-once",
        "Foo_Bar": "foo_bar",
        "你好 World": "你好-world",
        "checkout error": "checkout-error",
    }
    for raw, want in cases.items():
        rc, out = run("slug", raw)
        got = out.strip()
        if rc != 0 or got != want:
            fail("slug", f"{raw!r} -> {got!r} (want {want!r}, exit {rc})")


def case_slug_is_stateless() -> None:
    rc1, a = run("slug", "Same")
    rc2, b = run("slug", "Same")
    if rc1 or rc2 or a.strip() != "same" or b.strip() != "same":
        fail("slug_stateless", f"{a!r} {b!r}")


def case_hash_ignores_fenced_heading() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        doc = write(
            root,
            "design.md",
            "# Orders stock boundary\n"
            "- cancel writes stock once\n"
            "```\n"
            "# not a heading\n"
            "```\n"
            "- still in section\n"
            "# Next\n"
            "- other\n",
        )
        rc, out = run("hash", str(doc), "orders-stock-boundary")
        body = (
            "# Orders stock boundary\n"
            "- cancel writes stock once\n"
            "```\n"
            "# not a heading\n"
            "```\n"
            "- still in section\n"
        )
        if rc != 0 or out.strip() != sha256_text(body):
            fail("hash_fence", f"exit {rc}: {out.strip()} want {sha256_text(body)}")


def case_hash_setext_and_front_matter() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        text = (
            "<!-- specs:locked:abc1234 2026-01-01 type=system-design -->\n"
            "\n"
            "---\n"
            "title: x\n"
            "---\n"
            "Orders stock boundary\n"
            "=====================\n"
            "- cancel writes stock once\n"
            "\n"
            "Next\n"
            "====\n"
            "- other\n"
        )
        doc = write(root, "design.md", text)
        rc, out = run("hash", str(doc), "orders-stock-boundary")
        body = (
            "Orders stock boundary\n"
            "=====================\n"
            "- cancel writes stock once\n"
            "\n"
        )
        if rc != 0 or out.strip() != sha256_text(body):
            fail("hash_setext", f"exit {rc}: {out.strip()} want {sha256_text(body)}")


def case_unclosed_front_matter_fails_closed() -> None:
    with tempfile.TemporaryDirectory() as td:
        doc = write(Path(td), "design.md", "---\ntitle: x\n# Heading\n- a\n")
        rc, out = run("hash", str(doc), "heading")
        if rc == 0:
            fail("unclosed_fm", f"unclosed front matter hashed: {out.strip()}")
        if "not found" not in out.lower() and "front matter" not in out.lower():
            fail("unclosed_fm_msg", out.strip())


def case_duplicate_slug_not_found() -> None:
    with tempfile.TemporaryDirectory() as td:
        doc = write(
            Path(td),
            "design.md",
            "# Same\n- a\n## Same\n- b\n",
        )
        rc, out = run("hash", str(doc), "same")
        if rc == 0:
            fail("dup_slug", "duplicate slug hashed as found")


def case_hash_no_normalization() -> None:
    with tempfile.TemporaryDirectory() as td:
        a = write(Path(td), "a.md", "# Title\n- one\n")
        b = write(Path(td), "b.md", "# Title\n- one \n")
        _, ha = run("hash", str(a), "title")
        _, hb = run("hash", str(b), "title")
        if ha.strip() == hb.strip():
            fail("hash_norm", "trailing space was normalized away")


def case_subsection_is_inside_section() -> None:
    with tempfile.TemporaryDirectory() as td:
        doc = write(
            Path(td),
            "d.md",
            "# Parent\n- a\n## Child\n- b\n# Other\n- c\n",
        )
        rc, out = run("hash", str(doc), "parent")
        body = "# Parent\n- a\n## Child\n- b\n"
        if rc != 0 or out.strip() != sha256_text(body):
            fail("subsection", f"{out.strip()} want {sha256_text(body)}")


def case_check_valid_spec_passes() -> None:
    with tempfile.TemporaryDirectory() as td:
        doc = write(Path(td), "spec.md", spec_doc())
        rc, out = run("check", str(doc))
        if rc != 0:
            fail("check_valid", f"exit {rc}: {out.strip()}")


def case_check_open_claim_blocks() -> None:
    with tempfile.TemporaryDirectory() as td:
        claims = CLAIM.replace("**Status**: current", "**Status**: open") + "\n" + NFR_CLAIM
        doc = write(Path(td), "spec.md", spec_doc(claims=claims))
        rc, out = run("check", str(doc))
        if rc == 0 or "open" not in out.lower():
            fail("open_claim", f"exit {rc}: {out.strip()}")


def case_check_missing_from_blocks() -> None:
    with tempfile.TemporaryDirectory() as td:
        claims = CLAIM.replace("- **From**: cancellation decision\n", "") + "\n" + NFR_CLAIM
        doc = write(Path(td), "spec.md", spec_doc(claims=claims))
        rc, out = run("check", str(doc))
        if rc == 0:
            fail("missing_from", "claim with no From passed")


def case_check_vague_word_blocks() -> None:
    with tempfile.TemporaryDirectory() as td:
        claims = CLAIM.replace("returns its exact item quantity", "handles stock properly") + "\n" + NFR_CLAIM
        doc = write(Path(td), "spec.md", spec_doc(claims=claims))
        rc, out = run("check", str(doc))
        if rc == 0 or "properly" not in out.lower():
            fail("vague", f"exit {rc}: {out.strip()}")


def case_check_nfr_without_claim_blocks() -> None:
    with tempfile.TemporaryDirectory() as td:
        doc = write(Path(td), "spec.md", spec_doc(claims=CLAIM + "\n"))
        rc, out = run("check", str(doc))
        if rc == 0:
            fail("nfr_coverage", "kept NFR with no claim passed")


def case_check_pointer_hash_must_match() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        write(root, "system-design.md", "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN)
        claims = CLAIM.replace(
            "- **Points to**: none",
            "- **Points to**: system-design#orders-stock-boundary @ sha256:" + ("0" * 64),
        ) + "\n" + NFR_CLAIM
        doc = write(root, "spec.md", spec_doc(claims=claims))
        rc, out = run("check", str(doc), "--root", str(root))
        if rc == 0:
            fail("bad_hash", "mismatched pointer hash passed")


def case_check_pointer_hash_ok() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        design = write(
            root,
            "system-design.md",
            "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN,
        )
        rc, hashed = run("hash", str(design), "orders-stock-boundary")
        if rc != 0:
            fail("hash_for_pointer", hashed)
            return
        claims = CLAIM.replace(
            "- **Points to**: none",
            f"- **Points to**: system-design#orders-stock-boundary @ sha256:{hashed.strip()}",
        ) + "\n" + NFR_CLAIM
        doc = write(root, "spec.md", spec_doc(claims=claims))
        rc, out = run("check", str(doc), "--root", str(root))
        if rc != 0:
            fail("good_hash", f"exit {rc}: {out.strip()}")


def _locked_spec(claims: str, recheck: str = "N/A: first lock, no pointer changes") -> str:
    return (
        "<!-- specs:locked:abc1234 2026-01-01 type=spec -->\n\n"
        "## Link contract\n"
        "- **upstream** (this doc relies on): none\n"
        "- **referrers** (must cite this when they change): none\n\n"
        + spec_doc(claims=claims, recheck=recheck)
    )


def case_pointers_stale_hash_is_not_run() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        design = "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN
        write(repo, "system-design.md", design)
        rc, hashed = run("hash", str(repo / "system-design.md"), "orders-stock-boundary")
        claims = CLAIM.replace(
            "- **Points to**: none",
            f"- **Points to**: system-design#orders-stock-boundary @ sha256:{hashed.strip()}",
        ) + "\n" + NFR_CLAIM
        write(repo, "spec.md", _locked_spec(claims))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "lock")
        write(repo, "system-design.md", design.replace("once", "twice"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "change pointed section")
        # Working tree tries to hide the change; verification must use the base branch.
        write(repo, "system-design.md", design)
        rc, out = run("pointers", "--base", "main", "--root", str(repo))
        if rc == 0:
            fail("stale_rc", "stale pointer reported clean")
        if "not_run" not in out or "pointed section changed" not in out:
            fail("stale_msg", out.strip())
        if "not_impacted" in out or "unverifiable" in out:
            fail("stale_vocab", out.strip())


def case_pointers_ignore_working_tree_spec() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        write(repo, "spec.md", _locked_spec(CLAIM + "\n" + NFR_CLAIM))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "lock")
        write(repo, "spec.md", _locked_spec(CLAIM.replace("AC-3", "AC-9") + "\n" + NFR_CLAIM))
        rc, out = run("claims", "--base", "main", "--root", str(repo))
        if rc != 0:
            fail("claims_base", out.strip())
            return
        if "AC-3" not in out or "AC-9" in out:
            fail("claims_wt", f"loaded working tree claims: {out.strip()}")


def case_removed_pointer_needs_record() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        design = "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN
        write(repo, "system-design.md", design)
        _, hashed = run("hash", str(repo / "system-design.md"), "orders-stock-boundary")
        pointed = CLAIM.replace(
            "- **Points to**: none",
            f"- **Points to**: system-design#orders-stock-boundary @ sha256:{hashed.strip()}",
        ) + "\n" + NFR_CLAIM
        write(repo, "spec.md", _locked_spec(pointed))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "lock with pointer")
        write(repo, "spec.md", _locked_spec(CLAIM + "\n" + NFR_CLAIM))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "drop pointer without record")
        rc, out = run("pointers", "--base", "main", "--root", str(repo))
        if rc == 0 or "not_run" not in out:
            fail("removed_no_record", f"exit {rc}: {out.strip()}")


def case_removed_pointer_with_record_clears() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        design = "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN
        write(repo, "system-design.md", design)
        _, hashed = run("hash", str(repo / "system-design.md"), "orders-stock-boundary")
        ptr = f"system-design#orders-stock-boundary @ sha256:{hashed.strip()}"
        pointed = CLAIM.replace("- **Points to**: none", f"- **Points to**: {ptr}") + "\n" + NFR_CLAIM
        write(repo, "spec.md", _locked_spec(pointed))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "lock with pointer")
        record = (
            "- **claim_id**: AC-3\n"
            f"- **pointer_before**: {ptr}\n"
            "- **pointer_after**: none\n"
            "- **new_sha256**: n/a\n"
            "- **meaning_unchanged**: yes\n"
            "- **owner_approval**: owner 2026-01-02\n"
        )
        write(repo, "spec.md", _locked_spec(CLAIM + "\n" + NFR_CLAIM, recheck=record))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "drop pointer with record")
        rc, out = run("pointers", "--base", "main", "--root", str(repo))
        if rc != 0:
            fail("removed_with_record", f"exit {rc}: {out.strip()}")


def case_not_found_record_does_not_clear() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        design = "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN
        write(repo, "system-design.md", design)
        _, hashed = run("hash", str(repo / "system-design.md"), "orders-stock-boundary")
        ptr = f"system-design#orders-stock-boundary @ sha256:{hashed.strip()}"
        pointed = CLAIM.replace("- **Points to**: none", f"- **Points to**: {ptr}") + "\n" + NFR_CLAIM
        write(repo, "spec.md", _locked_spec(pointed))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "lock")
        record = (
            "- **claim_id**: AC-3\n"
            f"- **pointer_before**: {ptr}\n"
            "- **pointer_after**: not_found\n"
            "- **new_sha256**: not_found\n"
            "- **meaning_unchanged**: yes\n"
            "- **owner_approval**: owner 2026-01-02\n"
        )
        write(repo, "spec.md", _locked_spec(pointed, recheck=record))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "unresolved recheck")
        # Change the pointed section so the claim is stale unless a clearing record exists.
        write(repo, "system-design.md", design.replace("once", "twice"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "section change")
        rc, out = run("pointers", "--base", "main", "--root", str(repo))
        if rc == 0 or "not_run" not in out:
            fail("not_found_record", f"exit {rc}: {out.strip()}")


def case_zero_active_specs_fails_closed() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        write(repo, "README.md", "no spec\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "empty")
        rc, out = run("pointers", "--base", "main", "--root", str(repo))
        if rc == 0 or "not_run" not in out:
            fail("zero_specs", f"exit {rc}: {out.strip()}")


def case_two_active_specs_both_graded() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        write(repo, "a.md", _locked_spec(CLAIM + "\n" + NFR_CLAIM))
        other = NFR_CLAIM.replace("NFR-1", "NFR-2")
        write(repo, "b.md", _locked_spec(CLAIM.replace("AC-3", "AC-8") + "\n" + other))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "two specs")
        rc, out = run("claims", "--base", "main", "--root", str(repo))
        if rc != 0:
            fail("two_specs_rc", out.strip())
            return
        if "AC-3" not in out or "AC-8" not in out:
            fail("two_specs", f"did not load both active specs: {out.strip()}")


def case_later_unchanged_lock_does_not_clear_unrecorded_change() -> None:
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        git(repo, "init", "-q", "-b", "main")
        design = "<!-- specs:locked:abc 2026-01-01 type=system-design -->\n\n" + SYSTEM_DESIGN
        write(repo, "system-design.md", design)
        _, hashed = run("hash", str(repo / "system-design.md"), "orders-stock-boundary")
        pointed = CLAIM.replace(
            "- **Points to**: none",
            f"- **Points to**: system-design#orders-stock-boundary @ sha256:{hashed.strip()}",
        ) + "\n" + NFR_CLAIM
        write(repo, "spec.md", _locked_spec(pointed))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "baseline")
        write(repo, "spec.md", _locked_spec(CLAIM + "\n" + NFR_CLAIM))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "unrecorded removal")
        # Later lock leaves Points to: none unchanged and still has no record.
        write(
            repo,
            "spec.md",
            _locked_spec(CLAIM + "\n" + NFR_CLAIM).replace("abc1234", "def5678"),
        )
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "later lock unchanged pointer")
        rc, out = run("pointers", "--base", "main", "--root", str(repo))
        if rc == 0 or "not_run" not in out:
            fail("chain", f"later unchanged lock cleared an unrecorded removal: {out.strip()}")


def main() -> int:
    if not SPECDOC.is_file():
        print(f"FAIL exists: {SPECDOC} is missing")
        return 1
    for fn in (
        case_script_exists,
        case_slug_github_slugger_2,
        case_slug_is_stateless,
        case_hash_ignores_fenced_heading,
        case_hash_setext_and_front_matter,
        case_unclosed_front_matter_fails_closed,
        case_duplicate_slug_not_found,
        case_hash_no_normalization,
        case_subsection_is_inside_section,
        case_check_valid_spec_passes,
        case_check_open_claim_blocks,
        case_check_missing_from_blocks,
        case_check_vague_word_blocks,
        case_check_nfr_without_claim_blocks,
        case_check_pointer_hash_must_match,
        case_check_pointer_hash_ok,
        case_pointers_stale_hash_is_not_run,
        case_pointers_ignore_working_tree_spec,
        case_removed_pointer_needs_record,
        case_removed_pointer_with_record_clears,
        case_not_found_record_does_not_clear,
        case_zero_active_specs_fails_closed,
        case_two_active_specs_both_graded,
        case_later_unchanged_lock_does_not_clear_unrecorded_change,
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
    print("all specdoc cases pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
