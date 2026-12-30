"""Gem public job board API: api.gem.com/job_board/v0/{slug}/job_posts/"""
from __future__ import annotations

from ..http import Fetcher
from ..models import RawJob
from ..util import parse_dt, strip_html

NAME = "gem"


def board_url(slug: str) -> str:
    return f"https://jobs.gem.com/{slug}"


def parse(data: list) -> list[RawJob]:
    jobs = []
    for j in data:
        wt = {"remote": "remote", "hybrid": "hybrid", "in_office": "onsite", "onsite": "onsite", "on_site": "onsite"}.get(j.get("location_type") or "", "")
        jobs.append(RawJob(
            ext_id=str(j.get("id")),
            title=(j.get("title") or "").strip(),
            url=j.get("absolute_url") or "",
            apply_url=j.get("absolute_url") or "",
            location=(j.get("location") or {}).get("name") or "",
            remote=True if wt == "remote" else None,
            workplace=wt,
            department=", ".join(d["name"] for d in j.get("departments") or [] if d.get("name")),
            employment_type=(j.get("employment_type") or "").replace("_", " "),
            posted_at=parse_dt(j.get("first_published_at") or j.get("created_at")),
            description=j.get("content_plain") or strip_html(j.get("content")),
        ))
    return jobs


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    data = fetcher.get_json(f"https://api.gem.com/job_board/v0/{slug}/job_posts/")
    return parse(data)[:max_jobs] if isinstance(data, list) else None
