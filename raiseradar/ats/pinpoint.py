"""Pinpoint public postings feed: {slug}.pinpointhq.com/postings.json (it gives no posting dates)"""
from __future__ import annotations

from ..http import Fetcher
from ..models import RawJob
from ..util import strip_html

NAME = "pinpoint"


def board_url(slug: str) -> str:
    return f"https://{slug}.pinpointhq.com"


def parse(data: dict) -> list[RawJob]:
    jobs = []
    for j in data.get("data") or []:
        loc = j.get("location") or {}
        wt = (j.get("workplace_type") or "").replace("_", "").replace("-", "")
        wt = wt if wt in ("remote", "hybrid", "onsite") else ""
        parts = [(None, "description"), ("key_responsibilities_header", "key_responsibilities"),
                 ("skills_knowledge_expertise_header", "skills_knowledge_expertise"), ("benefits_header", "benefits")]
        text = ["\n".join(x for x in ((j.get(head) or "") if head else "", strip_html(j.get(body))) if x) for head, body in parts if j.get(body)]
        jobs.append(RawJob(
            ext_id=str(j.get("id")), title=(j.get("title") or "").strip(), url=j.get("url") or "", apply_url=j.get("url") or "",
            location=", ".join(dict.fromkeys(x for x in (loc.get("city"), loc.get("province")) if x)) or loc.get("name") or "",
            remote=True if wt == "remote" else None, workplace=wt, department=((j.get("job") or {}).get("department") or {}).get("name") or "",
            employment_type=j.get("employment_type_text") or "", description="\n\n".join(text),
            salary_text=(j.get("compensation") or "") if j.get("compensation_visible") else ""))
    return jobs


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    data = fetcher.get_json(f"https://{slug}.pinpointhq.com/postings.json")
    return parse(data)[:max_jobs] if isinstance(data, dict) and "data" in data else None
