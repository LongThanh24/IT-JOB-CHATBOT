from __future__ import annotations

import re
from datetime import date
from html import unescape

from bs4 import BeautifulSoup


def _parse_iso_date(value: str) -> date | None:
    try:
        return date.fromisoformat(value.strip()[:10])
    except (TypeError, ValueError):
        return None


def _relative_display(days_ago: int) -> str:
    if days_ago <= 0:
        return "Hôm nay"
    if days_ago == 1:
        return "1 ngày trước"
    return f"{days_ago} ngày trước"


def _clean_html(value: str) -> str:
    soup = BeautifulSoup(unescape(value or ""), "html.parser")
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def _extract_html(element) -> str:
    return _clean_html(element.decode_contents())


def _truncate(value: str, max_chars: int = 5000) -> str:
    value = re.sub(r"\s+", " ", value or "").strip()
    return value[:max_chars]
