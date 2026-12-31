#!/bin/bash
set -e
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd "$(dirname "$0")/.."

echo "Running Blood type checks..."
blood check

echo ""
echo "Running Python reference tests..."
python3 -m unittest test_reference -v

echo ""
echo "Running parity tests..."
if [ ! -d synthetic-test ]; then
    python3 parity.py synthetic-test
fi
echo "All tests passed."
