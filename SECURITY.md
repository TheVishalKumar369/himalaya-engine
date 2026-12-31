# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| 0.1.0-alpha | Current development |

## Reporting a Vulnerability

HIMALAYA Engine is an experimental project in early alpha. If you discover a security issue, please report it by opening a GitHub issue or contacting the maintainer directly.

The engine runs entirely offline and does not make network connections during operation. It reads local terrain data files and renders 3D graphics.

## Scope

Security considerations for this project include:
- Buffer overflows in heightmap parsing
- Path traversal in file loading
- Shader compilation injection (GLSL)

The engine does not handle authentication, user data, or network traffic.
