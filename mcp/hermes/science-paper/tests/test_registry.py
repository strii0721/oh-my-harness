"""Tests for the registry catalog and the MCP tool layer."""

from __future__ import annotations

import science_paper.server as server
from science_paper.registry import registry


def test_all_seven_literature_ids_registered():
    ids = {c["id"] for c in registry.catalog()}
    assert ids == {
        "arxiv",
        "openalex",
        "pubmed",
        "crossref",
        "semantic-scholar",
        "europepmc",
        "biorxiv",
    }
    for entry in registry.catalog():
        assert entry["domain"] == "literature"
        assert entry["description"]
        assert entry["name"]


def test_catalog_lists_implemented_connectors():
    catalog = {c["id"]: c for c in registry.catalog()}
    assert catalog["arxiv"]["description"]
    assert catalog["pubmed"]["description"]
    assert catalog["pubmed"]["formats"] == []
    assert catalog["biorxiv"]["formats"] == ["pdf"]


def test_unknown_db_returns_available_list():
    result = server.science_search("nosuchdb", "x")
    assert "No database" in result
    assert "arxiv" in result


def test_implemented_search_runs(monkeypatch):
    import science_paper.connectors.literature.arxiv as arxiv

    feed = """<feed xmlns="http://www.w3.org/2005/Atom">
      <entry><id>http://arxiv.org/abs/1706.03762v7</id><title>Attention</title>
      <summary>Summary text.</summary>
      <link title="pdf" href="http://arxiv.org/pdf/1706.03762v7"/>
      <author><name>A</name></author></entry></feed>"""
    monkeypatch.setattr(arxiv, "_http_get", lambda url: feed)
    result = server.science_search("arxiv", "attention")
    assert "Attention" in result
    assert "1706.03762v7" in result
    assert "**pdf**: http://arxiv.org/pdf/1706.03762v7" in result


def test_fetch_render_surfaces_pdf():
    from science_paper.server import _render_record

    flat = {"id": "1706.03762", "title": "T", "pdf": "http://arxiv.org/pdf/1706.03762"}
    assert "**pdf**: http://arxiv.org/pdf/1706.03762" in _render_record("arxiv", flat)

    nested = {"id": "W123", "title": "T", "extra": {"pdf": "http://example.com/x.pdf"}}
    assert "**pdf**: http://example.com/x.pdf" in _render_record("openalex", nested)
