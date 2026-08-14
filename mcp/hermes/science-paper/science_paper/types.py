"""Shared connector framework for scientific literature databases.

Mirrors the connector contract from the openscience project
(backend/cli/src/science/connectors/types.ts): each connector is a thin,
uniform wrapper over ONE public scholarly API. T2/T3 fill in the real
implementations under science_paper/connectors/.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, TypedDict, runtime_checkable


@dataclass
class ConnectorHit:
    """A single normalized search result from a connector."""

    id: str
    title: str
    summary: str | None = None
    url: str | None = None
    score: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class SearchOptions(TypedDict, total=False):
    """Options accepted by ``Connector.search``."""

    limit: int | None
    params: dict[str, Any]


class FetchOptions(TypedDict, total=False):
    """Options accepted by ``Connector.fetch`` / ``Connector.fetchFile``."""

    format: str | None
    params: dict[str, Any]


@dataclass
class FetchedFile:
    """A record retrieved as a file rather than a structured record."""

    body: str
    mime: str


@runtime_checkable
class Connector(Protocol):
    """The uniform contract every literature source implements.

    Implementations may also expose the metadata attributes used by the
    registry catalog (id, name, domain, description, formats).
    """

    id: str
    name: str
    domain: str
    description: str
    formats: list[str] | None

    def search(self, query: str, opts: SearchOptions | None = None) -> list[ConnectorHit]: ...

    def fetch(self, id: str, opts: FetchOptions | None = None) -> dict[str, Any] | None: ...

    def fetchFile(self, id: str, format: str, opts: FetchOptions | None = None) -> FetchedFile: ...
