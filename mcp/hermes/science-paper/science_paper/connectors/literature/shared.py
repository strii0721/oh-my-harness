"""Small, dependency-free helpers shared by the literature connectors.

Ported from the openscience project
(backend/cli/src/science/connectors/literature/shared.ts, Apache-2.0). These
cover the two recurring needs across scholarly APIs:

- light XML/Atom extraction (arXiv, PubMed EFetch) without pulling in a parser
- normalizing messy text (JATS/HTML abstracts, inverted indexes, snippets)

Everything here is defensive: given odd or partial input it returns ``None``
or an empty list rather than throwing. Pure standard library.
"""

from __future__ import annotations

import re
from typing import Any

_ENTITIES: dict[str, str] = {
    "&amp;": "&",
    "&lt;": "<",
    "&gt;": ">",
    "&quot;": '"',
    "&apos;": "'",
    "&#39;": "'",
    "&nbsp;": " ",
}


def _safe_code_point(code: int) -> str:
    if not isinstance(code, int) or code < 0 or code > 0x10FFFF:
        return ""
    try:
        return chr(code)
    except ValueError:
        return ""


def decode_entities(input: str) -> str:
    """Decode the handful of XML/HTML entities that show up in scholarly metadata."""
    out = re.sub(
        r"&#x([0-9a-fA-F]+);",
        lambda m: _safe_code_point(int(m.group(1), 16)),
        input,
    )
    out = re.sub(r"&#(\d+);", lambda m: _safe_code_point(int(m.group(1), 10)), out)
    out = re.sub(r"&[a-zA-Z]+;", lambda m: _ENTITIES.get(m.group(0), m.group(0)), out)
    return out


def strip_tags(input: str | None) -> str | None:
    """Strip XML/HTML tags (e.g. JATS ``<jats:p>`` abstracts) and collapse whitespace."""
    if not input:
        return None
    text = decode_entities(re.sub(r"<[^>]+>", " ", input))
    text = re.sub(r"\s+", " ", text).strip()
    return text if text else None


def snippet(input: str | None, max: int = 600) -> str | None:
    """Clamp a snippet to a readable length without cutting mid-word too hard."""
    text = strip_tags(input)
    if not text:
        return None
    if len(text) <= max:
        return text
    return re.sub(r"\s+\S*$", "", text[:max]) + "…"


def raw(value: Any) -> dict[str, Any]:
    """Pass a typed API record through as the connector's opaque ``extra`` payload."""
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    return {"value": value}


def from_inverted(index: dict[str, list[int]] | None) -> str | None:
    """Reconstruct a plain abstract from OpenAlex's ``abstract_inverted_index``."""
    if not index:
        return None
    words: list[str] = []
    for word, positions in index.items():
        for pos in positions or []:
            if isinstance(pos, int) and pos >= 0:
                while len(words) <= pos:
                    words.append("")
                words[pos] = word
    text = " ".join(w for w in words if w).strip()
    return text if text else None


def xml_text(xml: str, tag: str) -> str | None:
    """Inner text of the first ``<tag>…</tag>``, entity-decoded."""
    m = re.search(rf"<{tag}(?:\s[^>]*)?>([\s\S]*?)</{tag}>", xml)
    if not m:
        return None
    text = decode_entities(m.group(1))
    text = re.sub(r"\s+", " ", text).strip()
    return text if text else None


def xml_blocks(xml: str, tag: str) -> list[str]:
    """Inner text of every ``<tag>…</tag>`` block."""
    return [
        m.group(1)
        for m in re.finditer(rf"<{tag}(?:\s[^>]*)?>([\s\S]*?)</{tag}>", xml)
    ]


def xml_attr(xml: str, tag: str, attr: str) -> str | None:
    """Value of ``attr`` on the first ``<tag …>`` occurrence."""
    m = re.search(rf"<{tag}\b[^>]*?\b{attr}=\"([^\"]*)\"", xml)
    return decode_entities(m.group(1)) if m else None


def _parse_attrs(input: str) -> dict[str, str]:
    """Parse a run of ``key="value"`` attribute pairs into an entity-decoded map."""
    attrs: dict[str, str] = {}
    for m in re.finditer(r'([\w:.-]+)\s*=\s*"([^"]*)"', input):
        attrs[m.group(1)] = decode_entities(m.group(2))
    return attrs


def xml_self_closing(xml: str, tag: str) -> list[dict[str, Any]]:
    """Every self-closing ``<tag … />`` element with its (decoded) attributes.

    ``xml_blocks`` only matches paired ``<tag>…</tag>`` elements, so self-closing
    tags (Atom ``<link …/>``, ``<category …/>``) are invisible to it — a trap,
    because ``xml_attr`` DOES match a self-closing opening. This closes the gap:
    it returns each occurrence's attribute map, letting callers select by any
    attribute (e.g. arXiv's ``title="pdf"`` link) regardless of order.
    """
    return [
        {"attrs": _parse_attrs(m.group(1)), "raw": m.group(0)}
        for m in re.finditer(rf"<{tag}\b([^>]*?)/\s*>", xml)
    ]
