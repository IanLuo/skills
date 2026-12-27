#!/usr/bin/env bash
# check.sh — required ladder sections are present and non-empty.
#
#   check.sh <doc> --type <spec|system-design|architecture>
#   check.sh --list --type <spec>
#
# Exit: 0 complete, 1 gaps, 2 usage/read error.

set -euo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LADDER_DIR="$SELF_DIR/../references"

usage() {
  echo "Usage: check.sh <doc> --type <spec|system-design|architecture>" >&2
  echo "       check.sh --list --type <spec>" >&2
  exit 2
}

DOC=""
TYPE="spec"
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
  */*|*..*) echo "check.sh: --type names a ladder, not a path" >&2; exit 2 ;;
esac

LADDER="$LADDER_DIR/$TYPE.md"
[ -r "$LADDER" ] || { echo "check.sh: no ladder for --type '$TYPE'" >&2; exit 2; }

if [ "$LIST" -eq 0 ]; then
  [ -n "$DOC" ] || usage
  [ -r "$DOC" ] || { echo "check.sh: doc not readable: $DOC" >&2; exit 2; }
fi

python3 - "$LADDER" "$DOC" "$LIST" <<'PY'
import re, sys
ladder, doc, listing = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
titles = []
for line in open(ladder, encoding="utf-8"):
    m = re.match(r"^[0-9]+\. \*\*([^*]+)\*\*", line)
    if m:
        titles.append(m.group(1))
if not titles:
    print(f"check.sh: ladder has no rungs: {ladder}", file=sys.stderr)
    sys.exit(2)
if listing:
    print("\n".join(titles))
    sys.exit(0)

found = {t: False for t in titles}
content = {t: False for t in titles}
cur = None
for line in open(doc, encoding="utf-8"):
    if line.startswith("## "):
        cur = line[3:].strip()
        if cur in found:
            found[cur] = True
        else:
            cur = None
        continue
    if cur and line.strip():
        content[cur] = True

bad = 0
for t in titles:
    if not found[t]:
        print(f"MISSING  {t}")
        bad += 1
    elif not content[t]:
        print(f"EMPTY    {t}")
        bad += 1
print(f"{'INCOMPLETE' if bad else 'OK'}: {len(titles)} sections required, {bad} gap(s)")
sys.exit(1 if bad else 0)
PY
