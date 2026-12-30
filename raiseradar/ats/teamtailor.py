"""Teamtailor JSON feed: {host}/jobs.json. The "slug" is the career site's host, because most companies use their own
domain (careers.acme.com) instead of acme.teamtailor.com."""
from __future__ import annotations

from ..http import Fetcher
from ..models import RawJob
from ..util import strip_html
from . import jsonld

NAME = "teamtailor"


def board_url(slug: str) -> str:
    return f"https://{slug}/jobs"


def parse(data: dict) -> list[RawJob]:
    jobs = []
    for item in data.get("items", []):
        url = item.get("url") or ""
        job = jsonld.job_from_node({**(item.get("_jobposting") or {}), "title": item.get("title"), "url": url}, url)
        job.ext_id = str(item.get("id"))
        job.description = job.description or strip_html(item.get("content_html"))
        jobs.append(job)
    return jobs


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    jobs, url = [], f"https://{slug}/jobs.json"
    for _ in range(10):
        data = fetcher.get_json(url)
        if not isinstance(data, dict) or "items" not in data:
            return jobs or None
        jobs.extend(parse(data))
        url = data.get("next_url") or ""
        if len(jobs) >= max_jobs or not url.startswith(f"https://{slug}/"):
            break
    return jobs[:max_jobs]
