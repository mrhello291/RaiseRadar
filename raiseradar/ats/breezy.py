"""Breezy HR: {slug}.breezy.hr/json lists the roles; the job page carries the description as schema.org data."""
from __future__ import annotations

from ..http import Fetcher
from ..models import RawJob
from ..util import parse_dt
from . import jsonld

NAME = "breezy"
DETAIL_LIMIT = 40   # one extra request per job for the full JD, so only the first N get one


def board_url(slug: str) -> str:
    return f"https://{slug}.breezy.hr"


def parse(data: list) -> list[RawJob]:
    jobs = []
    for j in data:
        places = [x for x in (j.get("locations") or [j.get("location")]) if x]
        remote = any(x.get("is_remote") for x in places)
        jobs.append(RawJob(
            ext_id=str(j.get("id")),
            title=(j.get("name") or "").strip(),
            url=j.get("url") or "",
            apply_url=j.get("url") or "",
            location="; ".join(dict.fromkeys(", ".join(v for v in (x.get("name"), (x.get("country") or {}).get("name")) if v) for x in places)),
            remote=True if remote else None,
            workplace="remote" if remote else "",
            department=j.get("department") or "",
            employment_type=(j.get("type") or {}).get("name") or "",
            posted_at=parse_dt(j.get("published_date")),
            salary_text=j.get("salary") or "",
        ))
    return jobs


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    data = fetcher.get_json(f"https://{slug}.breezy.hr/json")
    if not isinstance(data, list):
        return None
    jobs = parse(data)[:max_jobs]
    for job in jobs[:DETAIL_LIMIT]:
        page = fetcher.get_html(job.url) if job.url else None
        found = jsonld.parse_html(page[1], page[0]) if page else []
        if found:
            job.description = found[0].description
    return jobs
