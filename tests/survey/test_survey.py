#!/usr/bin/env python3
"""
test_survey.py — behaviour tests for codebase-status's survey.py.

Builds a throwaway git repo with a Go module, a TypeScript module, tests, an lcov
report, a CI workflow, and a locked spec. Asserts the facts survey.py reports.

Covers:
  1. module grouping and cross-module import edges (Go module-local, JS relative)
  2. test-case counting for Go, Jest-style and Python tests
  3. lcov coverage parsed per module, with a total
  4. CI workflow triggers and deploy targets
  5. spec lock marker, spec IDs linked to code/tests, unlinked IDs
  6. a spec path that does not exist is reported; one that resolves from the
     doc's own folder is not
  7. a skill reference under skills/ is not treated as a project spec
  8. --html output: self-contained (no script/cdn), inline SVG that parses as XML,
     `--md` carries tables only
  8e. the page is self-contained (opens from file://) and each section and diagram
      has a copy button with a plain-text payload
  8d. geometry: every element inside its viewBox, one arrow per import edge,
      flow rows keep label and sub-line apart
  8b. diagram selection: --diagram draws only the named kind, requested-but-inapplicable
      kinds are named and draw nothing, bad ids exit 2
  9. bad repo argument exits 2

Usage: python3 tests/survey/test_survey.py     (run from anywhere)
Exit: 0 all pass, 1 any fail. Prints one line per check, FAIL lines on failure.
"""

import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SURVEY = ROOT / "skills/codebase-status/scripts/survey.py"

PASS, FAILS = 0, []


def check(name, cond, detail=""):
    global PASS
    if cond:
        PASS += 1
        print(f"  ok   {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name}: {detail}")


def write(path: pathlib.Path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                        "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"})


def build_repo(repo: pathlib.Path):
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "-b", "main")
    write(repo / "go.mod", "module example.com/app\n\ngo 1.22\n")
    write(repo / "internal/store/store.go",
          'package store\n\n// AC-1 storage\nfunc Save() {}\n')
    write(repo / "internal/store/store_test.go",
          'package store\n\nimport "testing"\n\n'
          'func TestSave(t *testing.T) {}\nfunc TestLoad(t *testing.T) {}\n')
    write(repo / "cmd/main.go",
          'package main\n\nimport "example.com/app/internal/store"\n\n'
          'func main() { store.Save() }\n')
    write(repo / "packages/web/src/app.ts",
          "import { render } from './view';\nexport const app = render;\n")
    write(repo / "packages/web/src/view.ts", "export function render() { return 1; }\n")
    write(repo / "packages/web/src/app.test.ts",
          "it('renders AC-2 page', () => {});\n"
          "test('boots', () => {});\n")
    write(repo / ".github/workflows/ci.yml",
          "name: ci\non:\n  push:\n  pull_request:\njobs:\n  test:\n    runs-on: ubuntu\n"
          "    steps:\n      - run: go test ./...\n  deploy:\n    runs-on: ubuntu\n"
          "    steps:\n      - run: fly deploy\n")
    write(repo / "coverage/lcov.info",
          "SF:internal/store/store.go\nLF:10\nLH:8\nend_of_record\n"
          "SF:packages/web/src/view.ts\nLF:4\nLH:4\nend_of_record\n")
    write(repo / ".agents/specs/app.md",
          "# App\n\n<!-- specs:locked:abc1234 2026-01-01 type=spec -->\n\n"
          "- AC-1 store saves data. See `internal/store/store.go`.\n"
          "- AC-2 page renders. See `packages/web/src/view.ts`.\n"
          "- AC-3 never built. See `internal/ghost/ghost.go`.\n"
          "- NFR-9 is referenced nowhere.\n"
          "- Helper: `../../README.md` exists from the spec folder.\n")
    write(repo / "skills/demo/references/spec.md",
          "# Spec\n\nAC-7 mentioned here. See `scripts/validate.py`.\n")
    write(repo / "cmd/extra_test.go", 'package main\n\nfunc TestExtra(t *testing.T) { _ = "AC-9" }\n')
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")


def load_survey():
    """Import survey.py as a module so builders can be exercised directly."""
    spec = importlib.util.spec_from_file_location("survey_under_test", SURVEY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def outside_viewbox(svg):
    """Geometry violations: a rect or text that falls outside its own viewBox."""
    ns = "{http://www.w3.org/2000/svg}"
    w, h = [float(v) for v in svg.get("viewBox").split()[2:]]
    bad = []
    for el in svg.iter():
        tag = el.tag.replace(ns, "")
        if tag == "rect":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            rw, rh = float(el.get("width", 0)), float(el.get("height", 0))
            if x < 0 or y < 0 or x + rw > w + 0.5 or y + rh > h + 0.5:
                bad.append(f"rect {x}+{rw} x {y}+{rh} outside {w}x{h}")
        elif tag == "text":
            x, y = float(el.get("x", 0)), float(el.get("y", 0))
            size = float(el.get("font-size", 12))
            est = len(el.text or "") * size * 0.55
            if el.get("text-anchor") == "middle":
                left, right = x - est / 2, x + est / 2
            else:
                left, right = x, x + est
            if left < -1 or right > w + 1 or y < 0 or y > h:
                bad.append(f"text {el.text!r} spans {left:.0f}..{right:.0f}, viewBox w={w}")
    return bad


SVG_RE = re.compile(r"<svg\b.*?</svg>", re.S)


def svgs_in(text):
    """Inline SVGs in a report, each parsed as XML (raises if malformed)."""
    return [ET.fromstring(m) for m in SVG_RE.findall(text)]


def survey(repo, *args):
    p = subprocess.run([sys.executable, str(SURVEY), str(repo), *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="survey-test-"))
    try:
        repo = tmp / "app"
        build_repo(repo)
        code, out, err = survey(repo)
        check("json mode exits 0", code == 0, err)
        d = json.loads(out)

        # ── 1. modules and edges ─────────────────────────────────────────
        mods = {m["name"]: m for m in d["modules"]}
        check("go module-local dirs form modules", "internal/store" in mods and "cmd" in mods,
              sorted(mods))
        check("packages/<x> groups at second level", "packages/web" in mods, sorted(mods))
        edges = {(e["from"], e["to"]): e["count"] for e in d["edges"]}
        check("go import becomes an edge cmd -> internal/store",
              edges.get(("cmd", "internal/store")) == 1, edges)
        check("relative JS import stays inside its module (no self-edge)",
              ("packages/web", "packages/web") not in edges, edges)

        # ── 2. tests ─────────────────────────────────────────────────────
        st = mods["internal/store"]
        check("go Test funcs counted", st["tests"] == 2, st)
        check("jest-style it/test counted", mods["packages/web"]["tests"] == 2, mods["packages/web"])
        check("test files are not counted as code files",
              st["files"] == 1 and st["test_files"] == 1, st)

        # ── 3. coverage ──────────────────────────────────────────────────
        cov = d["coverage"]
        check("lcov source detected", any(s["format"] == "lcov" for s in cov["sources"]),
              cov["sources"])
        check("per-module line coverage from lcov",
              st["coverage"] and st["coverage"]["pct"] == 80.0, st["coverage"])
        check("total coverage across modules",
              cov["total"] and cov["total"]["pct"] == 85.7, cov["total"])
        check("uncovered modules report null coverage", mods["cmd"]["coverage"] is None,
              mods["cmd"])

        # ── 4. deployment ────────────────────────────────────────────────
        wf = d["deploy"]["workflows"]
        check("one workflow found", len(wf) == 1, wf)
        check("workflow triggers read from on:", wf and set(wf[0]["triggers"]) == {"pull_request", "push"},
              wf and wf[0]["triggers"])
        check("deploy target found (fly deploy)",
              wf and "fly deploy" in wf[0]["deploy_targets"], wf and wf[0]["deploy_targets"])

        # ── 5. spec IDs ──────────────────────────────────────────────────
        docs = {x["path"]: x for x in d["specs"]["docs"]}
        app = docs.get(".agents/specs/app.md")
        check("locked spec found with lock sha", app and app["lock"]
              and app["lock"]["sha"] == "abc1234", app)
        ids = d["specs"]["ids"]
        check("AC-1 linked by code", ids.get("AC-1", {}).get("linked") is True, ids.get("AC-1"))
        check("AC-2 linked by a test name", ids.get("AC-2", {}).get("linked") is True,
              ids.get("AC-2"))
        check("AC-3 unlinked (named in spec, in no code)",
              "AC-3" in d["specs"]["unlinked"], d["specs"]["unlinked"])
        check("NFR-9 unlinked", "NFR-9" in d["specs"]["unlinked"], d["specs"]["unlinked"])
        check("AC-9 in code but not in any spec",
              "AC-9" in d["specs"]["referenced_not_in_spec"],
              d["specs"]["referenced_not_in_spec"])
        check("AC-7 from a skill reference is not a project spec",
              "AC-7" not in ids and "AC-7" not in d["specs"]["referenced_not_in_spec"],
              ids.get("AC-7"))

        # ── 6. missing paths ─────────────────────────────────────────────
        miss = app["missing_paths"] if app else None
        check("missing code path reported", miss and "internal/ghost/ghost.go" in miss, miss)
        check("existing code path not reported",
              miss is not None and "internal/store/store.go" not in miss, miss)
        check("path resolved from the doc's own folder is not reported",
              miss is not None and "../../README.md" not in miss, miss)

        # ── 7. skill references excluded ─────────────────────────────────
        check("skills/ reference is not in spec docs",
              "skills/demo/references/spec.md" not in docs, list(docs))

        # ── 8. markdown and html ──────────────────────────────────────
        code, md, _ = survey(repo, "--md")
        check("--md exits 0", code == 0)
        check("--md has summary table", "| Dimension | Status | Detail |" in md)
        check("--md emits no diagram markup", "<svg" not in md and "mermaid" not in md.lower(),
              md[:200])
        check("--md points at the HTML report for diagrams",
              "HTML report" in md, md[-500:])

        html_out = tmp / "report.html"
        code, _, err = survey(repo, "--html", str(html_out), "--diagram", "architecture")
        check("--html writes a file", code == 0 and html_out.exists(), err)
        page = html_out.read_text()
        check("--html has no mermaid and no cdn reference",
              "mermaid" not in page.lower() and "cdn" not in page.lower(), "")
        one_svg = svgs_in(page)
        check("--html embeds exactly the requested diagram", len(one_svg) == 1, len(one_svg))
        check("svg is well-formed XML with a viewBox and a label",
              one_svg and one_svg[0].get("viewBox") and one_svg[0].get("aria-label"),
              one_svg[0].attrib if one_svg else "none")

        # every kind, on a repo that has data for most of them
        all_out = tmp / "all.html"
        kinds = ["architecture", "test-distribution", "coverage-by-module",
                 "deploy-pipeline", "spec-links"]
        code, _, err = survey(repo, "--html", str(all_out),
                              *[a for k in kinds for a in ("--diagram", k)])
        page = all_out.read_text()
        roots = svgs_in(page)
        check("every requested kind yields a well-formed svg", code == 0 and len(roots) == len(kinds),
              f"{len(roots)}/{len(kinds)} {err}")
        check("all svgs parse as XML", all(r.get("viewBox") for r in roots), "")

        # geometry, not just presence: one bar per module that has tests
        pie = next((r for r in roots if "Test cases" in (r.get("aria-label") or "")), None)
        bars = ET.tostring(pie, encoding="unicode").count('rx="3"') if pie is not None else -1
        with_tests = sum(1 for m in d["modules"] if m["tests"])
        check("bar chart draws one bar per module with tests", bars == with_tests,
              f"bars={bars} expected={with_tests}")

        # a module below 50% coverage is coloured as a gap, one at/above 80% as ok
        cov = next((r for r in roots if "coverage" in (r.get("aria-label") or "").lower()), None)
        cov_xml = ET.tostring(cov, encoding="unicode") if cov is not None else ""
        check("coverage bar chart uses the ok colour for an 80% module",
              "#d3f9d8" in cov_xml, cov_xml[:200])
        check("coverage bar chart has no red bar when nothing is under 50%",
              "#ffe3e3" not in cov_xml, cov_xml[:200])

        # ── 8b. diagram selection ────────────────────────────────────────
        code, md0, _ = survey(repo, "--md")
        check("default --md lists applicable diagrams not drawn",
              "## Diagrams available" in md0 and "`architecture`" in md0, md0[-400:])

        code, lst, _ = survey(repo, "--list-diagrams")
        check("--list-diagrams exits 0", code == 0, lst)
        check("--list-diagrams names every kind",
              all(i in lst for i in ["architecture", "test-distribution", "coverage-by-module",
                                     "deploy-pipeline", "spec-links", "spec-drift"]), lst)
        check("--list-diagrams marks spec-links suggested (fixture has an unlinked ID)",
              any(l.startswith("spec-links") and "yes" in l.split()[2:3] for l in lst.splitlines()), lst)

        one = tmp / "one.html"
        code, _, _ = survey(repo, "--html", str(one), "--diagram", "architecture")
        check("--diagram draws exactly one diagram", code == 0 and len(svgs_in(one.read_text())) == 1,
              len(svgs_in(one.read_text())) if one.exists() else "no file")

        two = tmp / "two.html"
        code, _, _ = survey(repo, "--html", str(two),
                            "--diagram", "architecture", "--diagram", "spec-links")
        check("repeated --diagram draws both", len(svgs_in(two.read_text())) == 2,
              len(svgs_in(two.read_text())) if two.exists() else "no file")

        na = tmp / "na.html"
        code, _, _ = survey(repo, "--html", str(na), "--diagram", "spec-drift")
        na_page = na.read_text()
        check("requested-but-inapplicable kind exits 0", code == 0, "")
        check("requested kind without data is named, not silently dropped",
              "Requested but not drawn" in na_page and "spec-drift" in na_page
              and "no locked doc with a known lock commit" in na_page, "")
        check("requested-but-inapplicable kind draws no diagram", len(svgs_in(na_page)) == 0,
              len(svgs_in(na_page)))

        code, _, err = survey(repo, "--html", str(tmp / "x.html"), "--diagram", "nope")
        check("unknown diagram id exits 2", code == 2 and "unknown diagram" in err, err)

        code, _, err = survey(repo, "--md", "--diagram", "architecture")
        check("--diagram with --md (no --html) exits 2", code == 2, err)

        # ── 8c. the registry is open ─────────────────────────────
        # A new kind is one DIAGRAMS entry: no other file changes.
        scratch = tmp / "ext"
        scratch.mkdir()
        NEW_ENTRY = """DIAGRAMS = [
    {"id": "module-count", "dimension": "Implementation", "section": "Implementation status",
     "question": "How many code files per module?",
     "applies": lambda d: (bool(d["modules"]), str(len(d["modules"])) + " module(s)"),
     "svg": lambda d: svg_bars("Files per module",
                               [(m["name"], m["files"], None) for m in d["modules"]])},"""
        extended = scratch / "survey_ext.py"
        extended.write_text(SURVEY.read_text().replace("DIAGRAMS = [", NEW_ENTRY, 1))
        p = subprocess.run([sys.executable, str(extended), str(repo), "--list-diagrams"],
                           capture_output=True, text=True)
        check("a new DIAGRAMS entry shows in --list-diagrams",
              p.returncode == 0 and "module-count" in p.stdout, p.stdout + p.stderr)
        ext_out = scratch / "ext.html"
        p = subprocess.run([sys.executable, str(extended), str(repo), "--html", str(ext_out),
                            "--diagram", "module-count"], capture_output=True, text=True,
                           env={**os.environ, "SURVEY_TEMPLATE": str(
                               ROOT / "skills/codebase-status/assets/report-template.html")})
        drawn = len(svgs_in(ext_out.read_text())) if ext_out.exists() else 0
        check("a new DIAGRAMS entry renders", p.returncode == 0 and drawn == 1,
              f"drawn={drawn} {p.stdout[-200:]} {p.stderr[-300:]}")

        # ── 8d. geometry ──────────────────────────────────────────────
        # These catch the two layout bugs the eye found: dropped edges and a node
        # cut off at the right edge.
        geo = tmp / "geo.html"
        code, _, _ = survey(repo, "--html", str(geo),
                            "--diagram", "architecture", "--diagram", "test-distribution",
                            "--diagram", "coverage-by-module", "--diagram", "deploy-pipeline",
                            "--diagram", "spec-links")
        roots = svgs_in(geo.read_text())
        bad = [msg for r in roots for msg in outside_viewbox(r)]
        check("no rect or text falls outside its viewBox", not bad, bad[:4])

        graph = next((r for r in roots if r.get("aria-label") == "Module imports"), None)
        ns = "{http://www.w3.org/2000/svg}"
        arrows = [e for e in graph.iter() if e.tag == ns + "path"
                  and "marker-end" in ET.tostring(e, encoding="unicode")] if graph is not None else []
        check("graph draws one arrow per import edge", graph is not None and len(arrows) == len(d["edges"]),
              f"arrows={len(arrows)} edges={len(d['edges'])}")

        flow = next((r for r in roots if "deploy targets" in (r.get("aria-label") or "")), None)
        flow_texts = [e.text for e in flow.iter() if e.tag == ns + "text"] if flow is not None else []
        check("flow row keeps the label and its sub-line apart",
              flow is not None and "trigger" in flow_texts and ".github/workflows/ci.yml" in flow_texts,
              flow_texts)

        # direct builder tests: a shape the fixture does not produce
        mod = load_survey()

        # a 6-deep chain needs 6 columns; a fixed width would cut the last one off
        chain = [f"m{i}|1 files" for i in range(6)]
        chain_edges = [(f"m{i}", f"m{i + 1}", 1) for i in range(5)]
        chain_svg = mod.svg_graph("chain", chain, chain_edges)
        check("graph widens to fit its columns (no node cut off)",
              not outside_viewbox(ET.fromstring(chain_svg)),
              outside_viewbox(ET.fromstring(chain_svg))[:3])
        check("graph draws one arrow per edge in a chain",
              ET.fromstring(chain_svg).get("viewBox") is not None
              and chain_svg.count("marker-end") == 5, chain_svg.count("marker-end"))

        # a flow box carries two lines; they must not share a baseline
        flow_svg = mod.svg_flow_rows("f", [[{"label": "on: push", "sub": "trigger"}]])
        ftree = ET.fromstring(flow_svg)
        ys = [float(e.get("y")) for e in ftree.iter()
              if e.tag.endswith("text") and (e.text or "") in ("on: push", "trigger")]
        box = next((e for e in ftree.iter() if e.tag.endswith("rect") and e.get("rx") == "6"), None)
        inside = False
        if box is not None and len(ys) == 2:
            top, bottom = float(box.get("y")), float(box.get("y")) + float(box.get("height"))
            inside = all(top + 8 <= y <= bottom - 3 for y in ys)
        check("flow row separates its label and sub-line", len(ys) == 2 and abs(ys[0] - ys[1]) >= 12,
              ys)
        check("flow row keeps both text lines inside their box", inside,
              f"ys={ys} box={(box.get('y'), box.get('height')) if box is not None else None}")

        # ── 8e. self-contained page and copy buttons ────────────────────
        tpl = ROOT / "skills/codebase-status/assets/report-template.html"
        check("report template exists as an asset", tpl.exists(), str(tpl))

        ca = tmp / "copy.html"
        code, _, _ = survey(repo, "--html", str(ca),
                            "--diagram", "architecture", "--diagram", "coverage-by-module")
        page = ca.read_text()
        sections = page.count('<section class="block">')
        figures = page.count('<figure class="diagram">')
        buttons = page.count('<button class="copy"')
        payloads = page.count('class="payload"')
        check("page has sections", sections >= 5, sections)
        pids = set(re.findall(r'class="payload" id="([^"]+)"', page))
        btns = set(re.findall(r'data-payload="([^"]+)"', page))
        check("every copy button targets a payload that exists", btns <= pids,
              f"orphan buttons: {sorted(btns - pids)}")
        check("every payload has exactly one copy button", pids == btns,
              f"unreachable payloads: {sorted(pids - btns)}")
        check("each diagram has its own copy button", figures == 2
              and page.count('<figure class="diagram">') == 2, figures)

        # no external resource: the page must open from file:// with no server
        for pat, what in [("<script src", "external script"), ("<link ", "external stylesheet"),
                          ("<img src", "image"), ("<iframe", "iframe")]:
            check(f"page has no {what}", pat not in page.lower(), pat)

        # payloads carry real text the agent can act on
        tree = ET.fromstring("<root>" + re.sub(r"^.*?<body>|</body>.*$", "", page, flags=re.S)
                             .replace("&nbsp;", " ") + "</root>")
        texts = [(el.get("id"), el.text or "") for el in tree.iter() if el.get("class") == "payload"]
        non_empty = [t for t in texts if len(t[1].strip()) > 0]
        check("no empty payload (no dead copy button)", len(non_empty) == len(texts),
              [t[0] for t in texts if len(t[1].strip()) == 0])
        joined = "\n".join(t[1] for t in texts)
        check("section payload is Markdown (summary table pastes as a table)",
              "| Dimension | Status | Detail |" in joined, joined[:200])
        check("diagram payload is the plain-text fact list",
              "internal/store" in joined and "(" in joined, joined[:300])

        # ── 9. usage ─────────────────────────────────────────────────────
        code, _, _ = survey(tmp / "does-not-exist")
        check("missing repo exits 2", code == 2, f"exit={code}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n  {PASS} passed, {len(FAILS)} failed")
    if FAILS:
        print(f"FAIL summary: {', '.join(FAILS)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
