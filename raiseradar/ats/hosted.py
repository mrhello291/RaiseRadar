"""Boards with no public list API whose job pages carry schema.org data (JazzHR, Kula): read the list of links on the
board page, then the first job pages."""
from __future__ import annotations

import re
from typing import Callable

from bs4 import BeautifulSoup

from ..http import Fetcher
from ..models import RawJob
from . import jsonld

DETAIL_LIMIT = 40   # one request per job page, so only the first N get a description


def parse_links(html: str, link: re.Pattern, origin: str) -> list[RawJob]:
    """One RawJob per distinct job link. `link` has the job id as group 1; relative links are completed with `origin`."""
    jobs: dict[str, RawJob] = {}
    for a in BeautifulSoup(html or "", "html.parser").find_all("a", href=True):
        m = link.search(a["href"])
        if not m:
            continue
        url = a["href"] if a["href"].startswith("http") else origin + a["href"]
        title = re.sub(r"\s+", " ", a.get_text(" ")).strip()
        job = jobs.setdefault(m.group(1), RawJob(ext_id=m.group(1), title="", url=url, apply_url=url))
        job.title = job.title or (title if len(title) <= 120 else "")
    for job in jobs.values():       # the whole card is the link: fall back to the words in the address
        job.title = job.title or re.sub(r"[-_]+", " ", job.url.rstrip("/").split("?")[0].split("/")[-1].removeprefix(job.ext_id)).strip().title()
    return list(jobs.values())


def make_fetch(list_url: Callable[[str], str], link: Callable[[str], re.Pattern], origin: Callable[[str], str]):
    def fetch(fetcher: Fetcher, slug: str, max_jobs: int = 300) -> list[RawJob] | None:
        page = fetcher.get_html(list_url(slug))
        if page is None:
            return None
        jobs = parse_links(page[1], link(slug), origin(slug))[:max_jobs]
        for i, job in enumerate(jobs[:DETAIL_LIMIT]):
            got = fetcher.get_html(job.url)
            found = jsonld.parse_html(got[1], got[0]) if got else []
            if found:               # keep our own id and link: they stay the same when a page cannot be read once
                found[0].ext_id, found[0].url, found[0].apply_url = job.ext_id, job.url, job.apply_url
                jobs[i] = found[0]
        return jobs
    return fetch


def jazzhr_url(slug: str) -> str:
    return f"https://{slug}.applytojob.com/apply"


def kula_url(slug: str) -> str:
    return f"https://careers.kula.ai/{slug}"


fetch_jazzhr = make_fetch(jazzhr_url, lambda s: re.compile(r"/apply/(?!jobs\b)([A-Za-z0-9]{6,})/[^/?#]+"), lambda s: f"https://{s}.applytojob.com")
fetch_kula = make_fetch(kula_url, lambda s: re.compile(rf"/{re.escape(s)}/(\d+)(?:-|$)", re.I), lambda s: "https://careers.kula.ai")
