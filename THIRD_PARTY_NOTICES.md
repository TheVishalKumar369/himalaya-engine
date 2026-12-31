# Third-Party Notices

This file documents the licenses of all third-party software and data
used by HIMALAYA Engine. Engine source code is licensed separately
from geographic datasets — see the sections below.

---

## Software Dependencies

### Blood (compiler and standard library)

- Repository: https://github.com/anomalyco/blood
- Website: https://blood-lang.org/
- License: MIT
- Copyright: 2026 Anomaly
- Description: Programming language compiler and standard library
- Usage: Build-time dependency (the compiler); runtime standard library linked into all binaries

### raylib-blood

- Repository: https://github.com/spinualexandru/raylib-blood
- License: zlib/libpng
- Description: Blood language port of raylib 6.5-dev for Linux desktops
- Usage: Rendering, windowing, input, audio

### raylib

- Repository: https://github.com/raysan5/raylib
- License: zlib/libpng
- Copyright: 2013-2026 Ramon Santamaria (@raysan5)
- Description: Simple and easy-to-use library for videogame programming
- Usage: Underlying C library compiled as the raylib-blood backend

### GLFW

- Repository: https://github.com/glfw/glfw
- License: zlib/libpng
- Copyright: 2002-2006 Marcus Geelnard, 2006-2019 Camilla Löwy
- Description: Multi-platform library for OpenGL, window and input
- Usage: Embedded in raylib for platform abstraction

### miniaudio

- Repository: https://github.com/mackron/miniaudio
- License: MIT or public domain (Unlicense), dual-licensed
- Description: Single-header audio playback and capture library
- Usage: Embedded in raylib for audio

### stb libraries (stb_image, stb_image_write, stb_truetype, stb_vorbis, etc.)

- Repository: https://github.com/nothings/stb
- License: MIT or public domain (Unlicense), dual-licensed
- Description: Single-header libraries for image loading, font rendering, etc.
- Usage: Embedded in raylib for image and font loading

### dr_libs (dr_flac, dr_mp3, dr_wav)

- Repository: https://github.com/mackron/dr_libs
- License: MIT or public domain (Unlicense), dual-licensed
- Description: Single-header audio decoders
- Usage: Embedded in raylib for audio format decoding

### cgltf

- Repository: https://github.com/jkuhlmann/cgltf
- License: MIT
- Description: Single-header glTF 2.0 parser
- Usage: Embedded in raylib for 3D model loading

### par_shapes

- Repository: https://github.com/prideout/par
- License: MIT
- Description: Procedural mesh generation
- Usage: Embedded in raylib for shape generation

### GLAD (OpenGL loader)

- Repository: https://github.com/Dav1dde/glad
- License: MIT
- Description: Multi-language OpenGL loader-generator
- Usage: Embedded in raylib for OpenGL function loading

---

## Geographic Data

Geographic datasets are **not** source code and carry their own terms.
No geographic data is distributed in this repository — users download
it separately via `scripts/download_terrain.sh`.

### Mapzen Terrain Tiles

- Distributor: Mapzen / Tilezen (now maintained by Nextzen)
- Repository: https://github.com/tilezen/joerd
- Source URL: https://s3.amazonaws.com/elevation-tiles-prod/skadi/
- License: Mapzen released these tiles under open terms; however, the
  composite product includes data from multiple upstream providers with
  their own requirements (see below).
- Description: Composite elevation tiles in HGT format, gap-filled and
  mosaicked from multiple sources.
- Note: These are NOT raw NASA SRTM tiles. Per-pixel provenance is
  unknown — any given pixel may originate from SRTM, ASTER GDEM, NED,
  ETOPO1, or GMTED2010.

### NASA SRTM (upstream source in Mapzen tiles)

- Provider: NASA / USGS
- License: Public domain (U.S. government work)
- Attribution: NASA Shuttle Radar Topography Mission (SRTM)
- Description: Radar-derived elevation data, ~30m resolution, Feb 2000

### ASTER GDEM (upstream source in Mapzen tiles)

- Provider: NASA and Japan's Ministry of Economy, Trade and Industry (METI)
- License: Freely available, but redistribution requires acknowledgment
- Required attribution: "ASTER GDEM is a product of NASA and METI"
- Description: Stereo-optical elevation data, ~30m resolution
- Note: ASTER GDEM has specific redistribution terms that differ from
  SRTM's public domain status. Since per-pixel provenance in Mapzen
  tiles is unknown, this attribution applies to any region that may
  contain ASTER-derived pixels.

### ETOPO1 (upstream source in Mapzen tiles)

- Provider: NOAA National Centers for Environmental Information
- License: Public domain (U.S. government work)
- Attribution: Amante, C. and B.W. Eakins, 2009. ETOPO1 1 Arc-Minute
  Global Relief Model. NOAA Technical Memorandum NESDIS NGDC-24.
- Description: Global relief model for ocean bathymetry and land topography

### NED (upstream source in Mapzen tiles)

- Provider: USGS
- License: Public domain (U.S. government work)
- Description: National Elevation Dataset, covering the United States
