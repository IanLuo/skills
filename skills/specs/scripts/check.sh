#!/usr/bin/env bash
# check.sh — required ladder sections are present and non-empty.
#
#   check.sh <doc> --type <spec|system-design|architecture>
#   check.sh --list --type <spec>
#
# Exit: 0 complete, 1 gaps, 2 usage/read error. --help exits 0.

set -euo pipefail

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
LADDER_DIR="$SELF_DIR/../references"

usage() {
  local fd=2 code=2
  [ "${1:-}" = help ] && { fd=1; code=0; }
  echo "Usage: check.sh <doc> --type <spec|system-design|architecture>" >&"$fd"
  echo "       check.sh --list --type <spec>" >&"$fd"
  exit "$code"
}

DOC=""
TYPE="spec"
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
  */*|*..*) echo "check.sh: --type names a ladder, not a path" >&2; exit 2 ;;
esac

LADDER="$LADDER_DIR/$TYPE.md"
[ -r "$LADDER" ] || { echo "check.sh: no ladder for --type '$TYPE'" >&2; exit 2; }

if [ "$LIST" -eq 0 ]; then
  [ -n "$DOC" ] || usage
  [ -r "$DOC" ] || { echo "check.sh: doc not readable: $DOC" >&2; exit 2; }
fi

python3 - "$LADDER" "$DOC" "$LIST" "$TYPE" <<'PY'
import re, sys
ladder, doc, listing, typ = sys.argv[1], sys.argv[2], sys.argv[3] == "1", sys.argv[4]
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

def header_title(line):
    if not line.startswith("## "):
        return None
    h = line[3:].strip()
    if re.match(r"^R[0-9]+ ", h):
        h = h.split(" ", 1)[1]
    return h

found = {t: False for t in titles}
content = {t: False for t in titles}
recheck_found = False
recheck_content = False
cur = None
in_recheck = False
fence = None
open_claim = False
text = open(doc, encoding="utf-8").read().splitlines()
for line in text:
    stripped = line.lstrip()
    if fence is None and (stripped.startswith("```") or stripped.startswith("~~~")):
        fence = stripped[0]
        continue
    if fence is not None:
        if stripped.startswith(fence * 3):
            fence = None
        continue
    title = header_title(line)
    if title is not None:
        cur = title if title in found else None
        in_recheck = title == "Recheck and resolution records"
        if cur:
            found[cur] = True
        if in_recheck:
            recheck_found = True
        continue
    if cur and line.strip():
        content[cur] = True
    if in_recheck and line.strip():
        recheck_content = True
    if typ == "spec" and re.search(r"\*\*Status\*\*:\s*open\b", line):
        open_claim = True

bad = 0
for t in titles:
    if not found[t]:
        print(f"MISSING  {t}")
        bad += 1
    elif not content[t]:
        print(f"EMPTY    {t}")
        bad += 1
if typ == "spec":
    if not recheck_found:
        print("MISSING  Recheck and resolution records")
        bad += 1
    elif not recheck_content:
        print("EMPTY    Recheck and resolution records")
        bad += 1
    if open_claim:
        print("OPEN     claim Status is open")
        bad += 1
print(f"{'INCOMPLETE' if bad else 'OK'}: {len(titles)} sections required, {bad} gap(s)")
sys.exit(1 if bad else 0)
PY
