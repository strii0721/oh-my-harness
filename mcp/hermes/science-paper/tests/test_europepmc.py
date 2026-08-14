"""Tests for the Europe PMC connector (REST search JSON, extra passthrough)."""

from __future__ import annotations

from science_paper.connectors.literature import europepmc
from science_paper.connectors.literature.europepmc import EuropepmcConnector

from conftest import requires_network

SAMPLE_RESULT = {
    "id": "12345678",
    "source": "MED",
    "pmid": "12345678",
    "doi": "10.1000/xyz",
    "title": "A cancer study from Europe PMC",
    "abstractText": "Abstract text of the study.",
    "authorString": "Doe J, Smith K",
    "journalTitle": "Journal of Life Sciences",
    "pubYear": "2021",
    "citedByCount": 7,
}
SEARCH_RESPONSE = {"hitCount": 1, "resultList": {"result": [SAMPLE_RESULT]}}


def test_search_parses_fields(monkeypatch):
    captured: dict[str, str] = {}

    def fake(url: str):
        captured["url"] = url
        return SEARCH_RESPONSE

    monkeypatch.setattr(europepmc, "_http_get_json", fake)
    hits = EuropepmcConnector().search("cancer", {"limit": 3})
    assert len(hits) == 1
    hit = hits[0]
    assert hit.id == "MED/12345678"
    assert hit.title == "A cancer study from Europe PMC"
    assert "Abstract text of the study." in hit.summary
    assert hit.url == "https://europepmc.org/article/MED/12345678"
    assert hit.score == 7
    assert hit.extra is SAMPLE_RESULT
    assert "pageSize=3" in captured["url"]
    assert "resultType=core" in captured["url"]


def test_fetch_uses_ext_id_and_src_query(monkeypatch):
    captured: dict[str, str] = {}

    def fake(url: str):
        captured["url"] = url
        return SEARCH_RESPONSE

    monkeypatch.setattr(europepmc, "_http_get_json", fake)
    rec = EuropepmcConnector().fetch("MED/12345678")
    assert rec == SAMPLE_RESULT
    from urllib.parse import parse_qs, urlparse

    query = parse_qs(urlparse(captured["url"]).query)["query"][0]
    assert query == "ext_id:12345678 AND src:MED"
    assert "pageSize=1" in captured["url"]


def test_journal_name_from_nested_info():
    assert europepmc._journal_name(SAMPLE_RESULT) == "Journal of Life Sciences"
    nested = {"journalInfo": {"journal": {"title": "Nested Journal"}}}
    assert europepmc._journal_name(nested) == "Nested Journal"


def test_fetch_file_not_implemented():
    try:
        EuropepmcConnector().fetchFile("MED/12345678", "xml")
    except NotImplementedError:
        pass
    else:
        raise AssertionError("expected NotImplementedError")


@requires_network
def test_europepmc_smoke_live_search():
    hits = EuropepmcConnector().search("cancer", {"limit": 3})
    assert hits
    assert all(h.title for h in hits)
