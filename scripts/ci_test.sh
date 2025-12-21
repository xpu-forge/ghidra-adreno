#!/bin/bash
# CI test runner for the Adreno Ghidra extension.
#
# Validates SLEIGH files exist, runs Python tests, and runs decode coverage
# if a test corpus is present.
#
# Usage:
#     ./scripts/ci_test.sh
#
# Exit codes:
#     0 - All checks passed
#     1 - One or more checks failed

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
LANG_DIR="$PROJECT_DIR/data/languages"
CORPUS_DIR="$PROJECT_DIR/tests/corpus"

PASS=0
FAIL=0
ERRORS=""

check() {
    local desc="$1"
    shift
    echo -n "  $desc ... "
    if "$@" >/dev/null 2>&1; then
        echo "OK"
        ((PASS++))
    else
        echo "FAIL"
        ((FAIL++))
        ERRORS="$ERRORS\n  - $desc"
    fi
}

file_exists() {
    [ -f "$1" ]
}

echo "========================================"
echo "Adreno Ghidra Extension - CI Tests"
echo "========================================"
echo ""

echo "[1/3] Checking SLEIGH language files..."
EXPECTED_SLASPECS=(
    adreno_a3xx
    adreno_a4xx
    adreno_a5xx
    adreno_a6xx
    adreno_a7xx
    adreno_a8xx
)
EXPECTED_SINCS=(
    adreno_base
    adreno_cat0
    adreno_cat1
    adreno_cat2
    adreno_cat3
    adreno_cat4
    adreno_cat5
    adreno_cat6
    adreno_cat7
    adreno_misc
)

for spec in "${EXPECTED_SLASPECS[@]}"; do
    check "$spec.slaspec exists" file_exists "$LANG_DIR/${spec}.slaspec"
done
for sinc in "${EXPECTED_SINCS[@]}"; do
    check "$sinc.sinc exists" file_exists "$LANG_DIR/${sinc}.sinc"
done
echo ""

echo "[2/3] Running Python tests..."
echo -n "  pytest ... "
cd "$PROJECT_DIR"
if python3 -m pytest tests/ -q 2>&1; then
    echo "OK"
    ((PASS++))
else
    echo "FAIL"
    ((FAIL++))
    ERRORS="$ERRORS\n  - pytest failed"
fi
echo ""

echo "[3/3] Decode coverage (if corpus present)..."
if [ -d "$CORPUS_DIR" ] && [ "$(ls -A "$CORPUS_DIR"/*.bin 2>/dev/null)" ]; then
    echo -n "  decode_coverage.py ... "
    if COVERAGE_OUTPUT=$(python3 "$SCRIPT_DIR/decode_coverage.py" "$CORPUS_DIR" 2>&1); then
        RATE=$(echo "$COVERAGE_OUTPUT" | grep "OVERALL" | grep -oE '[0-9]+\.[0-9]+%' | head -1)
        echo "OK (${RATE:-unknown})"
        ((PASS++))
    else
        echo "FAIL"
        ((FAIL++))
        ERRORS="$ERRORS\n  - decode_coverage.py exited non-zero"
    fi
else
    echo "  (skipped -- no test corpus at $CORPUS_DIR)"
fi
echo ""

TOTAL=$((PASS + FAIL))
echo "========================================"
echo "Results: $PASS/$TOTAL passed, $FAIL failed"
echo "========================================"
if [ "$FAIL" -gt 0 ]; then
    echo -e "\nFailures:$ERRORS"
    exit 1
else
    echo "All checks passed."
    exit 0
fi
