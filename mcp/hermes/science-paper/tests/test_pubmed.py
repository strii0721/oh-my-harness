"""Tests for the PubMed connector (esearch + esummary, pacing)."""

from __future__ import annotations

from science_paper.connectors.literature import pubmed
from science_paper.connectors.literature.pubmed import PubmedConnector

from conftest import requires_network

ESEARCH = {"esearchresult": {"count": "2", "idlist": ["12345678", "87654321"]}}
ESUMMARY = {
    "result": {
        "uids": ["12345678", "87654321"],
        "12345678": {
            "uid": "12345678",
            "title": "A landmark cancer study",
            "fulljournalname": "Nature",
            "source": "Nature",
            "pubdate": "2020 Jan",
            "authors": [{"name": "Alice A"}, {"name": "Bob B"}],
        },
        "87654321": {"uid": "87654321", "title": "Another finding"},
    }
}


def _branching_get_json(url: str):
    if "esearch" in url:
        return ESEARCH
    return ESUMMARY


def test_search_two_hops(monkeypatch):
    captured: list[str] = []

    def fake(url: str):
        captured.append(url)
        return _branching_get_json(url)

    monkeypatch.setattr(pubmed, "_http_get_json", fake)
    hits = PubmedConnector().search("cancer", {"limit": 5})
    assert len(hits) == 2
    assert any("esearch.fcgi" in u for u in captured)
    assert any("esummary.fcgi" in u and "id=12345678,87654321" in u for u in captured)
    assert hits[0].id == "12345678"
    assert hits[0].title == "A landmark cancer study"
    assert hits[0].url == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert "Alice A" in hits[0].summary
    assert "Nature" in hits[0].summary


def test_search_empty_idlist_returns_empty(monkeypatch):
    monkeypatch.setattr(
        pubmed, "_http_get_json", lambda url: {"esearchresult": {"idlist": []}}
    )
    assert PubmedConnector().search("nonexistentxyz") == []


def test_fetch_esummary_and_efetch(monkeypatch):
    monkeypatch.setattr(pubmed, "_http_get_json", lambda url: ESUMMARY)
    monkeypatch.setattr(
        pubmed,
        "_http_get",
        lambda url: "Background\nAbstract text here.\n\nMore text.\n",
    )
    rec = PubmedConnector().fetch("12345678")
    assert rec is not None
    assert rec["pmid"] == "12345678"
    assert rec["url"] == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert rec["summary"]["title"] == "A landmark cancer study"
    assert rec["abstract"] == "Background\nAbstract text here.\n\nMore text."


def test_fetch_strips_non_digits_and_returns_none_for_empty(monkeypatch):
    assert PubmedConnector().fetch("pmid:abc") is None


def test_pacing_interval_is_at_least_0_34s():
    assert pubmed.MIN_INTERVAL_S >= 0.34


def test_fetch_file_not_implemented():
    try:
        PubmedConnector().fetchFile("12345678", "xml")
    except NotImplementedError:
        pass
    else:
        raise AssertionError("expected NotImplementedError")


@requires_network
def test_pubmed_smoke_live_search():
    hits = PubmedConnector().search("cancer", {"limit": 3})
    assert hits
    assert all(h.title for h in hits)
