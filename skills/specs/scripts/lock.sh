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

DOC_DIR="$(dirname "$DOC")"

contract_entries() {
  printf '%s' "$1" | sed 's/|/,/g' | tr ',' '\n' |
    sed 's/^[[:space:]]*//;s/[[:space:]]*$//' | grep -v '^$' || true
}

check_contract() {
  local flag="$1" raw="$2" entries count entry
  entries="$(contract_entries "$raw")"
  if [ -z "$entries" ]; then
    echo "lock: $flag was given no value; use \"$flag none\" to say there is none" >&2
    return 1
  fi
  count="$(printf '%s\n' "$entries" | wc -l | tr -d ' ')"
  while IFS= read -r entry; do
    if [ "$entry" = none ]; then
      if [ "$count" -gt 1 ]; then
        echo "lock: $flag lists \"none\" beside other entries; \"none\" is the whole list" >&2
        return 1
      fi
      continue
    fi
    if [ -e "$entry" ] || [ -e "$DOC_DIR/$entry" ]; then
      continue
    fi
    echo "lock: $flag got \"$entry\", which names no doc that exists here" >&2
    return 1
  done <<< "$entries"
}

check_contract --upstream "$UPSTREAM" || exit 2
check_contract --referrers "$REFERRERS" || exit 2

MARKERS="$(python3 - "$DOC" <<'PY'
import re, sys
path = sys.argv[1]
fence = None
own = foreign = ""
for i, line in enumerate(open(path, encoding="utf-8"), 1):
    s = line.lstrip()
    if fence is None and (s.startswith("```") or s.startswith("~~~")):
        fence = s[0]
        continue
    if fence is not None:
        if s.startswith(fence * 3):
            fence = None
        continue
    if re.match(r"^<!-- specs:locked:[0-9a-f]+ [0-9-]+ type=", line):
        own = line.rstrip("\n")
    elif re.match(r"^<!-- [A-Za-z][A-Za-z0-9_-]*:locked:", line):
        foreign = line.rstrip("\n")
print(own)
print(foreign)
PY
)"
OWN_MARKER="$(printf '%s\n' "$MARKERS" | sed -n '1p')"
FOREIGN_MARKER="$(printf '%s\n' "$MARKERS" | sed -n '2p')"

if [ -n "$OWN_MARKER" ] && [ "$FORCE" -ne 1 ]; then
  echo "lock: $DOC is already locked; pass --force to rotate" >&2
  exit 1
fi
if [ -n "$FOREIGN_MARKER" ] && [ "$FORCE" -ne 1 ]; then
  echo "lock: $DOC carries a lock this script did not write:" >&2
  echo "  $FOREIGN_MARKER" >&2
  echo "lock: pass --force to replace it" >&2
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
import re, sys
src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().splitlines()
out = []
fence = None
skip_contract = False
marker = re.compile(r"^<!-- [A-Za-z][A-Za-z0-9_-]*:locked:")
for line in lines:
    s = line.lstrip()
    if fence is None and (s.startswith("```") or s.startswith("~~~")):
        fence = s[0]
        out.append(line)
        continue
    if fence is not None:
        out.append(line)
        if s.startswith(fence * 3):
            fence = None
        continue
    if marker.match(line):
        continue
    if line == "## Link contract":
        skip_contract = True
        continue
    if skip_contract:
        if line.startswith("- **") or line == "":
            continue
        skip_contract = False
    out.append(line)
text = "\n".join(out).lstrip("\n")
open(dst, "w", encoding="utf-8").write(text + ("\n" if text else ""))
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
