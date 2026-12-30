"""Keka (common with Indian companies): {slug}.keka.com/careers names a portal id, which its public job list needs."""
from __future__ import annotations

import re

from ..http import Fetcher
from ..models import RawJob
from ..util import parse_dt, strip_html

NAME = "keka"
_PORTAL = re.compile(r"/ats/documents/([0-9a-f-]{36})/", re.I)


def board_url(slug: str) -> str:
    return f"https://{slug}.keka.com/careers"


def parse(data: list, slug: str) -> list[RawJob]:
    jobs = []
    for j in data:
        url = f"{board_url(slug)}/jobdetails/{j.get('id')}"
        places = [", ".join(str(x[k]) for k in ("city", "state", "countryName") if x.get(k)) or x.get("name") or ""
                  for x in j.get("jobLocations") or [] if isinstance(x, dict)]
        years = str(j.get("experience") or "").strip()
        desc = strip_html(j.get("description"))
        if re.fullmatch(r"\d+(\s*[-–]\s*\d+)?\+?", years):      # a field of its own on the page: add it so it is read like the rest
            desc = f"{years} years of experience required\n\n{desc}"
        jobs.append(RawJob(
            ext_id=str(j.get("id")), title=(j.get("title") or "").strip(), url=url, apply_url=url, location="; ".join(p for p in places if p),
            department=j.get("departmentName") or "", posted_at=parse_dt(j.get("publishedOn")), description=desc,
            salary_text=j.get("salaryRangeFormat") or ""))
    return jobs


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    page = fetcher.get_html(f"{board_url(slug)}/")
    m = _PORTAL.search(page[1]) if page else None
    if not m:
        return None
    data = fetcher.get_json(f"{board_url(slug)}/api/embedjobs/default/active/{m.group(1)}")
    return parse(data, slug)[:max_jobs] if isinstance(data, list) else None
