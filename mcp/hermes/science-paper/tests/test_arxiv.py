"""Tests for the arXiv connector (parse, PDF link, rate limit, error handling)."""

from __future__ import annotations

import re

import pytest

from science_paper.connectors.literature import arxiv
from science_paper.connectors.literature.arxiv import ArxivConnector

from conftest import requires_network

SAMPLE_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <title>Search results</title>
  <entry>
    <id>http://arxiv.org/abs/1706.03762v7</id>
    <updated>2023-07-31T12:00:00Z</updated>
    <published>2017-06-12T17:22:26Z</published>
    <title>Attention Is All You Need</title>
    <summary>  The dominant sequence transduction models are based on complex
    recurrent or convolutional neural networks. </summary>
    <author><name>Ashish Vaswani</name></author>
    <author><name>Noam Shazeer</name></author>
    <author><name>Niki Parmar</name></author>
    <author><name>Jakob Uszkoreit</name></author>
    <author><name>Llion Jones</name></author>
    <link title="abs" href="http://arxiv.org/abs/1706.03762v7" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/1706.03762v7" rel="related" type="application/pdf"/>
    <arxiv:doi>10.48550/arXiv.1706.03762</arxiv:doi>
    <arxiv:primary_category term="cs.CL" scheme="http://arxiv.org/schemas/atom"/>
  </entry>
</feed>"""

ERROR_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/api/errors#the_page_requested_was_not_found</id>
    <title>Error</title>
    <summary>The page you requested was not found.</summary>
  </entry>
</feed>"""


def test_parse_extracts_fields():
    entries = arxiv._parse(SAMPLE_FEED)
    assert len(entries) == 1
    e = entries[0]
    assert e["id"] == "http://arxiv.org/abs/1706.03762v7"
    assert e["title"] == "Attention Is All You Need"
    assert "transduction models" in e["summary"]
    assert e["published"] == "2017-06-12T17:22:26Z"
    assert e["authors"] == ["Ashish Vaswani", "Noam Shazeer", "Niki Parmar", "Jakob Uszkoreit", "Llion Jones"]
    assert e["doi"] == "10.48550/arXiv.1706.03762"
    assert e["primaryCategory"] == "cs.CL"
    assert e["pdf"] == "http://arxiv.org/pdf/1706.03762v7"


def test_search_extracts_pdf_into_extra(monkeypatch):
    captured: dict[str, str] = {}

    def fake_get(url: str) -> str:
        captured["url"] = url
        return SAMPLE_FEED

    monkeypatch.setattr(arxiv, "_http_get", fake_get)
    hits = ArxivConnector().search("transformer", {"limit": 3})
    assert len(hits) == 1
    hit = hits[0]
    assert hit.id == "1706.03762v7"
    assert hit.title == "Attention Is All You Need"
    assert hit.extra["pdf"] == "http://arxiv.org/pdf/1706.03762v7"
    assert hit.extra["primaryCategory"] == "cs.CL"
    assert hit.url == "http://arxiv.org/abs/1706.03762v7"
    assert "search_query=all%3Atransformer" in captured["url"]
    assert "start=0" in captured["url"]
    assert "max_results=3" in captured["url"]
    assert "sortBy=relevance" in captured["url"]


def test_fielded_query_is_passed_through():
    assert arxiv._search_expr("transformer") == "all:transformer"
    assert arxiv._search_expr("ti:transformer AND cat:cs.LG") == "ti:transformer AND cat:cs.LG"


def test_fetch_uses_id_list(monkeypatch):
    captured: dict[str, str] = {}

    def fake_get(url: str) -> str:
        captured["url"] = url
        return SAMPLE_FEED

    monkeypatch.setattr(arxiv, "_http_get", fake_get)
    rec = ArxivConnector().fetch("1706.03762v7")
    assert rec is not None
    assert rec["id"] == "1706.03762v7"
    assert "id_list=1706.03762v7" in captured["url"]
    assert "max_results=1" in captured["url"]


def test_non_atom_response_raises(monkeypatch):
    monkeypatch.setattr(arxiv, "_http_get", lambda url: "<html>Rate limit exceeded</html>")
    with pytest.raises(RuntimeError, match="non-Atom"):
        ArxivConnector().search("transformer")


def test_error_entry_raises(monkeypatch):
    monkeypatch.setattr(arxiv, "_http_get", lambda url: ERROR_FEED)
    with pytest.raises(RuntimeError, match="rejected the query"):
        ArxivConnector().search("badquery")


def test_rate_limit_paces_requests(monkeypatch):
    monotonic = iter([100.0, 100.0, 100.0, 100.0, 103.0, 103.0])
    sleeps: list[float] = []
    monkeypatch.setattr(arxiv.time, "monotonic", lambda: next(monotonic))
    monkeypatch.setattr(arxiv.time, "sleep", sleeps.append)
    arxiv._LAST_REQUEST_AT = 0.0

    arxiv._pace()  # first request in window: no wait
    assert sleeps == []
    arxiv._pace()  # 0s later: must wait the full 3s interval
    assert sleeps == [3.0]
    arxiv._pace()  # exactly 3s later: interval satisfied, no wait
    assert sleeps == [3.0]


def test_min_interval_is_at_least_three_seconds():
    assert arxiv.MIN_INTERVAL_S >= 3.0


def test_fetch_file_not_implemented():
    with pytest.raises(NotImplementedError):
        ArxivConnector().fetchFile("1706.03762", "pdf")


@requires_network
def test_arxiv_smoke_live_search():
    hits = ArxivConnector().search("transformer", {"limit": 3})
    assert len(hits) >= 3
    assert all(re.match(r"^\d{4}\.\d{4,5}", h.id) for h in hits)
    assert all(h.extra.get("pdf") for h in hits)
