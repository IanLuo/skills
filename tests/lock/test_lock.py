#!/usr/bin/env python3
"""
test_lock.py — behaviour tests for the specs skill's lock.sh.

lock.sh writes two things into a doc: the marker that names the commit the doc
was locked against, and the Link contract that names what it relies on and what
must cite it. For a doc whose file is untracked, the contract is the *only*
record of that dependency graph — there is no git history to recover it from.

Three rotations destroyed the contract of five specs by running `--force` with
no contract flags: an absent flag was rendered as the literal value "none", and
the write was unconditional, so a real referrer list became indistinguishable
from a doc that genuinely has none. Each case below is the property that was
missing.

Every refusal case asserts the same three things: the script exits non-zero,
its message names what was wrong, and the target is byte-identical afterwards
with nothing left beside it. Case 5 asserts a correct invocation still writes
the contract it was given, so a refusal cannot pass by refusing always.

"Leaves nothing beside it" is a claim about what this run wrote, not a licence
to clear the directory: cases 14-16 are that claim from both sides — a
<doc>.body that was already there survives a refusal that staged nothing, and
the stage this run did write does not survive a write that failed. Case 17 is
the other half of `--force`: replacing a marker replaces it.

Usage: python3 tests/lock/test_lock.py     (run from anywhere)
Exit: 0 all pass, 1 any fail. Prints one line per failure, prefixed FAIL.
"""

import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / "skills/specs/scripts/lock.sh"
sys.path.insert(0, str(HERE.parents[0] / "specs"))
from fixtures import spec_doc  # noqa: E402

PASS, FAILS = 0, []
DOC = "specs/thing.md"

# The shape lock.sh writes: marker, blank, contract, blank, body.
LOCKED = (
    "<!-- specs:locked:abc1234 2026-01-01 type=spec -->\n\n"
    "## Link contract\n"
    "- **upstream** (this doc relies on): none\n"
    "- **referrers** (must cite this when they change): specs/other.md\n\n"
    + spec_doc()
)

# The contract line a locked doc records. A doc carrying someone else's marker
# has none, so those cases assert the marker survived instead.
CONTRACT_REFERRERS = "- **referrers** (must cite this when they change): specs/other.md"

# A marker lock.sh did not write, in the position both regimes write one in.
DESIGN_LOCKED = "<!-- design:locked:640b994 2026-09-28 -->\n\n# Design\n"
NO_TYPE_LOCKED = "<!-- specs:locked:640b994 2026-09-28 -->\n\n# AG\n"


def check(name, cond, detail=""):
    global PASS
    if cond:
        PASS += 1
        print(f"  ok   {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name}: {detail}")


def git(repo, *args):
    e = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
    }
    return subprocess.run(["git", *args], cwd=repo, capture_output=True,
                          text=True, env=e, check=True).stdout.strip()


def write(repo, rel, text):
    p = pathlib.Path(repo) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def listing(path):
    return sorted(os.listdir(pathlib.Path(path).parent))


def run(repo, *args, bash_bin="bash"):
    """Run lock.sh with the throwaway repo as cwd, as the specs skill does."""
    e = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    args = list(args)
    if "--type" in args:
        i = args.index("--type")
        if i + 1 < len(args) and args[i + 1] == "spec" and "--challenge-passed" not in args:
            args.append("--challenge-passed")
    p = subprocess.run([bash_bin, str(SCRIPT), *args], cwd=repo,
                       capture_output=True, text=True, env=e)
    return p.returncode, p.stdout + p.stderr, p.stderr


def new_repo():
    """A repo with one commit, a locked doc, and the doc its contract cites."""
    repo = tempfile.mkdtemp(prefix="lock-")
    git(repo, "init", "-q", "-b", "main")
    write(repo, "src/a.go", "package main\n")
    write(repo, "specs/other.md", "# Other\n")
    write(repo, DOC, LOCKED)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add src and specs")
    return repo, pathlib.Path(repo) / DOC


def refusal(name, repo, doc, args, expect_in, contains=CONTRACT_REFERRERS):
    """One refusal case: non-zero, says what is wrong on stderr, changes nothing."""
    before_sha, before_files = digest(doc), listing(doc)
    code, out, err = run(repo, DOC, "--type", "spec", *args)
    check(f"{name} refuses", code != 0, f"exit 0, output: {out}")
    check(f"{name} names what is wrong", expect_in in err, f"expected {expect_in!r} in {err!r}")
    check(f"{name} leaves the doc byte-identical",
          digest(doc) == before_sha, "the doc was rewritten")
    check(f"{name} leaves nothing beside the doc",
          listing(doc) == before_files, f"{listing(doc)} != {before_files}")
    if contains:
        check(f"{name} keeps the recorded contract", contains in doc.read_text(),
              doc.read_text())


def main():
    check("the script is readable", SCRIPT.is_file(), f"{SCRIPT} is missing")

    # 1 — the destructive call: --force with no contract flags. This is the
    #     exact command that erased five specs' contracts, three times.
    repo, doc = new_repo()
    refusal("a bare --force (missing --upstream)", repo, doc, ["--force", "--referrers", "none"],
            "--upstream")
    shutil.rmtree(repo)

    # 2 — the other half of the same call.
    repo, doc = new_repo()
    refusal("--force with a missing --referrers", repo, doc, ["--force", "--upstream", "none"],
            "--referrers")
    shutil.rmtree(repo)

    # 3 — a supplied value that is not a doc: the sha shape that was written.
    repo, doc = new_repo()
    refusal("a --upstream that is a sha", repo, doc,
            ["--force", "--upstream", "6120814", "--referrers", "none"], "6120814")
    shutil.rmtree(repo)

    # 4 — a supplied value that names no file.
    repo, doc = new_repo()
    refusal("a --referrers that names nothing here", repo, doc,
            ["--force", "--upstream", "none", "--referrers", "no-such-doc.md"], "no-such-doc.md")
    shutil.rmtree(repo)

    # 5 — a correct rotation still writes the contract it was given: a refusal
    #     that always refuses proves nothing.
    repo, doc = new_repo()
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                        "--upstream", "none", "--referrers", "specs/other.md")
    head = git(repo, "rev-parse", "--short", "HEAD")
    text = doc.read_text()
    check("a correct rotation is written", code == 0, f"exit {code}: {out}")
    check("its marker names HEAD", text.startswith(f"<!-- specs:locked:{head} "), text[:80])
    check("it keeps the upstream it was given",
          "- **upstream** (this doc relies on): none" in text, text)
    check("it keeps the referrers it was given",
          "- **referrers** (must cite this when they change): specs/other.md" in text, text)
    check("the body survives the rotation", "### AC-3:" in text and "## Claim blocks" in text, text)
    shutil.rmtree(repo)

    # 6 — `none` is still how a doc says it has no upstream: an explicit none
    #     must not be refused along with the absent flag.
    repo, doc = new_repo()
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                        "--upstream", "none", "--referrers", "none")
    check("an explicit none is accepted", code == 0, f"exit {code}: {out}")
    check("and is written as the whole list",
          "- **upstream** (this doc relies on): none" in doc.read_text(), doc.read_text())
    shutil.rmtree(repo)

    # 7 — a linked doc that exists is accepted, so the check is not a blanket
    #     refusal of every value.
    repo, doc = new_repo()
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                        "--upstream", "specs/other.md", "--referrers", "none")
    check("a doc-relative upstream is accepted", code == 0, f"exit {code}: {out}")
    check("and lands in the contract",
          "- **upstream** (this doc relies on): specs/other.md" in doc.read_text(),
          doc.read_text())
    shutil.rmtree(repo)

    # 8 — "none" beside a real entry says two things at once, and it would be
    #     written as a contract line that looks like a real one.
    repo, doc = new_repo()
    refusal("a --upstream that mixes none with a doc", repo, doc,
            ["--force", "--upstream", "none,specs/other.md", "--referrers", "none"], "none")
    shutil.rmtree(repo)

    # 9 — the shape the specs skill writes: a basename resolved against the
    #     doc's own directory, with the caller in a different one.
    repo, _ = new_repo()
    write(repo, ".agents/specs/other.md", "# Other\n")
    doc2 = write(repo, ".agents/specs/thing.md", LOCKED.replace("specs/thing.md", ".agents/specs/thing.md"))
    code, out, _ = run(repo, ".agents/specs/thing.md", "--type", "spec", "--force",
                       "--upstream", "other.md", "--referrers", "none")
    check("a doc-relative basename is accepted", code == 0, f"exit {code}: {out}")
    check("and lands in the contract",
          "- **upstream** (this doc relies on): other.md" in doc2.read_text(), doc2.read_text())
    shutil.rmtree(repo)

    # 10 — a lock this script did not write. Another regime's marker is not an
    #      unlocked doc: the write is unconditional, so a marker the script does
    #      not recognise is one it would destroy. Reproduced before the fix —
    #      the design freeze was gone and the exit was 0.
    repo, doc3 = new_repo()
    doc3.write_text(DESIGN_LOCKED)
    refusal("another regime's marker", repo, doc3,
            ["--upstream", "none", "--referrers", "none"], "design:locked", contains=None)
    shutil.rmtree(repo)

    # 11 — the shape README.md documents, which carries no type= and so is not a
    #      marker this script can parse. Unparseable is a refusal too: the
    #      filename is the same, the marker is not.
    repo, doc4 = new_repo()
    doc4.write_text(NO_TYPE_LOCKED)
    refusal("a marker with no type=", repo, doc4,
            ["--upstream", "none", "--referrers", "none"], "specs:locked:640b994", contains=None)
    shutil.rmtree(repo)

    # 12 — and --force is the documented way past it, so the refusal is not a
    #      blanket refusal of a doc that carries someone else's marker.
    repo, doc5 = new_repo()
    doc5.write_text(DESIGN_LOCKED + "\n" + spec_doc())
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    head = git(repo, "rev-parse", "--short", "HEAD")
    check("--force replaces a marker it did not write", code == 0, f"exit {code}: {out}")
    check("and writes its own",
          doc5.read_text().startswith(f"<!-- specs:locked:{head} "), doc5.read_text()[:80])
    shutil.rmtree(repo)

    # 13 — a directory is not a doc. It used to reach the write and leave a
    #      staged <dir>.body beside it, which is not a refusal.
    repo, _ = new_repo()
    adir = pathlib.Path(repo) / "specs/adir"
    adir.mkdir()
    before_files = sorted(os.listdir(adir.parent))
    code, out, err = run(repo, "specs/adir", "--type", "spec",
                         "--upstream", "none", "--referrers", "none")
    check("a directory is refused", code != 0, f"exit 0: {out}")
    check("and named as not a file", "specs/adir" in err, err)
    check("and leaves nothing beside it",
          sorted(os.listdir(adir.parent)) == before_files, sorted(os.listdir(adir.parent)))
    check("and is still a directory", adir.is_dir())
    shutil.rmtree(repo)

    # 14 — the cleanup removes only what this run staged. A <doc>.body that was
    #      already there belongs to someone else, and a bad --type is the exit
    #      path where the script wrote nothing at all: it used to delete the
    #      stranger's file on the way out.
    repo, doc = new_repo()
    stranger = pathlib.Path(repo) / f"{DOC}.body"
    stranger.write_text("PRECIOUS USER DATA\n")
    code, out, err = run(repo, DOC, "--type", "bogus",
                         "--upstream", "none", "--referrers", "none")
    check("a bad --type is refused", code != 0, f"exit 0: {out}")
    check("and names the type it got", "bogus" in err, err)
    check("and a body it did not write survives", stranger.exists(),
          "the run removed a file it did not create")
    after = stranger.read_text() if stranger.exists() else None
    check("and that body's contents are unchanged", after == "PRECIOUS USER DATA\n",
          f"the file now holds {after!r}")
    shutil.rmtree(repo)

    # 15 — and the other half: the path the cleanup exists for. A read-only doc
    #      stages its body and then fails at the redirect, so the stage is on
    #      disk with nothing left to remove it but the trap.
    repo, doc = new_repo()
    doc.chmod(0o444)
    before_files, before_sha = listing(doc), digest(doc)
    code, out, err = run(repo, DOC, "--type", "spec", "--force",
                         "--upstream", "none", "--referrers", "none")
    check("a read-only doc fails the write", code != 0, f"exit 0: {out}")
    check("and leaves nothing beside it", listing(doc) == before_files, listing(doc))
    check("and the doc is unwritten", digest(doc) == before_sha, "the doc was rewritten")
    shutil.rmtree(repo)

    # 15b — the same read-only doc under /bin/bash (this machine's bash 3.2,
    #      where set -e does not abort a failed compound redirect). The write
    #      must be checked explicitly: exit non-zero, never print "locked",
    #      and leave the doc byte-identical.
    repo, doc = new_repo()
    doc.chmod(0o444)
    before_files, before_sha = listing(doc), digest(doc)
    code, out, err = run(repo, DOC, "--type", "spec", "--force",
                         "--upstream", "none", "--referrers", "none",
                         bash_bin="/bin/bash")
    check("a read-only doc under /bin/bash fails the write", code != 0, f"exit 0: {out}")
    check("and never prints locked", "locked @" not in out, out)
    check("and leaves nothing beside it", listing(doc) == before_files, listing(doc))
    check("and the doc is unwritten", digest(doc) == before_sha, "the doc was rewritten")
    shutil.rmtree(repo)

    # 16 — a missing parent directory: the stage cannot even be created, so
    #      nothing may be left behind either.
    repo, _ = new_repo()
    before_root = sorted(os.listdir(repo))
    code, out, err = run(repo, "nodir/x.md", "--type", "spec",
                         "--upstream", "none", "--referrers", "none")
    check("a missing parent directory is refused", code != 0, f"exit 0: {out}")
    check("and leaves nothing behind",
          sorted(os.listdir(repo)) == before_root, sorted(os.listdir(repo)))
    shutil.rmtree(repo)

    # 17 — replacing a marker replaces it. --force is the documented way past
    #      the refusal above, so a doc it was told to replace must not end up
    #      carrying both locks.
    repo, doc6 = new_repo()
    doc6.write_text(DESIGN_LOCKED + "\n" + spec_doc())
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc6.read_text()
    check("--force over a foreign marker succeeds", code == 0, f"exit {code}: {out}")
    check("and the doc carries one marker", text.count(":locked:") == 1, text)
    check("and no trace of the lock it replaced", "design:locked" not in text, text)
    check("and the body survives", "## Claim blocks" in text, text)
    shutil.rmtree(repo)

    # 18 — a foreign marker below line 1: detection finds it anywhere, so
    #      --force must strip that detected marker, not only a marker on line 1.
    repo, doc7 = new_repo()
    doc7.write_text("# Title\n\n<!-- design:locked:640b994 2026-09-28 -->\n\n" + spec_doc())
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc7.read_text()
    check("--force over a marker below line 1 succeeds", code == 0, f"exit {code}: {out}")
    check("and the doc carries one marker", text.count(":locked:") == 1, text)
    check("and no trace of the lock it replaced", "design:locked" not in text, text)
    check("and the title and body survive",
          "# Title" in text and "## Claim blocks" in text, text)
    shutil.rmtree(repo)

    # 19 — a fenced example that merely quotes the shape is prose, not a lock:
    #      --force strips the marker it detected, not any line matching the shape.
    repo, doc8 = new_repo()
    doc8.write_text(
        "# Title\n\n"
        "<!-- design:locked:640b994 2026-09-28 -->\n\n"
        + spec_doc()
        + "\nA lock marker looks like this:\n\n"
        "```\n"
        "<!-- design:locked:aaaa111 2026-01-01 -->\n"
        "```\n"
    )
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc8.read_text()
    check("--force with a quoted example succeeds", code == 0, f"exit {code}: {out}")
    check("and the quoted example survives", "<!-- design:locked:aaaa111 2026-01-01 -->" in text, text)
    check("and the detected marker is the one stripped", "640b994" not in text, text)
    check("and exactly one spec marker is written", text.count("specs:locked:") == 1, text)
    shutil.rmtree(repo)

    # 20 — a doc whose only marker-shaped line is a fenced example is unlocked
    #      prose, not a lock: --force must not strip the quoted line.
    repo, doc9 = new_repo()
    doc9.write_text(
        spec_doc()
        + "\nA lock marker looks like this:\n\n"
        "```\n"
        "<!-- design:locked:aaaa111 2026-01-01 -->\n"
        "```\n"
    )
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc9.read_text()
    check("--force over a quoted example alone succeeds", code == 0, f"exit {code}: {out}")
    check("and the quoted example survives", "<!-- design:locked:aaaa111 2026-01-01 -->" in text, text)
    check("and exactly one spec marker is written", text.count("specs:locked:") == 1, text)
    shutil.rmtree(repo)

    # 21 — the fence that quotes the shape may be a tilde fence: CommonMark
    #      admits both fence styles, so a ~~~-fenced quote is prose, not a
    #      lock, and --force must not strip it.
    repo, doc10 = new_repo()
    doc10.write_text(
        spec_doc()
        + "\nA lock marker looks like this:\n\n"
        "~~~\n"
        "<!-- design:locked:aaaa111 2026-01-01 -->\n"
        "~~~\n"
    )
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc10.read_text()
    check("--force over a tilde-quoted example alone succeeds", code == 0, f"exit {code}: {out}")
    check("and the tilde-quoted example survives", "<!-- design:locked:aaaa111 2026-01-01 -->" in text, text)
    check("and exactly one spec marker is written", text.count("specs:locked:") == 1, text)
    shutil.rmtree(repo)

    # 22 — a real foreign marker beside a tilde-fenced quote: detection still
    #      finds the marker, and --force strips the marker, not the quote.
    repo, doc11 = new_repo()
    doc11.write_text(
        "# Title\n\n"
        "<!-- design:locked:640b994 2026-09-28 -->\n\n"
        + spec_doc()
        + "\nA lock marker looks like this:\n\n"
        "~~~\n"
        "<!-- design:locked:aaaa111 2026-01-01 -->\n"
        "~~~\n"
    )
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc11.read_text()
    check("--force with a tilde-quoted example succeeds", code == 0, f"exit {code}: {out}")
    check("and the tilde-quoted example survives", "<!-- design:locked:aaaa111 2026-01-01 -->" in text, text)
    check("and the detected marker is the one stripped", "640b994" not in text, text)
    check("and exactly one spec marker is written", text.count("specs:locked:") == 1, text)
    shutil.rmtree(repo)

    # 23 — a mixed fence closes nothing: the character run that opens a fence
    #      is the run that closes it, so a ~~~ line inside a ``` fence is
    #      content, and a marker quoted after it is still fenced prose.
    repo, doc12 = new_repo()
    doc12.write_text(
        spec_doc()
        + "\n```\n"
        "~~~\n"
        "<!-- design:locked:aaaa111 2026-01-01 -->\n"
        "```\n"
    )
    code, out, _ = run(repo, DOC, "--type", "spec", "--force",
                       "--upstream", "none", "--referrers", "none")
    text = doc12.read_text()
    check("a mixed fence leaves the quote fenced", code == 0, f"exit {code}: {out}")
    check("and the mixed-fenced quote survives", "<!-- design:locked:aaaa111 2026-01-01 -->" in text, text)
    check("and exactly one spec marker is written", text.count("specs:locked:") == 1, text)
    shutil.rmtree(repo)

    # 24 — spec lock without the fresh-context challenge flag is refused.
    repo, doc = new_repo()
    before_sha, before_files = digest(doc), listing(doc)
    e = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    p = subprocess.run(
        ["bash", str(SCRIPT), DOC, "--type", "spec", "--force",
         "--upstream", "none", "--referrers", "specs/other.md"],
        cwd=repo, capture_output=True, text=True, env=e,
    )
    check("spec lock without --challenge-passed refuses", p.returncode != 0, p.stdout + p.stderr)
    check("and names the challenge flag", "--challenge-passed" in p.stderr, p.stderr)
    check("and leaves the doc byte-identical", digest(doc) == before_sha, "rewritten")
    check("and leaves nothing beside the doc", listing(doc) == before_files, listing(doc))
    shutil.rmtree(repo)

    print()
    if FAILS:
        print(f"{len(FAILS)} failed, {PASS} passed")
        return 1
    print(f"{PASS} passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
