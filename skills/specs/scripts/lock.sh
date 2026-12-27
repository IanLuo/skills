#!/usr/bin/env bash
# lock.sh — stamp the specs lock marker and link contract.
#
#   lock.sh <doc> --type <spec|system-design|architecture> \
#           --upstream <docs> --referrers <docs> [--force] [--date YYYY-MM-DD] \
#           [--challenge-passed]
#
# Exit: 0 written, 1 refused, 2 usage error.

set -euo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

DOC=""
TYPE=""
UPSTREAM=""
REFERRERS=""
UPSTREAM_SET=0
REFERRERS_SET=0
FORCE=0
DATE=""
CHALLENGE=0

while [ $# -gt 0 ]; do
  case "$1" in
    --type) shift; TYPE="${1:-}"; shift ;;
    --upstream) shift; UPSTREAM="${1:-}"; UPSTREAM_SET=1; shift ;;
    --referrers) shift; REFERRERS="${1:-}"; REFERRERS_SET=1; shift ;;
    --force) FORCE=1; shift ;;
    --date) shift; DATE="${1:-}"; shift ;;
    --challenge-passed) CHALLENGE=1; shift ;;
    -h|--help)
      echo "Usage: lock.sh <doc> --type <spec|system-design|architecture> --upstream <docs> --referrers <docs> [--force] [--date YYYY-MM-DD] [--challenge-passed]"
      exit 0
      ;;
    -*) echo "lock: unknown option: $1" >&2; exit 2 ;;
    *)
      if [ -z "$DOC" ]; then DOC="$1"; else echo "lock: unexpected arg: $1" >&2; exit 2; fi
      shift
      ;;
  esac
done

[ -n "$DOC" ] || { echo "lock: <doc> is required" >&2; exit 2; }
[ -f "$DOC" ] || { echo "lock: $DOC is not a file" >&2; exit 2; }

case "$TYPE" in
  spec|system-design|architecture) ;;
  *) echo "lock: --type must be spec|system-design|architecture" >&2; exit 2 ;;
esac

[ "$UPSTREAM_SET" -eq 1 ] || { echo "lock: --upstream is required; pass \"none\" to say there is genuinely none" >&2; exit 2; }
[ "$REFERRERS_SET" -eq 1 ] || { echo "lock: --referrers is required; pass \"none\" to say there is genuinely none" >&2; exit 2; }
[ -n "$UPSTREAM" ] || { echo "lock: --upstream was given no value" >&2; exit 2; }
[ -n "$REFERRERS" ] || { echo "lock: --referrers was given no value" >&2; exit 2; }

if grep -qE '^<!-- specs:locked:' "$DOC" && [ "$FORCE" -ne 1 ]; then
  echo "lock: $DOC is already locked; pass --force to rotate" >&2
  exit 1
fi

if [ "$TYPE" = spec ]; then
  [ "$CHALLENGE" -eq 1 ] || { echo "lock: --challenge-passed is required for --type spec" >&2; exit 1; }
  bash "$SELF_DIR/check.sh" "$DOC" --type spec >/dev/null || {
    echo "lock: $DOC failed check.sh; refusing to lock" >&2
    exit 1
  }
fi

SHA="$(git rev-parse --short HEAD 2>/dev/null || true)"
[ -n "$SHA" ] || { echo "lock: not in a git repo (no HEAD)" >&2; exit 1; }
[ -n "$DATE" ] || DATE="$(date +%F)"

normalize() {
  printf '%s' "$1" | sed 's/|/,/g' | tr ',' '\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' | grep -v '^$' | paste -sd, - | sed 's/,/, /g'
}

UPSTREAM_NORM="$(normalize "$UPSTREAM")"
REFERRERS_NORM="$(normalize "$REFERRERS")"

BODY="$(mktemp)"
trap 'rm -f "$BODY"' EXIT

python3 - "$DOC" "$BODY" <<'PY'
import sys
src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().splitlines()
i = 0
if lines and lines[0].startswith("<!-- specs:locked:"):
    i = 1
    if i < len(lines) and lines[i] == "":
        i += 1
if i < len(lines) and lines[i] == "## Link contract":
    i += 1
    while i < len(lines) and (lines[i].startswith("- **") or lines[i] == ""):
        if lines[i] == "":
            i += 1
            break
        i += 1
open(dst, "w", encoding="utf-8").write("\n".join(lines[i:]).lstrip("\n") + ("\n" if lines[i:] else ""))
PY

{
  printf '<!-- specs:locked:%s %s type=%s -->\n\n' "$SHA" "$DATE" "$TYPE"
  printf '## Link contract\n'
  printf -- '- **upstream** (this doc relies on): %s\n' "$UPSTREAM_NORM"
  printf -- '- **referrers** (must cite this when they change): %s\n' "$REFERRERS_NORM"
  if [ -s "$BODY" ]; then
    printf '\n'
    cat "$BODY"
  fi
} > "$DOC"

echo "lock: $DOC locked @ $SHA ($DATE)"
echo "  type=$TYPE upstream=$UPSTREAM_NORM referrers=$REFERRERS_NORM"
