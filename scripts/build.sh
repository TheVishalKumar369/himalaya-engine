#!/bin/bash
set -e
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd "$(dirname "$0")/.."

echo "Checking engine..."
blood check

echo "Building nepal_viewer..."
blood build -p nepal_viewer -o build/nepal_viewer

echo "Done. Binary: build/nepal_viewer"
