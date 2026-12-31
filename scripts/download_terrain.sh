#!/bin/bash
set -e

DEST="$(dirname "$0")/../datasets/nepal"
mkdir -p "$DEST"

echo "Downloading NASA SRTM 30m tiles for Annapurna region..."
echo "Source: AWS Terrain Tiles (public domain, NASA/USGS)"
echo ""

# Download SRTM 1-arcsecond tiles (N28E083, N28E084)
for tile in N28E083 N28E084; do
    if [ -f "$DEST/${tile}.hgt" ]; then
        echo "$tile.hgt already exists, skipping."
    else
        echo "Downloading ${tile}.hgt.gz..."
        curl -fSL "https://s3.amazonaws.com/elevation-tiles-prod/skadi/N28/${tile}.hgt.gz" \
            -o "$DEST/${tile}.hgt.gz"
        echo "Extracting..."
        gunzip "$DEST/${tile}.hgt.gz"
        echo "Done: $DEST/${tile}.hgt ($(stat -c%s "$DEST/${tile}.hgt") bytes)"
    fi
done

echo ""
echo "Processing heightmap..."
python3 "$(dirname "$0")/../tools/geospatial/process_terrain.py" \
    --tiles "$DEST/N28E083.hgt" "$DEST/N28E084.hgt" \
    --output "$DEST/annapurna_512_u16.raw" \
    --south 28.2 --north 28.7 --west 83.6 --east 84.1 \
    --size 512

echo ""
echo "Dataset ready: $DEST/annapurna_512_u16.raw"
echo "Region: 28.2N-28.7N, 83.6E-84.1E (Annapurna/Ghandruk)"
echo "License: Public domain (NASA/USGS SRTM)"
