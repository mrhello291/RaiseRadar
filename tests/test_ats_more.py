"""Gem, Rippling, Teamtailor, Breezy, BambooHR, Personio, Pinpoint, Keka, JazzHR and Kula. The samples keep the fields real boards send."""
import json

import pytest

from raiseradar import ats, careers
from raiseradar.models import RawJob
from conftest import html_response, json_response, make_fetcher

LD = '<script type="application/ld+json">{"@type":"JobPosting","title":"%s","description":"&lt;p&gt;3+ years&lt;/p&gt;","datePosted":"2026-12-01","jobLocation":{"address":{"addressLocality":"Pune"}}}</script>'


def fetch(name, slug, routes):
    """Run an adapter against {url: json | html}; anything else is a 404. A slug that does not exist must give None."""
    def web(req):
        body = routes.get(str(req.url))
        return html_response("", 404) if body is None else html_response(body) if isinstance(body, str) else json_response(body)
    f = make_fetcher(web)
    assert ats.ADAPTERS[name][0](make_fetcher(lambda r: html_response("", 404)), "nope", 300) is None
    return ats.ADAPTERS[name][0](f, slug, 300)


def test_gem():
    [j] = fetch("gem", "acme", {"https://api.gem.com/job_board/v0/acme/job_posts/": [
        {"id": "4", "title": "Engineer", "absolute_url": "https://jobs.gem.com/acme/4", "content": "<p>x</p>", "content_plain": "5+ years", "location": {"name": "SF"},
         "location_type": "hybrid", "departments": [{"name": "Eng"}], "employment_type": "full_time", "first_published_at": "2026-12-01T00:00:00Z"}]})
    assert (j.ext_id, j.workplace, j.location, j.department, j.employment_type, j.description) == ("4", "hybrid", "SF", "Eng", "full time", "5+ years")


def test_rippling_merges_the_places_of_one_role():
    api = "https://api.rippling.com/platform/api/ats/v1/board/acme/jobs"
    item = lambda place: {"uuid": "u1", "name": "AE", "department": {"label": "Sales"}, "url": "https://ats.rippling.com/acme/jobs/u1", "workLocation": {"label": place}}
    [j] = fetch("rippling", "acme", {api: [item("New York, NY"), item("Austin, TX"), item("Austin, TX")],
                                     f"{api}/u1": {"description": {"company": "<p>About</p>", "role": "<p>Sell</p>"}, "createdOn": "2026-08-12T12:08:39-07:00",
                                                   "employmentType": {"id": "Salaried, full-time"}}})
    assert j.location == "New York, NY; Austin, TX" and j.description == "Sell\n\nAbout" and j.posted_at.startswith("2026-08-12")


def test_teamtailor_uses_the_company_domain_and_follows_pages():
    item = lambda i: {"id": f"id{i}", "title": f"Role {i}", "url": f"https://careers.acme.com/jobs/{i}", "content_html": "<p>fallback</p>",
                      "_jobposting": {"@type": "JobPosting", "title": "x", "identifier": {"value": "9"}, "datePosted": "2026-12-18T09:13:51+01:00", "employmentType": "FULL_TIME",
                                      "jobLocation": [{"address": {"addressLocality": "Helsinki", "addressCountry": "FI"}}]}}
    jobs = fetch("teamtailor", "careers.acme.com", {"https://careers.acme.com/jobs.json": {"items": [item(1)], "next_url": "https://careers.acme.com/jobs.json?page=2"},
                                                    "https://careers.acme.com/jobs.json?page=2": {"items": [item(2)], "next_url": "https://evil.example/x"}})
    assert [(j.ext_id, j.title, j.location) for j in jobs] == [("id1", "Role 1", "Helsinki, FI"), ("id2", "Role 2", "Helsinki, FI")]
    assert jobs[0].description == "fallback"


def test_breezy_takes_the_description_from_the_job_page():
    url = "https://acme.breezy.hr/p/1-x"
    base = {"type": {"name": "Full-Time"}, "department": "Ops", "salary": "$1", "published_date": "2026-02-15T14:37:22Z"}
    jobs = fetch("breezy", "acme", {"https://acme.breezy.hr/json": [
        {"id": "1", "name": "Ops", "url": url, "location": {"name": "Miami, FL", "country": {"name": "United States"}, "is_remote": True}, **base},
        {"id": "2", "name": "No page", "url": "https://acme.breezy.hr/p/2", "location": None, **base}], url: LD % "Ops"})
    assert jobs[0].description == "3+ years" and jobs[0].workplace == "remote" and jobs[0].location == "Miami, FL, United States"
    assert jobs[1].title == "No page" and jobs[1].description == ""             # a page that cannot be read does not lose the role


def test_bamboohr():
    base = "https://acme.bamboohr.com/careers"
    [a, b] = fetch("bamboohr", "acme", {f"{base}/list": {"result": [
        {"id": "36", "jobOpeningName": "Engineer", "departmentLabel": "R&D", "employmentStatusLabel": "Full-Time", "location": {"city": "Lehi", "state": "Utah"}, "locationType": "0"},
        {"id": "37", "jobOpeningName": "Writer", "location": {"city": None}, "atsLocation": {"country": "Peru"}, "locationType": "1"}]},
        f"{base}/36/detail": {"result": {"jobOpening": {"description": "<p>Build</p>", "datePosted": "2026-04-03", "compensation": None, "location": {"city": "Lehi", "state": "Utah", "addressCountry": "United States"}}}}})
    assert (a.description, a.location, a.workplace, a.url) == ("Build", "Lehi, Utah, United States", "", f"{base}/36")
    assert (b.location, b.workplace) == ("Peru", "remote")


def test_personio():
    xml = """<?xml version="1.0" encoding="UTF-8"?><workzag-jobs><position><id>29</id><office>Munich</office><additionalOffices><office>Berlin</office></additionalOffices>
    <department>Sales</department><name>Manager (d/f/m)</name><jobDescriptions><jobDescription><name>Role</name><value><![CDATA[<p>Sell &amp; smile</p>]]></value></jobDescription></jobDescriptions>
    <seniority>entry-level</seniority><schedule>full-time</schedule><createdAt>2026-12-01T10:00:00+00:00</createdAt></position></workzag-jobs>"""
    [j] = fetch("personio", "acme", {"https://acme.jobs.personio.de/xml?language=en": xml})
    assert (j.ext_id, j.title, j.location, j.description, j.url) == ("29", "Manager (d/f/m)", "Munich; Berlin", "Role\nSell & smile", "https://acme.jobs.personio.de/job/29")
    assert fetch("personio", "acme", {"https://acme.jobs.personio.de/xml?language=en": "<html>login</html>"}) is None


def test_pinpoint():
    [j] = fetch("pinpoint", "acme", {"https://acme.pinpointhq.com/postings.json": {"data": [
        {"id": "6", "title": "Eng", "url": "https://acme.pinpointhq.com/en/postings/6", "description": "<p>Hi</p>", "key_responsibilities_header": "You will", "key_responsibilities": "<p>Do</p>",
         "compensation": "£1", "compensation_visible": False, "workplace_type": "remote", "employment_type_text": "Full Time", "job": {"department": {"name": "Tech"}},
         "location": {"city": "London", "province": "London", "name": "Remote"}}]}})
    assert (j.description, j.location, j.workplace, j.department, j.salary_text) == ("Hi\n\nYou will\nDo", "London", "remote", "Tech", "")


def test_keka_finds_its_portal_id_and_reads_the_experience_field():
    from raiseradar.experience import extract_experience
    guid = "350ad025-b87c-4c10-940f-8f95377d5133"
    [j] = fetch("keka", "acme", {"https://acme.keka.com/careers/": f"<script>fetch('/ats/documents/{guid}/careerportal/x.html')</script>",
                                 f"https://acme.keka.com/careers/api/embedjobs/default/active/{guid}": [
        {"id": 148, "title": "AI Lead", "description": "<p>Lead</p>", "departmentName": "AI", "jobLocations": [{"city": "Bengaluru", "countryName": "India"}], "experience": "5 - 7",
         "publishedOn": "2026-06-29T11:50:01.55Z", "salaryRangeFormat": ""}]})
    exp = extract_experience(j.description, j.title)
    assert (exp.min, exp.max) == (5, 7) and j.location == "Bengaluru, India" and j.url == "https://acme.keka.com/careers/jobdetails/148"


@pytest.mark.parametrize("name, slug, board, link, ext", [
    ("jazzhr", "acme", "https://acme.applytojob.com/apply", "https://acme.applytojob.com/apply/UpBX94FVgq/Data-Engineer", "UpBX94FVgq"),
    ("kula", "acme", "https://careers.kula.ai/acme", "/acme/24477-data-engineer", "24477")])
def test_boards_read_through_their_pages(name, slug, board, link, ext):
    full = link if link.startswith("http") else "https://careers.kula.ai" + link
    page = f'<a href="{link}">Data Engineer</a><a href="{link}"></a><a href="/about">About</a>'
    [j] = fetch(name, slug, {board: page, full: LD % "Data Engineer (Pune)"})
    assert (j.ext_id, j.url, j.title, j.location, j.description) == (ext, full, "Data Engineer (Pune)", "Pune", "3+ years")
    [j] = fetch(name, slug, {board: f'<a href="{link}"></a>'})                 # the job page is down: same id, title from the link
    assert (j.ext_id, j.title.lower()) == (ext, "data engineer")
    assert fetch(name, slug, {board: "<p>No openings</p>"}) == []


@pytest.mark.parametrize("html, want", [
    ("https://jobs.gem.com/casap/am9i", ("gem", "casap")), ("https://api.gem.com/job_board/v0/fabric/job_posts/", ("gem", "fabric")),
    ("https://ats.rippling.com/en-GB/vouch-inc/jobs", ("rippling", "vouch-inc")), ("https://hioperator.breezy.hr/", ("breezy", "hioperator")),
    ("https://remi.bamboohr.com/careers/36", ("bamboohr", "remi")), ("https://planqc-gmbh.jobs.personio.de/", ("personio", "planqc-gmbh")),
    ("https://safewill.teamtailor.com/jobs", ("teamtailor", "safewill.teamtailor.com")), ("https://satsure.keka.com/careers", ("keka", "satsure")),
    ("https://odaia.applytojob.com/apply", ("jazzhr", "odaia")), ("https://careers.kula.ai/cashfree?jobs=true", ("kula", "cashfree")),
    ("https://acme.pinpointhq.com/postings", ("pinpoint", "acme"))])
def test_detection(html, want):
    assert ats.detect_ats(f'<a href="{html}">x</a>') == [(*want, True)]


@pytest.mark.parametrize("noise", ["https://assets-cdn.breezy.hr/x.css", "https://www.teamtailor.com", "https://app.teamtailor.com/x", "https://cdn.keka.com/careers/v/2026/",
                                   "https://www.bamboohr.com/careers", "https://resources.bamboohr.com/careers"])
def test_vendor_pages_are_not_boards(noise):
    assert ats.detect_ats(f'<a href="{noise}">x</a>') == []


# ------------------------------------------------------------------ finding the board
def discover(pages, **kw):
    return careers.discover(make_fetcher(lambda r: html_response(pages[str(r.url)]) if str(r.url) in pages else html_response("", 404)), "https://acme.com", "Acme", probe=False, **kw)


def test_the_list_may_be_one_click_behind_the_careers_page():
    info = discover({"https://acme.com": '<a href="/careers">Careers</a>', "https://acme.com/careers": 'Our culture <a href="/open-roles">Open roles</a>',
                     "https://acme.com/open-roles": '<a href="https://job-boards.greenhouse.io/acmespace/jobs/1">Welder</a>'})
    assert (info.ats, info.ats_slug, info.careers_url) == ("greenhouse", "acmespace", "https://acme.com/open-roles")


def test_teamtailor_on_the_company_domain():
    info = discover({"https://acme.com": '<a href="https://careers.acme.com/">Careers</a>', "https://careers.acme.com/": '<link href="https://assets-aws.teamtailor-cdn.com/x.css">'})
    assert (info.ats, info.ats_slug, info.supported) == ("teamtailor", "careers.acme.com", True)


def test_the_number_of_pages_read_is_limited():
    seen = []

    def web(req):
        seen.append(str(req.url))
        n = len(seen)
        return html_response("".join(f'<a href="/careers/p{n}x{i}">Jobs</a>' for i in range(5)))
    careers.discover(make_fetcher(web), "https://acme.com", "Acme", probe=False)
    assert len(seen) <= careers.MAX_PAGES + 1


def test_a_guessed_board_cannot_prove_itself_with_its_own_address():
    job = lambda url, text="We bake bread": [RawJob("1", "Baker", url, description=text)]
    assert not careers.board_belongs(job("https://jobs.lever.co/clara/1"), "Clara", "clara.co")
    assert careers.board_belongs(job("https://clara.co/careers/1"), "Clara", "clara.co")
    assert careers.board_belongs(job("https://jobs.lever.co/clara/1", "Join Clara"), "Clara", "clara.co")


def test_guessing_never_touches_workable():
    """It blocks us after a few wrong guesses, and with that the Workable boards we do track."""
    seen = []
    careers.probe_boards(make_fetcher(lambda r: seen.append(r.url.host) or html_response("", 404)), "Acme", "acme.com")
    assert seen and not any("workable" in h for h in seen)


def test_a_single_role_page_is_not_taken_for_the_whole_board():
    pages = {"https://acme.com": '<a href="/careers">Careers</a>',
             "https://acme.com/careers": '<a href="/careers/data-engineer">Careers: Data Engineer</a><a href="/careers/welder">Careers: Welder</a>',
             "https://acme.com/careers/data-engineer": LD % "Data Engineer", "https://acme.com/careers/welder": LD % "Welder &amp; Fitter"}
    info = discover(pages)
    assert (info.ats, info.ats_slug) == ("jsonld", "https://acme.com/careers")
    web = make_fetcher(lambda r: html_response(pages[str(r.url)]) if str(r.url) in pages else html_response("", 404))
    assert [j.title for j in careers.fetch_jobs(web, "jsonld", info.ats_slug)] == ["Data Engineer", "Welder & Fitter"]
