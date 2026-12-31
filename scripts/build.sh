#!/bin/bash
set -e
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

cd "$(dirname "$0")/.."

# Build raylib backend if needed
if [ ! -f raylib-blood/build/libraylib_backend.a ]; then
    echo "Building raylib backend..."
    cd raylib-blood
    make fetch 2>/dev/null || true
    make backend
    cd ..
fi

mkdir -p build

echo "Checking engine..."
blood check

echo "Building nepal_viewer..."
blood build nepal_viewer.main -o build/nepal_viewer

echo "Building hgt_query..."
blood build hgt_query.main -o build/hgt_query

echo "Building hello_terrain..."
blood build hello_terrain.main -o build/hello_terrain

echo "Done."
echo "  nepal_viewer:  build/nepal_viewer ($(stat -c%s build/nepal_viewer) bytes)"
echo "  hgt_query:     build/hgt_query ($(stat -c%s build/hgt_query) bytes)"
echo "  hello_terrain: build/hello_terrain ($(stat -c%s build/hello_terrain) bytes)"
