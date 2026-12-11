#!/bin/bash
#
# Runs test_performance.sh and then test_video.sh for every video in
# /var/tmp/footage/, one test at a time. Between the tests the
# script waits a while, so that the leftovers of one test (Xvnc shutting
# down, CPU load, disk activity) do not affect the next one.
#
# Usage: test_all.sh <test name>
#
# The test name is passed on to every test script and becomes part of
# the result folder names, e.g. <date>_<time>_performance_<test name>_2.
#
# The time to wait between the tests, in seconds, can be given in PAUSE,
# e.g. PAUSE=30 test_all.sh. XVNC_ARGS and the other variables of the
# test scripts are passed on to them.
#
# The videos are read from the local disk, as they are too large to be
# played from NFS without stalls. Another folder can be given in
# FOOTAGE_DIR, e.g. FOOTAGE_DIR=~/footage test_all.sh <test name>.
#

set -uo pipefail

# --- Setup -------------------------------------------------------------

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
FOOTAGE_DIR=${FOOTAGE_DIR:-/var/tmp/footage}
PAUSE=${PAUSE:-15}
TEST_NAME=${1:?Usage: $0 <test name>}

TESTS=(test_performance.sh test_video.sh)
#TESTS=(test_video.sh)

# The numbers of the videos to test, separated by spaces, e.g. (1 2).
# Leave it empty, (), to test every video
VIDEOS=(2)

# Returns 0 if the video number is in VIDEOS, or if VIDEOS is empty
should_test() {
  if [ ${#VIDEOS[@]} -eq 0 ]; then
    return 0
  fi
  for wanted in "${VIDEOS[@]}"; do
    if [ "$wanted" = "$1" ]; then
      return 0
    fi
  done
  return 1
}

# Every video is in its own folder as footage/<name>/<name>.<ext>.
# The video number is the digits in its name, as in the test scripts
VIDEO_FILES=()
for dir in "$FOOTAGE_DIR"/*/; do
  name=$(basename "$dir")
  for video in "$dir$name".*; do
    case "$video" in
      *.zones) ;;
      *)
        nr=$(basename "${video%.*}" | tr -cd '0-9')
        if [ -f "$video" ] && should_test "$nr"; then
          VIDEO_FILES+=("$(realpath "$video")")
        fi
        ;;
    esac
  done
done

if [ ${#VIDEO_FILES[@]} -eq 0 ]; then
  echo "No videos to test found in $FOOTAGE_DIR" >&2
  exit 1
fi

TOTAL=$((${#VIDEO_FILES[@]} * ${#TESTS[@]}))

# --- Running -----------------------------------------------------------

count=0
FAILED=()
for video in "${VIDEO_FILES[@]}"; do
  for test in "${TESTS[@]}"; do
    # Wait before every test except the first one
    if [ $count -gt 0 ]; then
      echo "Waiting $PAUSE s before the next test..."
      sleep "$PAUSE"
    fi
    count=$((count + 1))

    echo
    echo "=== [$count/$TOTAL] $test $(basename "$video") ==="
    if ! "$SCRIPT_DIR/$test" "$video" "$TEST_NAME"; then
      FAILED+=("$test $(basename "$video")")
    fi
  done
done

# --- Results -----------------------------------------------------------

echo
echo "Ran $TOTAL tests, ${#FAILED[@]} failed"
for failed in "${FAILED[@]}"; do
  echo "  Failed: $failed"
done

[ ${#FAILED[@]} -eq 0 ]
