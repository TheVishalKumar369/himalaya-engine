[![HIMALAYA Engine](docs/media/ridge.svg)](README.md)

[Home](README.md)  ·  [Architecture](ARCHITECTURE.md)  ·  [Accuracy](ACCURACY.md)  ·  [Data policy](DATA_POLICY.md)  ·  [Validation](SCIENTIFIC_VALIDATION.md)  ·  **Contribute**

# Contributing to HIMALAYA Engine

Thank you for your interest in contributing.

## Status

HIMALAYA Engine is in early alpha development. We welcome bug reports, documentation improvements, and discussions. Large feature contributions should be discussed in an issue first.

## Getting Started

1. Fork the repository
2. Create a feature branch from `main`
3. Follow the build instructions in README.md
4. Run the full verification suite before submitting: `./scripts/test.sh`

## Code Style

- Blood source files use the conventions from the Blood language documentation
- GLSL shaders target version 330 (OpenGL 3.3)
- Python scripts use standard library only where possible
- No trailing semicolons in Blood code

## What We Need Help With

- Geospatial validation against independent reference data
- Dataset processing tools for additional elevation sources
- Documentation and tutorials
- Performance optimization for integrated graphics
- Cross-platform testing (currently Linux x86-64 only)

## What to Avoid

- Do not submit proprietary datasets or copyrighted assets
- Do not add cloud service dependencies (the engine must work offline)
- Do not claim scientific accuracy without measured validation results
- Do not add paid dependencies or services

## Reporting Issues

Please include:
- Operating system and GPU
- Blood toolchain version
- Steps to reproduce
- Expected vs actual behavior
