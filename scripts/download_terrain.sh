#!/bin/bash
set -e

DEST="$(dirname "$0")/../datasets/nepal"
mkdir -p "$DEST"

echo "Downloading elevation tiles for Annapurna region..."
echo ""
echo "PROVENANCE NOTICE:"
echo "  Distributor:  Mapzen / Tilezen (via AWS S3)"
echo "  Bucket:       s3://elevation-tiles-prod/skadi/"
echo "  Upstream:     Multiple sources including NASA SRTM, ASTER GDEM, NED, ETOPO1"
echo "  Product:      Mapzen Terrain Tiles (1 arcsecond, HGT format)"
echo "  Processing:   Mapzen applied gap-filling and mosaicking from multiple sources"
echo "  IMPORTANT:    These tiles are NOT raw NASA SRTM v3. They are a Mapzen composite"
echo "                product that uses SRTM as one of several sources. The exact upstream"
echo "                data for each pixel is not documented per-tile."
echo "  License:      Public domain (component datasets are public domain)"
echo "  See:          https://github.com/tilezen/joerd"
echo ""

DOWNLOAD_DATE=$(date -u +%Y-%m-%d)

for tile in N28E083 N28E084; do
    if [ -f "$DEST/${tile}.hgt" ]; then
        echo "$tile.hgt already exists, skipping."
    else
        echo "Downloading ${tile}.hgt.gz..."
        curl -fSL "https://s3.amazonaws.com/elevation-tiles-prod/skadi/N28/${tile}.hgt.gz" \
            -o "$DEST/${tile}.hgt.gz"
        echo "Extracting..."
        gunzip "$DEST/${tile}.hgt.gz"
        FSIZE=$(stat -c%s "$DEST/${tile}.hgt")
        SHA256=$(sha256sum "$DEST/${tile}.hgt" | cut -d' ' -f1)
        echo "Done: $DEST/${tile}.hgt ($FSIZE bytes, sha256: $SHA256)"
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
echo "Updating provenance metadata..."
python3 -c "
import json
from pathlib import Path
meta_path = Path('$DEST/annapurna_512_u16.json')
meta = json.loads(meta_path.read_text())
meta['source'] = 'Mapzen Terrain Tiles (composite, includes NASA SRTM among others)'
meta['source_url'] = 'https://s3.amazonaws.com/elevation-tiles-prod/skadi/'
meta['distributor'] = 'Mapzen / Tilezen via AWS S3'
meta['upstream_datasets'] = 'Multiple: NASA SRTM, ASTER GDEM, NED, ETOPO1 (per-pixel provenance unknown)'
meta['product_version'] = 'Mapzen joerd (version unknown)'
meta['acquisition_epoch'] = 'Mixed (SRTM: Feb 2000, others vary)'
meta['download_date'] = '$DOWNLOAD_DATE'
meta['processing_history'] = 'Mapzen gap-fill + mosaic -> HGT tiles -> bilinear resampling to 512x512 u16'
meta['license'] = 'Public domain (component datasets are public domain)'
meta['attribution'] = 'Elevation data from Mapzen Terrain Tiles; upstream sources include NASA/USGS SRTM'
meta_path.write_text(json.dumps(meta, indent=2))
print('Provenance metadata updated.')
"

echo ""
echo "Dataset ready: $DEST/annapurna_512_u16.raw"
echo "Region: 28.2N-28.7N, 83.6E-84.1E (Annapurna/Ghandruk)"
echo "License: Public domain"
