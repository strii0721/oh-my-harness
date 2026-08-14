"""Literature connectors — scholarly / preprint databases.

All seven ids (arxiv, openalex, pubmed, crossref, semantic-scholar, europepmc,
biorxiv) are implemented and registered with the shared registry. Catalog
descriptions mirror the openscience connector set.
"""

from __future__ import annotations

from ...registry import registry
from .arxiv import ArxivConnector
from .biorxiv import BiorxivConnector
from .crossref import CrossrefConnector
from .europepmc import EuropepmcConnector
from .openalex import OpenAlexConnector
from .pubmed import PubmedConnector
from .semantic_scholar import SemanticScholarConnector

__all__ = [
    "ArxivConnector",
    "OpenAlexConnector",
    "PubmedConnector",
    "CrossrefConnector",
    "SemanticScholarConnector",
    "EuropepmcConnector",
    "BiorxivConnector",
]


def _register_all() -> None:
    for connector in (
        ArxivConnector(),
        OpenAlexConnector(),
        PubmedConnector(),
        CrossrefConnector(),
        SemanticScholarConnector(),
        EuropepmcConnector(),
        BiorxivConnector(),
    ):
        registry.register(connector)


_register_all()
