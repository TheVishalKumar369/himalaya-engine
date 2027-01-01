"""
Phase 2.3D — Annapurna terrain integration for measurement queries.

Demonstrates practical measurement between geographic features using
real SRTM terrain data and the Blood ENU measurement engine.

VERTICAL DATUM WARNING:
  SRTM elevations are orthometric (EGM96 geoid), NOT WGS84 ellipsoidal.
  The geoid undulation in the Annapurna region is approximately -30 to -25 m
  (the geoid is below the WGS84 ellipsoid). All elevation values in this
  test are labeled as orthometric and are NEVER silently assigned to the
  WGS84 height_m field without explicit annotation.

  Horizontal distances computed via ENU use h=0 (on the ellipsoid) to avoid
  mixing datums. Height differences are reported as orthometric (SRTM) and
  clearly distinguished from ellipsoidal height differences.
"""

import json
import math
import os
import struct
import subprocess
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.resolve()
COORD_QUERY = PROJECT_ROOT / "build" / "coord_query"
HGT_DIR = PROJECT_ROOT / "datasets" / "nepal"


def read_hgt_elevation(lat, lon, hgt_dir=HGT_DIR):
    """Read SRTM 1-arc-second elevation from HGT tile.

    Returns orthometric elevation in meters (EGM96 geoid), or None
    if the tile doesn't exist or the point is void (-32768).
    """
    lat_int = int(math.floor(lat))
    lon_int = int(math.floor(lon))
    ns = 'N' if lat_int >= 0 else 'S'
    ew = 'E' if lon_int >= 0 else 'W'
    filename = f"{ns}{abs(lat_int):02d}{ew}{abs(lon_int):03d}.hgt"
    filepath = hgt_dir / filename

    if not filepath.exists():
        return None

    # SRTM 1-arc-second: 3601 x 3601 grid
    grid_size = 3601
    frac_lat = lat - lat_int
    frac_lon = lon - lon_int

    row = int(round((1.0 - frac_lat) * (grid_size - 1)))
    col = int(round(frac_lon * (grid_size - 1)))
    row = max(0, min(grid_size - 1, row))
    col = max(0, min(grid_size - 1, col))

    offset = (row * grid_size + col) * 2

    with open(filepath, 'rb') as f:
        f.seek(offset)
        data = f.read(2)
        if len(data) < 2:
            return None
        elev = struct.unpack('>h', data)[0]  # HGT is big-endian signed 16-bit
        if elev == -32768:
            return None
        return float(elev)


def run_blood_measure(test_cases):
    """Run coord_query --measure and return results."""
    input_path = '/tmp/himalaya_annapurna_input.json'
    output_path = '/tmp/himalaya_annapurna_output.json'

    with open(input_path, 'w') as f:
        json.dump(test_cases, f)

    result = subprocess.run(
        [str(COORD_QUERY), '--measure', input_path, output_path],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"coord_query failed: {result.stderr}")

    with open(output_path) as f:
        return json.load(f)


# Well-known geographic features in the Annapurna region
# All coordinates are WGS84 lat/lon. Elevations are from published sources
# and verified against SRTM for approximate consistency.
ANNAPURNA_FEATURES = {
    "annapurna_i": {
        "name": "Annapurna I (summit)",
        "lat": 28.5964, "lon": 83.8203,
        "published_elev_m": 8091,
        "note": "10th highest peak in the world",
    },
    "annapurna_basecamp": {
        "name": "Annapurna Base Camp (ABC)",
        "lat": 28.5310, "lon": 83.8770,
        "published_elev_m": 4130,
        "note": "Popular trekking destination",
    },
    "pokhara_airport": {
        "name": "Pokhara Airport",
        "lat": 28.2005, "lon": 83.9821,
        "published_elev_m": 827,
        "note": "Gateway to Annapurna region",
    },
    "phewa_lake": {
        "name": "Phewa Lake (center)",
        "lat": 28.2095, "lon": 83.9482,
        "published_elev_m": 784,
        "note": "Second largest lake in Nepal",
    },
    "muktinath": {
        "name": "Muktinath Temple",
        "lat": 28.8174, "lon": 83.8694,
        "published_elev_m": 3710,
        "note": "Sacred pilgrimage site",
    },
}


@unittest.skipUnless(
    (HGT_DIR / "N28E083.hgt").exists() and (HGT_DIR / "N28E084.hgt").exists(),
    "SRTM HGT tiles not available"
)
class TestAnnapurnaMeasurement(unittest.TestCase):
    """Practical measurement queries using Annapurna terrain data."""

    def test_srtm_elevation_sanity(self):
        """Verify SRTM elevations approximately match published values."""
        print("\n" + "="*70)
        print("SRTM Elevation Verification (orthometric, EGM96)")
        print("="*70)

        for key, feat in ANNAPURNA_FEATURES.items():
            elev = read_hgt_elevation(feat['lat'], feat['lon'])
            if elev is None:
                self.skipTest(f"No elevation data for {feat['name']}")
                continue

            diff = abs(elev - feat['published_elev_m'])
            status = "OK" if diff < 500 else "WARN"

            print(f"  {feat['name']:35s}: SRTM={elev:7.0f}m, "
                  f"published={feat['published_elev_m']:7.0f}m, "
                  f"diff={diff:+.0f}m [{status}]")

            # SRTM is a DEM, not a peak elevation model — summit cells
            # average over ~30m area, so peaks can be hundreds of meters low
            if 'summit' not in feat['name'].lower():
                self.assertLess(diff, 500,
                    f"{feat['name']}: SRTM differs from published by {diff}m")

        print(
            "\nNote: SRTM is a terrain model (30m resolution). Summit\n"
            "elevations may be significantly lower than published peak\n"
            "heights due to spatial averaging."
        )

    def test_annapurna_to_basecamp_measurement(self):
        """Measure distance from Annapurna I summit to ABC."""
        a = ANNAPURNA_FEATURES["annapurna_i"]
        b = ANNAPURNA_FEATURES["annapurna_basecamp"]

        # Use midpoint as frame origin for best tangent-plane accuracy
        origin_lat = (a['lat'] + b['lat']) / 2
        origin_lon = (a['lon'] + b['lon']) / 2

        cases = [{
            "origin_lat": origin_lat, "origin_lon": origin_lon, "origin_h": 0.0,
            "lat_a": a['lat'], "lon_a": a['lon'], "h_a": 0.0,
            "lat_b": b['lat'], "lon_b": b['lon'], "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])

        # SRTM elevations for vertical analysis
        elev_a = read_hgt_elevation(a['lat'], a['lon'])
        elev_b = read_hgt_elevation(b['lat'], b['lon'])

        print(f"\n{'='*70}")
        print(f"Measurement: {a['name']} → {b['name']}")
        print(f"{'='*70}")
        print(f"  Horizontal distance (ENU 2D): {r['distance_2d']:.1f} m "
              f"({r['distance_2d']/1000:.2f} km)")
        print(f"  Bearing (from North):         {r['bearing_deg']:.2f}°")
        if elev_a is not None and elev_b is not None:
            ortho_diff = elev_b - elev_a
            print(f"  SRTM elevation A:             {elev_a:.0f} m (orthometric, EGM96)")
            print(f"  SRTM elevation B:             {elev_b:.0f} m (orthometric, EGM96)")
            print(f"  Orthometric height diff:      {ortho_diff:+.0f} m")
            print(f"  NOTE: These are NOT ellipsoidal heights. Geoid undulation")
            print(f"        (~-28m in this region) is not applied.")

        # Sanity: summit-to-basecamp should be ~8-10 km horizontal
        self.assertGreater(r['distance_2d'], 5000)
        self.assertLess(r['distance_2d'], 15000)

    def test_pokhara_to_annapurna_measurement(self):
        """Measure line-of-sight distance from Pokhara to Annapurna I."""
        a = ANNAPURNA_FEATURES["pokhara_airport"]
        b = ANNAPURNA_FEATURES["annapurna_i"]

        origin_lat = (a['lat'] + b['lat']) / 2
        origin_lon = (a['lon'] + b['lon']) / 2

        cases = [{
            "origin_lat": origin_lat, "origin_lon": origin_lon, "origin_h": 0.0,
            "lat_a": a['lat'], "lon_a": a['lon'], "h_a": 0.0,
            "lat_b": b['lat'], "lon_b": b['lon'], "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])

        elev_a = read_hgt_elevation(a['lat'], a['lon'])
        elev_b = read_hgt_elevation(b['lat'], b['lon'])

        print(f"\n{'='*70}")
        print(f"Measurement: {a['name']} → {b['name']}")
        print(f"{'='*70}")
        print(f"  Horizontal distance (ENU 2D): {r['distance_2d']:.1f} m "
              f"({r['distance_2d']/1000:.2f} km)")
        print(f"  Bearing (from North):         {r['bearing_deg']:.2f}°")
        if elev_a is not None and elev_b is not None:
            ortho_diff = elev_b - elev_a
            print(f"  SRTM elevation A:             {elev_a:.0f} m (orthometric)")
            print(f"  SRTM elevation B:             {elev_b:.0f} m (orthometric)")
            print(f"  Orthometric height diff:      {ortho_diff:+.0f} m")

        # Pokhara to Annapurna: ~45-50 km
        self.assertGreater(r['distance_2d'], 30000)
        self.assertLess(r['distance_2d'], 60000)

    def test_phewa_lake_to_pokhara_airport(self):
        """Measure short distance within Pokhara city."""
        a = ANNAPURNA_FEATURES["phewa_lake"]
        b = ANNAPURNA_FEATURES["pokhara_airport"]

        cases = [{
            "origin_lat": a['lat'], "origin_lon": a['lon'], "origin_h": 0.0,
            "lat_a": a['lat'], "lon_a": a['lon'], "h_a": 0.0,
            "lat_b": b['lat'], "lon_b": b['lon'], "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])

        print(f"\n{'='*70}")
        print(f"Measurement: {a['name']} → {b['name']}")
        print(f"{'='*70}")
        print(f"  Horizontal distance (ENU 2D): {r['distance_2d']:.1f} m "
              f"({r['distance_2d']/1000:.2f} km)")
        print(f"  Bearing (from North):         {r['bearing_deg']:.2f}°")

        # Phewa Lake to airport: ~3-5 km
        self.assertGreater(r['distance_2d'], 2000)
        self.assertLess(r['distance_2d'], 7000)

    def test_muktinath_to_annapurna(self):
        """Measure north-south distance across the Annapurna massif."""
        a = ANNAPURNA_FEATURES["muktinath"]
        b = ANNAPURNA_FEATURES["annapurna_i"]

        origin_lat = (a['lat'] + b['lat']) / 2
        origin_lon = (a['lon'] + b['lon']) / 2

        cases = [{
            "origin_lat": origin_lat, "origin_lon": origin_lon, "origin_h": 0.0,
            "lat_a": a['lat'], "lon_a": a['lon'], "h_a": 0.0,
            "lat_b": b['lat'], "lon_b": b['lon'], "h_b": 0.0,
        }]
        results = run_blood_measure(cases)
        r = results[0]
        self.assertTrue(r['valid'])

        elev_a = read_hgt_elevation(a['lat'], a['lon'])
        elev_b = read_hgt_elevation(b['lat'], b['lon'])

        print(f"\n{'='*70}")
        print(f"Measurement: {a['name']} → {b['name']}")
        print(f"{'='*70}")
        print(f"  Horizontal distance (ENU 2D): {r['distance_2d']:.1f} m "
              f"({r['distance_2d']/1000:.2f} km)")
        print(f"  Bearing (from North):         {r['bearing_deg']:.2f}°")
        if elev_a is not None and elev_b is not None:
            ortho_diff = elev_b - elev_a
            print(f"  SRTM elevation A:             {elev_a:.0f} m (orthometric)")
            print(f"  SRTM elevation B:             {elev_b:.0f} m (orthometric)")
            print(f"  Orthometric height diff:      {ortho_diff:+.0f} m")

        # Muktinath to Annapurna: ~25-30 km
        self.assertGreater(r['distance_2d'], 15000)
        self.assertLess(r['distance_2d'], 40000)

    def test_elevation_profile_along_trek(self):
        """Sample elevation profile along the Annapurna trek route.

        Demonstrates terrain data integration without mixing vertical datums.
        All elevations are reported as orthometric (SRTM/EGM96) and never
        assigned to WGS84 ellipsoidal height fields.
        """
        # Simplified trek waypoints from Pokhara to ABC
        waypoints = [
            ("Pokhara", 28.200, 83.982),
            ("Nayapul", 28.282, 83.693),
            ("Tikhedhunga", 28.341, 83.730),
            ("Chhomrong", 28.380, 83.822),
            ("Bamboo", 28.438, 83.852),
            ("Deurali", 28.478, 83.870),
            ("ABC", 28.531, 83.877),
        ]

        print(f"\n{'='*70}")
        print("Elevation Profile: Pokhara → Annapurna Base Camp")
        print("(All elevations: orthometric, SRTM/EGM96)")
        print(f"{'='*70}")

        prev = None
        cumulative_dist = 0.0
        for name, lat, lon in waypoints:
            elev = read_hgt_elevation(lat, lon)
            elev_str = f"{elev:.0f}" if elev is not None else "N/A"

            if prev is not None:
                p_name, p_lat, p_lon = prev
                # Compute horizontal distance using ENU (h=0 to avoid datum mixing)
                cases = [{
                    "origin_lat": (lat + p_lat) / 2,
                    "origin_lon": (lon + p_lon) / 2,
                    "origin_h": 0.0,
                    "lat_a": p_lat, "lon_a": p_lon, "h_a": 0.0,
                    "lat_b": lat, "lon_b": lon, "h_b": 0.0,
                }]
                results = run_blood_measure(cases)
                r = results[0]
                self.assertTrue(r['valid'])
                seg_dist = r['distance_2d']
                cumulative_dist += seg_dist
                bearing = r['bearing_deg']

                print(f"  {p_name:20s} → {name:20s}: "
                      f"{seg_dist/1000:6.1f} km, "
                      f"bearing {bearing:5.1f}°, "
                      f"elev {elev_str}m")
            else:
                print(f"  Start: {name:20s}: elev {elev_str}m")

            prev = (name, lat, lon)

        print(f"  {'':20s}   Total horizontal:  {cumulative_dist/1000:6.1f} km")
        print(
            "\n  Note: These are straight-line segments between waypoints,\n"
            "  not terrain-following trail distances. Actual trek distance\n"
            "  is significantly longer due to switchbacks and terrain."
        )


if __name__ == '__main__':
    unittest.main(verbosity=2)
