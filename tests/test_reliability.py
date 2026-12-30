"""One bad company, stage or run must never silently stop the updates (a duplicate job id once did, for three weeks)."""
import argparse
import json
import sqlite3

import pytest

from raiseradar import cli, report
from raiseradar.alert import RunProblem
from raiseradar.config import Config
from raiseradar.db import DB
from raiseradar.models import RawJob
from raiseradar.pipeline import Pipeline
from raiseradar.util import now_iso


def job(i, title="Engineer"):
    return {"id": f"j{i}", "title": title, "description": "d", "matches_profile": 0}


def pipeline(db, tmp_path, boards, monkeypatch):
    """A pipeline whose companies' job boards are the given lists (None = unreachable, an exception = broken data)."""
    cfg = Config(root=tmp_path)
    cfg.data["http"]["workers"] = 1
    p = Pipeline(cfg, db, None)
    for name in boards:
        cid, _ = db.upsert_company(name, origin="manual")
        db.update_company(cid, ats="lever", ats_slug=name.lower())
    by_slug = {n.lower(): v for n, v in boards.items()}
    monkeypatch.setattr("raiseradar.pipeline.careers_mod.fetch_jobs", lambda f, ats, slug, cap: by_slug[slug])
    return p


def raw(i, title="Engineer", location=""):
    return RawJob(ext_id=str(i), title=title, url=f"https://x/{i}", location=location)


def test_a_role_listed_twice_by_the_board_is_stored_once(db):
    cid, _ = db.upsert_company("Quandela")
    assert db.sync_jobs(cid, [job(1, "First"), job(2), job(1, "Copy")], now_iso()) == (2, 0, 0)
    assert {j["id"]: j["title"] for j in db.jobs_for(cid)} == {"j1": "First", "j2": "Engineer"}
    assert db.open_counts(cid)[-1][1] == 2                                     # the chart does not count it twice either


def test_a_role_that_belongs_to_another_company_is_skipped(db):
    a, _ = db.upsert_company("Hive")
    b, _ = db.upsert_company("Hive Energy")
    db.sync_jobs(a, [job(1)], now_iso())
    assert db.sync_jobs(b, [job(1), job(2)], now_iso()) == (1, 0, 0)
    assert [j["id"] for j in db.jobs_for(a)] == ["j1"] and [j["id"] for j in db.jobs_for(b)] == ["j2"]


def test_one_broken_company_does_not_hide_the_ones_after_it(db, tmp_path, monkeypatch):
    p = pipeline(db, tmp_path, {"Aaa": [raw(1)], "Bad": [raw(2)], "Zzz": [raw(3)]}, monkeypatch)
    good = db.sync_jobs

    def sync(cid, jobs, *a, **k):
        if db.get_company(cid)["name"] == "Bad":
            db.conn.execute("UPDATE companies SET description='half written' WHERE id=?", (cid,))
            raise sqlite3.IntegrityError("boom")
        return good(cid, jobs, *a, **k)
    monkeypatch.setattr(db, "sync_jobs", sync)
    totals = p.fetch_jobs()
    assert totals["companies_failed"] == 1 and totals["companies_with_jobs"] == 2 and p.problems == []
    assert db.jobs_for(db.find_company("Zzz")["id"]) and db.find_company("Bad")["description"] is None      # rolled back


def test_most_boards_failing_is_reported_but_a_few_are_not(db, tmp_path, monkeypatch):
    names = [f"Comp{i}" for i in range(6)]
    p = pipeline(db, tmp_path, dict.fromkeys(names), monkeypatch)
    p.fetch_jobs()
    assert "6 of 6" in p.problems[0] and "no internet" in p.problems[0]
    p = pipeline(db, tmp_path, {**{n: [raw(n)] for n in names}, "Comp0": None}, monkeypatch)
    p.fetch_jobs()
    assert p.problems == []


def test_a_failing_stage_does_not_stop_the_next_ones(db, tmp_path, monkeypatch):
    p = pipeline(db, tmp_path, {"Acme": [raw(1)]}, monkeypatch)
    monkeypatch.setattr(p, "discover_yc", lambda: 1 / 0)
    monkeypatch.setattr(p, "resolve_websites", lambda *_: {})
    monkeypatch.setattr(p, "discover_careers", lambda *_: {})
    stats = p.run_all(news=False)
    assert stats["jobs_active"] == 1 and "ZeroDivisionError" in stats["problems"][0] and "Y Combinator" in stats["problems"][0]


@pytest.fixture
def broken_run(tmp_path, monkeypatch):
    (tmp_path / "config.toml").write_text("")
    monkeypatch.setattr(Pipeline, "discover_yc", lambda self: 1 / 0)
    monkeypatch.setattr(cli, "interactive", lambda: False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    return tmp_path


def test_a_partly_failed_run_still_writes_the_report_and_alerts(broken_run, no_desktop_alerts):
    with pytest.raises(SystemExit) as exc:
        cli.main(["-c", str(broken_run / "config.toml"), "run", "--skip-news"])
    assert exc.value.code not in (0, None)
    assert "ZeroDivisionError" in no_desktop_alerts[0][1]
    data = json.loads((broken_run / "reports" / "data.json").read_text())
    assert "ZeroDivisionError" in data["problems"][0]
    db = DB(broken_run / "data" / "companyfinder.db")
    assert db.conn.execute("SELECT finished_at FROM runs").fetchone()[0]
    db.close()


def test_a_crash_alerts_too(broken_run, no_desktop_alerts, monkeypatch):
    monkeypatch.setattr(Pipeline, "discover_yc", lambda self: {})
    monkeypatch.setattr(cli, "write_report", lambda *a, **k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        cli.main(["-c", str(broken_run / "config.toml"), "run", "--skip-news"])
    assert "failed" in no_desktop_alerts[0][0]


def test_serve_retries_a_partly_failed_run_instead_of_dying(broken_run, monkeypatch):
    import threading
    from raiseradar.config import load_config
    from raiseradar.serve import Scheduler
    s = Scheduler(load_config(broken_run / "config.toml"), 12, 4, None, threading.Event())
    with pytest.raises(RunProblem):                 # an Exception: the scheduler loop logs it and tries again in an hour
        s.tick(__import__("time").time())
    assert s.tick(__import__("time").time()) is None


def test_public_reports_do_not_show_internal_errors(db, tmp_path):
    p = Pipeline(Config(root=tmp_path), db, None)
    p.problems.append("secret path /home/me")
    report.write_report(p, tmp_path / "pub", public=True)
    assert all("/home/me" not in f.read_text() for f in (tmp_path / "pub").rglob("*") if f.is_file())


# ------------------------------------------------------------------ upgrading an existing database
def test_upgrade_keeps_a_backup_once_and_looks_again_with_the_new_finders(tmp_path):
    path = tmp_path / "x.db"
    db = DB(path)
    a, _ = db.upsert_company("Acme")
    db.update_company(a, country="USA", careers_checked_at="2026-12-01", website="https://acme.com")
    db.conn.execute("PRAGMA user_version=0")
    db.close()
    db = DB(path)
    c = db.get_company(a)
    assert c["country"] == "United States" and c["careers_checked_at"] is None
    db.close()
    backup = tmp_path / "x.db.before-v2.bak"
    old = sqlite3.connect(backup)
    assert old.execute("SELECT country FROM companies").fetchone()[0] == "USA"
    old.close()
    before = backup.stat().st_mtime_ns
    DB(path).close()
    assert backup.stat().st_mtime_ns == before and not list(tmp_path.glob("*.part"))


def test_a_new_database_needs_no_backup(tmp_path):
    DB(tmp_path / "new.db").close()
    DB(tmp_path / "new.db").close()
    assert not list(tmp_path.glob("*.bak"))


def test_finished_companies_are_saved_before_the_stage_ends(db, tmp_path, monkeypatch):
    p = pipeline(db, tmp_path, {"Aaa": [raw(1)], "Zzz": [raw(2)]}, monkeypatch)
    from raiseradar import careers

    def fetch(f, ats, slug, cap):
        if slug == "zzz":
            raise KeyboardInterrupt
        return [raw(1)]
    monkeypatch.setattr(careers, "fetch_jobs", fetch)
    with pytest.raises(KeyboardInterrupt):
        p.fetch_jobs()
    assert len(db.jobs_for(db.find_company("Aaa")["id"])) == 1
