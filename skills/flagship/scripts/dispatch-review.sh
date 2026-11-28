#!/usr/bin/env bash
#
# dispatch-review.sh — run review rounds: ask `fs plan` which round is ready, run
# the command it prints, then reap the round once fs shows a verdict.
#
# The decision is not made here. `fs plan` derives it from rows — a review whose
# developer has reported a tree and that no reviewer has answered — and this script
# only carries that answer out. A second opinion about which review needs a reviewer
# is how the two disagree, and a coordinator that disagrees with fs starts a second
# agent on work that is already moving.
#
# What it does not do, because fs does it: mint the session id, make the review
# checkout (fs dispatch --worktree: at the commit the developer reported, never one
# this script chooses), write the prompt, write the launch row, decide whether a
# pane is still a worker, and remove a checkout it made. Every one of those used to
# live here, and each copy was a place to drift.
#
# A round:
#   1. `fs plan --project P` → every step whose state is `review-ready`.
#   2. Run each command it printed, as printed.
#   3. Wait until each review leaves `working`: closed, a verdict, or the gate.
#   4. `fs reap --project P` — closes the panes whose round ended and removes the
#      checkouts fs made. A reviewer still working is never closed, however long its
#      checks run, and neither is a pane fs has no launch row for.
#
# Success is the verdict in fs, not the spawn and not the claim. A reviewer that
# never claims, or claims and lets its lease lapse, leaves the task open: that is
# reported as no verdict, and the next round starts from the same `review-ready`.
#
# Usage:
#   dispatch-review.sh --project demo --dry-run        # what would be dispatched
#   dispatch-review.sh --project demo                  # one round, now
#   dispatch-review.sh --project demo --watch 60       # a round every 60 s, until stopped
#
# Flags:
#   --project P    required — the fs project scope to dispatch in
#   --kind K       agent kind for the pane (default: pi; claude | codex also work)
#   --wait SECONDS how long to wait for a verdict before reaping anyway (default: 600)
#   --poll SECONDS how often to ask fs (default: 5)
#   --watch SECONDS run a round every SECONDS (not with --dry-run)
#   --dry-run      print the plan's commands, spawn nothing, change nothing
#
# Exit: 0 every dispatched reviewer reached a verdict · 1 refused, or a reviewer gave
# none within --wait. With --watch the exit code is not used: it runs until stopped.

set -euo pipefail

PROJECT=""
KIND="pi"
WAIT_S=600
POLL_S=5
WATCH_S=0
DRY_RUN=0
FAILED=0

die() { printf 'dispatch-review: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --project) PROJECT="${2:-}"; shift 2 ;;
    --kind)    KIND="${2:-}";    shift 2 ;;
    --wait)    WAIT_S="${2:-}";  shift 2 ;;
    --poll)    POLL_S="${2:-}";  shift 2 ;;
    --watch)   WATCH_S="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    # Both used to select the tree a reviewer reads. fs decides that now: the
    # checkout is made at the commit the developer reported, because the party
    # under review must not choose what it is measured against.
    --commit|--cwd)
      die "$1 is gone: fs dispatch --worktree makes the review checkout at the developer's dev-done commit" ;;
    -h|--help) sed -n '2,/^set -euo/p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown flag: $1" ;;
  esac
done

[ -n "$PROJECT" ] || die "--project is required"
FS="$(command -v fs)" || die "fs is not on PATH"
if [ "$DRY_RUN" -eq 0 ] && [ "${HERDR_ENV:-}" != "1" ]; then
  die "not inside herdr (HERDR_ENV != 1); read the same state with: fs plan --project $PROJECT --format table"
fi
if [ "$WATCH_S" -ne 0 ] && [ "$DRY_RUN" -eq 1 ]; then
  die "--dry-run does not watch"
fi

# ready prints one TSV row per review fs says is ready: task, and the command that
# advances it, exactly as fs printed it.
ready() {
  "$FS" plan --project "$PROJECT" --format json \
    | jq -r '.data.steps[] | select(.state == "review-ready") | [.task, .command] | @tsv'
}

# state prints a task's plan state, or empty when the task has no step — which is
# what a closed task looks like.
state() { # state <task>
  "$FS" plan --project "$PROJECT" --format json \
    | jq -r --arg t "$1" '[.data.steps[] | select(.task == $t) | .state] | first // ""'
}

# await waits until a dispatched review leaves `working`. It returns the word to
# report: done, fail, refused, or none when the wait ran out with the work still
# unanswered. A reviewer that keeps writing keeps its step at `working`, so a long
# check is waited out rather than killed.
await() { # await <task>
  local task="$1" waited=0 s
  while :; do
    s="$(state "$task")" || return 1
    case "$s" in
      "")          printf 'done'; return 0 ;;
      needs-fix)   printf 'fail'; return 0 ;;
      gate-refused) printf 'refused'; return 0 ;;
    esac
    if [ "$waited" -ge "$WAIT_S" ]; then printf 'none'; return 0; fi
    sleep "$POLL_S"
    waited=$((waited + POLL_S))
  done
}

round() {
  local steps task command dispatched=0 verdict
  steps="$(ready)" || die "fs plan failed for project $PROJECT"
  if [ -z "$steps" ]; then
    printf 'nothing to review in %s: no round is ready for a reviewer\n' "$PROJECT"
    return 0
  fi

  # fd 3, not stdin: fs and jq run inside the loop and must not eat the list.
  local -a tasks=()
  while IFS=$'\t' read -r -u 3 task command; do
    [ -n "$task" ] || continue
    case "$command" in
      "fs dispatch "*) ;;
      *) die "refusing to run a command that is not an fs dispatch: $command" ;;
    esac
    if [ "$DRY_RUN" -eq 1 ]; then
      printf '[dry run] %s\n  %s --kind %s\n' "$task" "$command" "$KIND"
      continue
    fi
    printf 'dispatch %s\n' "$task"
    $command --kind "$KIND" >/dev/null
    tasks+=("$task")
    dispatched=$((dispatched + 1))
  done 3<<< "$steps"
  [ "$DRY_RUN" -eq 0 ] || return 0
  [ "$dispatched" -gt 0 ] || return 0

  for task in "${tasks[@]}"; do
    if ! verdict="$(await "$task")"; then
      printf 'FAILED %s: fs plan failed while waiting\n' "$task" >&2
      FAILED=1
      continue
    fi
    case "$verdict" in
      done)    printf 'closed  %s: reviewed and completed\n' "$task" ;;
      fail)    printf 'reviewed %s: failed; the developer implements the feedback, then reports dev-done\n' "$task" ;;
      refused) printf 'reviewed %s: the gate declined to close and named what is missing\n' "$task"; FAILED=1 ;;
      none)    printf 'FAILED  %s: no verdict within %ss; the task stays open for the next round\n' "$task" "$WAIT_S" >&2
               FAILED=1 ;;
    esac
  done

  # Whatever the verdict, the round's panes and checkouts are fs's to clear.
  "$FS" reap --project "$PROJECT" >/dev/null || printf 'reap refused for %s; the panes stay open\n' "$PROJECT" >&2
  return 0
}

if [ "$WATCH_S" -eq 0 ]; then
  round
  exit "$FAILED"
fi
while :; do
  printf '%s round\n' "$(date -u +%H:%M:%S)"
  round || true
  sleep "$WATCH_S"
done
