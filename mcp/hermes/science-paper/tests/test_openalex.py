"""Tests for the OpenAlex connector (inverted index, short id, DOI fetch, mailto)."""

from __future__ import annotations

import pytest

from science_paper.connectors.literature import openalex
from science_paper.connectors.literature.openalex import OpenAlexConnector
from science_paper.connectors.literature.shared import from_inverted

from conftest import requires_network

SAMPLE_WORK = {
    "id": "https://openalex.org/W2626778328",
    "doi": "https://doi.org/10.65215/2q58a426",
    "display_name": "Attention Is All You Need",
    "publication_year": 2017,
    "cited_by_count": 12345,
    "relevance_score": 42.5,
    "abstract_inverted_index": {
        "attention": [0],
        "is": [1],
        "all": [2],
        "you": [3],
        "need": [4],
    },
    "authorships": [
        {"author": {"display_name": "Ashish Vaswani"}},
        {"author": {"display_name": "Noam Shazeer"}},
        {"author": {"display_name": "Niki Parmar"}},
        {"author": {"display_name": "Jakob Uszkoreit"}},
        {"author": {"display_name": "Llion Jones"}},
    ],
    "primary_location": {
        "source": {"display_name": "arXiv"},
        "landing_page_url": "https://arxiv.org/abs/1706.03762",
    },
}


def test_from_inverted_reconstructs_plain_text():
    index = {"the": [0], "cat": [2], "sat": [1]}
    assert from_inverted(index) == "the sat cat"
    assert from_inverted(None) is None
    assert from_inverted({}) is None


def test_short_id():
    assert openalex._short_id("https://openalex.org/W2626778328") == "W2626778328"
    assert openalex._short_id("W12345") == "W12345"
    assert openalex._short_id(None) == ""


def test_search_reconstructs_summary_and_short_id(monkeypatch):
    captured: dict[str, str] = {}

    def fake_get_json(url: str) -> dict:
        captured["url"] = url
        return {"meta": {"count": 1}, "results": [SAMPLE_WORK]}

    monkeypatch.setattr(openalex, "_http_get_json", fake_get_json)
    hits = OpenAlexConnector().search("transformer", {"limit": 3})
    assert len(hits) == 1
    hit = hits[0]
    assert hit.id == "W2626778328"
    assert hit.title == "Attention Is All You Need"
    assert hit.summary == "attention is all you need"
    assert hit.score == 42.5
    assert hit.url == "https://openalex.org/W2626778328"
    assert hit.extra is SAMPLE_WORK
    assert "search=transformer" in captured["url"]
    assert "per-page=3" in captured["url"]


def test_search_falls_back_to_cited_by_count_score(monkeypatch):
    work = {**SAMPLE_WORK, "relevance_score": None}
    monkeypatch.setattr(openalex, "_http_get_json", lambda url: {"results": [work]})
    hit = OpenAlexConnector().search("x")[0]
    assert hit.score == 12345


def test_search_default_mailto(monkeypatch):
    captured: dict[str, str] = {}

    def fake_get_json(url: str) -> dict:
        captured["url"] = url
        return {"results": [SAMPLE_WORK]}

    monkeypatch.setattr(openalex, "_http_get_json", fake_get_json)
    OpenAlexConnector().search("transformer")
    assert "mailto=support%40syntheticsciences.ai" in captured["url"]


def test_search_mailto_from_env(monkeypatch):
    monkeypatch.setenv("OPENALEX_MAILTO", "researcher@example.com")
    captured: dict[str, str] = {}

    def fake_get_json(url: str) -> dict:
        captured["url"] = url
        return {"results": [SAMPLE_WORK]}

    monkeypatch.setattr(openalex, "_http_get_json", fake_get_json)
    OpenAlexConnector().search("transformer")
    assert "mailto=researcher%40example.com" in captured["url"]


def test_fetch_w_id_uses_bare_id_path(monkeypatch):
    captured: dict[str, str] = {}

    def fake_get_json(url: str) -> dict:
        captured["url"] = url
        return SAMPLE_WORK

    monkeypatch.setattr(openalex, "_http_get_json", fake_get_json)
    rec = OpenAlexConnector().fetch("W2626778328")
    assert rec == SAMPLE_WORK
    assert "works/W2626778328?" in captured["url"]
    assert "doi:" not in captured["url"]


def test_fetch_doi_keeps_slash_and_colon_unencoded(monkeypatch):
    captured: dict[str, str] = {}

    def fake_get_json(url: str) -> dict:
        captured["url"] = url
        return SAMPLE_WORK

    monkeypatch.setattr(openalex, "_http_get_json", fake_get_json)
    rec = OpenAlexConnector().fetch("10.65215/2q58a426")
    assert rec is not None
    assert "works/doi:10.65215/2q58a426?" in captured["url"]


def test_fetch_file_not_implemented():
    with pytest.raises(NotImplementedError):
        OpenAlexConnector().fetchFile("W2626778328", "pdf")


@requires_network
def test_openalex_smoke_live_search():
    hits = OpenAlexConnector().search("transformer", {"limit": 3})
    assert len(hits) >= 1
    assert all(h.id.startswith("W") for h in hits)
    assert any(h.summary for h in hits)
