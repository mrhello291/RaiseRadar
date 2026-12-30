"""Personio XML feed: {slug}.jobs.personio.de/xml"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from ..http import Fetcher
from ..models import RawJob
from ..util import parse_dt, strip_html

NAME = "personio"


def board_url(slug: str) -> str:
    return f"https://{slug}.jobs.personio.de"


def parse(xml: str, slug: str) -> list[RawJob] | None:
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return None
    if root.tag != "workzag-jobs":
        return None
    jobs = []
    for p in root.iter("position"):
        def text(tag: str) -> str:
            return (p.findtext(tag) or "").strip()
        parts = [f"{(d.findtext('name') or '').strip()}\n{strip_html(d.findtext('value'))}".strip() for d in p.iter("jobDescription")]
        offices = [text("office"), *((o.text or "").strip() for o in p.findall("additionalOffices/office"))]
        url = f"{board_url(slug)}/job/{text('id')}"
        jobs.append(RawJob(
            ext_id=text("id"), title=text("name"), url=url, apply_url=url, location="; ".join(dict.fromkeys(o for o in offices if o)),
            department=text("department"), employment_type=text("schedule") or text("employmentType"), posted_at=parse_dt(text("createdAt")),
            description="\n\n".join(x for x in parts if x), experience_hint=text("seniority").replace("-", " ")))
    return jobs


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    resp = fetcher.get(f"{board_url(slug)}/xml?language=en")
    if resp is None or resp.status_code != 200:
        return None
    jobs = parse(resp.text, slug)
    return jobs[:max_jobs] if jobs is not None else None
