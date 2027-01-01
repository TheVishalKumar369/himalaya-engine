#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_TOOLCHAIN=0.0.23

BENCH_DIR="bench"
BACKUP_DIR="/tmp/himalaya_03a_backup"
mkdir -p "$BENCH_DIR"

swap_to_02b() {
    git show HEAD:engine/rendering.blood > engine/rendering.blood
    git show HEAD:shaders/terrain/terrain.fs > shaders/terrain/terrain.fs
    sed -i 's/himalaya_engine\.draw_mountain_sky(width, height, sky_t)/himalaya_engine.draw_sky_gradient(width, height, sky_t)/' \
        examples/nepal_viewer/main.blood
    blood build nepal_viewer.main -o build/nepal_viewer 2>&1 | tail -1
}

swap_to_03a() {
    cp "$BACKUP_DIR/rendering.blood" engine/rendering.blood
    cp "$BACKUP_DIR/terrain.fs" shaders/terrain/terrain.fs
    cp "$BACKUP_DIR/main.blood" examples/nepal_viewer/main.blood
    blood build nepal_viewer.main -o build/nepal_viewer 2>&1 | tail -1
}

run_bench() {
    local version=$1 quality=$2 run=$3
    local tag="${version}_${quality}_${run}"
    echo "  Running $tag ..."
    ./build/nepal_viewer --benchmark --preset 0 --quality "$quality" 2> "$BENCH_DIR/${tag}.log"
    grep "Median frame" "$BENCH_DIR/${tag}.log" | sed "s/^/    [$tag] /"
    grep "P99 frame" "$BENCH_DIR/${tag}.log" | sed "s/^/    [$tag] /"
}

echo "=== Interleaved Benchmark Suite ==="
echo "3 rounds x 2 versions x 2 qualities = 12 runs"
echo ""

for round in 1 2 3; do
    echo "--- Round $round: 03A ---"
    if [ "$round" -gt 1 ]; then
        swap_to_03a
    fi
    run_bench 03a medium "$round"
    run_bench 03a high "$round"

    echo "--- Round $round: 02B ---"
    swap_to_02b
    run_bench 02b medium "$round"
    run_bench 02b high "$round"
done

echo ""
echo "--- Restoring 03A ---"
swap_to_03a
echo "=== Done ==="
