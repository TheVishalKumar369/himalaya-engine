#!/usr/bin/env python3
"""Independently verify benchmark statistics from nepal_viewer output.

Reads benchmark log files (stderr captures), extracts raw frame timings
from CSV_START/CSV_END markers, computes statistics, and verifies:
  min <= median <= P95 <= P99 <= max

Also compares computed statistics against the values reported by the
Blood benchmark code to confirm they match.
"""

import sys
import os
import re
import statistics

def parse_log(path):
    """Parse a benchmark log file, extracting reported stats and raw frame times."""
    reported = {}
    raw_ms = []
    in_csv = False

    with open(path) as f:
        for line in f:
            line = line.strip()

            # Extract reported statistics
            m = re.match(r'Median frame:\s+([\d.]+)ms', line)
            if m:
                reported['median'] = float(m.group(1))
            m = re.match(r'P95 frame:\s+([\d.]+)ms', line)
            if m:
                reported['p95'] = float(m.group(1))
            m = re.match(r'P99 frame:\s+([\d.]+)ms', line)
            if m:
                reported['p99'] = float(m.group(1))
            m = re.match(r'Min frame:\s+([\d.]+)ms', line)
            if m:
                reported['min'] = float(m.group(1))
            m = re.match(r'Max frame:\s+([\d.]+)ms', line)
            if m:
                reported['max'] = float(m.group(1))
            m = re.match(r'Avg FPS:\s+([\d.]+)', line)
            if m:
                reported['avg_fps'] = float(m.group(1))
            m = re.match(r'BENCHMARK:\s+(\d+) frames', line)
            if m:
                reported['n_frames'] = int(m.group(1))
            m = re.match(r'Quality:\s+(\w+)', line)
            if m:
                reported['quality'] = m.group(1)

            # Extract raw CSV data
            if line.startswith('CSV_START'):
                in_csv = True
                continue
            if line == 'CSV_END':
                in_csv = False
                continue
            if in_csv:
                try:
                    raw_ms.append(float(line))
                except ValueError:
                    pass

    return reported, raw_ms


def compute_stats(raw_ms):
    """Compute statistics from raw frame time array (in ms)."""
    n = len(raw_ms)
    sorted_ms = sorted(raw_ms)
    return {
        'n': n,
        'min': sorted_ms[0],
        'median': sorted_ms[n // 2],
        'p95': sorted_ms[n * 95 // 100],
        'p99': sorted_ms[n * 99 // 100],
        'max': sorted_ms[-1],
        'mean': statistics.mean(raw_ms),
        'stdev': statistics.stdev(raw_ms) if n > 1 else 0.0,
        'avg_fps': n / (sum(t / 1000.0 for t in raw_ms)),
    }


def verify_ordering(stats):
    """Verify min <= median <= P95 <= P99 <= max."""
    checks = [
        ('min <= median', stats['min'] <= stats['median']),
        ('median <= P95', stats['median'] <= stats['p95']),
        ('P95 <= P99', stats['p95'] <= stats['p99']),
        ('P99 <= max', stats['p99'] <= stats['max']),
    ]
    return checks


def compare_reported(reported, computed):
    """Compare reported vs computed values, returning discrepancies."""
    diffs = []
    tol = 0.015  # 0.015ms tolerance for float rounding
    for key in ['min', 'median', 'p95', 'p99', 'max']:
        if key in reported:
            r = reported[key]
            c = computed[key]
            if abs(r - c) > tol:
                diffs.append((key, r, c, abs(r - c)))
    return diffs


def analyze_file(path):
    """Analyze a single benchmark log file."""
    name = os.path.basename(path)
    print(f"\n{'='*60}")
    print(f"File: {name}")
    print(f"{'='*60}")

    reported, raw_ms = parse_log(path)

    if not raw_ms:
        print("  ERROR: No raw frame timing data found")
        return False

    print(f"  Frames: {len(raw_ms)}")
    if 'quality' in reported:
        print(f"  Quality: {reported['quality']}")

    stats = compute_stats(raw_ms)
    print(f"\n  Computed statistics:")
    print(f"    Min:    {stats['min']:.4f} ms")
    print(f"    Median: {stats['median']:.4f} ms")
    print(f"    Mean:   {stats['mean']:.4f} ms")
    print(f"    P95:    {stats['p95']:.4f} ms")
    print(f"    P99:    {stats['p99']:.4f} ms")
    print(f"    Max:    {stats['max']:.4f} ms")
    print(f"    Stdev:  {stats['stdev']:.4f} ms")
    print(f"    Avg FPS:{stats['avg_fps']:.2f}")

    # Verify ordering
    checks = verify_ordering(stats)
    all_pass = True
    print(f"\n  Ordering verification:")
    for label, ok in checks:
        status = "PASS" if ok else "FAIL"
        if not ok:
            all_pass = False
        print(f"    {label}: {status}")

    # Compare with reported values
    if reported:
        diffs = compare_reported(reported, stats)
        if diffs:
            print(f"\n  Reported vs computed discrepancies:")
            for key, r, c, d in diffs:
                print(f"    {key}: reported={r:.4f}, computed={c:.4f}, diff={d:.4f}")
            all_pass = False
        else:
            print(f"\n  Reported values match computed: PASS")

    return all_pass, stats


def main():
    if len(sys.argv) < 2:
        print("Usage: verify_benchmark.py <log_file> [log_file ...]")
        sys.exit(1)

    results = {}
    all_pass = True
    for path in sys.argv[1:]:
        ok, stats = analyze_file(path)
        results[os.path.basename(path)] = stats
        if not ok:
            all_pass = False

    # Summary table if multiple files
    if len(results) > 1:
        print(f"\n{'='*60}")
        print("SUMMARY TABLE")
        print(f"{'='*60}")
        print(f"{'File':<25} {'Median':>8} {'P95':>8} {'P99':>8} {'Max':>8} {'Stdev':>7}")
        for name, s in results.items():
            print(f"{name:<25} {s['median']:>8.2f} {s['p95']:>8.2f} {s['p99']:>8.2f} {s['max']:>8.2f} {s['stdev']:>7.3f}")

    print(f"\nOverall: {'ALL PASS' if all_pass else 'FAILURES DETECTED'}")
    sys.exit(0 if all_pass else 1)


if __name__ == '__main__':
    main()
