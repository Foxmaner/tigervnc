#!/bin/bash
#
# Makes the graphs of the runs in completeTestresults/<test>/ and saves
# them in completeTestresults/_GraphsComplete/. Runs named
# <letters><number>, e.g. G8, G32, G128, are compared in tests_<letters>/.
# Other tests, e.g. Baseconf, get the graphs of every run in
# <test>/performance/ and <test>/video/. Only the Baseconf performance
# runs are compared with its *_baseline runs.
#
# Usage: graphs_complete.sh [test ...]
#
# Without arguments every test is used.
#

set -uo pipefail
shopt -s nullglob

# --- Setup -------------------------------------------------------------

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
RESULTS_ROOT=$(dirname "$SCRIPT_DIR")/completeTestresults
GRAPHS_ROOT=$RESULTS_ROOT/_GraphsComplete

# No window is needed, the graphs are only saved as PDF
export MPLBACKEND=Agg

if [ $# -gt 0 ]; then
  TESTS=("$@")
else
  TESTS=()
  for dir in "$RESULTS_ROOT"/[!_]*/; do
    TESTS+=("$(basename "$dir")")
  done
fi

# --- Graphs ------------------------------------------------------------

FAILED=()

# Runs a graph script, remembers it if it fails
run_graph() {
  if ! python3 "$WORK_DIR/scripts/$1" "$2"; then
    FAILED+=("$test: $1 $2")
  fi
}

for test in "${TESTS[@]}"; do
  runs=("$RESULTS_ROOT/$test"/*/)
  if [ ${#runs[@]} -eq 0 ]; then
    echo "Skipping $test, it has no runs"
    continue
  fi
  echo
  echo "=== $test ==="

  # The graph scripts read from ../results and write to ../graphs
  WORK_DIR=$(mktemp -d)
  mkdir "$WORK_DIR/scripts" "$WORK_DIR/results"
  cp "$SCRIPT_DIR"/graphs_*.py "$WORK_DIR/scripts/"
  ln -s "${runs[@]%/}" "$WORK_DIR/results/"

  prefixes=$(printf '%s\n' "${runs[@]}" |
    sed -nE 's|.*/[0-9]{8}_[0-9]{6}_[a-z]+_([A-Za-z]+)[0-9]+_[0-9]+/$|\1|p' |
    sort -u)

  for prefix in $prefixes; do
    if ls "$RESULTS_ROOT/$test" | grep -q "_performance_$prefix[0-9]"; then
      run_graph graphs_performance_multiple.py "$prefix"
    fi
    if ls "$RESULTS_ROOT/$test" | grep -q "_detection_$prefix[0-9]"; then
      run_graph graphs_video_multiple.py "$prefix"
    fi
    mkdir -p "$GRAPHS_ROOT/tests_$prefix"
    cp "$WORK_DIR"/graphs/multiple_*_"$prefix"/*.pdf "$GRAPHS_ROOT/tests_$prefix/"
  done

  if [ -z "$prefixes" ]; then
    out_dir=$GRAPHS_ROOT/${test,,}
    mkdir -p "$out_dir/performance" "$out_dir/video"
    for run in "${runs[@]}"; do
      name=$(basename "$run")
      case "$name" in
        *_baseline) ;;
        *_performance_*)
          run_graph graphs_performance.py "$name"
          # cpu_memory_performance_<test>_<video nr>.pdf -> cpu_memory_<video nr>.pdf
          for pdf in "$WORK_DIR/graphs/$name"/*.pdf; do
            file=$(basename "$pdf")
            cp "$pdf" "$out_dir/performance/${file%%_performance_*}_${file##*_}"
          done
          ;;
        *_detection_*)
          run_graph graphs_video.py "$name"
          cp "$WORK_DIR/graphs/$name"/*.pdf "$out_dir/video/"
          ;;
      esac
    done
  fi

  rm -rf "$WORK_DIR"
done

# --- Results -----------------------------------------------------------

echo
echo "Made the graphs of ${#TESTS[@]} tests, ${#FAILED[@]} graph scripts failed"
for failed in "${FAILED[@]}"; do
  echo "  Failed: $failed"
done

[ ${#FAILED[@]} -eq 0 ]
