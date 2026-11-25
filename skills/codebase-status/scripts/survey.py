#!/usr/bin/env python3
"""
survey.py — facts about a repo's implementation, tests, coverage, deployment and
specs. Default output is JSON. --md and --html render the same facts as a report
with Mermaid diagrams.

Reads files and existing coverage reports only. Never runs tests, builds, or
makes network calls.

Usage:
  survey.py [repo]                 JSON facts (repo defaults to cwd)
  survey.py [repo] --md            Markdown report (tables; diagrams need --html)
  survey.py [repo] --html OUT      standalone HTML report with inline SVG diagrams

Exit: 0 ok, 2 bad arguments.
"""

import argparse
import datetime
import html
import json
import os
import pathlib
import posixpath
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import PurePosixPath

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "target", ".venv", "venv",
    "__pycache__", ".next", ".direnv", "result", ".idea", ".vscode",
    "third_party",
}
JS_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
CODE_EXT = {
    ".go", ".py", ".rs", ".java", ".kt", ".rb", ".swift", ".c", ".cc", ".cpp", ".h",
    ".cs", ".php", ".ex", ".exs", ".sh", ".nix", ".sql", ".tf", ".feature",
} | JS_EXT
CONTAINERS = {"src", "internal", "pkg", "packages", "apps", "lib", "cmd", "services"}
TEST_DIRS = {"tests", "test", "__tests__"}
COVERAGE_NAMES = {"lcov.info", "coverage.out", "coverage-summary.json", "coverage.xml"}
DEPLOY_NAMES = {
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yml",
    "compose.yaml", "Procfile", "fly.toml", "wrangler.toml", "wrangler.json",
    "vercel.json", "netlify.toml", "render.yaml", "railway.json", "serverless.yml",
    "serverless.yaml", "app.yaml", "Chart.yaml",
}
DEPLOY_DIRS = {"k8s", "kubernetes", "helm", "charts", "terraform", "infra", "deploy"}
DEPLOY_CMD_RE = re.compile(
    r"kubectl|terraform apply|fly deploy|wrangler deploy|vercel|netlify deploy|"
    r"docker push|helm upgrade|gcloud|aws |serverless deploy|pulumi up|railway up|"
    r"npm publish|gh release|nix build"
)
TRIGGERS = ("push", "pull_request", "workflow_dispatch", "schedule", "release", "tags")
LOCK_RE = re.compile(r"<!-- (specs|design):locked:(\S+) (\S+) type=(\S+) -->")
ID_RE = re.compile(r"\b(?:AC|NFR|FR|REQ|US|KPI|G)-\d+[a-z]?\b")
TEST_FILE_RE = re.compile(r"(_test\.go|\.(test|spec)\.[jt]sx?|(^|/)test_[^/]*\.py|_test\.py|Test\.java)$")
TEST_PATTERNS = [
    re.compile(r"^func Test\w+", re.M),
    re.compile(r"\b(?:it|test)\(\s*['\"`]"),
    re.compile(r"^\s*def test_\w+", re.M),
    re.compile(r"@Test\b"),
    re.compile(r"^\s*Scenario(?: Outline)?:", re.M),
]
TOKEN_RE = re.compile(r"`([^`\s]+)`")
NAME_LIMIT = 5  # sample files kept per spec ID


# ── helpers ───────────────────────────────────────────────────────────────

def walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for f in sorted(filenames):
            yield pathlib.Path(dirpath, f).relative_to(root).as_posix()


def read(root, rel, limit=1_000_000):
    p = root / rel
    try:
        if p.stat().st_size > limit:
            return ""
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", str(root), *args],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def module_of(rel):
    parts = rel.split("/")
    if len(parts) == 1:
        return "."
    if parts[0] in CONTAINERS and len(parts) > 2:
        return parts[0] + "/" + parts[1]
    return parts[0]


def is_test(rel):
    if TEST_FILE_RE.search(rel) or PurePosixPath(rel).suffix == ".feature":
        return True
    return any(p in TEST_DIRS for p in rel.split("/")[:-1])


def count_tests(text):
    return sum(len(p.findall(text)) for p in TEST_PATTERNS)


def go_module_path(root):
    m = re.search(r"^module\s+(\S+)", read(root, "go.mod"), re.M)
    return m.group(1) if m else None


def imports_of(rel, text, go_mod):
    """Module-level import targets. Go (module-local paths) and JS/TS (relative only)."""
    out = set()
    ext = PurePosixPath(rel).suffix
    if ext == ".go" and go_mod:
        for imp in re.findall(r'"(%s(?:/[^"]*)?)"' % re.escape(go_mod), text):
            sub = imp[len(go_mod):].lstrip("/")
            if sub:
                out.add(module_of(sub + "/_"))
    elif ext in JS_EXT:
        base = posixpath.dirname(rel)
        for spec in re.findall(
                r"""(?:from\s+|import\s*\(?\s*|require\(\s*)['"](\.{1,2}/[^'"]+)['"]""", text):
            tgt = posixpath.normpath(posixpath.join(base, spec))
            if not tgt.startswith("..") and tgt != ".":
                out.add(module_of(tgt))
    return out


def normalize(p, root):
    p = p.strip()
    if os.path.isabs(p):
        rel = os.path.relpath(p, root)
        return p if rel.startswith("..") else rel
    return posixpath.normpath(p)


# ── coverage ──────────────────────────────────────────────────────────────

def parse_lcov(text, root, go_mod):
    out, cur = {}, None
    for line in text.splitlines():
        if line.startswith("SF:"):
            cur = normalize(line[3:], root)
        elif cur and line.startswith("LF:"):
            out.setdefault(cur, [0, 0])[0] = int(line[3:])
        elif cur and line.startswith("LH:"):
            out.setdefault(cur, [0, 0])[1] = int(line[3:])
        elif line == "end_of_record":
            cur = None
    return out


def parse_go_cover(text, root, go_mod):
    out = {}
    for line in text.splitlines()[1:]:
        m = re.match(r"^(.+?):\d+\.\d+,\d+\.\d+ (\d+) (\d+)$", line)
        if not m:
            continue
        f = m.group(1)
        if go_mod and f.startswith(go_mod + "/"):
            f = f[len(go_mod) + 1:]
        rec = out.setdefault(f, [0, 0])
        rec[0] += int(m.group(2))
        if int(m.group(3)) > 0:
            rec[1] += int(m.group(2))
    return out


def parse_istanbul(text, root, go_mod):
    out = {}
    data = json.loads(text)
    for key, val in data.items():
        if key == "total":
            continue
        lines = val.get("lines", {})
        out[normalize(key, root)] = [int(lines.get("total", 0)), int(lines.get("covered", 0))]
    return out


def parse_cobertura(text, root, go_mod):
    out = {}
    tree = ET.fromstring(text)
    for cls in tree.iter("class"):
        fn = normalize(cls.get("filename", ""), root)
        rec = out.setdefault(fn, [0, 0])
        for line in cls.iter("line"):
            rec[0] += 1
            if int(line.get("hits", "0")) > 0:
                rec[1] += 1
    return out


PARSERS = {
    "lcov.info": ("lcov", parse_lcov),
    "coverage.out": ("go-cover", parse_go_cover),
    "coverage-summary.json": ("istanbul", parse_istanbul),
    "coverage.xml": ("cobertura", parse_cobertura),
}


def collect_coverage(root, files, go_mod, head_dt):
    sources, per_file = [], {}
    for rel in files:
        base = posixpath.basename(rel)
        if base not in COVERAGE_NAMES:
            continue
        kind, parser = PARSERS[base]
        try:
            parsed = parser(read(root, rel, limit=20_000_000), root, go_mod)
        except (ValueError, ET.ParseError, json.JSONDecodeError):
            sources.append({"path": rel, "format": kind, "error": "unparseable"})
            continue
        per_file.update(parsed)
        mtime = (root / rel).stat().st_mtime
        stale = None
        if head_dt:
            stale = datetime.datetime.fromtimestamp(mtime, datetime.timezone.utc) < head_dt
        sources.append({"path": rel, "format": kind, "stale": stale,
                        "mtime": datetime.datetime.fromtimestamp(
                            mtime, datetime.timezone.utc).isoformat()})
    return sources, per_file


def pct(covered, total):
    return round(100.0 * covered / total, 1) if total else None


# ── deploy ────────────────────────────────────────────────────────────────

def deploy_info(root, files):
    artifacts = set()
    tf = 0
    for rel in files:
        parts = rel.split("/")
        if rel.endswith(".tf"):
            tf += 1
        if parts[-1] in DEPLOY_NAMES and len(parts) <= 3:
            artifacts.add(rel)
        if len(parts) >= 2 and parts[0] in DEPLOY_DIRS:
            artifacts.add(parts[0] + "/")
    workflows = []
    for rel in files:
        if not (rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml"))):
            continue
        text = read(root, rel)
        on = re.search(r"^on:(.*?)(?=^\S|\Z)", text, re.M | re.S)
        on_text = on.group(1) if on else ""
        triggers = [t for t in TRIGGERS if re.search(r"\b%s\b" % t, on_text)]
        jobs_part = text.split("\njobs:", 1)[1] if "\njobs:" in text else ""
        jobs = re.findall(r"^  ([\w-]+):\s*$", jobs_part, re.M)
        targets = sorted({m.group(0) for m in DEPLOY_CMD_RE.finditer(text)})
        workflows.append({"file": rel, "triggers": triggers, "jobs": jobs,
                          "deploy_targets": targets})
    return {"artifacts": sorted(artifacts), "terraform_files": tf, "workflows": workflows}


# ── specs ─────────────────────────────────────────────────────────────────

def missing_paths(root, doc_rel, text, top_dirs):
    out = []
    doc_dir = root / posixpath.dirname(doc_rel)
    for tok in sorted(set(TOKEN_RE.findall(text))):
        t = re.sub(r"[:(].*$", "", tok).rstrip("/")
        if "/" not in t or "://" in t or t.startswith("..") or not re.fullmatch(r"[\w.\-/]+", t):
            continue
        if t.split("/")[0] not in top_dirs and PurePosixPath(t).suffix not in CODE_EXT:
            continue
        # A path resolves from the repo root or from the doc's own folder.
        if not ((root / t).exists() or (doc_dir / t).exists()):
            out.append(t)
    return out


def spec_info(root, files, top_dirs):
    docs = []
    for rel in files:
        if not rel.endswith(".md"):
            continue
        text = read(root, rel)
        lock_m = LOCK_RE.search(text)
        # Project specs: locked docs, the .agents/specs tree, or a top-level spec doc.
        # An unlocked skill reference named "spec" is not a project spec.
        spec_ish = (lock_m or rel.startswith(".agents/specs/")
                    or re.fullmatch(r"(docs/)?spec[^/]*\.md", rel))
        if not spec_ish or (rel.startswith("skills/") and not lock_m):
            continue
        lock = None
        since = None
        if lock_m:
            lock = {"kind": lock_m.group(1), "sha": lock_m.group(2),
                    "date": lock_m.group(3), "type": lock_m.group(4)}
            since_out = git(root, "rev-list", "--count", f"{lock['sha']}..HEAD")
            since = int(since_out) if since_out and since_out.isdigit() else None
        docs.append({
            "path": rel, "lock": lock, "commits_since_lock": since,
            "ids": sorted(set(ID_RE.findall(text))),
            "missing_paths": missing_paths(root, rel, text, top_dirs),
        })
    return docs


# ── collect ───────────────────────────────────────────────────────────────

def collect(root):
    files = list(walk(root))
    code = [f for f in files if PurePosixPath(f).suffix in CODE_EXT]
    go_mod = go_module_path(root)
    head = git(root, "rev-parse", "--short", "HEAD")
    head_iso = git(root, "log", "-1", "--format=%cI")
    head_dt = datetime.datetime.fromisoformat(head_iso) if head_iso else None
    dirty = git(root, "status", "--porcelain")
    diag = []
    if head is None:
        diag.append("not a git repository or no commits: commit times and lock distance unknown")
    if any(f.endswith(".go") for f in code) and not go_mod:
        diag.append("Go files found but no go.mod: Go imports not resolved")
    if any(PurePosixPath(f).suffix == ".py" for f in code):
        diag.append("Python imports not resolved (edges cover Go and JS/TS only)")

    mods, edges = {}, Counter()
    ids_code = {}
    langs = Counter()
    test_cases = 0
    test_files = 0
    for f in code:
        text = read(root, f)
        m = module_of(f)
        st = mods.setdefault(m, {"name": m, "files": 0, "test_files": 0, "lines": 0,
                                 "tests": 0})
        st["lines"] += text.count("\n")
        test = is_test(f)
        if test:
            n = count_tests(text)
            st["test_files"] += 1
            st["tests"] += n
            test_cases += n
            test_files += 1
        else:
            st["files"] += 1
            langs[PurePosixPath(f).suffix] += 1
        for tgt in imports_of(f, text, go_mod):
            if tgt != m:
                edges[(m, tgt)] += 1
        for ident in set(ID_RE.findall(text)):
            rec = ids_code.setdefault(ident, {"tests": [], "code": []})
            rec["tests" if test else "code"].append(f)

    cov_sources, cov_files = collect_coverage(root, files, go_mod, head_dt)
    for m, st in mods.items():
        lines = covered = 0
        for f, (tot, cov) in cov_files.items():
            if module_of(f) == m:
                lines += tot
                covered += cov
        st["coverage"] = {"lines": lines, "covered": covered, "pct": pct(covered, lines)} if lines else None
    tot_lines = sum(v[0] for v in cov_files.values())
    tot_cov = sum(v[1] for v in cov_files.values())
    if cov_sources and tot_lines:
        cov_total = {"lines": tot_lines, "covered": tot_cov, "pct": pct(tot_cov, tot_lines)}
    else:
        cov_total = None
        if not cov_sources:
            diag.append("no coverage report found (lcov.info, coverage.out, coverage-summary.json, coverage.xml)")

    top_dirs = {f.split("/")[0] for f in files}
    docs = spec_info(root, files, top_dirs)
    if not docs:
        diag.append("no spec docs found (lock markers, .agents/specs/, or *spec* paths)")
    defined = {}
    for doc in docs:
        for ident in doc["ids"]:
            defined.setdefault(ident, []).append(doc["path"])
    ids = {}
    for ident, where in sorted(defined.items()):
        seen = ids_code.get(ident, {"tests": [], "code": []})
        ids[ident] = {
            "defined_in": where,
            "test_files": sorted(set(seen["tests"]))[:NAME_LIMIT],
            "code_files": sorted(set(seen["code"]))[:NAME_LIMIT],
            "linked": bool(seen["tests"] or seen["code"]),
        }
    not_in_spec = sorted(set(ids_code) - set(defined))

    edge_list = [{"from": a, "to": b, "count": c} for (a, b), c in
                 sorted(edges.items(), key=lambda kv: -kv[1])]
    module_list = sorted(mods.values(), key=lambda s: (-s["files"], s["name"]))

    return {
        "root": str(root),
        "name": root.name,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "git": {"head": head, "head_time": head_iso,
                "branch": git(root, "rev-parse", "--abbrev-ref", "HEAD"),
                "dirty_files": len(dirty.splitlines()) if dirty else 0},
        "languages": dict(langs.most_common()),
        "modules": module_list,
        "edges": edge_list,
        "tests": {"cases": test_cases, "files": test_files},
        "coverage": {"sources": cov_sources, "total": cov_total,
                     "files_covered": len(cov_files)},
        "deploy": deploy_info(root, files),
        "specs": {"docs": docs, "ids": ids, "defined": len(ids),
                  "linked": sum(1 for v in ids.values() if v["linked"]),
                  "unlinked": [k for k, v in ids.items() if not v["linked"]],
                  "referenced_not_in_spec": not_in_spec},
        "diagnostics": diag,
    }


# ── SVG diagram builders ──────────────────────────────────────────────────
#
# Self-contained SVG: no JavaScript, no CDN, no external file. Every diagram is
# a function of the facts, so the tests parse the SVG as XML and check geometry.

FONT = "-apple-system, system-ui, 'Segoe UI', Helvetica, Arial, sans-serif"
INK, MUTED, LINE = "#1b1f24", "#57606a", "#d0d7de"
OK_FILL, OK_EDGE = "#d3f9d8", "#2b8a3e"
GAP_FILL, GAP_EDGE = "#ffe3e3", "#c92a2a"
NEUTRAL_FILL = "#eaeef2"


ARROW_DEFS = ('<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
               'markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
               f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{MUTED}"/></marker></defs>')


def esc(t):
    return html.escape(str(t), quote=True)


def clip(t, n=34):
    t = str(t)
    return t if len(t) <= n else t[: n - 1] + "…"


def svg_open(w, h, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" role="img" aria-label="{esc(title)}" '
            f'font-family="{FONT}">'
            f'<title>{esc(title)}</title>'
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>')


def svg_text(x, y, t, size=12, fill=None, anchor="start", weight="normal"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill or INK}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{esc(t)}</text>')


def svg_box(x, y, w, h, fill, edge, rx=6):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{edge}" stroke-width="1"/>')


def svg_bars(title, rows, unit="", label_w=230, bar_h=16, row_h=26, width=720,
             colour=None):
    """Horizontal bars. rows = [(label, value, status)] — status picks the colour."""
    rows = rows[:18]
    top, height = 34, 34 + max(1, len(rows)) * row_h + 8
    peak = max([r[1] for r in rows], default=0) or 1
    bar_x = label_w + 8

    def fill_of(status):
        return {"ok": OK_FILL, "gap": GAP_FILL, "warn": NEUTRAL_FILL}.get(status, NEUTRAL_FILL)

    def edge_of(status):
        return {"ok": OK_EDGE, "gap": GAP_EDGE}.get(status, LINE)

    out = [svg_open(width, height, title), svg_text(8, 22, title, 13, weight="600")]
    for i, (label, value, status) in enumerate(rows):
        y = top + i * row_h
        w = max(2, int((float(value) / peak) * (width - bar_x - 70)))
        out.append(svg_text(8, y + bar_h - 3, clip(label), 12))
        out.append(svg_box(bar_x, y, w, bar_h,
                           colour or fill_of(status), edge_of(status), 3))
        txt = f"{value}{unit}"
        out.append(svg_text(bar_x + w + 6, y + bar_h - 3, txt, 11, MUTED))
    if not rows:
        out.append(svg_text(8, top + 14, "no data", 12, MUTED))
    out.append("</svg>")
    return "".join(out)


def svg_flow_rows(title, rows, width=720, box_h=42, row_gap=14, arrow=34):
    """Each row is a chain of boxes with arrows: [{label, sub, status}] per stage."""
    top = 34
    cols = max((len(r) for r in rows), default=0)
    col_w = max(120, (width - 16 - arrow * (max(cols, 1) - 1)) // max(cols, 1))
    height = top + max(1, len(rows)) * (box_h + row_gap) + 8
    out = [svg_open(width, height, title), ARROW_DEFS,
           svg_text(8, 22, title, 13, weight="600")]
    for i, stages in enumerate(rows):
        y = top + i * (box_h + row_gap)
        for j, st in enumerate(stages):
            x = 8 + j * (col_w + arrow)
            ok = st.get("status")
            out.append(svg_box(x, y, col_w, box_h,
                               {"ok": OK_FILL, "gap": GAP_FILL}.get(ok, NEUTRAL_FILL),
                               {"ok": OK_EDGE, "gap": GAP_EDGE}.get(ok, LINE)))
            out.append(svg_text(x + 8, y + 18, clip(st["label"], 22), 11))
            if st.get("sub"):
                out.append(svg_text(x + 8, y + 33, clip(st["sub"], 26), 9, MUTED))
            if j < len(stages) - 1:
                ax = x + col_w
                ay = y + box_h // 2
                out.append(f'<path d="M {ax + 4} {ay} L {ax + arrow - 6} {ay}" '
                           f'stroke="{MUTED}" stroke-width="1.4" fill="none" '
                           f'marker-end="url(#arrow)"/>')
    out.append("</svg>")
    return "".join(out)


def svg_graph(title, nodes, edges, width=760, node_w=150, node_h=40,
              col_gap=60, row_gap=18):
    """Layered node-link graph: columns by longest-path depth, arrows labelled."""
    if not nodes:
        return svg_open(width, 60, title) + svg_text(8, 30, "no data", 12, MUTED) + "</svg>"
    nodes = nodes[:24]
    # A node may carry a subtitle after "|"; edges name the node itself.
    keys = [str(n).split("|")[0] for n in nodes]
    edges = [(a, b, c) for a, b, c in edges if a in keys and b in keys][:40]
    order = {k: i for i, k in enumerate(keys)}
    preds = {n: [] for n in keys}
    for a, b, _ in edges:
        preds[b].append(a)
    depth = {}

    def d(n, seen=()):
        if n in depth:
            return depth[n]
        if n in seen:
            return 0
        depth[n] = 0 if not preds[n] else 1 + max(d(p, seen + (n,)) for p in preds[n])
        return depth[n]

    for n in keys:
        d(n)
    columns = {}
    for n in sorted(keys, key=order.get):
        columns.setdefault(depth[n], []).append(n)
    ncols = max(columns) + 1 if columns else 1
    maxrows = max(len(v) for v in columns.values())
    # Width follows the column count, or the last node is cut off.
    width = max(width, 20 + ncols * node_w + (ncols - 1) * col_gap)
    height = max(120, 34 + maxrows * (node_h + row_gap) + 10)
    out = [svg_open(width, height, title), ARROW_DEFS,
           svg_text(8, 22, title, 13, weight="600")]
    pos = {}
    node_svg = []
    for col, names in columns.items():
        x = 8 + col * (node_w + col_gap)
        total = len(names) * (node_h + row_gap) - row_gap
        y0 = 34 + (height - 44 - total) / 2
        for i, n in enumerate(names):
            y = y0 + i * (node_h + row_gap)
            pos[n] = (x, y)
            node_svg.append(svg_box(x, y, node_w, node_h, NEUTRAL_FILL, LINE))
            label, _, sub = str(n).partition("|")
            node_svg.append(svg_text(x + 8, y + 17, clip(label, 20), 11, weight="600"))
            node_svg.append(svg_text(x + 8, y + 31, clip(sub, 24), 9, MUTED))
    for a, b, c in edges:
        x1, y1 = pos[a][0] + node_w, pos[a][1] + node_h // 2
        x2, y2 = pos[b][0], pos[b][1] + node_h // 2
        mx = (x1 + x2) / 2
        out.append(f'<path d="M {x1 + 4} {y1} C {mx} {y1}, {mx} {y2}, {x2 - 6} {y2}" '
                   f'stroke="{MUTED}" stroke-width="1.2" fill="none" '
                   f'marker-end="url(#arrow)"/>')
        out.append(svg_text(mx, (y1 + y2) / 2 - 3, c, 9, MUTED, "middle"))
    out.extend(node_svg)
    out.append("</svg>")
    return "".join(out)


# ── diagram registry ──────────────────────────────────────────────────────
#
# Each kind answers one question. A kind is drawn only when asked for with
# --diagram ID. `applies` says whether this repo has the data for it, with a
# reason. `suggest` ranks it: a kind is suggested when it applies and its
# summary dimension needs attention (gap, stale, unknown, none), or it is
# structural (the module graph). To add a kind, add one entry here.

def _status(d, dim):
    return next((row[1] for row in summary_rows(d) if row[0] == dim), "unknown")


def summary_rows(d):
    g, cov, tests, dep, sp = d["git"], d["coverage"], d["tests"], d["deploy"], d["specs"]
    mods = d["modules"]
    n_files = sum(m["files"] for m in mods)
    n_lines = sum(m["lines"] for m in mods)
    locked = sum(1 for doc in sp["docs"] if doc["lock"])
    missing = sum(len(doc["missing_paths"]) for doc in sp["docs"])
    stale = any(s.get("stale") for s in cov["sources"])
    if cov["total"]:
        cov_status = "stale" if stale else "ok"
        cov_detail = (f'{cov["total"]["pct"]}% of lines across {cov["files_covered"]} file(s)'
                      + (" (report older than HEAD)" if stale else ""))
    else:
        cov_status, cov_detail = "unknown", "no coverage report found"
    spec_status = ("unknown" if not sp["docs"]
                   else "gap" if sp["unlinked"] or missing else "ok")
    deploy_status = "ok" if (dep["workflows"] or dep["artifacts"]) else "none"
    return [
        ["Implementation", "ok" if n_files else "none",
         f"{len(mods)} module(s), {n_files} code files, {n_lines} lines"],
        ["Tests", "ok" if tests["cases"] else "gap",
         f"{tests['cases']} test cases in {tests['files']} file(s)"],
        ["Coverage", cov_status, cov_detail],
        ["Deployment", deploy_status,
         f"{len(dep['artifacts'])} artifact(s), {len(dep['workflows'])} workflow(s)"],
        ["Specs", spec_status,
         f"{len(sp['docs'])} doc(s), {locked} locked, {sp['defined']} IDs, "
         f"{sp['linked']} linked, {len(sp['unlinked'])} unlinked, {missing} missing path(s)"],
    ]


def _applies_architecture(d):
    n = len(d["edges"])
    return (n > 0, f"{n} cross-module edge(s)" if n else "no cross-module imports detected")


def _applies_tests(d):
    n = sum(1 for m in d["modules"] if m["tests"])
    return (n > 0, f"tests in {n} module(s)" if n else "no test cases detected")


def _applies_coverage(d):
    n = sum(1 for m in d["modules"] if m["coverage"])
    return (n > 0, f"coverage for {n} module(s)" if n else "no coverage report matched a module")


def _applies_deploy(d):
    n = len(d["deploy"]["workflows"])
    return (n > 0, f"{n} workflow(s)" if n else "no CI workflow under .github/workflows/")


def _applies_spec_links(d):
    n = len(d["specs"]["ids"])
    return (n > 0, f"{n} spec ID(s)" if n else "no spec IDs found in locked docs")


def _applies_spec_drift(d):
    n = sum(1 for doc in d["specs"]["docs"] if doc["lock"] and doc["commits_since_lock"] is not None)
    return (n > 0, f"{n} locked doc(s) with a commit count" if n else "no locked doc with a known lock commit")


def _text_architecture(d):
    if not d["edges"]:
        return "Module imports: none detected."
    rows = [f"- {e['from']} → {e['to']} ({e['count']} imports)" for e in d["edges"]]
    return "Module imports (from → to, count):\n" + "\n".join(rows)


def _text_tests(d):
    rows = [f"- {m['name']}: {m['tests']} test cases in {m['test_files']} file(s)"
            for m in d["modules"] if m["tests"]]
    return ("Test cases per module:\n" + "\n".join(rows)) if rows else "No test cases detected."


def _text_coverage(d):
    rows = [f"- {m['name']}: {m['coverage']['pct']}% lines "
            f"({m['coverage']['covered']}/{m['coverage']['lines']})"
            for m in d["modules"] if m["coverage"]]
    total = d["coverage"]["total"]
    if not rows:
        return "Line coverage: no coverage report matched a module."
    head = f"Line coverage: {total['pct']}% overall ({total['covered']}/{total['lines']} lines)"
    return head + "\n" + "\n".join(rows)


def _text_deploy(d):
    rows = []
    for w in d["deploy"]["workflows"]:
        on = ", ".join(w["triggers"]) or "—"
        tgt = ", ".join(w["deploy_targets"]) or "no deploy command found"
        rows.append(f"- {w['file']}: on {on} → {tgt}")
    return ("CI workflows:\n" + "\n".join(rows)) if rows else "No CI workflow under .github/workflows/."


def _text_spec_links(d):
    if not d["specs"]["ids"]:
        return "No spec IDs found in locked docs."
    rows = []
    for ident, info in d["specs"]["ids"].items():
        n = len(info["test_files"]) + len(info["code_files"])
        where = ", ".join(info["test_files"][:2] + info["code_files"][:2]) or "no file mentions it"
        rows.append(f"- {ident}: {'linked' if info['linked'] else 'UNLINKED'} ({n} file(s); {where})")
    return "Spec IDs and where they are referenced:\n" + "\n".join(rows)


def _text_spec_drift(d):
    rows = [f"- {doc['path']}: {doc['commits_since_lock']} commits since lock "
            f"{doc['lock']['sha']} ({doc['lock']['date']})"
            for doc in d["specs"]["docs"]
            if doc["lock"] and doc["commits_since_lock"] is not None]
    return ("Commits since each spec was locked:\n" + "\n".join(rows)) if rows else "No locked doc."


def _svg_architecture(d):
    seen = {}
    for e in d["edges"]:
        for side in ("from", "to"):
            seen.setdefault(e[side], 0)
    for m in d["modules"]:
        if m["name"] in seen:
            seen[m["name"]] = m["files"]
    nodes = [f'{name}|{files} files' for name, files in seen.items()]
    edges = [(e["from"], e["to"], e["count"]) for e in d["edges"]]
    return svg_graph("Module imports", nodes, edges)


def _svg_tests(d):
    rows = [(m["name"], m["tests"], None) for m in d["modules"] if m["tests"]]
    return svg_bars("Test cases per module", rows)


def _svg_coverage(d):
    rows = []
    for m in d["modules"]:
        if m["coverage"]:
            p = m["coverage"]["pct"]
            rows.append((m["name"], p, "ok" if p >= 80 else ("gap" if p < 50 else "warn")))
    return svg_bars("Line coverage by module", rows, unit="%")


def _svg_deploy(d):
    rows = []
    for w in d["deploy"]["workflows"]:
        stages = [{"label": "on: " + ", ".join(w["triggers"]) if w["triggers"] else "on: —",
                   "sub": "trigger"}]
        stages.append({"label": PurePosixPath(w["file"]).name, "sub": w["file"]})
        if w["deploy_targets"]:
            stages.append({"label": ", ".join(w["deploy_targets"]), "sub": "deploy",
                           "status": "ok"})
        else:
            stages.append({"label": "no deploy command", "sub": "from workflow text",
                           "status": "gap"})
        rows.append(stages)
    return svg_flow_rows("CI triggers and deploy targets", rows)


def _svg_spec_links(d):
    rows = []
    for ident, info in d["specs"]["ids"].items():
        n = len(info["test_files"]) + len(info["code_files"])
        rows.append((ident, n, "ok" if info["linked"] else "gap"))
    rows.sort(key=lambda r: (r[2] == "ok", -r[1], r[0]))
    return svg_bars("Spec IDs by number of referring files (red = none)", rows)


def _svg_spec_drift(d):
    rows = []
    for doc in d["specs"]["docs"]:
        if doc["lock"] and doc["commits_since_lock"] is not None:
            c = doc["commits_since_lock"]
            rows.append((PurePosixPath(doc["path"]).name, c,
                         "ok" if c <= 10 else ("gap" if c > 30 else "warn")))
    rows.sort(key=lambda r: -r[1])
    return svg_bars("Commits since each spec was locked", rows, label_w=250)


DIAGRAMS = [
    {"id": "architecture", "dimension": "Implementation", "section": "Architecture",
     "question": "How do the modules depend on each other?",
     "applies": _applies_architecture, "svg": _svg_architecture, "text": _text_architecture, "structural": True},
    {"id": "test-distribution", "dimension": "Tests", "section": "Test coverage",
     "question": "Where are the test cases concentrated?",
     "applies": _applies_tests, "svg": _svg_tests, "text": _text_tests},
    {"id": "coverage-by-module", "dimension": "Coverage", "section": "Test coverage",
     "question": "Which modules have low line coverage?",
     "applies": _applies_coverage, "svg": _svg_coverage, "text": _text_coverage},
    {"id": "deploy-pipeline", "dimension": "Deployment", "section": "Deployment",
     "question": "What triggers CI and what does it deploy?",
     "applies": _applies_deploy, "svg": _svg_deploy, "text": _text_deploy},
    {"id": "spec-links", "dimension": "Specs", "section": "Spec consistency",
     "question": "Which spec IDs are linked to code or tests, and which are not?",
     "applies": _applies_spec_links, "svg": _svg_spec_links, "text": _text_spec_links},
    {"id": "spec-drift", "dimension": "Specs", "section": "Spec consistency",
     "question": "How far has the code moved since each spec was locked?",
     "applies": _applies_spec_drift, "svg": _svg_spec_drift, "text": _text_spec_drift},
]
DIAGRAM_IDS = [k["id"] for k in DIAGRAMS]


def diagram_status(d):
    """One row per kind: applies, suggested, reason. Pure function of the facts."""
    rows = []
    for k in DIAGRAMS:
        applies, reason = k["applies"](d)
        dim = _status(d, k["dimension"])
        suggested = applies and (k.get("structural") or dim in ("gap", "stale", "unknown", "none"))
        rows.append({"id": k["id"], "question": k["question"], "applies": applies,
                     "suggested": suggested, "reason": reason, "dimension": k["dimension"],
                     "dimension_status": dim})
    return rows


# ── report blocks (shared by Markdown and HTML) ───────────────────────────

def build_blocks(d, selected=()):
    """Tables and text for every section; diagrams only for ids in `selected`."""
    g, sp, dep = d["git"], d["specs"], d["deploy"]
    mods = d["modules"]
    chosen = [k for k in DIAGRAMS if k["id"] in selected]

    applies = {r["id"]: r["applies"] for r in diagram_status(d)}

    def emit(section):
        # Every selected kind is drawn here or reported under "Requested but not
        # drawn". Section names come from each kind's "section" field.
        for k in chosen:
            if k["section"] == section and applies[k["id"]]:
                fallback = f'{k.get("question", "diagram")} (no text form)'
                blocks.append(("svg", k["svg"](d),
                               k["text"](d) if "text" in k else fallback))


    blocks = [
        ("h1", f"Codebase status: {d['name']}"),
        ("p", f"Commit {g['head'] or 'unknown'} on {g['branch'] or 'unknown'} · "
              f"{g['dirty_files']} uncommitted file(s) · generated {d['generated_at']}. "
              "Facts come from files and existing coverage reports. No tests were run."),
        ("h2", "Summary"),
        ("table", ["Dimension", "Status", "Detail"], summary_rows(d)),
        ("h2", "Architecture"),
        ("p", "Modules are top-level directories, or the second level under src, internal, "
              "pkg, packages, apps, lib, cmd, services. Edges count imports between modules "
              "(Go module-local imports; JS/TS relative imports)."),
    ]
    if d["edges"]:
        emit("Architecture")
        drawn_modules = len({e["from"] for e in d["edges"]} | {e["to"] for e in d["edges"]})
        more_mods, more_edges = max(0, drawn_modules - 24), max(0, len(d["edges"]) - 40)
        if more_mods or more_edges:
            blocks.append(("p", f"Truncated: {more_mods} module(s), {more_edges} edge(s) not drawn."))
    else:
        blocks.append(("p", "No cross-module imports detected."))

    blocks += [
        ("h2", "Implementation status"),
        ("table", ["Module", "Code files", "Lines", "Test files", "Test cases", "Line coverage"],
         [[m["name"], m["files"], m["lines"], m["test_files"], m["tests"],
           f'{m["coverage"]["pct"]}%' if m["coverage"] else "—"] for m in mods]),
    ]
    # emit() is keyed on the section header, so a kind in ANY section is drawn.
    emit("Implementation status")
    blocks.append(("h2", "Test coverage"))
    if any(m["tests"] for m in mods) or any(m["coverage"] for m in mods):
        emit("Test coverage")
    else:
        blocks.append(("p", "No test cases or coverage detected."))

    blocks.append(("h2", "Deployment"))
    if dep["workflows"]:
        emit("Deployment")
    else:
        blocks.append(("p", "No CI workflow under .github/workflows/."))
    if dep["artifacts"]:
        blocks.append(("list", [f"`{a}`" for a in dep["artifacts"]]
                       + ([f"{dep['terraform_files']} Terraform file(s)"] if dep["terraform_files"] else [])))

    blocks.append(("h2", "Spec consistency"))
    if sp["docs"]:
        blocks.append(("table", ["Doc", "Lock", "Commits since lock", "IDs", "Missing paths"],
                       [[doc["path"],
                         f'{doc["lock"]["sha"]} {doc["lock"]["date"]}' if doc["lock"] else "unlocked",
                         "—" if doc["commits_since_lock"] is None else doc["commits_since_lock"],
                         len(doc["ids"]), len(doc["missing_paths"])] for doc in sp["docs"]]))
        emit("Spec consistency")
        if sp["unlinked"]:
            blocks.append(("p", f"Unlinked IDs (no test or code mentions them): {len(sp['unlinked'])}"))
            blocks.append(("list", [f"`{i}`" for i in sp["unlinked"][:50]]))
        if sp["referenced_not_in_spec"]:
            blocks.append(("p", "IDs in code but in no spec doc:"))
            blocks.append(("list", [f"`{i}`" for i in sp["referenced_not_in_spec"][:50]]))
        miss = [(doc["path"], p) for doc in sp["docs"] for p in doc["missing_paths"]]
        if miss:
            blocks.append(("p", "Paths named in specs that do not exist:"))
            blocks.append(("list", [f"{doc}: `{p}`" for doc, p in miss[:50]]))
    else:
        blocks.append(("p", "No spec docs found."))

    # The no-miss rule: every applicable diagram that was not drawn is listed,
    # with the flag that draws it.
    unseen = [r for r in diagram_status(d) if r["applies"] and r["id"] not in selected]
    blocks.append(("h2", "Diagrams available"))
    if unseen:
        blocks.append(("p", "Applicable diagrams not drawn. Add any with `--diagram <id>`:"))
        blocks.append(("list", [f'`{r["id"]}`{" (suggested)" if r["suggested"] else ""}: {r["question"]}'
                                for r in unseen]))
        blocks.append(("p", "Diagrams are inline SVG, so they appear in the HTML report: "
                            "`--html OUT --diagram <id>`."))
    else:
        blocks.append(("p", "No further diagrams apply to this repo."))

    # A requested kind that does not apply is said, not dropped.
    facts = {r["id"]: r for r in diagram_status(d)}
    skipped = [i for i in selected if not facts[i]["applies"]]
    if skipped:
        blocks.append(("h2", "Requested but not drawn"))
        blocks.append(("list", [f"`{i}`: {facts[i]['reason']}" for i in skipped]))

    blocks.append(("h2", "Diagnostics"))
    blocks.append(("list", d["diagnostics"] or ["none"]))
    return blocks


def list_diagrams_text(d):
    rows = diagram_status(d)
    width = max(len(r["id"]) for r in rows)
    out = [f"{'id'.ljust(width)}  applies  suggested  question  (why)"]
    for r in rows:
        out.append(f"{r['id'].ljust(width)}  {'yes' if r['applies'] else 'no ':7}  "
                   f"{'yes' if r['suggested'] else 'no ':9}  {r['question']}  ({r['reason']})")
    sugg = [r["id"] for r in rows if r["suggested"]]
    out.append("")
    out.append("Suggested: " + (", ".join(sugg) if sugg else "none"))
    out.append("Draw with: survey.py <repo> --md --diagram <id> [--diagram <id> ...]")
    return "\n".join(out)


# ── renderers ─────────────────────────────────────────────────────────────

def md_cell(v):
    return str(v).replace("|", "\\|").replace("\n", " ")


def render_md(blocks):
    out = []
    for b in blocks:
        kind = b[0]
        if kind == "h1":
            out.append(f"# {b[1]}\n")
        elif kind == "h2":
            out.append(f"\n## {b[1]}\n")
        elif kind == "p":
            out.append(b[1] + "\n")
        elif kind == "table":
            hdr, rows = b[1], b[2]
            out.append("| " + " | ".join(hdr) + " |")
            out.append("|" + "---|" * len(hdr))
            for r in rows:
                out.append("| " + " | ".join(md_cell(c) for c in r) + " |")
            out.append("")
        elif kind == "svg":
            out.append("_diagram: in the HTML report (`--html OUT`)_\n")
        elif kind == "list":
            out.extend(f"- {item}" for item in b[1])
            out.append("")
    return "\n".join(out)


def esc_inline(s):
    # Backticks become <code>; everything else is escaped.
    parts = str(s).split("`")
    return "".join(html.escape(p) if i % 2 == 0 else f"<code>{html.escape(p)}</code>"
                   for i, p in enumerate(parts))


TEMPLATE_PATH = pathlib.Path(
    os.environ.get("SURVEY_TEMPLATE")
    or pathlib.Path(__file__).resolve().parent.parent / "assets/report-template.html")


def load_template():
    try:
        return TEMPLATE_PATH.read_text(encoding="utf-8")
    except OSError as e:
        raise SystemExit(f"survey: cannot read the report template at {TEMPLATE_PATH}: {e}")


def _payload_id(n):
    return f"payload-{n}"


def payload(pre_id, text):
    """Hidden text a copy button reads. Kept out of the attribute to avoid escaping."""
    return f'<pre class="payload" id="{pre_id}">{html.escape(text)}</pre>'


def copy_button(pre_id, label="Copy"):
    return f'<button class="copy" data-payload="{pre_id}" type="button">{label}</button>'


def _group_sections(blocks):
    """Split blocks after the header into (title, [content blocks]) sections."""
    cut = next((i for i, b in enumerate(blocks) if b[0] == "h2"), len(blocks))
    header, rest = blocks[:cut], blocks[cut:]
    sections, cur = [], None
    for b in rest:
        if b[0] == "h2":
            cur = (b[1], [])
            sections.append(cur)
        elif cur is not None:
            cur[1].append(b)
    return header, sections


def render_html(blocks):
    """Wrap each section in a copy button carrying its Markdown form."""
    title = next((b[1] for b in blocks if b[0] == "h1"), "Codebase status")
    header, sections = _group_sections(blocks)
    out, n = [], 0

    for b in header:
        if b[0] == "h1":
            out.append(f"<h1>{html.escape(b[1])}</h1>")
        elif b[0] == "p":
            out.append(f"<p>{esc_inline(b[1])}</p>")

    for sec_title, content in sections:
        pid = _payload_id(n)
        n += 1
        body = []
        for b in content:
            kind = b[0]
            if kind == "p":
                body.append(f"<p>{esc_inline(b[1])}</p>")
            elif kind == "table":
                head = "".join(f"<th>{html.escape(str(h))}</th>" for h in b[1])
                rows = "".join("<tr>" + "".join(f"<td>{esc_inline(c)}</td>" for c in r) + "</tr>"
                               for r in b[2])
                body.append(f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>")
            elif kind == "list":
                items = "".join(f"<li>{esc_inline(i)}</li>" for i in b[1])
                body.append(f"<ul>{items}</ul>")
            elif kind == "svg":
                label = re.search(r'aria-label="([^"]*)"', b[1])
                label = html.escape(label.group(1)) if label else "diagram"
                text = (b[2] if len(b) > 2 else "").strip()
                fpid = _payload_id(n) if text else None
                n += 1 if text else 0
                # The SVG carries its own title, so the caption is only the button.
                body.append((payload(fpid, text) if text else "")
                            + '<figure class="diagram">'
                            + f'<div class="fig-head">{copy_button(fpid) if text else ""}</div>'
                            + f"{b[1]}</figure>")
        md = render_md(content).strip()
        head = f"<h2>{html.escape(sec_title)}</h2>"
        if md:
            out.append(f'<section class="block">{payload(pid, md)}'
                       f'<div class="sec-head">{head}{copy_button(pid)}</div>'
                       + "".join(body) + "</section>")
        else:
            out.append(f'<section class="block"><div class="sec-head">{head}</div>'
                       + "".join(body) + "</section>")

    return load_template().replace("{{title}}", html.escape(title)).replace("{{body}}", "\n".join(out))


# ── main ──────────────────────────────────────────────────────────────────

def main(argv=None):
    ap = argparse.ArgumentParser(description="Survey a repo's implementation, tests, deployment and specs.")
    ap.add_argument("repo", nargs="?", default=".", help="repo root (default: cwd)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--md", action="store_true", help="print a Markdown report (tables only)")
    mode.add_argument("--html", metavar="OUT",
                      help="write a standalone HTML report with inline SVG diagrams")
    mode.add_argument("--list-diagrams", action="store_true",
                      help="list diagram kinds, which apply to this repo, and suggestions")
    ap.add_argument("--diagram", action="append", default=[], metavar="ID",
                    help=f"draw this diagram (repeatable). ids: {', '.join(DIAGRAM_IDS)}")
    a = ap.parse_args(argv)

    root = pathlib.Path(a.repo).resolve()
    if not root.is_dir():
        print(f"survey: not a directory: {root}", file=sys.stderr)
        return 2
    bad = [i for i in a.diagram if i not in DIAGRAM_IDS]
    if bad:
        print(f"survey: unknown diagram id(s): {', '.join(bad)}. "
              f"valid: {', '.join(DIAGRAM_IDS)}", file=sys.stderr)
        return 2
    if a.diagram and not a.html:
        print("survey: --diagram needs --html OUT (diagrams are inline SVG in HTML)",
              file=sys.stderr)
        return 2

    data = collect(root)
    if a.list_diagrams:
        print(list_diagrams_text(data))
    elif a.html:
        pathlib.Path(a.html).write_text(render_html(build_blocks(data, a.diagram)), encoding="utf-8")
        print(f"survey: wrote {a.html}", file=sys.stderr)
    elif a.md:
        print(render_md(build_blocks(data, a.diagram)))
    else:
        print(json.dumps(data, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
