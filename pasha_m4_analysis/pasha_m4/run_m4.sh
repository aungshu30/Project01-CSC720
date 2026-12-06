#!/bin/bash
# Pasha Milestone 4: build Study A figure/table, controller summary and the cross-study comparison.
# usage: ./run_m4.sh <studya_results_dir> [studyb_results.csv] [studyc_results.csv]
set -e
A=${1:?give the Study A results folder (the one holding study_a_results.csv)}
B=$2; C=$3
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/m4_out; mkdir -p "$OUT"
python3 "$HERE/make_studya_figure.py" "$A/study_a_results.csv" "$OUT"
python3 "$HERE/adapt_log_summary.py" "$A" | tee "$OUT/adapt_summary.txt"
ARGS="--a $A/study_a_results.csv --out $OUT"
[ -n "$B" ] && ARGS="$ARGS --b $B"
[ -n "$C" ] && ARGS="$ARGS --c $C"
python3 "$HERE/compare_policies.py" $ARGS
echo; echo "Done. Outputs in $OUT"; ls -l "$OUT"
