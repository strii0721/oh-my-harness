"""Tests for the Semantic Scholar connector (openAccessPdf, score, 429 retry)."""

from __future__ import annotations

import httpx
import pytest

from science_paper.connectors.literature import semantic_scholar as ss
from science_paper.connectors.literature.semantic_scholar import SemanticScholarConnector

from conftest import requires_network

SAMPLE_PAPER = {
    "paperId": "abc123def",
    "title": "A semantic paper",
    "abstract": "Some abstract text.",
    "url": "https://www.semanticscholar.org/paper/abc123def",
    "year": 2020,
    "venue": "Proc. AI",
    "citationCount": 42,
    "authors": [{"name": "Alice A"}],
    "openAccessPdf": {"url": "https://www.s2-pdf.example/abc.pdf"},
}


class _FakeResponse:
    def __init__(self, status: int, payload=None):
        self.status_code = status
        self._payload = payload

    def raise_for_status(self):
        if self.status_code != 200:
            raise httpx.HTTPStatusError(
                f"status {self.status_code}", request=None, response=self
            )

    def json(self):
        return self._payload


def test_search_extracts_pdf_and_score(monkeypatch):
    monkeypatch.setattr(ss, "_http_get_json", lambda url: {"data": [SAMPLE_PAPER]})
    hits = SemanticScholarConnector().search("semantic", {"limit": 3})
    assert len(hits) == 1
    hit = hits[0]
    assert hit.id == "abc123def"
    assert hit.title == "A semantic paper"
    assert hit.extra["pdf"] == "https://www.s2-pdf.example/abc.pdf"
    assert hit.score == 42


def test_api_key_header_sent_when_env_set(monkeypatch):
    monkeypatch.setenv("S2_API_KEY", "secret-key-123")
    captured: list[dict] = []

    def fake_get(url, timeout=30.0, headers=None):
        captured.append(headers or {})
        return _FakeResponse(200, {"data": [SAMPLE_PAPER]})

    monkeypatch.setattr(ss, "_pace", lambda: None)
    monkeypatch.setattr(ss.httpx, "get", fake_get)
    SemanticScholarConnector().search("semantic", {"limit": 2})
    assert captured[0].get("x-api-key") == "secret-key-123"


def test_no_api_key_header_when_env_unset(monkeypatch):
    monkeypatch.delenv("S2_API_KEY", raising=False)
    captured: list[dict] = []

    def fake_get(url, timeout=30.0, headers=None):
        captured.append(headers or {})
        return _FakeResponse(200, {"data": [SAMPLE_PAPER]})

    monkeypatch.setattr(ss, "_pace", lambda: None)
    monkeypatch.setattr(ss.httpx, "get", fake_get)
    SemanticScholarConnector().search("semantic", {"limit": 2})
    assert "x-api-key" not in captured[0]


def test_fetch_uses_raw_id_path(monkeypatch):
    captured: dict[str, str] = {}

    def fake(url: str):
        captured["url"] = url
        return SAMPLE_PAPER
    monkeypatch.setattr(ss, "_http_get_json", fake)
    rec = SemanticScholarConnector().fetch("DOI:10.1000/xyz")
    assert rec == SAMPLE_PAPER
    assert "paper/DOI:10.1000/xyz?" in captured["url"]


def test_retries_on_429_then_succeeds(monkeypatch):
    monkeypatch.setattr(ss, "_pace", lambda: None)
    sleeps: list[float] = []
    monkeypatch.setattr(ss.time, "sleep", sleeps.append)
    calls = {"n": 0}

    def fake_get(url, timeout=30.0, headers=None):
        calls["n"] += 1
        if calls["n"] < 3:
            return _FakeResponse(429)
        return _FakeResponse(200, {"data": [SAMPLE_PAPER]})

    monkeypatch.setattr(ss.httpx, "get", fake_get)
    hits = SemanticScholarConnector().search("semantic", {"limit": 2})
    assert calls["n"] == 3
    assert sleeps  # backoff happened
    assert len(hits) == 1


def test_raises_after_exhausting_retries(monkeypatch):
    monkeypatch.setattr(ss, "_pace", lambda: None)
    monkeypatch.setattr(ss.time, "sleep", lambda s: None)

    def fake_get(url, timeout=30.0, headers=None):
        return _FakeResponse(429)

    monkeypatch.setattr(ss.httpx, "get", fake_get)
    with pytest.raises(RuntimeError, match="429"):
        SemanticScholarConnector().search("semantic")


def test_fetch_file_not_implemented():
    try:
        SemanticScholarConnector().fetchFile("abc123", "pdf")
    except NotImplementedError:
        pass
    else:
        raise AssertionError("expected NotImplementedError")


@requires_network
def test_semantic_scholar_smoke_live_search():
    try:
        hits = SemanticScholarConnector().search("cancer", {"limit": 3})
    except RuntimeError as exc:
        if "429" in str(exc):
            pytest.skip(f"Semantic Scholar rate limited: {exc}")
        raise
    assert hits
    assert hits[0].title
