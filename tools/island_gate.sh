#!/bin/bash
# CI only (a booted simulator with the app installed): is Clawd really on the Dynamic Island, in every mask variant?
#   env: UDID, APP (bundle id), PY (python with numpy, Pillow, OpenCV)      usage: tools/island_gate.sh OUT_DIR
# The island is drawn by the widget extension, so launch arguments never reach it: the app hands the mask variant and the
# timer origin over in the Live Activity's content state (`-clawdMask`, `-clawdOriginEpoch`, see Shared/ClawdMotion.swift).
# For every variant the status "waiting" is recorded twice, about 11 s before to 9 s after its timer string grows
# ("9:59" -> "10:00"): once with the closed island (Settings in front), once with `-clawdAlertEvery 5`, whose updates
# open the island wide. tools/island_check.py judges every recording before and after the rollover.
#   legacy   the mask as on main: the positive control, it must show Clawd on the island before the rollover
#   fixonly  the legacy font with fixedSize only; clip: .clipped() only; fixclip: both (tells which modifier empties the island)
#   nofix    font A, an explicit frame instead of fixedSize, clipped
#   noclip   font A, an explicit frame, cut by a mask shape instead of .clipped()
#   a        font A with fixedSize and clipped (the 0.4.3 default of runs 1-4)
#   default  no mask argument: what a release runs
# Fails when the control (manual runs only) does not behave as the known-bad mask (the check or the recording is broken) or when the
# default mask does not pass with zero tolerance.
#   --verdict-only OUT_DIR: no recording; judge the results.txt that is already in OUT_DIR (VARIANTS says which were recorded);
#   tools/island_gate_test.sh uses it to test the rules below.
set -u
VERDICT_ONLY=0
if [ "${1:-}" = --verdict-only ]; then VERDICT_ONLY=1; shift; fi
OUT=${1:?out dir}
mkdir -p "$OUT"
RESULTS="$OUT/results.txt"
[ "$VERDICT_ONLY" = 1 ] || : > "$RESULTS"
VARIANTS=${VARIANTS:-"legacy fixonly clip fixclip nofix noclip a default"}

now() { "$PY" -c 'import time; print(time.time())'; }
wait_until() { while [ "$(date +%s)" -lt "$1" ]; do sleep 0.2; done; }

MIN_BEFORE=4  # seconds a recording needs before the rollover, or there is nothing to judge "before" with
record() {  # variant surface: a slow machine can start the recorder too late, so such a take is thrown away and repeated
  local try rolled
  for try in 1 2 3; do
    take "$1" "$2"
    rolled=$(cat "$OUT/$1-$2.roll")
    "$PY" -c "import sys; sys.exit(float('$rolled') < $MIN_BEFORE)" && return
    echo "take $try: the recorder started too late ($rolled s before the string grows, $MIN_BEFORE needed)"
  done
  echo "::warning::$1 $2: three takes started too late; the check below judges what is there"
}

take() {  # variant surface
  local v=$1 surface=$2 f="$OUT/$1-$2" T E args pid start rolled
  T=$(( $(date +%s) + 17 ))
  E=$((T - 600)); E=$((E - E % 2)); T=$((E + 600))   # an even origin; the string grows at T
  args="-show waiting -still NO -clawdFresh YES -clawdOriginEpoch $E"
  [ "$v" = default ] || args="$args -clawdMask $v"
  [ "$surface" = expanded ] && args="$args -clawdAlertEvery 5"
  echo "== $v $surface (origin $E, the string grows at $T)"
  xcrun simctl launch --terminate-running-process "$UDID" "$APP" $args > /dev/null
  sleep 3
  xcrun simctl launch "$UDID" com.apple.Preferences > /dev/null
  sleep 1
  xcrun simctl io "$UDID" recordVideo --codec h264 --force "$f.mp4" 2> "$f.log" &
  pid=$!
  for _ in $(seq 1 40); do grep -q 'Recording started' "$f.log" 2>/dev/null && break; sleep 0.25; done
  start=$(now)
  wait_until $((T + 9))
  kill -INT "$pid"; wait "$pid" || true
  rolled=$("$PY" -c "print(round($T - $start, 2))")
  echo "$rolled" > "$f.roll"
  xcrun simctl io "$UDID" screenshot "$f.png" > /dev/null 2>&1 || true
  echo "recording $(stat -f %z "$f.mp4") bytes, the string grows $rolled s into it"
}

judge() {  # variant surface
  local v=$1 surface=$2 f="$OUT/$1-$2" rolled phase extra
  rolled=$(cat "$f.roll")
  for phase in before after; do
    extra=""   # the shipped mask: zero tolerance. The control is the known-bad mask: 90 % of its frames before, gone after.
    if [ "$v" = legacy ]; then [ "$phase" = before ] && extra="--share 0.9" || extra="--lost"; fi
    "$PY" tools/island_check.py video --surface "$surface" --status waiting --rollover "$rolled" --gate "$phase" $extra \
      --label "$v/$phase" --sheet "$OUT/sheet-$v-$surface-$phase.png" "$f.mp4" > "$OUT/detail-$v-$surface-$phase.txt" || true
    grep '^RESULT' "$OUT/detail-$v-$surface-$phase.txt" | tee -a "$RESULTS"
  done
}

if [ "$VERDICT_ONLY" = 0 ]; then
  for v in $VARIANTS; do
    for surface in compact expanded; do record "$v" "$surface"; judge "$v" "$surface"; done
  done
fi

cell() {  # surface variant phase
  grep "^RESULT $1 $2/$3:" "$RESULTS" | head -1 \
    | sed -E 's/^RESULT [a-z]+ [^:]+: (PASS|FAIL)( \(expected lost\))? gate=[a-z]+ one-pose ([0-9]+\/[0-9]+) \(overlap [0-9]+, longest [0-9.]+ s of [0-9.]+ allowed\), body pixels min ([0-9]+) median ([0-9]+) max ([0-9]+), distinct poses ([0-9]+).*/\1\2, \3 frames one pose, body px \4 \/ \5 \/ \6, \7 poses/'
}
SUMMARY="$OUT/summary.md"
{
  echo "| variant | closed island before | closed island after | open island before | open island after |"
  echo "| --- | --- | --- | --- | --- |"
  for v in $VARIANTS; do
    echo "| $v | $(cell compact "$v" before) | $(cell compact "$v" after) | $(cell expanded "$v" before) | $(cell expanded "$v" after) |"
  done
} > "$SUMMARY"
echo; cat "$SUMMARY"
[ -n "${GITHUB_STEP_SUMMARY:-}" ] && cat "$SUMMARY" >> "$GITHUB_STEP_SUMMARY"

passed() { grep -q "^RESULT $1 $2/$3: PASS" "$RESULTS"; }
bad=0
# The control (only on manual runs) is the known-bad mask: it has to show Clawd on the closed island before the rollover (90 % of
# the frames; the shipped mask gets zero tolerance) and have lost it after. If not, the recording or the check is broken and no
# other verdict means anything.
if echo " $VARIANTS " | grep -q ' legacy '; then
  passed compact legacy before || { echo "::error::the control (legacy mask) shows no Clawd on the closed island before the rollover: the check or the recording is broken"; bad=1; }
  passed compact legacy after || { echo "::error::the control (legacy mask) did not lose Clawd after the rollover: the bug did not reproduce"; bad=1; }
fi
# What a release runs has to show Clawd on the closed island, before and after the rollover.
if echo " $VARIANTS " | grep -q ' default '; then
  for phase in before after; do
    passed compact default "$phase" || { echo "::error::the default mask fails on the closed island ($phase the rollover)"; bad=1; }
  done
  # The open island is judged with zero tolerance. With a control, the control has to be seen on the open island before the rollover
  # (and lose Clawd after it); otherwise the open-island recording cannot be trusted, which fails the run: no warning, no pass.
  if echo " $VARIANTS " | grep -q ' legacy '; then
    passed expanded legacy before || { echo "::error::the control (legacy mask) was not seen on the open island before the rollover: the open-island recording or check is broken"; bad=1; }
    passed expanded legacy after || { echo "::error::the control (legacy mask) did not lose Clawd on the open island after the rollover"; bad=1; }
  fi
  for phase in before after; do
    passed expanded default "$phase" || { echo "::error::the default mask fails on the open island ($phase the rollover)"; bad=1; }
  done
fi
exit $bad
