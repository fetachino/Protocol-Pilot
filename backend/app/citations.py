"""Helpers for citations and text matching."""

from __future__ import annotations

import re
import unicodedata


def clean_space(text: str) -> str:
    """Collapse whitespace into single spaces."""
    return re.sub(r"\s+", " ", text or "").strip()


def normalize_for_match(text: str) -> str:
    """Normalize text for comparisons and similarity checks."""
    value = unicodedata.normalize("NFKC", text or "").lower()
    value = value.replace("–", "-").replace("—", "-").replace("−", "-").replace("’", "'").replace("±", "+/-")
    value = re.sub(r"[^a-z0-9.%/<>=+-]+", " ", value)
    return clean_space(value).strip(" .")


def normalize_page_text(text: str) -> str:
    """Normalize page text for substring checks."""
    value = unicodedata.normalize("NFKC", text or "").lower()
    value = value.replace("–", "-").replace("—", "-").replace("−", "-").replace("’", "'").replace("±", "+/-")
    return re.sub(r"\s+", " ", value).strip()


def quote_in_page(page_text: str, quote: str) -> bool:
    """Return True if the quote appears on the page text."""
    needle = normalize_page_text(quote)
    if not needle:
        return False
    return needle in normalize_page_text(page_text)


def citation_from_rule(rule) -> dict:
    """Build a citation dict from a rule row or rule dict."""
    return {
        "page": int(_get(rule, "page") or 1),
        "quote": _get(rule, "quote") or _get(rule, "text") or "",
        "section": _get(rule, "section") or None,
    }


def citation_is_valid(citation: dict, page_texts: list[str]) -> bool:
    """Check that a citation points to a real page and its quote is on that page."""
    page = citation.get("page")
    quote = citation.get("quote") or ""
    if not isinstance(page, int) or page < 1 or page > len(page_texts):
        return False
    return quote_in_page(page_texts[page - 1], quote)


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)
