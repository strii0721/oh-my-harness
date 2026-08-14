"""Tests for the bioRxiv connector (details API, term ranking, PDF download)."""

from __future__ import annotations

from pathlib import Path

import httpx

from science_paper.connectors.literature import biorxiv
from science_paper.connectors.literature.biorxiv import BiorxivConnector

from conftest import requires_network

PAPER = {
    "doi": "10.1101/2020.01.01.123456",
    "title": "A preprint about cell biology",
    "abstract": "Some abstract about cells and signaling.",
    "authors": "Doe J, Smith K",
    "date": "2020-01-02",
    "version": "1",
    "category": "cell biology",
    "server": "biorxiv",
}


def test_doi_search_resolves_exact(monkeypatch):
    captured: list[str] = []

    def fake(url: str):
        captured.append(url)
        if "medrxiv" in url:
            return {"collection": []}
        return {"collection": [{**PAPER}]}

    monkeypatch.setattr(biorxiv, "_http_get_json", fake)
    hits = BiorxivConnector().search("10.1101/2020.01.01.123456")
    assert len(hits) == 1
    hit = hits[0]
    assert hit.id == "biorxiv:10.1101/2020.01.01.123456"
    assert hit.title == "A preprint about cell biology"
    assert hit.url == "https://www.biorxiv.org/content/10.1101/2020.01.01.123456v1"
    assert any("/biorxiv/10.1101/2020.01.01.123456" in u for u in captured)
    assert any("/medrxiv/" in u for u in captured)


def test_term_search_ranks_and_filters(monkeypatch):
    match = {**PAPER, "title": "Cell division mechanisms in detail"}
    unrelated = {
        **PAPER,
        "doi": "10.1101/9999",
        "title": "Quantum computing notes",
        "abstract": "Qubits and entanglement.",
        "category": "computer science",
    }
    monkeypatch.setattr(
        biorxiv,
        "_http_get_json",
        lambda url: {"collection": [unrelated, match]},
    )
    hits = BiorxivConnector().search("cell", {"limit": 5, "params": {"server": "biorxiv"}})
    assert [h.id for h in hits] == ["biorxiv:10.1101/2020.01.01.123456"]
    assert hits[0].score and hits[0].score > 0


def test_fetch_returns_latest_version(monkeypatch):
    v1 = {**PAPER, "version": "1"}
    v2 = {**PAPER, "version": "2"}
    monkeypatch.setattr(biorxiv, "_details", lambda server, path: [v1, v2])
    rec = BiorxivConnector().fetch("10.1101/2020.01.01.123456")
    assert rec == v2


def test_fetch_file_downloads_pdf(monkeypatch, tmp_path):
    class _FakeResponse:
        status_code = 200
        content = b"%PDF-1.4 fake pdf bytes"

        def raise_for_status(self):
            pass

    captured: dict[str, str] = {}

    def fake_get(url, timeout=60.0, follow_redirects=True, headers=None):
        captured["url"] = url
        return _FakeResponse()

    monkeypatch.setattr(biorxiv.httpx, "get", fake_get)
    monkeypatch.setattr(biorxiv, "FETCH_DIR", tmp_path)
    file = BiorxivConnector().fetchFile("10.1101/2020.01.01.123456", "pdf")
    assert file.mime == "application/pdf"
    path = Path(file.body)
    assert path == tmp_path / "10.1101_2020.01.01.123456.pdf"
    assert path.read_bytes() == b"%PDF-1.4 fake pdf bytes"
    assert captured["url"] == "https://www.biorxiv.org/content/10.1101/2020.01.01.123456v1.full.pdf"


def test_fetch_file_rejects_non_pdf_format():
    try:
        BiorxivConnector().fetchFile("10.1101/2020.01.01.123456", "xml")
    except NotImplementedError:
        pass
    else:
        raise AssertionError("expected NotImplementedError")


def test_server_prefix_split():
    assert biorxiv._server("medrxiv:10.1101/abc") == ("medrxiv", "10.1101/abc")
    assert biorxiv._server("10.1101/abc") == ("biorxiv", "10.1101/abc")


@requires_network
def test_biorxiv_smoke_live_search():
    hits = BiorxivConnector().search("cell biology", {"limit": 3})
    assert hits
    assert all(h.title for h in hits)
