"""BambooHR public careers API: {slug}.bamboohr.com/careers/list and /careers/{id}/detail"""
from __future__ import annotations

from ..http import Fetcher
from ..models import RawJob
from ..util import parse_dt, strip_html

NAME = "bamboohr"
DETAIL_LIMIT = 40   # one extra request per job for the full JD, so only the first N get one
_WORKPLACE = {"1": "remote", "2": "hybrid"}     # "0" means on site, but it is also the default nobody changed


def board_url(slug: str) -> str:
    return f"https://{slug}.bamboohr.com/careers"


def _place(*parts: dict) -> str:
    for p in parts:
        text = ", ".join(str(p[k]) for k in ("city", "state", "province", "addressCountry", "country") if (p or {}).get(k))
        if text:
            return text
    return ""


def parse(data: dict, slug: str) -> list[RawJob]:
    jobs = []
    for j in data.get("result") or []:
        wt = "remote" if j.get("isRemote") else _WORKPLACE.get(str(j.get("locationType")), "")
        url = f"{board_url(slug)}/{j.get('id')}"
        jobs.append(RawJob(
            ext_id=str(j.get("id")), title=(j.get("jobOpeningName") or "").strip(), url=url, apply_url=url,
            location=_place(j.get("location") or {}, j.get("atsLocation") or {}), remote=True if wt == "remote" else None, workplace=wt,
            department=j.get("departmentLabel") or "", employment_type=j.get("employmentStatusLabel") or ""))
    return jobs


def apply_detail(job: RawJob, d: dict) -> None:
    job.description = strip_html(d.get("description"))
    job.posted_at = parse_dt(d.get("datePosted"))
    job.salary_text = d.get("compensation") or ""
    job.experience_hint = d.get("minimumExperience") or ""
    job.location = _place(d.get("location") or {}, d.get("atsLocation") or {}) or job.location


def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
    data = fetcher.get_json(f"{board_url(slug)}/list")
    if not isinstance(data, dict) or "result" not in data:
        return None
    jobs = parse(data, slug)[:max_jobs]
    for job in jobs[:DETAIL_LIMIT]:
        detail = fetcher.get_json(f"{board_url(slug)}/{job.ext_id}/detail")
        opening = ((detail or {}).get("result") or {}).get("jobOpening") if isinstance(detail, dict) else None
        if isinstance(opening, dict):
            apply_detail(job, opening)
    return jobs
