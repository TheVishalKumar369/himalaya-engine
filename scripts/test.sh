#!/bin/bash
# Canonical local verification for HIMALAYA Engine.
# Covers: Blood type check, all Python test suites (including scientific
# evidence with pyproj), example builds, and Blood/Python HGT parity.
#
# This is the single verification entry point. scripts/verify_local.sh
# delegates here.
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
echo " HIMALAYA Engine — Local Verification"
echo "=========================================="

# --- Ensure pyproj venv exists for scientific evidence tests ---
VENV=/tmp/himalaya-venv
if ! "$VENV/bin/python" -c "import pyproj" 2>/dev/null; then
    echo ""
    echo "--- Setting up pyproj venv at $VENV ---"
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --quiet pyproj
fi
PYPROJ_PYTHON="$VENV/bin/python"

echo ""
echo "=== Stage 1: Blood type check ==="
run_check "Blood type check" blood check

echo ""
echo "=== Stage 2: Python test suites ==="
run_check "test_reference (9 tests)" python3 -m unittest test_reference -v
run_check "test_process_terrain (12 tests)" python3 -m unittest test_process_terrain -v
run_check "test_validation (41 tests)" python3 -m unittest test_validation -v
run_check "test_scientific_evidence (22 tests)" "$PYPROJ_PYTHON" -m unittest test_scientific_evidence -v

echo ""
echo "=== Stage 3: Blood builds ==="
mkdir -p build
run_check "Build nepal_viewer" blood build nepal_viewer.main -o build/nepal_viewer
run_check "Build hgt_query" blood build hgt_query.main -o build/hgt_query
run_check "Build hello_terrain" blood build hello_terrain.main -o build/hello_terrain
run_check "Build terrain_info" blood build terrain_info.main -o build/terrain_info
run_check "Build coord_query" blood build coord_query.main -o build/coord_query

echo ""
echo "=== Stage 4: Headless terrain tests ==="
run_check "Headless terrain tests (22 tests)" python3 -m unittest test_headless_terrain -v

echo ""
echo "=== Stage 5: Blood/Python HGT parity ==="
rm -rf synthetic-test
rm -f readings.json
python3 parity.py synthetic-test
./build/hgt_query synthetic-test synthetic-test/queries.json
run_check "Parity check (16 readings)" python3 parity.py synthetic-test --check readings.json
rm -f readings.json

echo ""
echo "=== Stage 6: Blood native tests ==="
run_check "Coordinate tests (114 tests)" blood test engine/coordinates_tests.blood

echo ""
echo "=== Stage 7: Coordinate conversion verification ==="
run_check "Coordinate conversions (18 tests, 184 points)" "$PYPROJ_PYTHON" -m unittest test_coordinate_conversions -v

echo ""
echo "=== Stage 8: ENU conversion verification ==="
run_check "ENU conversions (32 tests, 1049+ points)" "$PYPROJ_PYTHON" -m unittest test_enu_conversions -v

echo ""
echo "=== Stage 9: Measurement verification ==="
run_check "Blood measurement tests (39 tests)" blood test engine/measurement_tests.blood
run_check "Measurement vs pyproj (32 tests, 360+ pairs)" "$PYPROJ_PYTHON" -m unittest test_measurement -v
run_check "Annapurna integration (6 tests)" "$PYPROJ_PYTHON" -m unittest test_annapurna_measurement -v

echo ""
echo "=========================================="
echo " Results: $PASS/$TOTAL passed, $FAIL failed"
echo "=========================================="
if [ "$FAIL" -gt 0 ]; then
    echo "SOME CHECKS FAILED"
    exit 1
fi
echo "All checks passed."
