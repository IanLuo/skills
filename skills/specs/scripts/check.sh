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
# the two can never drift.
#
# A header matches its rung either verbatim (`## Problem & who breaks`) or with a
# rung-number prefix (`## R1 Problem & who breaks`), which older docs in this repo
# use. A section counts as complete when it holds at least one non-blank line; an
# explicit `N/A: <why>` is a complete section by design — absence is the only gap.
#
# This is what replaces asking the user to proofread the drafted doc: the human
# signs the decisions, the script signs the document.
#
# Exit: 0 every section present and non-empty
#       1 one or more gaps (each named on stdout)
#       2 usage or read error

set -uo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LADDER_DIR="$SELF_DIR/../references"

usage() {
  sed -n '3,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
  exit 2
}

DOC=''
TYPE=''
LIST=0

while [ $# -gt 0 ]; do
  case "$1" in
    --type) [ $# -ge 2 ] || usage; TYPE="$2"; shift 2 ;;
    --list) LIST=1; shift ;;
    -h|--help) usage ;;
    -*) echo "check.sh: unknown flag $1" >&2; usage ;;
    *) [ -z "$DOC" ] || usage; DOC="$1"; shift ;;
  esac
done

case "$TYPE" in
  ''|spec) LADDER="$LADDER_DIR/spec.md" ;;
  system-design) LADDER="$LADDER_DIR/system-design.md" ;;
  architecture) LADDER="$LADDER_DIR/architecture.md" ;;
  *) echo "check.sh: --type takes spec, system-design or architecture (got '$TYPE')" >&2; exit 2 ;;
esac

[ -r "$LADDER" ] || { echo "check.sh: ladder not readable: $LADDER" >&2; exit 2; }
if [ "$LIST" -eq 0 ]; then
  [ -n "$DOC" ] || usage
  [ -r "$DOC" ] || { echo "check.sh: doc not readable: $DOC" >&2; exit 2; }
fi

# One awk program, two modes. mode=list reads the ladder alone; mode=check reads
# the ladder (ARGV[1]) and then the doc, and reports gaps in END.
if [ "$LIST" -eq 1 ]; then
  awk -v mode=list '
    match($0, /^[0-9]+\. \*\*[^*]+\*\*/) {
      t = $0; sub(/^[0-9]+\. \*\*/, "", t); sub(/\*\*.*$/, "", t)
      print t
    }
  ' "$LADDER"
  exit 0
fi

awk -v mode=check '
  FILENAME == ARGV[1] {
    if (match($0, /^[0-9]+\. \*\*[^*]+\*\*/)) {
      t = $0; sub(/^[0-9]+\. \*\*/, "", t); sub(/\*\*.*$/, "", t)
      nt++; title[nt] = t
    }
    next
  }
  /^#/ {
    h = $0; sub(/^#+[ \t]*/, "", h); sub(/[ \t]+$/, "", h)
    if (h ~ /^R[0-9]+ /) h = substr(h, index(h, " ") + 1)
    cur = 0
    for (i = 1; i <= nt; i++) if (h == title[i]) { cur = i; found[i] = 1 }
    next
  }
  cur && $0 ~ /[^ \t]/ { content[cur] = 1 }
  END {
    bad = 0
    for (i = 1; i <= nt; i++) {
      if (!found[i])        { printf "MISSING  %s\n", title[i]; bad++ }
      else if (!content[i]) { printf "EMPTY    %s\n", title[i]; bad++ }
    }
    printf "%s: %d sections required, %d gap(s)\n", (bad ? "INCOMPLETE" : "OK"), nt, bad
    exit (bad ? 1 : 0)
  }
' "$LADDER" "$DOC"
