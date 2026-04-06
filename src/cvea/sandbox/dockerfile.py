from __future__ import annotations

ECOSYSTEM_IMAGES = {
    "npm": "node:22-alpine",
    "pypi": "python:3.13-slim",
    "go": "golang:1.24-alpine",
    "crates.io": "rust:1.83-slim",
}


def get_base_image(ecosystem: str) -> str:
    return ECOSYSTEM_IMAGES.get(ecosystem, "python:3.13-slim")
