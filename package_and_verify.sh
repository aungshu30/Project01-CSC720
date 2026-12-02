#!/usr/bin/env bash
set -euo pipefail

BUNDLE="CSC720_Project01_Final"
FRESH_DIR="/tmp/csc720_fresh_verify_$$"

echo "1. Preparing clean submission folder: $BUNDLE"
rm -rf "$BUNDLE" "${BUNDLE}.tar.gz"
mkdir -p "$BUNDLE/src" "$BUNDLE/include" "$BUNDLE/scripts" "$BUNDLE/results/study_c"

# Copy clean C/C++ source files, headers, Makefile, and scripts
cp src/*.c "$BUNDLE/src/" 2>/dev/null || true
cp src/*.cpp "$BUNDLE/src/" 2>/dev/null || true
cp src/*.h "$BUNDLE/src/" 2>/dev/null || true
cp include/*.h "$BUNDLE/include/" 2>/dev/null || true
cp Makefile Makefile.m4 "$BUNDLE/"
cp record_env.sh run_study_c.sh "$BUNDLE/scripts/" 2>/dev/null || true

# Copy raw Study C results and unit test log
cp results/study_c/*.csv "$BUNDLE/results/study_c/" 2>/dev/null || true
cp results/study_c/*.txt "$BUNDLE/results/study_c/" 2>/dev/null || true
cp results/study_c/*.tex "$BUNDLE/results/study_c/" 2>/dev/null || true
cp sirisha_controller_test_log.csv "$BUNDLE/results/" 2>/dev/null || true

echo "2. Creating archive ${BUNDLE}.tar.gz"
tar -czf "${BUNDLE}.tar.gz" "$BUNDLE"

echo "3. Extracting into fresh copy ($FRESH_DIR) and testing clean build"
mkdir -p "$FRESH_DIR"
tar -xzf "${BUNDLE}.tar.gz" -C "$FRESH_DIR"
cd "$FRESH_DIR/$BUNDLE"

make -f Makefile.m4 clean
make -f Makefile.m4 test

cd - > /dev/null
rm -rf "$FRESH_DIR"
echo "SUCCESS: Fresh-copy build and verification passed!"