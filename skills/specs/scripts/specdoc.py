#!/usr/bin/env python3
"""Claim-block, pointed-section hash, coverage, and pointer-staleness helpers.

Used by check.sh / lock.sh at spec lock, and by review-task to load locked docs
from the base branch. Heading rules follow CommonMark 0.31.x as specified in
specs-artifact v1. Slugs are github-slugger 2.0.0 slug() (stateless).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

SELF_DIR = Path(__file__).resolve().parent
SLUG_RE = re.compile((SELF_DIR / "github-slugger-2.0.0.regex").read_text())

LOGICAL_TYPES = {
    "system-design": "system-design",
    "architecture": "architecture",
    "visual-design": "visual-design",
}
LOCK_RE = re.compile(
    r"<!-- (specs|design):locked:(\S+) (\S+)(?: type=(\S+))? -->"
)
CLAIM_HEAD_RE = re.compile(r"^### ([A-Za-z][A-Za-z0-9]*-\d+[A-Za-z]?): (.+)$")
FIELD_RE = re.compile(r"^- \*\*([^*]+)\*\*: (.*)$")
POINTER_RE = re.compile(
    r"^(\S+)#(\S+) @ sha256:([0-9a-fA-F]{64}|<[^>]+>)$"
)
BANNED = (
    "properly",
    "correctly",
    "fast",
    "quickly",
    "gracefully",
    "reasonable",
    "appropriate",
    "as expected",
    "should work",
    "handle",
    "robust",
    "user-friendly",
)
REQUIRED_FIELDS = (
    "Rule",
    "Pass",
    "Reject",
    "Verify",
    "Points to",
    "From",
    "Status",
)
RECORD_FIELDS = (
    "claim_id",
    "pointer_before",
    "pointer_after",
    "new_sha256",
    "meaning_unchanged",
    "owner_approval",
)
SOURCE_SECTIONS = (
    "Non-negotiable outcome",
    "Scope in / out + primary flow",
    "Non-functional requirements",
    "Data requirements",
    "Rollback & recovery",
    "Security & compliance",
)


def slug(value: str) -> str:
    if not isinstance(value, str):
        return ""
    return SLUG_RE.sub("", value.lower()).replace(" ", "-")


def rendered_heading(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = text.replace("`", "")
    text = re.sub(r"[*_]{1,3}", "", text)
    text = re.sub(r"\s+#+\s*$", "", text)
    return text.strip()


@dataclass
class Heading:
    line: int  # 0-based index of first heading line
    last_line: int
    level: int
    raw: str
    rendered: str
    slug: str


@dataclass
class ParseResult:
    headings: list[Heading]
    lines: list[str]
    unclosed_front_matter: bool = False
    body_start: int = 0


def _is_html_comment_line(line: str) -> bool:
    s = line.strip()
    return s.startswith("<!--") and s.endswith("-->")


def _front_matter_end(lines: list[str]) -> tuple[int, bool]:
    """Return (first body line index, unclosed)."""
    i = 0
    n = len(lines)
    while i < n and (lines[i].strip() == "" or _is_html_comment_line(lines[i])):
        i += 1
    if i >= n or lines[i].strip() != "---":
        return 0, False
    j = i + 1
    while j < n:
        if lines[j].strip() in ("---", "..."):
            return j + 1, False
        j += 1
    return 0, True


def _fence_opener(line: str) -> str | None:
    m = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
    return m.group(1)[0] if m else None


def _is_indented_code(line: str) -> bool:
    return line.startswith("    ") or line.startswith("\t")


def _is_blockquote(line: str) -> bool:
    return bool(re.match(r"^ {0,3}>", line))


def _is_list_item(line: str) -> bool:
    return bool(re.match(r"^ {0,3}([-*+]|\d{1,9}[.)])([ \t]+|$)", line))


def _atx(line: str) -> tuple[int, str] | None:
    m = re.match(r"^ {0,3}(#{1,6})(?:[ \t]+(.*)|[ \t]*)$", line)
    if not m:
        return None
    hashes, rest = m.group(1), m.group(2) or ""
    rest = re.sub(r"[ \t]+#+[ \t]*$", "", rest).rstrip()
    return len(hashes), rest


def _setext_underline(line: str) -> int | None:
    m = re.match(r"^ {0,3}(=+|-+)[ \t]*$", line)
    if not m:
        return None
    marks = m.group(1)
    if set(marks) == {"="}:
        return 1
    if set(marks) == {"-"}:
        return 2
    return None


def parse_headings(text: str) -> ParseResult:
    lines = text.splitlines(keepends=True)
    # Work with newline-stripped copies for classification; keep original lines for hashing.
    bare = [ln[:-1] if ln.endswith("\n") else ln for ln in lines]
    if bare and bare[-1] == "" and text.endswith("\n"):
        pass
    body_start, unclosed = _front_matter_end(bare)
    if unclosed:
        return ParseResult([], lines, True, 0)

    headings: list[Heading] = []
    i = body_start
    n = len(bare)
    fence: str | None = None
    para_start: int | None = None
    in_list = False

    def in_content_block(idx: int) -> bool:
        line = bare[idx]
        if fence is not None:
            return True
        if _is_indented_code(line) or _is_blockquote(line) or _is_list_item(line):
            return True
        if in_list and (line.startswith("  ") or line.startswith("\t") or line.strip() == ""):
            return True
        if "<!--" in line:
            return True
        return False

    while i < n:
        line = bare[i]
        opener = _fence_opener(line)
        if fence is None and opener:
            fence = opener
            para_start = None
            i += 1
            continue
        if fence is not None:
            if re.match(rf"^ {{0,3}}{re.escape(fence)}{{3,}}[ \t]*$", line):
                fence = None
            i += 1
            continue

        if line.strip() == "":
            para_start = None
            in_list = False
            i += 1
            continue

        if _is_list_item(line):
            in_list = True
            para_start = None
            i += 1
            continue
        if in_list and (line.startswith("  ") or line.startswith("\t")):
            i += 1
            continue
        in_list = False

        if in_content_block(i) and _atx(line) is None:
            para_start = None
            i += 1
            continue

        atx = None if in_content_block(i) else _atx(line)
        if atx:
            level, raw = atx
            rendered = rendered_heading(raw)
            headings.append(Heading(i, i, level, raw, rendered, slug(rendered)))
            para_start = None
            i += 1
            continue

        underline = _setext_underline(line)
        if underline and para_start is not None:
            raw_lines = [bare[k] for k in range(para_start, i)]
            raw = " ".join(s.strip() for s in raw_lines)
            rendered = rendered_heading(raw)
            headings.append(
                Heading(para_start, i, underline, raw, rendered, slug(rendered))
            )
            para_start = None
            i += 1
            continue

        # paragraph text
        if para_start is None:
            para_start = i
        i += 1

    return ParseResult(headings, lines, False, body_start)


def section_text(text: str, section_slug: str) -> str | None:
    parsed = parse_headings(text)
    if parsed.unclosed_front_matter:
        return None
    matches = [h for h in parsed.headings if h.slug == section_slug]
    if len(matches) != 1:
        return None
    start = matches[0]
    start_idx = start.line
    end_idx = len(parsed.lines)
    for h in parsed.headings:
        if h.line > start.last_line and h.level <= start.level:
            end_idx = h.line
            break
    return "".join(parsed.lines[start_idx:end_idx])


def section_sha256(text: str, section_slug: str) -> str | None:
    body = section_text(text, section_slug)
    if body is None:
        return None
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ── claim blocks ──────────────────────────────────────────────────────────


@dataclass
class Pointer:
    document: str
    section: str
    sha256: str

    def key(self) -> str:
        return f"{self.document}#{self.section}"

    def full(self) -> str:
        return f"{self.document}#{self.section} @ sha256:{self.sha256}"


@dataclass
class Claim:
    id: str
    title: str
    fields: dict[str, str] = field(default_factory=dict)

    def pointers(self) -> list[Pointer] | None:
        raw = self.fields.get("Points to", "").strip()
        if raw == "none":
            return []
        out = []
        for part in [p.strip() for p in raw.split(";") if p.strip()]:
            m = POINTER_RE.match(part)
            if not m:
                return None
            out.append(Pointer(m.group(1), m.group(2), m.group(3).lower()))
        return out


def extract_section(text: str, title: str) -> str | None:
    parsed = parse_headings(text)
    if parsed.unclosed_front_matter:
        return None
    want = title.lower()
    matches = []
    for h in parsed.headings:
        name = h.rendered
        if re.match(r"^R[0-9]+ ", name):
            name = name.split(" ", 1)[1]
        if name.lower() == want or h.slug == slug(title):
            matches.append(h)
    if not matches:
        # also accept exact ATX `## Title`
        lines = text.splitlines()
        start = None
        for i, line in enumerate(lines):
            h = line.lstrip("#").strip()
            if h.startswith("R") and re.match(r"^R[0-9]+ ", h):
                h = h.split(" ", 1)[1]
            if line.startswith("#") and h == title:
                start = i + 1
                break
        if start is None:
            return None
        body = []
        for line in lines[start:]:
            if line.startswith("## "):
                break
            body.append(line)
        return "\n".join(body)
    h = matches[0]
    return section_text(text, h.slug)


def parse_claims(section: str) -> list[Claim]:
    claims: list[Claim] = []
    current: Claim | None = None
    for line in section.splitlines():
        m = CLAIM_HEAD_RE.match(line)
        if m:
            current = Claim(m.group(1), m.group(2).strip())
            claims.append(current)
            continue
        if current is None:
            continue
        fm = FIELD_RE.match(line)
        if fm:
            current.fields[fm.group(1)] = fm.group(2).strip()
    return claims


def parse_records(section: str) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in section.splitlines():
        fm = FIELD_RE.match(line)
        if not fm:
            continue
        key, val = fm.group(1), fm.group(2).strip()
        if key not in RECORD_FIELDS:
            continue
        if key == "claim_id" and current:
            records.append(current)
            current = {}
        current[key] = val
    if current:
        records.append(current)
    return records


def _section_is_na(body: str | None) -> bool:
    if body is None:
        return False
    for line in body.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        return s.startswith("N/A:")
    return False


def check_spec_text(text: str, root: Path | None, read_doc) -> list[str]:
    gaps: list[str] = []
    claims_body = extract_section(text, "Claim blocks")
    recheck_body = extract_section(text, "Recheck and resolution records")
    if claims_body is None:
        gaps.append("MISSING  Claim blocks")
        return gaps
    if recheck_body is None:
        gaps.append("MISSING  Recheck and resolution records")
    elif not recheck_body.strip():
        gaps.append("EMPTY    Recheck and resolution records")

    if _section_is_na(claims_body):
        if recheck_body is None:
            gaps.append("MISSING  Recheck and resolution records")
        return gaps

    claims = parse_claims(claims_body)
    if not claims:
        gaps.append("EMPTY    Claim blocks")
        return gaps

    ids = [c.id for c in claims]
    if len(ids) != len(set(ids)):
        gaps.append("DUPLICATE claim id")

    current = []
    for c in claims:
        status = c.fields.get("Status", "")
        if status == "open":
            gaps.append(f"OPEN     {c.id}")
        if status == "superseded":
            gaps.append(f"ARCHIVE  {c.id} is superseded; move it out of the active spec")
        if status not in ("current", "superseded", "open"):
            gaps.append(f"STATUS   {c.id} status must be current|superseded|open")
        for f in REQUIRED_FIELDS:
            if f not in c.fields or not c.fields[f]:
                gaps.append(f"FIELD    {c.id} missing {f}")
        blob = " ".join(c.fields.get(k, "") for k in ("Rule", "Pass", "Reject")).lower()
        for word in BANNED:
            if re.search(rf"\b{re.escape(word)}\b", blob):
                gaps.append(f"PROSE    {c.id} uses banned word {word!r}")
        if status == "current":
            current.append(c)
        ptrs = c.pointers()
        if ptrs is None:
            gaps.append(f"POINTER  {c.id} Points to is not none or document#section @ sha256:<hash>")
            continue
        if root is None:
            continue
        for p in ptrs:
            doc_text, err = read_doc(p.document)
            if err:
                gaps.append(f"POINTER  {c.id} {err}")
                continue
            hashed = section_sha256(doc_text, p.section)
            if hashed is None:
                gaps.append(f"POINTER  {c.id} pointed section not found: {p.key()}")
            elif hashed != p.sha256:
                gaps.append(
                    f"POINTER  {c.id} pointed section changed: {p.key()} recorded {p.sha256} recomputed {hashed}"
                )

    # Coverage: sources that state required behavior need a current claim.
    from_values = " ".join(c.fields.get("From", "") for c in current).lower()
    claim_ids = {c.id for c in current}
    for title in SOURCE_SECTIONS:
        body = extract_section(text, title)
        if body is None or _section_is_na(body) or not body.strip():
            continue
        cited = set(re.findall(r"\b(?:AC|NFR|FR|REQ)-\d+[A-Za-z]?\b", body))
        if cited and not (cited & claim_ids) and title != "Non-functional requirements":
            gaps.append(f"COVERAGE {title} cites no current claim id")
        if title == "Non-negotiable outcome" and not cited:
            gaps.append("COVERAGE Non-negotiable outcome names no claim id")
        nfr_ids = set(re.findall(r"\bNFR-\d+[A-Za-z]?\b", body))
        if title == "Non-functional requirements":
            missing = nfr_ids - claim_ids
            if missing:
                gaps.append("COVERAGE kept NFR has no claim: " + ", ".join(sorted(missing)))
        if title in ("Data requirements", "Rollback & recovery", "Security & compliance"):
            # Constraining sources: if the section cites claim ids, those ids must exist.
            missing = cited - claim_ids
            if missing:
                gaps.append(
                    f"COVERAGE {title} cites unknown claim: " + ", ".join(sorted(missing))
                )

    if not current:
        gaps.append("COVERAGE no current claim block")
    return gaps


# ── git / document resolution ─────────────────────────────────────────────


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, env=env
    )


def git_show(root: Path, ref: str, path: str) -> str | None:
    p = git(root, "show", f"{ref}:{path}")
    if p.returncode != 0:
        return None
    return p.stdout


def list_md(root: Path, ref: str | None) -> list[str]:
    if ref is None:
        out = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules"}]
            for name in filenames:
                if name.endswith(".md"):
                    rel = str(Path(dirpath, name).relative_to(root))
                    out.append(rel)
        return sorted(out)
    p = git(root, "ls-tree", "-r", "--name-only", ref)
    if p.returncode != 0:
        return []
    return [ln for ln in p.stdout.splitlines() if ln.endswith(".md")]


def read_at(root: Path, ref: str | None, path: str) -> str | None:
    if ref is None:
        fp = root / path
        if not fp.is_file():
            return None
        return fp.read_text()
    return git_show(root, ref, path)


def lock_info(text: str) -> dict | None:
    for line in text.splitlines()[:12]:
        m = LOCK_RE.search(line)
        if m:
            return {
                "kind": m.group(1),
                "sha": m.group(2),
                "date": m.group(3),
                "type": m.group(4) or ("visual-design" if m.group(1) == "design" else ""),
            }
    return None


def superseded_target(text: str) -> str | None:
    for line in text.splitlines()[:20]:
        m = re.match(r"^Superseded by:\s*(.+)$", line.strip())
        if m:
            return m.group(1).strip()
    return None


def active_docs(root: Path, ref: str | None, typ: str) -> list[tuple[str, str]]:
    found = []
    for path in list_md(root, ref):
        text = read_at(root, ref, path)
        if text is None:
            continue
        info = lock_info(text)
        if not info or info["type"] != typ:
            continue
        if superseded_target(text):
            continue
        found.append((path, text))
    return found


def resolve_document(root: Path, ref: str | None, name: str) -> tuple[str | None, str | None]:
    if name in LOGICAL_TYPES:
        cands = active_docs(root, ref, LOGICAL_TYPES[name])
        if len(cands) != 1:
            return None, "pointed document not found"
        return cands[0]
    # explicit path, follow Superseded by
    seen = set()
    path = name
    while path:
        if path in seen:
            return None, "pointed document not found"
        seen.add(path)
        text = read_at(root, ref, path)
        if text is None:
            return None, "pointed document not found"
        info = lock_info(text)
        if not info:
            return None, "pointed document not found"
        target = superseded_target(text)
        if not target:
            if target == "N/A":
                return None, "pointed document not found"
            return path, text
        if target == "N/A":
            return None, "pointed document not found"
        path = target
    return None, "pointed document not found"


def load_active_specs(root: Path, ref: str) -> list[tuple[str, str]]:
    return active_docs(root, ref, "spec")


def spec_versions(root: Path, base: str, path: str) -> list[tuple[str, str]]:
    p = git(root, "log", "--reverse", "--format=%H", base, "--", path)
    versions = []
    if p.returncode != 0:
        return versions
    for sha in p.stdout.splitlines():
        text = git_show(root, sha, path)
        if not text:
            continue
        info = lock_info(text)
        if info and info["type"] == "spec":
            versions.append((sha, text))
    return versions


def pointer_map(claim: Claim) -> dict[str, Pointer]:
    ptrs = claim.pointers() or []
    return {p.key(): p for p in ptrs}


def record_matches_update(rec: dict[str, str], claim_id: str, before: str, after_key: str) -> bool:
    if rec.get("claim_id") != claim_id:
        return False
    if rec.get("meaning_unchanged") != "yes":
        return False
    if not rec.get("owner_approval"):
        return False
    if rec.get("pointer_after") in ("not_found", None) or rec.get("new_sha256") in ("not_found", None):
        return False
    pb = rec.get("pointer_before", "")
    if before == "none":
        if pb != "none":
            return False
    elif not pb.startswith(before.split(" @ ")[0]) and pb != before:
        # pointer_before is prior document#section @ sha256
        if pb.split(" @ ")[0] != before.split(" @ ")[0]:
            return False
    pa = rec.get("pointer_after", "")
    if pa != after_key and pa.split(" @ ")[0] != after_key:
        return False
    return True


def record_matches_removal(rec: dict[str, str], claim_id: str, before_full: str) -> bool:
    if rec.get("claim_id") != claim_id:
        return False
    if rec.get("pointer_after") != "none":
        return False
    if rec.get("new_sha256") != "n/a":
        return False
    if rec.get("meaning_unchanged") != "yes":
        return False
    if not rec.get("owner_approval"):
        return False
    pb = rec.get("pointer_before", "")
    return pb == before_full or pb.split(" @ ")[0] == before_full.split(" @ ")[0]


def gate_claim(
    root: Path,
    base: str,
    spec_path: str,
    tip_text: str,
    claim: Claim,
    records: list[dict[str, str]],
) -> list[str]:
    reasons: list[str] = []
    ptrs = claim.pointers()
    if ptrs is None:
        return [f"{claim.id} not_run pointed section not found"]

    for p in ptrs:
        resolved = resolve_document(root, base, p.document)
        if resolved[0] is None:
            reasons.append(f"{claim.id} not_run pointed document not found")
            continue
        hashed = section_sha256(resolved[1], p.section)
        if hashed is None:
            reasons.append(f"{claim.id} not_run pointed section not found")
        elif hashed != p.sha256:
            reasons.append(f"{claim.id} not_run pointed section changed")

    versions = spec_versions(root, base, spec_path)
    if not versions:
        return reasons

    # Find baseline: later of first introduction of claim and first Recheck section.
    first_claim = None
    first_recheck = None
    parsed_versions = []
    for sha, text in versions:
        body = extract_section(text, "Claim blocks") or ""
        ids = {c.id: c for c in parse_claims(body)}
        has_recheck = extract_section(text, "Recheck and resolution records") is not None
        parsed_versions.append((sha, text, ids, has_recheck))
        if first_claim is None and claim.id in ids:
            first_claim = len(parsed_versions) - 1
        if first_recheck is None and has_recheck:
            first_recheck = len(parsed_versions) - 1
    if first_claim is None:
        return reasons
    baseline = first_claim if first_recheck is None else max(first_claim, first_recheck)

    for i in range(baseline + 1, len(parsed_versions)):
        prev_ids = parsed_versions[i - 1][2]
        cur_ids = parsed_versions[i][2]
        if claim.id not in prev_ids or claim.id not in cur_ids:
            continue
        before = pointer_map(prev_ids[claim.id])
        after = pointer_map(cur_ids[claim.id])
        before_keys = set(before)
        after_keys = set(after)
        for key in sorted(after_keys - before_keys):
            rec_ok = any(
                record_matches_update(r, claim.id, "none", key) for r in records
            )
            # also accept pointer_before none and pointer_after document#section
            if not rec_ok:
                rec_ok = any(
                    r.get("claim_id") == claim.id
                    and r.get("pointer_before") == "none"
                    and r.get("pointer_after", "").split(" @ ")[0] == key
                    and r.get("meaning_unchanged") == "yes"
                    and r.get("owner_approval")
                    and r.get("new_sha256") not in (None, "not_found")
                    and r.get("pointer_after") != "not_found"
                    for r in records
                )
            if not rec_ok:
                reasons.append(f"{claim.id} not_run updated pointer lacks matching record")
        for key in sorted(before_keys & after_keys):
            b, a = before[key], after[key]
            if b.sha256 != a.sha256 or b.document != a.document or b.section != a.section:
                rec_ok = any(record_matches_update(r, claim.id, b.full(), key) for r in records)
                if not rec_ok:
                    reasons.append(f"{claim.id} not_run updated pointer lacks matching record")
                else:
                    # latest record for current pointer must match recomputed hash
                    latest = None
                    for r in records:
                        if r.get("claim_id") == claim.id and r.get("pointer_after", "").split(" @ ")[0] == key:
                            latest = r
                    if latest and latest.get("new_sha256") not in (a.sha256, None):
                        resolved = resolve_document(root, base, a.document)
                        if resolved[1]:
                            recomputed = section_sha256(resolved[1], a.section)
                            if recomputed and latest.get("new_sha256") != recomputed:
                                reasons.append(
                                    f"{claim.id} not_run updated pointer lacks matching record"
                                )
        for key in sorted(before_keys - after_keys):
            rec_ok = any(record_matches_removal(r, claim.id, before[key].full()) for r in records)
            if not rec_ok:
                # replacement covered as update
                rec_ok = any(
                    r.get("claim_id") == claim.id
                    and r.get("pointer_before", "").split(" @ ")[0] == key
                    and r.get("pointer_after") not in (None, "none", "not_found")
                    and r.get("meaning_unchanged") == "yes"
                    and r.get("owner_approval")
                    for r in records
                )
            if not rec_ok:
                reasons.append(f"{claim.id} not_run removed pointer lacks matching record")
    # unique
    out = []
    for r in reasons:
        if r not in out:
            out.append(r)
    return out


def cmd_check(doc: Path, root: Path) -> int:
    text = doc.read_text()

    def read_doc(name: str):
        path, payload = resolve_document(root, None, name)
        if path is None:
            return None, "pointed document not found"
        return payload, None

    gaps = check_spec_text(text, root, read_doc)
    for g in gaps:
        print(g)
    if gaps:
        print(f"INCOMPLETE claims: {len(gaps)} gap(s)")
        return 1
    print("OK claims")
    return 0


def cmd_claims(root: Path, base: str) -> int:
    specs = load_active_specs(root, base)
    if not specs:
        print("not_run no active locked spec")
        return 1
    for path, text in specs:
        body = extract_section(text, "Claim blocks") or ""
        for c in parse_claims(body):
            if c.fields.get("Status") == "current":
                print(f"{path}\t{c.id}\t{c.title}")
        rec = extract_section(text, "Recheck and resolution records")
        if rec is None:
            print(f"{path}\tMISSING Recheck and resolution records")
    return 0


def cmd_pointers(root: Path, base: str) -> int:
    specs = load_active_specs(root, base)
    if not specs:
        print("not_run no active locked spec")
        return 1
    bad = 0
    for path, text in specs:
        rec_body = extract_section(text, "Recheck and resolution records") or ""
        records = parse_records(rec_body)
        body = extract_section(text, "Claim blocks") or ""
        for c in parse_claims(body):
            if c.fields.get("Status") != "current":
                continue
            reasons = gate_claim(root, base, path, text, c, records)
            if reasons:
                bad += 1
                for r in reasons:
                    print(r)
            else:
                print(f"{c.id} pointer_ok")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="specdoc.py")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("slug")
    s.add_argument("text")

    h = sub.add_parser("hash")
    h.add_argument("doc")
    h.add_argument("section")

    c = sub.add_parser("check")
    c.add_argument("doc")
    c.add_argument("--root", default=".")

    cl = sub.add_parser("claims")
    cl.add_argument("--base", required=True)
    cl.add_argument("--root", default=".")

    pt = sub.add_parser("pointers")
    pt.add_argument("--base", required=True)
    pt.add_argument("--root", default=".")

    args = p.parse_args(argv)

    if args.cmd == "slug":
        print(slug(args.text))
        return 0
    if args.cmd == "hash":
        path = Path(args.doc)
        if not path.is_file():
            print("pointed section not found", file=sys.stderr)
            return 1
        text = path.read_text()
        parsed = parse_headings(text)
        if parsed.unclosed_front_matter:
            print("pointed section not found: unclosed front matter", file=sys.stderr)
            return 1
        digest = section_sha256(text, args.section)
        if digest is None:
            print("pointed section not found", file=sys.stderr)
            return 1
        print(digest)
        return 0
    if args.cmd == "check":
        return cmd_check(Path(args.doc), Path(args.root).resolve())
    if args.cmd == "claims":
        return cmd_claims(Path(args.root).resolve(), args.base)
    if args.cmd == "pointers":
        return cmd_pointers(Path(args.root).resolve(), args.base)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
