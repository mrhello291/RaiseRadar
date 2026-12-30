"""The role-first page (reports/openings.html): written with every report, one record per open role, no job text."""
import json
import re

from raiseradar import openings
from raiseradar.demo import build_demo_data, write_demo


def _page_data(html: str) -> dict:
    return json.loads(re.search(r"const D=(.*?);\n", html, re.S).group(1).replace("<\\/", "</"))


def test_written_next_to_the_main_report(tmp_path):
    write_demo(tmp_path)
    html = (tmp_path / "openings.html").read_text(encoding="utf-8")
    assert "<title>Openings" in html and 'href="index.html"' in html
    assert 'href="openings.html"' in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_one_record_per_open_role_without_descriptions():
    data = build_demo_data()
    page = openings.build(data)
    assert len(page["jobs"]) == sum(len(c["jobs"]) for c in data["companies"])
    assert len(page["companies"]) == sum(1 for c in data["companies"] if c["jobs"])
    first = page["jobs"][0]
    assert page["companies"][first["c"]]["n"] and first["t"] and first["u"]
    assert not any("description" in j for j in page["jobs"])


def test_markup_in_titles_cannot_break_out_of_the_script(tmp_path):
    data = build_demo_data()
    data["companies"][0]["jobs"][0]["title"] = "Engineer</script><script>alert(1)</script>"
    html = openings.write(data, tmp_path).read_text(encoding="utf-8")
    assert html.count("</script>") == 1
    assert _page_data(html)["jobs"][0]["t"].startswith("Engineer</script>")


def test_public_page_is_not_indexed(tmp_path):
    data = build_demo_data()
    data["public"] = {"jd_chars": 100}
    assert 'name="robots" content="noindex' in openings.write(data, tmp_path).read_text(encoding="utf-8")
