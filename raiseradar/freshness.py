"""Is a "new" funding round really new?

Some publishers re-date their archive, so Google News offers a 2021 round as this week's news. A search without a time
limit usually also returns the original report with its real date: when the same company, round and amount were already
in the news months earlier, the announcement is old. A publisher caught doing this repeatedly stops being believed on its own.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from .extract import round_keyword_regex
from .http import Fetcher
from .models import Article
from .sources.news import google_news_url, parse_feed

OLD_AFTER_DAYS = 120        # an earlier report counts as "the original" when it is at least this much older
ENOUGH_PUBLISHERS = 3       # this many independent reports within the search window: no need to look further
SAME_AMOUNT = 0.02          # rounding only: one Pulley raised $40M in 2022, a different Pulley $41M in 2026
REPEAT_OFFENDER = 3         # a publisher with this many proven old rounds (and at least half of those checked) is not believed alone

_AMOUNT = re.compile(r"(US\$|A\$|C\$|S\$|\$|€|£|₹|USD|EUR|GBP|INR|Rs\.?)\s*(\d[\d,]*(?:\.\d+)?)\s*(billion|bln|bn|b|million|mln|mn|m|crore|cr|lakh)?\b", re.I)
_UNIT = {"b": 1000, "bn": 1000, "bln": 1000, "billion": 1000, "crore": 10, "cr": 10, "lakh": 0.1}
_CURRENCY = {"us$": "$", "usd": "$", "eur": "€", "gbp": "£", "inr": "₹", "rs": "₹", "rs.": "₹"}
_AFTER_NAME = re.compile(r"\s*(?:$|[,:;|()’'–—]|-(?!\w)|[a-z\d$€£₹]|(?:Raises?|Raised|Secures?|Closes?|Lands?|Bags?|Nabs?|Scores?|Hauls?|Gets?|Adds?|Announces?|"
                         r"Completes?|Picks?|Snags?|Grabs?|Pulls?|Banks?|Receives?|Procures?|Elevates?|Series|Funding|Valued|Hits?|Inc|Ltd)\b)")
_MORE_MONEY = re.compile(r"\b(extension|extended|extends?|tranche|second close|final close|top[- ]?up|follow[- ]on)\b", re.I)


def parse_amount(text: str | None) -> tuple[str, float] | None:
    """'US$65 million' -> ('$', 65.0); 'Rs 200 crore' -> ('₹', 2000.0) (millions). None when no amount is stated."""
    m = _AMOUNT.search(text or "")
    if not m or not m.group(3):
        return None
    cur = m.group(1).lower()
    return _CURRENCY.get(cur, cur), float(m.group(2).replace(",", "")) * _UNIT.get(m.group(3).lower(), 1)


def earlier_report(name: str, round_: str, amounts: list[tuple[str, float]], announced_at: str, articles: list[Article], more_money: bool = False) -> Article | None:
    """The oldest article that reports this very round long before `announced_at`, or None.

    An old report with the same amount is proof. One without an amount is proof only when nothing speaks against it: no old
    report of that round states another amount (a namesake, or an earlier part of the round), and the new one is not an
    extension or a second tranche (`more_money`), which is new money in an old round."""
    limit = (datetime.fromisoformat(announced_at) - timedelta(days=OLD_AFTER_DAYS)).isoformat()
    rx_round, rx_name = round_keyword_regex([round_]), re.compile(rf"(?<!\w){re.escape(name)}(?!\w)")
    same, silent, another = [], [], False
    for a in articles:
        m = rx_name.search(a.title)
        if not m or not a.published_at or a.published_at > limit or not rx_round.search(a.title):
            continue
        then = parse_amount(a.title)
        ours = [x for cur, x in amounts if then and cur == then[0]]
        if any(abs(x - then[1]) <= SAME_AMOUNT * max(x, then[1]) for x in ours):
            same.append(a)
        elif not _AFTER_NAME.match(a.title[m.end():]):
            continue                        # about somebody else: "Alloy Therapeutics" is not "Alloy", nor is a "Matrix-backed" startup "Matrix"
        elif ours:
            another = True
        else:
            silent.append(a)
    proof = same + silent if same or not (another or more_money) else []
    return min(proof, key=lambda a: a.published_at, default=None)


def check_round(fetcher: Fetcher, name: str, round_: str, reports: list[dict], announced_at: str) -> tuple[bool, str] | None:
    """(is it old, why) or None when the search could not be made. `reports` are the funding rows of this round."""
    url = google_news_url(f'"{name}" "{round_}"', "US:US:en", 0)
    resp = fetcher.get(url)
    if resp is None or resp.status_code != 200:
        return None
    amounts = [a for a in (parse_amount(r["amount_text"]) for r in reports) if a]
    more = any(_MORE_MONEY.search(r["headline"] or "") for r in reports)
    old = earlier_report(name, round_, amounts, announced_at, parse_feed(resp.content, url), more)
    if old:
        return True, f"old: {old.publisher or 'another site'} reported it on {old.published_at[:10]} ({old.url})"
    return False, "no earlier report found"


def unreliable(record: tuple[int, int] | None) -> bool:
    """Has this publisher been caught re-dating old stories often enough to need a second source?"""
    old, checked = record or (0, 0)
    return old >= REPEAT_OFFENDER and old * 2 >= checked
