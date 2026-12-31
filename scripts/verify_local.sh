#!/bin/bash
# Local equivalent of GitHub Actions CI — run this when hosted CI is blocked.
# Covers all three CI jobs: python-tests, blood-check, parity-tests.
set -e
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd "$(dirname "$0")/.."

PASS=0
FAIL=0
TOTAL=0

run_check() {
    local label="$1"
    shift
    TOTAL=$((TOTAL + 1))
    echo ""
    echo "--- [$TOTAL] $label ---"
    if "$@" 2>&1; then
        echo "PASS: $label"
        PASS=$((PASS + 1))
    else
        echo "FAIL: $label"
        FAIL=$((FAIL + 1))
    fi
}

echo "=========================================="
echo " HIMALAYA Engine — Local CI Verification"
echo "=========================================="

echo ""
echo "=== Job 1: Python tests ==="
run_check "Python reference tests" python3 -m unittest test_reference -v
run_check "Python process_terrain regression tests" python3 -m unittest test_process_terrain -v

echo ""
echo "=== Job 2: Blood type check and build ==="
run_check "Blood type check" blood check
mkdir -p build
run_check "Build nepal_viewer" blood build nepal_viewer.main -o build/nepal_viewer
run_check "Build hgt_query" blood build hgt_query.main -o build/hgt_query
run_check "Build hello_terrain" blood build hello_terrain.main -o build/hello_terrain

echo ""
echo "=== Job 3: Blood HGT parity tests ==="
rm -rf synthetic-test
python3 parity.py synthetic-test
./build/hgt_query synthetic-test synthetic-test/queries.json
run_check "Parity check (16 readings)" python3 parity.py synthetic-test --check readings.json
rm -f readings.json

echo ""
echo "=========================================="
echo " Results: $PASS/$TOTAL passed, $FAIL failed"
echo "=========================================="
if [ "$FAIL" -gt 0 ]; then
    echo "SOME CHECKS FAILED"
    exit 1
fi
echo "All checks passed — matches CI expectations."
