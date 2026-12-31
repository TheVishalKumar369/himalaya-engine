# HIMALAYA Engine

An offline 3D terrain engine project in Blood, starting with Nepal.

**Public development preview · terrain query pilot.** This repository contains an experimental Blood math module and a working Python reference reader with synthetic tests. The interactive renderer and real Nepal datasets are not included yet.

The first milestone is reproducible measurement. A mountain may appear taller for a cinematic shot, but its reported source elevation should stay the same. The pilot tests that contract at 1× and 1.5× display scale. Independent field validation is pending.

## Quick start

```bash
git clone https://github.com/TheVishalKumar369/himalaya-engine.git
cd himalaya-engine
```

## Run offline on Linux

From this directory, use Python 3.9+ with the standard library. Choose a fresh test directory outside all real datasets.

```bash
python3 -m unittest -v
python3 parity.py synthetic-test
python3 reference.py synthetic-test/N28E083.hgt 28.5 83.5 --source synthetic --vertical arbitrary
```

Expected centre height is 2800 m on this invented ramp. The name mimics HGT file naming solely to exercise the parser. Never copy this tile into the real terrain cache. Two adjacent tiles share a boundary sample. For a 1201-sample edge there are 1200 intervals.

## Connect to Blood

The file terrain.blood is an uncompiled arithmetic module intended for adaptation to the existing namespace. It has no renderer dependencies. Use f64 coordinates and source heights. Implement the actual HGT reader, bounds, missing-value handling and JSON adapter in the repo. The Python program is an independent test oracle. Do not call it from the engine to generate answers.

Run the engine on the generated tile using synthetic-test/queries.json. For each query set the requested visual scale, call the actual measurement API, and return one JSON object with id, scale and height_m. Save the array as readings.json. Use null for missing height. Then run

```bash
python3 parity.py synthetic-test --check readings.json
```

The checker requires all 16 readings. Its 1e-6 metre tolerance tests arithmetic on synthetic data only. It makes no claim about survey accuracy.

## Input contract

Uncompressed one-degree HGT with 1201 or 3601 point samples per edge, north row first, signed big-endian 16-bit metres. Standard N/S and E/W filename encodes the southwest corner. Queries use latitude then longitude in decimal degrees, WGS 84 assumed. Endpoints are inclusive. Reject out-of-bounds inputs. Snap grid positions within 1e-9 sample intervals of an integer before interpolation. A -32768 corner with positive weight yields null. Ignore zero-weight corners. No gap filling, reprojection or vertical conversion. The source and vertical reference are declarations supplied by the operator. Confirm them from product metadata. The viewer's processed 512 grid is a separate derivative and cannot be read as raw HGT.

## Nepal pilot

Use a lawfully obtained, documented source tile covering the chosen viewpoint. Record provider, product version, acquisition epoch, source URL, license, checksum, grid registration, CRS, vertical datum, void policy and all processing. Cross-check the native samples and interpolated results against an independent GIS implementation with matching pixel registration. Separately compare against independent surveyed reference points with compatible datums, dates and uncertainty. Report count, coverage, signed bias, MAE and RMSE by slope and land cover. Until then describe field accuracy as unvalidated.

See [GDAL HGT](https://gdal.org/en/stable/drivers/raster/srtmhgt.html) and [NASA Earthdata](https://www.earthdata.nasa.gov/). The pilot requires no cloud account, token, paid API or network connection.
