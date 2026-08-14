"""In-memory registry of connectors, mirroring openscience's ConnectorRegistry."""

from __future__ import annotations

from typing import Any

from .types import Connector


class Registry:
    """In-memory registry of connectors, keyed by connector id."""

    def __init__(self) -> None:
        self._connectors: dict[str, Connector] = {}

    def register(self, connector: Connector) -> None:
        if connector.id in self._connectors:
            raise ValueError(f'Connector "{connector.id}" is already registered')
        self._connectors[connector.id] = connector

    def get(self, id: str) -> Connector | None:
        return self._connectors.get(id)

    def has(self, id: str) -> bool:
        return id in self._connectors

    def all(self) -> list[Connector]:
        return list(self._connectors.values())

    def by_domain(self, domain: str) -> list[Connector]:
        return [c for c in self.all() if c.domain == domain]

    def catalog(self) -> list[dict[str, Any]]:
        """Serializable catalog entries for tools/UI (drops search/fetch functions)."""
        return [
            {
                "id": c.id,
                "name": c.name,
                "domain": c.domain,
                "description": c.description,
                "formats": list(c.formats or []),
            }
            for c in self.all()
        ]


registry = Registry()
