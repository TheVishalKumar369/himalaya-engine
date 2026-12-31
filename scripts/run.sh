#!/bin/bash
set -e
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd "$(dirname "$0")/.."

if [ ! -f build/nepal_viewer ]; then
    echo "Binary not found. Run scripts/build.sh first."
    exit 1
fi

./build/nepal_viewer "$@"
