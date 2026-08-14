"""Shared pytest fixtures / markers for science-paper connector tests."""

from __future__ import annotations

import httpx
import pytest

import science_paper.connectors.literature  # noqa: F401  (populates the registry)


def _network_available() -> bool:
    try:
        httpx.get(
            "https://api.openalex.org/works?search=transformer&per-page=1",
            timeout=5.0,
        ).raise_for_status()
        return True
    except Exception:
        return False


requires_network = pytest.mark.skipif(
    not _network_available(), reason="network unavailable; skipping live API smoke test"
)
