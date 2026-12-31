# Changelog

All notable changes to HIMALAYA Engine are documented here.

## [0.1.0-alpha] - 2026-12-31

### Added
- Core engine library with modular Blood source files
- Geospatial module with WGS84 coordinate system, geographic bounds, bilinear interpolation
- Source/render terrain separation: rendering exaggeration never alters scientific measurements
- Terrain chunk renderer loading NASA SRTM u16 heightmaps (512x512, 4x4 grid, 524K triangles)
- Geographic coordinate conversion (world-to-geo, geo-to-world)
- Elevation query API returning source measurements in meters
- FPS fly camera with WASD/mouse/shift-run controls
- GLSL 330 terrain shader with procedural materials, snow, atmospheric fog, ACES tonemapping
- 10 render/debug modes (standard, albedo, normals, snow mask, materials, lighting, atmosphere, flat grey, grey+light, elevation)
- Sky gradient renderer with sun-angle interpolation
- Nepal viewer example application (Annapurna/Ghandruk region)
- Scientific data panel showing dataset source, CRS, vertical datum, accuracy status
- Vertical exaggeration toggle (0.8x / 1.0x / 1.2x / 1.5x)
- Lighting presets (Neutral Daylight / Himalayan Sunrise)
- Python reference HGT reader with bilinear interpolation
- Synthetic parity test suite (8 unit tests + 16-reading parity check)
- Terrain download and processing scripts
- Dataset manifest with full provenance metadata
- Build/run/test scripts
