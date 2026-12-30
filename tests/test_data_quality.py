"""Old rounds with a new date, duplicate companies, honest labels, countries."""
import json
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

import httpx
import pytest

from raiseradar import freshness, openings, places, report
from raiseradar.config import Config
from raiseradar.models import Article
from raiseradar.pipeline import Pipeline
from raiseradar.report import build_data
from conftest import json_response, make_fetcher


def ago(days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).replace(microsecond=0).isoformat()


def add(db, name, publisher="TechCrunch", round_="Series C", usd=300, text="$300m", days=5, lead=(), **kw):
    cid, _ = db.upsert_company(name, origin="news", **kw)
    db.add_funding(cid, round=round_, amount_usd_m=usd, amount_text=text, investors=list(lead), lead_investors=list(lead), announced_at=ago(days),
                   source_name=publisher, source_url=f"https://n/{name}/{publisher}/{round_}", headline=f"{name} raises {text} {round_}")
    return cid


def art(title, days, publisher="X"):
    return Article(id=title, title=title, summary="", url="https://n/old", publisher=publisher, published_at=ago(days), feed="")


# ------------------------------------------------------------------ old rounds
@pytest.mark.parametrize("text, want", [
    ("$300m", ("$", 300)), ("US$65 million", ("$", 65)), ("$62 mln", ("$", 62)), ("€255.14 million", ("€", 255.14)), ("Rs 200 crore", ("₹", 2000)),
    ("$1.2B", ("$", 1200)), ("$5 Billion", ("$", 5000)), ("no amount", None), (None, None), ("$500", None)])
def test_parse_amount(text, want):
    got = freshness.parse_amount(text)
    assert got == want or (got[0] == want[0] and got[1] == pytest.approx(want[1]))


@pytest.mark.parametrize("title, old", [
    ("Ramp elevates series C to $300m", True),
    ("Ramp Raises Series C at a $3.9B Valuation", False),                       # another amount: not proof on its own
    ("Ramp Raises Series C to build corporate cards", True),                    # no amount, but clearly about Ramp
    ("Ramp nabs $115m Series C", False),                                        # a different round
    ("Midnite secures £26m Series C to ramp up plans", False),                  # the word, not the company
    ("Ramp Analytics raises Series C", False),                                  # a longer name: another company
    ("Ramp nabs $300m Series B", False)])
def test_an_earlier_report_of_the_same_round_proves_it_is_old(title, old):
    hit = freshness.earlier_report("Ramp", "Series C", [("$", 300.0)], ago(5), [art(title, 1900)])
    assert bool(hit) is old


def test_another_company_with_the_same_name_and_a_similar_amount():
    """Pulley (equity software, $40M in 2022) is not Pulley (building permits, $41M in 2026)."""
    old = [art("Pulley Raises $40M Series B to Help Startups", 1500)]
    assert freshness.earlier_report("Pulley", "Series B", [("$", 41.0)], ago(5), old) is None
    assert freshness.earlier_report("Pulley", "Series B", [("$", 40.2)], ago(5), old)


def test_old_reports_without_an_amount_are_weak_proof():
    pulley = [art("Pulley Raises $40M Series B to Help Startups", 1500), art("Pulley Raises A Big Series B", 1498)]
    assert freshness.earlier_report("Pulley", "Series B", [("$", 41.0)], ago(5), pulley) is None                # the old round had another size
    olyv = [art("Khaitan acts on Olyv ₹207 crore Series C fundraise", 270)]
    assert freshness.earlier_report("Olyv", "Series C", [("$", 6.15), ("₹", 580.0)], ago(5), olyv) is None
    note = [art("Investment | Resilire (Series B) | DNX", 130)]
    assert freshness.earlier_report("Resilire", "Series B", [], ago(5), note, more_money=True) is None          # a second tranche is new money
    assert freshness.earlier_report("Resilire", "Series B", [], ago(5), note)
    backed = [art("Matrix-backed travel startup Itilite pulls in Series B funding", 2000)]
    assert freshness.earlier_report("Matrix", "Series B", [("$", 7.5)], ago(5), backed) is None                 # an investor's name


def test_recent_reports_are_not_proof():
    assert freshness.earlier_report("Ramp", "Series C", [("$", 300.0)], ago(5), [art("Ramp nabs $300m Series C", 40)]) is None


def feed(*items):
    rows = "".join(f"<item><title>{escape(t)} - {p}</title><link>https://n/{i}</link><guid>{i}</guid>"
                   f"<pubDate>{datetime.fromisoformat(ago(d)).strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate></item>" for i, (t, p, d) in enumerate(items))
    return httpx.Response(200, text=f'<rss version="2.0"><channel><title>x</title>{rows}</channel></rss>', headers={"content-type": "application/rss+xml"})


def checker(db, tmp_path, history):
    """A pipeline whose news archive holds `history`: {company: [(title, publisher, days ago)]}. Also returns the searches made."""
    asked = []

    def web(req):
        q = req.url.params["q"]
        asked.append(q)
        assert "when:" not in q                     # no time limit, or the original could never be found
        return feed(*next((v for k, v in history.items() if f'"{k}"' in q), []))
    cfg = Config(root=tmp_path)
    cfg.data["http"]["workers"] = 1
    return Pipeline(cfg, db, make_fetcher(web)), asked


def test_old_rounds_leave_the_report_and_are_looked_up_once(db, tmp_path):
    old, new = add(db, "Ramp", "PEI"), add(db, "Payhawk", "Wowtale", usd=280, text="$280M")
    p, asked = checker(db, tmp_path, {"Ramp": [("Ramp elevates series C to $300m", "Global Venturing", 1950)]})
    assert p.check_funding_age() == {"rounds_checked": 2, "rounds_old": 1}
    assert db.funding_for(old) == [] and len(db.funding_for(old, include_stale=True)) == 1 and db.funding_for(new)
    assert [c["name"] for c in p.scoped()] == ["Payhawk"]
    p.check_funding_age()
    assert len(asked) == 2


def test_widely_reported_rounds_need_no_lookup(db, tmp_path):
    for pub in ("A", "B", "C"):
        cid = add(db, "Payhawk", pub)
    p, asked = checker(db, tmp_path, {})
    assert p.check_funding_age()["rounds_checked"] == 0 and asked == [] and db.unchecked_rounds() == [] and len(db.funding_for(cid)) == 3


def test_a_publisher_that_redates_its_archive_is_not_believed_alone(db, tmp_path):
    history = {n: [(f"{n} nabs $300m Series C", "X", 1500)] for n in ("Ramp", "Moloco", "Inpria")}
    for n in history:
        add(db, n, "PEI")
    trulioo, fine, both = add(db, "Trulioo", "PEI"), add(db, "Payhawk", "Wowtale"), add(db, "Clara", "PEI")
    add(db, "Clara", "LatamList")
    p, _ = checker(db, tmp_path, history)
    p.check_funding_age()
    assert db.funding_for(trulioo) == [] and db.funding_for(fine) and len(db.funding_for(both)) == 2


def test_age_check_survives_a_blocked_search_and_can_be_switched_off(db, tmp_path):
    add(db, "Ramp", "PEI")
    cfg = Config(root=tmp_path)
    p = Pipeline(cfg, db, make_fetcher(lambda r: httpx.Response(503)))
    assert p.check_funding_age()["rounds_checked"] == 0 and len(db.unchecked_rounds()) == 1       # asked again next time
    cfg.data["news"]["google_news"] = False
    p = Pipeline(cfg, db, make_fetcher(lambda r: pytest.fail("no request expected")))
    assert p.check_funding_age()["rounds_checked"] == 0


def test_without_google_news_only_your_feeds_are_read(db, tmp_path):
    seen = []
    cfg = Config(root=tmp_path)
    cfg.data["news"].update(google_news=False, extra_feeds=["https://feeds.example/x"])
    Pipeline(cfg, db, make_fetcher(lambda r: seen.append(r.url.host) or feed())).discover_news()
    assert seen == ["feeds.example"]


# ------------------------------------------------------------------ duplicates
def test_name_variants_with_the_same_round_are_merged_and_stay_merged(db):
    a, b = add(db, "Baaz", "A", usd=20, text="$20M"), add(db, "Baaz Bikes", "B", usd=20.5, text="Rs 170 crore", days=8)
    db.update_company(b, website="https://baaz.example", website_confidence="verified", ats="lever", ats_slug="baaz")
    assert db.merge_duplicates_by_round() == [("Baaz", "Baaz Bikes")]           # the better-known one is kept
    assert len(db.funding_for(b)) == 2 and db.get_company(a) is None
    assert db.upsert_company("Baaz", origin="news") == (b, False)               # tomorrow's headline does not bring it back


@pytest.mark.parametrize("other", [
    dict(name="Alloy Health", usd=52, text="$52M"),                              # another amount
    dict(name="Alloy Health", days=90),                                         # another time
    dict(name="Alloy Health", round_="Series B"),                               # another round
    dict(name="Other Alloy"),                                                   # the name does not start the same
    dict(name="Alloy Health", usd=None, text=None)])                            # nothing to compare
def test_similar_names_alone_are_not_merged(db, other):
    add(db, "Alloy", "A")
    add(db, publisher="B", **other)
    assert db.merge_duplicates_by_round() == []


def test_the_same_lead_investor_is_enough_when_an_amount_is_missing(db):
    add(db, "Allink", "A", usd=None, text=None, lead=["Lilly Asia"])
    add(db, "AllinkBio", "B", lead=["lilly asia"])
    assert len(db.merge_duplicates_by_round()) == 1


def test_two_confirmed_websites_are_two_companies(db):
    a, b = add(db, "Alloy", "A"), add(db, "Alloy Health", "B")
    db.update_company(a, website="https://alloy.com", domain="alloy.com", website_confidence="verified")
    db.update_company(b, website="https://alloyhealth.com", domain="alloyhealth.com", website_confidence="yc")
    assert db.merge_duplicates_by_round() == []


def test_adding_a_merged_name_with_its_own_website_splits_it_again(db):
    a, b = add(db, "Giga", "A", website="https://giga.ai", domain="giga.ai"), add(db, "Giga Energy", "B")
    db.merge_companies(a, b)
    assert not db.split_alias("Giga Energy", "https://giga.ai")                 # the same site: nothing to split
    assert db.split_alias("Giga Energy", "gigaenergy.com") and db.find_company("Giga Energy") is None


def test_a_short_name_does_not_keep_someone_elses_website(db):
    """orca.xyz (a crypto exchange) was guessed for "Orca" in a headline about ORCA Computing."""
    guess = dict(website="https://orca.xyz", domain="orca.xyz", website_confidence="unsure", ats="ashby", ats_slug="orca")
    a, b = add(db, "Orca", "A"), add(db, "ORCA Computing", "B")
    db.update_company(a, **guess)
    db.sync_jobs(a, [{"id": "j1", "title": "Solana Engineer", "matches_profile": 0}], ago(0))
    db.update_company(b, resolve_checked_at=ago(1))
    db.merge_duplicates_by_round()
    kept = db.find_company("orca")
    assert (kept["id"], kept["name"], kept["website"], kept["ats"], kept["resolve_checked_at"]) == (b, "ORCA Computing", None, None, None)
    c, d = add(db, "Karman", "A", usd=320, text="$320M"), add(db, "Karman Industries", "B", usd=320, text="$320M")
    db.update_company(c, website="https://karman.example", domain="karman.example", website_confidence="verified")
    db.merge_duplicates_by_round()
    assert db.find_company("Karman Industries")["id"] == c                      # a confirmed site beats the longer name


# ------------------------------------------------------------------ honest labels
def test_yc_companies_without_a_round_are_not_called_recently_funded(db, tmp_path):
    funded = add(db, "Payhawk")
    yc, _ = db.upsert_company("Clearpath", origin="yc")
    manual, _ = db.upsert_company("Friend Co", origin="manual")
    for i, cid in enumerate((funded, yc, manual)):
        db.sync_jobs(cid, [{"id": f"j{i}", "title": "Engineer", "matches_profile": 0}], ago(0))
    p = Pipeline(Config(root=tmp_path), db, None)
    data = build_data(p)
    assert {c["name"]: c["kind"] for c in data["companies"]} == {"Payhawk": "funded", "Clearpath": "yc", "Friend Co": "manual"}
    assert next(c for c in data["companies"] if c["name"] == "Payhawk")["funding"][0]["single_source"] is True
    assert {c["n"]: c["k"] for c in openings.build(data)["companies"]}["Clearpath"] == "yc"


def test_old_roles_are_marked_and_the_limit_can_be_switched_off(db, tmp_path):
    cid, _ = db.upsert_company("Acme", origin="manual")
    db.sync_jobs(cid, [{"id": "old", "title": "A", "matches_profile": 0, "posted_at": ago(200)}, {"id": "new", "title": "B", "matches_profile": 0, "posted_at": ago(3)},
                       {"id": "undated", "title": "C", "matches_profile": 0}], ago(0))
    cfg = Config(root=tmp_path)
    old = lambda: {j["title"]: j["old"] for j in build_data(Pipeline(cfg, db, None))["companies"][0]["jobs"]}
    assert old() == {"A": True, "B": False, "C": False}
    cfg.data["report"]["old_role_days"] = 0
    assert not any(old().values())


def test_descriptions_are_outside_the_page(db, tmp_path):
    cid, _ = db.upsert_company("Acme", origin="manual")
    db.sync_jobs(cid, [{"id": "k1", "title": "A", "matches_profile": 0, "description": "UNIQUE </script> TEXT", "exp_mentions": '["3+ years"]'}], ago(0))
    out = tmp_path / "r"
    (out / "jd").mkdir(parents=True)
    (out / "jd" / "c999.js").write_text("a company that is gone")
    (out / "jd" / "custom.js").write_text("mine")
    report.write_report(Pipeline(Config(root=tmp_path), db, None), out)
    assert "UNIQUE" not in (out / "index.html").read_text() and "UNIQUE" in (out / "data.json").read_text()
    js = (out / "jd" / f"c{cid}.js").read_text()
    assert json.loads(js[len(f"window.jdLoaded({cid},"):-3]) == {"k1": ["UNIQUE </script> TEXT", ["3+ years"], ""]}
    assert sorted(f.name for f in (out / "jd").iterdir()) == [f"c{cid}.js", "custom.js"]


# ------------------------------------------------------------------ countries
@pytest.mark.parametrize("text, want", [("USA", "United States"), ("US", "United States"), ("uk", "United Kingdom"), ("Korea", "South Korea"),
                                        ("Wakanda", "Wakanda"), ("", None), (None, None)])
def test_norm_country(text, want):
    assert places.norm_country(text) == want


@pytest.mark.parametrize("text, want", [("Bengaluru, IN", "India"), ("Austin, TX", "United States"), ("Berlin, DE", "Germany"), ("Remote - US", "United States"),
                                        ("Indianapolis, IN", "United States"), ("Toronto, ON, CA", "Canada"), ("Remote", None), ("Join us in person", None)])
def test_country_of_location(text, want):
    assert places.country_of_location(text) == want


def test_a_guessed_country_is_labelled_and_a_stated_one_wins(db, tmp_path):
    cid, _ = db.upsert_company("Acme", origin="manual")
    db.update_company(cid, ats="lever", ats_slug="acme")
    p = Pipeline(Config(root=tmp_path), db, None)
    db.sync_jobs(cid, [{"id": f"j{i}", "title": "E", "location": "Pune", "matches_profile": 0} for i in range(3)], ago(0))
    p.guess_countries()
    [c] = build_data(p)["companies"]
    assert c["country"] == "India" and "open roles are there" in c["country_guess"] and db.get_company(cid)["country"] is None
    db.upsert_company("Acme", country="US")
    [c] = build_data(p)["companies"]
    assert c["country"] == "United States" and c["country_guess"] is None


def test_website_suggestions_are_only_ideas():
    from raiseradar import resolve
    web = lambda r: json_response([{"name": "Acme Inc", "domain": "acme-hq.example"}, {"name": "Acme Paint", "domain": "paint.example"}, {"name": None, "domain": None}])
    assert resolve.suggested_domains(make_fetcher(web), "Acme") == ["acme-hq.example"]
    assert resolve.suggested_domains(make_fetcher(lambda r: httpx.Response(500)), "Acme") == []
