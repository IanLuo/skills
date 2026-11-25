---
name: codebase-status
description: 'Survey a repository from its own files and report implementation, architecture, deployment, test coverage and spec consistency as tables, drawing only the diagram kinds you ask for. Use when asked for the status of a codebase or repo, what is implemented, which modules exist or how they import each other, what CI triggers or what gets deployed, test coverage or what is untested in a repo, or whether code matches its locked specs and goals. Literal triggers: "codebase status", "repo status", "implementation status", "test coverage status", "spec consistency", "what is untested". Runs --list-diagrams to say which kinds this repo has data for and which it suggests. Do NOT use to explain a concept, a diff, a flow or a layout with a picture (show-me), for per-goal verdicts from Observe (observe), to write or lock specs (specs), to review a diff against its spec (review-task), or to run the test suite (it reads reports only).'
metadata:
  audience: personal
  domain: tooling
---

# codebase-status

Give the user one picture of where a project stands. Every fact comes from the
repo's files and any coverage report already on disk. The skill never runs tests,
builds, or deploys.

## Run it

```bash
S=skills/codebase-status/scripts/survey.py
python3 $S <repo> --list-diagrams            # every kind: applies? suggested? why
python3 $S <repo> --md                       # tables only
python3 $S <repo> --html /tmp/status.html    # tables, no diagrams
python3 $S <repo> --html /tmp/status.html --diagram architecture --diagram spec-links
python3 $S <repo>                            # JSON facts
```

`<repo>` defaults to the cwd. Stdlib Python. It reads source files and coverage
reports (`lcov.info`, `coverage.out`, `coverage-summary.json`, `coverage.xml`).
No network calls.

**Diagrams are inline SVG, so they exist only in `--html`.** `--md` carries the
tables and points at the HTML report.

The page needs **no server**. It is one file with inline SVG, an inline script and
an inline stylesheet, so open it straight from disk (`open report.html`, or a
`file://` URL). Verified in Chromium: `file://` renders, has zero external
resources, and the copy buttons work (`isSecureContext` is true there).

**Copy buttons.** Every section and every diagram has one. A section copies its
Markdown; a diagram copies its plain-text fact list (edge list, per-module counts,
workflow → target), so a click pastes into an agent as text, not as an image.

**Styling lives in one asset file:** `assets/report-template.html` — CSS, the copy
handler, and the `{{title}}` / `{{body}}` placeholders. Change the look there, not
in `survey.py`. `SURVEY_TEMPLATE=/path/to/template.html` overrides it, which is how
a copied or vendored `survey.py` still finds a template.

## Diagram kinds

Never draw everything. Pick by the question asked. `--list-diagrams` is the source
of truth; it reports which kinds this repo has data for and which it suggests.

| id | Answers | Applies when |
|---|---|---|
| `architecture` | How do modules depend on each other? | two or more modules share an import edge |
| `test-distribution` | Where are the test cases concentrated? | at least one module has tests |
| `coverage-by-module` | Which modules have low line coverage? | a coverage report matches a module |
| `deploy-pipeline` | What triggers CI and what does it deploy? | a workflow exists under `.github/workflows/` |
| `spec-links` | Which spec IDs are linked to code or tests? | a locked doc names spec IDs |
| `spec-drift` | How far has code moved since each spec was locked? | a locked doc has a resolvable lock commit |

The list is open by design. A kind is one entry in `DIAGRAMS` in `survey.py`: an id,
the question, an `applies` check, and an SVG renderer. To add one, add an entry. Do
not hardcode a kind in the prose or in a test list — the registry is the one place.

A kind whose data is missing is reported under `Requested but not drawn`, never
dropped silently.

Three SVG builders cover the shapes: `svg_graph` (layered node-link, for imports),
`svg_bars` (horizontal bars, for counts and percentages) and `svg_flow_rows`
(stages with arrows, for pipelines). A new kind composes those, so it needs no new
drawing code.

## Workflow

1. Run `--md` on the target repo. Read the summary table first. It carries no
   diagrams.
2. Run `--list-diagrams`. Take the `suggested` rows — those are kinds whose
   dimension needs attention.
3. Choose by the user's question, not by what is suggested when they name a
   concern. Deploying → `deploy-pipeline`. Untested modules → `coverage-by-module`
   or `test-distribution`. Structure → `architecture`. Specs → `spec-links`,
   `spec-drift`.
4. If the user asked for the picture and named nothing, draw the suggested kinds
   (at most three) and offer the rest by id. Never draw all six.
5. Check `Diagnostics`. Report a gap in the input (no coverage report, no specs,
   Python imports unresolved) as a gap in the status, not as a fact about the code.
6. For a spec question, read `Spec consistency`. An "unlinked" ID means nothing in
   the code or tests mentions that ID. Report it. Do not infer the feature is
   missing.
7. Answer with the summary table plus the chosen diagrams. Quote the file paths and
   IDs the table gives you.

## What each section means

| Section | Source | Verdict meaning |
|---|---|---|
| Summary | all sections | `ok`, `gap`, `stale`, `unknown`, `none` — one per dimension |
| Architecture | import edges (Go module-local, JS/TS relative) | modules are top-level dirs, or the second level under `src`, `internal`, `packages`, `apps`, … |
| Implementation | file and line counts per module | counts, not completeness |
| Test coverage | test-case counts from source, line coverage from reports | `stale` = report older than HEAD; `unknown` = no report |
| Deployment | `.github/workflows/*.yml`, deploy artifacts | triggers and deploy commands read from workflow text |
| Spec consistency | locked docs, spec IDs, backticked paths | `unlinked` = ID named in no code or test; `missing path` = backticked path that resolves neither from repo root nor from the doc's folder |

## Rules

- **Report, do not repair.** A `gap` or `stale` line is a finding. Route fixes
  elsewhere: `dev-task` to close a gap, `specs` to re-lock a doc, `review-task` for
  a diff against its spec.
- **Coverage is never a pass.** A percentage says how many lines a test ran. It does
  not say the behaviour is right. For a goal-level verdict, use `observe`.
- **Test cases are an estimate.** The count matches Go `func Test…`, `it(`/`test(`,
  Python `def test_…`, JUnit `@Test`, and Gherkin `Scenario:`. A custom test helper
  (e.g. a `check()` function) is not counted. Say so when the count is 0 but tests
  exist.
- **Unknown is an answer.** A dimension with no input is `unknown` or `none`. Report
  that. Do not fill it from guesses.
- **Spec IDs are matched by name.** `AC-1`, `NFR-9` and the like. A feature that
  uses other words is invisible to this check.
- **Name the stale input.** If a coverage report is older than HEAD, say so and say
  the percentage may be out of date.

## Output to the user

- Lead with the summary table. One line per dimension.
- Add the diagrams the question needs. When the user names no concern, draw the
  suggested kinds only, and at most three.
- Always name the kinds you did not draw and what each answers, so the user can ask
  for more. That list is already in the report under `Diagrams available`.
- Put the report at a path the user can open (`--html`) — that is the only way to
  get the diagrams. Do not paste the full JSON. Tell the user the sections and
  diagrams each have a Copy button, so they can paste one back into the chat.
- Quote each figure with its source path. A figure with no source is a guess.

## Gaps this skill does not close

- Python, Rust, Java, and other languages get file counts but no import edges.
- Test-case counts for custom test helpers are not detected.
- Deployment is read from text. A workflow that calls a script which deploys is
  reported by the script's name, not by what the script does.
- Spec-to-code links use the ID names only. Prose that describes a feature with no ID
  is not linked.
