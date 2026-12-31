#!/bin/bash
set -e
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd "$(dirname "$0")/.."

PASS=0
FAIL=0

echo "=== Blood type checks ==="
if blood check; then
    echo "PASS: type check"
    PASS=$((PASS + 1))
else
    echo "FAIL: type check"
    FAIL=$((FAIL + 1))
fi

echo ""
echo "=== Python reference tests ==="
if python3 -m unittest test_reference -v 2>&1; then
    echo "PASS: reference tests"
    PASS=$((PASS + 1))
else
    echo "FAIL: reference tests"
    FAIL=$((FAIL + 1))
fi

echo ""
echo "=== Python process_terrain regression tests ==="
if python3 -m unittest test_process_terrain -v 2>&1; then
    echo "PASS: process_terrain regression tests"
    PASS=$((PASS + 1))
else
    echo "FAIL: process_terrain regression tests"
    FAIL=$((FAIL + 1))
fi

echo ""
echo "=== Python validation tests ==="
if python3 -m unittest test_validation -v 2>&1; then
    echo "PASS: validation tests"
    PASS=$((PASS + 1))
else
    echo "FAIL: validation tests"
    FAIL=$((FAIL + 1))
fi

echo ""
echo "=== Blood HGT parity tests ==="
mkdir -p build
if blood build hgt_query.main -o build/hgt_query 2>&1; then
    echo "Built hgt_query"
else
    echo "FAIL: cannot build hgt_query"
    FAIL=$((FAIL + 1))
fi

rm -rf synthetic-test
python3 parity.py synthetic-test

./build/hgt_query synthetic-test synthetic-test/queries.json

if python3 parity.py synthetic-test --check readings.json 2>&1; then
    echo "PASS: 16 parity readings match"
    PASS=$((PASS + 1))
else
    echo "FAIL: parity check"
    FAIL=$((FAIL + 1))
fi
rm -f readings.json

echo ""
echo "=== Blood build (nepal_viewer) ==="
if blood build nepal_viewer.main -o build/nepal_viewer 2>&1; then
    echo "PASS: nepal_viewer builds ($(stat -c%s build/nepal_viewer) bytes)"
    PASS=$((PASS + 1))
else
    echo "FAIL: nepal_viewer build"
    FAIL=$((FAIL + 1))
fi

echo ""
echo "=== Blood build (hello_terrain) ==="
if blood build hello_terrain.main -o build/hello_terrain 2>&1; then
    echo "PASS: hello_terrain builds ($(stat -c%s build/hello_terrain) bytes)"
    PASS=$((PASS + 1))
else
    echo "FAIL: hello_terrain build"
    FAIL=$((FAIL + 1))
fi

echo ""
echo "================================"
echo "Results: $PASS passed, $FAIL failed"
if [ "$FAIL" -gt 0 ]; then
    echo "SOME TESTS FAILED"
    exit 1
fi
echo "All tests passed."
