# Sourced by the recording steps: start and stop `simctl io recordVideo` so that a slow Mac cannot hang the job.
#   start_recorder FILE.mp4 LOG    returns once the recorder says it is recording (or after 20 s, with a warning)
#   stop_recorder                  asks it to finish; repeats the signal (one sent too early is ignored), then kills it
# RECORDER is the command in front of the file name; tools/recorder_test.sh replaces it.
RECORDER=${RECORDER:-"xcrun simctl io $UDID recordVideo --codec h264 --force"}
RECORDER_PID=""

start_recorder() {
  local i
  : > "$2"
  $RECORDER "$1" 2> "$2" &
  RECORDER_PID=$!
  for i in $(seq 1 80); do
    grep -q 'Recording started' "$2" 2>/dev/null && return 0
    kill -0 "$RECORDER_PID" 2>/dev/null || { echo "::warning::the recorder ended before it started: $1"; return 0; }
    sleep 0.25
  done
  echo "::warning::the recorder did not report a start within 20 s: $1"
}

stop_recorder() {
  local i
  for i in $(seq 1 72); do
    [ $((i % 24)) = 1 ] && kill -INT "$RECORDER_PID" 2>/dev/null
    kill -0 "$RECORDER_PID" 2>/dev/null || break
    sleep 0.25
  done
  if kill -0 "$RECORDER_PID" 2>/dev/null; then
    echo "::warning::the recorder ignored three stop signals and was killed"
    kill -KILL "$RECORDER_PID" 2>/dev/null
  fi
  wait "$RECORDER_PID" 2>/dev/null || true
}
