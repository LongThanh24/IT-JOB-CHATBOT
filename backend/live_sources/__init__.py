"""Public job-board crawlers adapted from Good Jobs (MIT)."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed

from .itviec import scrape_itviec
from .topcv import scrape_topcv
from .vietnamworks import scrape_vietnamworks

SCRAPERS = {
    "ITviec": scrape_itviec,
    "TopCV": scrape_topcv,
    "VietnamWorks": scrape_vietnamworks,
}


def _normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFD", value.lower())
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def fetch_jobs(keyword: str, location: str, per_source: int = 10,
               sources: list[str] | None = None) -> list[dict]:
    """Read recent public listings from the selected job boards concurrently."""
    selected = sources or list(SCRAPERS)
    unknown = sorted(set(selected) - SCRAPERS.keys())
    if unknown:
        raise ValueError(f"Nguồn không hỗ trợ: {', '.join(unknown)}")

    jobs: list[dict] = []
    with ThreadPoolExecutor(max_workers=min(3, len(selected))) as pool:
        futures = {
            pool.submit(SCRAPERS[name], keyword, location, per_source): name
            for name in selected
        }
        for future in as_completed(futures, timeout=75):
            source = futures[future]
            try:
                rows = future.result(timeout=1)
                jobs.extend(rows)
                print(f"{source}: lấy được {len(rows)} tin")
            except Exception as exc:
                print(f"{source}: không lấy được tin ({type(exc).__name__}: {exc})")

    unique: dict[str, dict] = {}
    query_terms = [term for term in _normalize_text(keyword).split() if len(term) > 2]
    for job in jobs:
        url = (job.get("link") or "").strip()
        title = (job.get("title") or "").strip()
        company = (job.get("company") or "").strip()
        if not url or not title:
            continue
        # Some boards occasionally ignore their search query and return generic listings.
        # Keep only results whose title or description mentions at least one query term.
        search_text = _normalize_text(f"{title} {job.get('description', '')}")
        if query_terms and not any(term in search_text for term in query_terms):
            continue
        job_id = hashlib.sha256(url.encode("utf-8")).hexdigest()[:20]
        job["id"] = f"live-{job_id}"
        job["url"] = url
        job["company"] = company or "Chưa công bố"
        job["salary"] = job.get("salary") or "Chưa công bố"
        job["description"] = job.get("description") or ""
        unique[url] = job
    return list(unique.values())

