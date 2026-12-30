"""robots.txt the way RFC 9309 defines it. Python's own parser takes the first matching rule, so a file that says
"Disallow: /" and then "Allow: /careers" looked closed to us although it opens exactly the page we want."""
from __future__ import annotations

import re
from urllib.parse import unquote, urlparse


def parse(text: str, agent: str) -> list[tuple[bool, str]]:
    """The (allowed, path pattern) rules for `agent`: those of the groups that name it, else those for everybody ("*")."""
    m = re.search(r"compatible;\s*([^/;)\s]+)", agent)          # "Mozilla/5.0 (compatible; RaiseRadar/0.1; ...)" -> raiseradar
    token = (m.group(1) if m else agent.split("/")[0]).strip().lower()
    groups: list[tuple[set[str], list[tuple[bool, str]]]] = []
    in_header = False
    for line in text.lstrip("\ufeff").splitlines():
        key, sep, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not sep:
            continue
        if key == "user-agent":
            if not in_header:
                groups.append((set(), []))
            groups[-1][0].add(value.split("/")[0].strip().lower())
            in_header = True
        elif key in ("allow", "disallow"):
            in_header = False
            if groups and value:        # an empty "Disallow:" forbids nothing
                groups[-1][1].append((key == "allow", unquote(value)))
    own = [rules for names, rules in groups if token in names]
    return [r for rules in (own or [rules for names, rules in groups if "*" in names]) for r in rules]


def _matches(pattern: str, path: str) -> bool:
    """`*` = anything, a final `$` = end of the path, otherwise a prefix."""
    end = pattern.endswith("$")
    first, *rest = (pattern[:-1] if end else pattern).split("*")
    if not path.startswith(first):
        return False
    pos = len(first)
    if not rest:
        return not end or pos == len(path)
    for part in rest[:-1]:
        i = path.find(part, pos)
        if i < 0:
            return False
        pos = i + len(part)
    if end:
        return path.endswith(rest[-1]) and len(path) - len(rest[-1]) >= pos
    return path.find(rest[-1], pos) >= 0


def allowed(rules: list[tuple[bool, str]], url: str) -> bool:
    """The longest matching rule decides; Allow wins a tie; no rule = allowed."""
    p = urlparse(url)
    path = unquote(p.path or "/") + (f"?{unquote(p.query)}" if p.query else "")
    hits = [(len(pattern), ok) for ok, pattern in rules if _matches(pattern, path)]
    return max(hits)[1] if hits else True
