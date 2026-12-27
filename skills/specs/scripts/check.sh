#!/usr/bin/env bash
#
# check.sh — verify a spec doc is section-complete against its ladder.
#
# Usage:
#   check.sh <doc> --type <spec|system-design|architecture>
#   check.sh --list --type <spec>
#
# The ladder in references/<type>.md is the ONLY definition of the required
# sections: each rung's bold title is the doc's header. This script restates none
# of them, so adding a rung to the ladder adds a requirement here for free and
# the two can never drift. The readable ladders in that directory are the whole
# list of types; this script names no type of its own.
#
# A header matches its rung either verbatim (`## Problem & who breaks`) or with a
# rung-number prefix (`## R1 Problem & who breaks`), which older docs in this repo
# use. A section counts as complete when it holds at least one non-blank line; an
# explicit `N/A: <why>` is a complete section by design — absence is the only gap.
#
# For --type spec, after the ladder sections are present, specdoc.py checks
# claim blocks, coverage, pointed-section SHA-256, and Recheck and resolution
# records. Those rules live in specdoc.py, not in a second section list here.
#
# This is what replaces asking the user to proofread the drafted doc: the human
# signs the decisions, the script signs the document.
#
# Exit: 0 every section present and non-empty
#       1 one or more gaps (each named on stdout)
#       2 usage or read error, or a ladder that parses to no rungs

set -euo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LADDER_DIR="$SELF_DIR/../references"

# One definition of the usage text. Errors print it on stderr and exit 2;
# --help prints it on stdout and exits 0, because help is an answer.
usage() {
  local fd=2 code=2
  [ "${1:-}" = help ] && { fd=1; code=0; }
  cat >&"$fd" <<'USAGE'
check.sh — verify a spec doc is section-complete against its ladder.

  check.sh <doc> --type <spec|system-design|architecture>
  check.sh --list --type <spec>

The ladder in references/<type>.md defines the required sections; each rung's
bold title is the doc's header. Exit 0 complete, 1 gaps, 2 usage/read error.
USAGE
  exit "$code"
}

DOC=''
TYPE=''
LIST=0

while [ $# -gt 0 ]; do
  case "$1" in
    --type) [ $# -ge 2 ] || usage; TYPE="$2"; shift 2 ;;
    --list) LIST=1; shift ;;
    -h|--help) usage help ;;
    -*) echo "check.sh: unknown flag $1" >&2; usage ;;
    *) [ -z "$DOC" ] || usage; DOC="$1"; shift ;;
  esac
done

case "$TYPE" in
  */*|*..*) echo "check.sh: --type names a ladder, not a path (got '$TYPE')" >&2; exit 2 ;;
esac
TYPE="${TYPE:-spec}"
LADDER="$LADDER_DIR/$TYPE.md"
if [ ! -r "$LADDER" ]; then
  types=''
  for f in "$LADDER_DIR"/*.md; do
    [ -r "$f" ] && types="$types ${f##*/}"
  done
  echo "check.sh: no ladder for --type '$TYPE' (have:${types:- none})" >&2
  exit 2
fi

if [ "$LIST" -eq 0 ]; then
  [ -n "$DOC" ] || usage
  [ -r "$DOC" ] || { echo "check.sh: doc not readable: $DOC" >&2; exit 2; }
fi

# One awk program, two modes. mode=list prints the ladder's titles; mode=check
# reads the ladder (ARGV[1]) then the doc, and reports gaps in END. A ladder that
# yields no rungs is a broken registry, never a complete doc: exiting 0 there
# would silently pass every doc.
MODE=check
set -- "$LADDER"
if [ "$LIST" -eq 1 ]; then MODE=list; else set -- "$LADDER" "$DOC"; fi

awk -v mode="$MODE" '
  FILENAME == ARGV[1] {
    if (match($0, /^[0-9]+\. \*\*[^*]+\*\*/)) {
      t = $0; sub(/^[0-9]+\. \*\*/, "", t); sub(/\*\*.*$/, "", t)
      nt++; title[nt] = t
      if (mode == "list") print t
    }
    next
  }
  /^##[ \t]/ {
    h = $0; sub(/^##[ \t]*/, "", h); sub(/[ \t]+$/, "", h)
    if (h ~ /^R[0-9]+ /) h = substr(h, index(h, " ") + 1)
    cur = 0
    for (i = 1; i <= nt; i++) if (h == title[i]) { cur = i; found[i] = 1 }
    next
  }
  cur && $0 ~ /[^ \t]/ { content[cur] = 1 }
  END {
    if (nt == 0) {
      printf "check.sh: ladder has no rungs: %s\n", ARGV[1] > "/dev/stderr"
      exit 2
    }
    if (mode == "list") exit 0
    bad = 0
    for (i = 1; i <= nt; i++) {
      if (!found[i])        { printf "MISSING  %s\n", title[i]; bad++ }
      else if (!content[i]) { printf "EMPTY    %s\n", title[i]; bad++ }
    }
    printf "%s: %d sections required, %d gap(s)\n", (bad ? "INCOMPLETE" : "OK"), nt, bad
    exit (bad ? 1 : 0)
  }
' "$@" || status=$?
status=${status:-0}

if [ "$LIST" -eq 0 ] && [ "$TYPE" = spec ] && [ "$status" -eq 0 ]; then
  python3 "$SELF_DIR/specdoc.py" check "$DOC" --root "$(pwd -P)"
  exit $?
fi
exit "$status"
