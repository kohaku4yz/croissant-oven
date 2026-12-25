#!/bin/bash
# CI only (a booted simulator with the app installed): is the big Clawd really animating while a timer string grows?
#   env: UDID, APP (bundle id), PY (python with Pillow and numpy)      usage: tools/alive_check.sh OUT_DIR
# For every mask candidate (-clawdMask legacy|wide|a|b) and every series the page is shot about every 0.4 s from nine
# seconds before to nine seconds after the moment the timer string grows. tools/pose_check.py then needs exactly one pose
# in every shot and more than one pose over the series. A probe page shows the same mask in a view drawn at launch and in a
# view created after the rollover. Fails if the harness broke, the legacy mask never fails, or the default mask fails a series.
set -u
OUT=${1:?out dir}
mkdir -p "$OUT"
RESULTS="$OUT/results.txt"
: > "$RESULTS"
MODES=${MODES:-"legacy wide a b default"}   # a push checks only the default; a manual run all
SERIES="s600:600 s3600:3600 s240:240"   # 9:59 -> 10:00, 59:59 -> 1:00:00, 3:59 -> 4:00

mask_arg() { [ "$1" = default ] || echo "-clawdMask $1"; }   # "default" = no argument: what the island runs

wait_until() { while [ "$(date +%s)" -lt "$1" ]; do sleep 0.2; done; }

shoot_until() {  # dir, end epoch: about every 0.4 s, named <n>-<unix seconds>.png
  local n=0
  while [ "$(date +%s)" -lt "$2" ]; do
    n=$((n + 1))
    xcrun simctl io "$UDID" screenshot "$1/$(printf %03d $n)-$(date +%s).png" >/dev/null 2>&1
    sleep 0.17
  done
}

keep_some() {  # keep every 15th full screenshot as evidence, drop the rest
  local keep="$OUT/keep-$2"; mkdir -p "$keep"
  local n=0 f
  for f in "$1"/*.png; do n=$((n + 1)); [ $((n % 15)) -eq 1 ] && cp "$f" "$keep/"; done
}

run_series() {  # mode label boundary
  local mode=$1 label=$2 boundary=$3 now E dir
  now=$(date +%s)
  E=$((now + 16 - boundary)); E=$((E - E % 2))   # an even epoch: the timer of a mask that starts at 0 reads `boundary` at now + 16
  dir="$OUT/raw/$label-$mode"; mkdir -p "$dir"
  echo "== series $label mask $mode (origin $E, the string grows at $((E + boundary)))"
  xcrun simctl launch --terminate-running-process "$UDID" "$APP" -show idle -still NO $(mask_arg "$mode") -clawdOriginEpoch "$E" >/dev/null
  wait_until $((E + boundary - 9))
  shoot_until "$dir" $((E + boundary + 9))
  echo "shots: $(ls "$dir" | wc -l)"
  "$PY" tools/pose_check.py series --label "$label/$mode" --origin "$E" --boundary "$boundary" \
    --sheet "$OUT/sheet-$label-$mode.png" "$dir"/*.png | tee "$OUT/detail-$label-$mode.txt" | tee -a "$RESULTS" | grep -E '^RESULT|^shots'
  keep_some "$dir" "$label-$mode"
  rm -rf "$dir"
}

run_probe() {  # mode: the same mask in a view drawn at launch and one created 6 s after the rollover at 10:00
  local mode=$1 now E late dir
  now=$(date +%s)
  E=$((now + 16 - 600)); E=$((E - E % 2)); late=$((E + 600 + 6))
  dir="$OUT/raw/probe-$mode"; mkdir -p "$dir"
  echo "== probe mask $mode (origin $E, second view at $late)"
  xcrun simctl launch --terminate-running-process "$UDID" "$APP" -clawdProbe YES $(mask_arg "$mode") \
    -clawdOriginEpoch "$E" -clawdProbeLate "$late" >/dev/null
  wait_until $((E + 600 - 6))
  shoot_until "$dir" $((E + 600 + 18))
  "$PY" tools/pose_check.py probe --label "probe/$mode" --origin "$E" --boundary 600 --late "$late" \
    --sheet "$OUT/sheet-probe-$mode.png" "$dir"/*.png | tee "$OUT/detail-probe-$mode.txt" | tee -a "$RESULTS" | grep -E '^RESULT'
  keep_some "$dir" "probe-$mode"
  rm -rf "$dir"
}

for mode in $MODES; do
  for pair in $SERIES; do run_series "$mode" "${pair%%:*}" "${pair##*:}"; done
  run_probe "$mode"
done
rm -rf "$OUT/raw"

echo
echo "SUMMARY (PASS = exactly one pose in every shot and more than one pose over the series)"
SUMMARY="$OUT/summary.md"
{
  echo "| mask | s600 (9:59 to 10:00) | s3600 (59:59 to 1:00:00) | s240 (3:59 to 4:00) | probe (live vs fresh) |"
  echo "| --- | --- | --- | --- | --- |"
  for mode in $MODES; do
    row="| $mode |"
    for label in s600 s3600 s240 probe; do
      line=$(grep "^RESULT [a-z]* $label/$mode:" "$RESULTS" | head -1 | sed -E 's/^RESULT [a-z]* [^:]*: //')
      row="$row ${line:-NO RESULT} |"
    done
    echo "$row"
  done
} > "$SUMMARY"
cat "$SUMMARY"
[ -n "${GITHUB_STEP_SUMMARY:-}" ] && cat "$SUMMARY" >> "$GITHUB_STEP_SUMMARY"
# The harness itself must have worked: every series produced results, the old code failed somewhere, and the default
# (what the island runs) passed every series. The probe is informational.
COUNT=$(echo $MODES | wc -w)
test "$(grep -c '^RESULT series' "$RESULTS")" -eq $((3 * COUNT)) || { echo "::error::a series is missing"; exit 1; }
test "$(grep -c '^RESULT probe' "$RESULTS")" -eq "$COUNT" || { echo "::error::a probe is missing"; exit 1; }
if echo " $MODES " | grep -q ' legacy '; then
  grep '^RESULT series [a-z0-9]*/legacy: FAIL' "$RESULTS" > /dev/null || { echo "::error::the legacy mask never failed: the bug did not reproduce"; exit 1; }
fi
if grep '^RESULT series [a-z0-9]*/default: FAIL' "$RESULTS"; then echo "::error::the default mask fails a series"; exit 1; fi
exit 0
