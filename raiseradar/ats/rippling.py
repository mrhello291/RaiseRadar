"""Rippling public job board API: api.rippling.com/platform/api/ats/v1/board/{slug}/jobs"""
from __future__ import annotations

from ..http import Fetcher
from ..models import RawJob
from ..util import parse_dt, strip_html

NAME = "rippling"
DETAIL_LIMIT = 40   # one extra request per job for the full JD, so only the first N get one
API = "https://api.rippling.com/platform/api/ats/v1/board"


def board_url(slug: str) -> str:
    return f"https://ats.rippling.com/{slug}/jobs"


def parse(data: list) -> list[RawJob]:
    """A role open in several places is listed once per place: one RawJob with all of them."""
    jobs: dict[str, RawJob] = {}
    for j in data:
        place = (j.get("workLocation") or {}).get("label") or ""
        job = jobs.setdefault(str(j.get("uuid")), RawJob(
            ext_id=str(j.get("uuid")), title=(j.get("name") or "").strip(), url=j.get("url") or "", apply_url=j.get("url") or "",
            department=(j.get("department") or {}).get("label") or ""))
        if place and place not in job.location.split("; "):
            job.location = "; ".join(x for x in (job.location, place) if x)
    return list(jobs.values())


def apply_detail(job: RawJob, d: dict) -> None:
    desc = d.get("description") or {}
    job.description = "\n\n".join(x for x in (strip_html(desc.get("role")), strip_html(desc.get("company"))) if x) if isinstance(desc, dict) else strip_html(desc)
    job.employment_type = (d.get("employmentType") or {}).get("id") or ""
    job.posted_at = parse_dt(d.get("createdOn"))


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    data = fetcher.get_json(f"{API}/{slug}/jobs")
    if not isinstance(data, list):
        return None
    jobs = parse(data)[:max_jobs]
    for job in jobs[:DETAIL_LIMIT]:
        detail = fetcher.get_json(f"{API}/{slug}/jobs/{job.ext_id}")
        if isinstance(detail, dict):
            apply_detail(job, detail)
    return jobs
