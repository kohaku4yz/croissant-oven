#!/bin/bash
# Self-test of the verdict rules of tools/island_gate.sh, on made-up results (no simulator needed).  usage: tools/island_gate_test.sh
set -u
cd "$(dirname "$0")/.."
T=$(mktemp -d)
line() { echo "RESULT $1 $2/$3: $4 gate=$3 one-pose 10/10 (overlap 0), body pixels min 1 median 2 max 3, distinct poses 2, x"; }
case_() {  # name, expected exit, variants, then the PASS/FAIL of: legacy-compact-before legacy-compact-after legacy-expanded-before legacy-expanded-after default x4
  local name=$1 want=$2 variants=$3; shift 3
  local r="$T/$name"; mkdir -p "$r"; : > "$r/results.txt"
  local cells=(legacy:compact:before legacy:compact:after legacy:expanded:before legacy:expanded:after default:compact:before default:compact:after default:expanded:before default:expanded:after)
  local i=0 c
  for c in "${cells[@]}"; do
    IFS=: read -r v s p <<< "$c"; [ -n "${1:-}" ] || break
    echo " $variants " | grep -q " $v " && line "$s" "$v" "$p" "$1" >> "$r/results.txt"
    shift; i=$((i + 1))
  done
  VARIANTS="$variants" bash tools/island_gate.sh --verdict-only "$r" > "$r/out.txt" 2>&1; local got=$?
  if [ "$got" -ne "$want" ]; then echo "FAIL $name: exit $got, wanted $want"; cat "$r/out.txt"; exit 1; fi
  echo "ok   $name (exit $got)"
}
P=PASS; F=FAIL
case_ all-good        0 "legacy default" $P $P $P $P $P $P $P $P
case_ control-closed-missing 1 "legacy default" $F $P $P $P $P $P $P $P
case_ control-not-lost       1 "legacy default" $P $F $P $P $P $P $P $P
case_ control-not-seen-open  1 "legacy default" $P $P $F $P $P $P $P $P   # a warning and exit 0 was wrong
case_ control-open-not-lost  1 "legacy default" $P $P $P $F $P $P $P $P
case_ default-closed-fails   1 "legacy default" $P $P $P $P $F $P $P $P
case_ default-open-fails     1 "legacy default" $P $P $P $P $P $P $F $P
case_ push-no-control        0 "default"        $P $P $P $P $P $P $P $P
case_ push-default-open-fail 1 "default"        $P $P $P $P $P $P $P $F
rm -rf "$T"
echo "island_gate verdict rules ok"
