#!/bin/bash
# Offline test of tools/recorder.sh with stand-in recorders: a good one, one that is deaf at first, one that never stops, one that dies.
set -u
cd "$(dirname "$0")/.." || exit 1
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; UDID=none; bad=0
# A job started with & in a script ignores SIGINT until the program installs its own handler, as simctl does once it is ready.
cat > "$D/fake.py" <<'F'
import os, signal, sys, time
mode = os.environ["MODE"]
if mode == "dies": sys.exit(1)
print("Recording started", file=sys.stderr, flush=True)
if mode == "deaf": time.sleep(2)
if mode != "never": signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
while True: time.sleep(0.05)
F
RECORDER="python3 $D/fake.py"; . tools/recorder.sh
check() {  # mode, most seconds allowed, text expected in the output
  export MODE=$1; local t0=$SECONDS out
  start_recorder "$D/x.mp4" "$D/log" > "$D/out"; stop_recorder >> "$D/out"; out=$(cat "$D/out")
  if [ $((SECONDS - t0)) -gt "$2" ] || kill -0 "$RECORDER_PID" 2>/dev/null || { [ -n "$3" ] && ! grep -q "$3" "$D/out"; }; then
    echo "FAIL $1: $((SECONDS - t0)) s, output: $out"; bad=1
  else echo "ok $1 ($((SECONDS - t0)) s)"; fi
}
case "${1:-all}" in
  all) for m in good deaf never dies; do bash "$0" $m & done; for j in $(jobs -p); do wait "$j" || bad=1; done;;
  good) check good 5 "";;
  deaf) check deaf 9 "";;
  never) check never 24 "was killed";;
  dies) check dies 5 "ended before";;
esac
exit $bad
