"""Countries: one spelling for each, and a careful guess when the news did not say where a company is based."""
from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache

# name | other spellings | demonyms | web suffixes that really mean the country | big hiring cities
_TABLE = """
United States|usa,us,u.s.,u.s.a.,united states of america,america|american,us|us|san francisco,new york,nyc,los angeles,seattle,boston,austin,chicago,denver,palo alto,mountain view,san mateo,san jose,sunnyvale,brooklyn,miami,atlanta,dallas,houston,san diego,washington dc,philadelphia,salt lake city,redwood city,menlo park,bay area
United Kingdom|uk,u.k.,great britain,britain,england,scotland,wales,northern ireland|british,uk,scottish,welsh|uk|london,manchester,edinburgh,bristol,oxford,leeds,belfast,glasgow
India|bharat|indian|in|bengaluru,bangalore,mumbai,delhi,new delhi,gurugram,gurgaon,noida,hyderabad,pune,chennai,kolkata,ahmedabad
China|prc,mainland china,people's republic of china|chinese|cn|beijing,shanghai,shenzhen,hangzhou,guangzhou,suzhou
South Korea|korea,republic of korea,s. korea|korean,south korean|kr|seoul,pangyo
Japan||japanese|jp|tokyo,osaka,kyoto
Singapore||singaporean|sg|
Hong Kong|hong kong sar||hk|
Taiwan||taiwanese|tw|taipei
Indonesia||indonesian|id|jakarta
Malaysia||malaysian|my|kuala lumpur
Thailand||thai|th|bangkok
Vietnam|viet nam|vietnamese|vn|ho chi minh city,hanoi
Philippines|the philippines|filipino,philippine|ph|manila,makati
Pakistan||pakistani|pk|karachi,lahore
Bangladesh||bangladeshi|bd|dhaka
Sri Lanka||sri lankan|lk|colombo
Australia||australian|au|sydney,melbourne,brisbane,perth
New Zealand|nz|new zealand|nz|auckland,wellington
Canada||canadian|ca|toronto,vancouver,montreal,montréal,ottawa,calgary,waterloo
Mexico|méxico|mexican|mx|mexico city,ciudad de méxico,guadalajara,monterrey
Brazil|brasil|brazilian|br|são paulo,sao paulo,rio de janeiro
Argentina||argentine,argentinian|ar|buenos aires
Chile||chilean|cl|santiago
Colombia||colombian||bogotá,bogota,medellín,medellin
Peru|perú|peruvian|pe|lima
Germany|deutschland|german|de|berlin,munich,münchen,hamburg,frankfurt,cologne,stuttgart
France||french|fr|paris,lyon,toulouse
Netherlands|the netherlands,holland|dutch|nl|amsterdam,rotterdam,eindhoven,utrecht
Belgium||belgian|be|brussels,ghent,antwerp
Luxembourg|||lu|
Switzerland||swiss|ch|zurich,zürich,geneva,lausanne,basel
Austria||austrian|at|vienna
Italy|italia|italian||milan,milano,rome,turin
Spain|españa|spanish|es|madrid,barcelona,valencia
Portugal||portuguese|pt|lisbon,lisboa,porto
Ireland|republic of ireland|irish|ie|dublin,cork,galway
Sweden||swedish|se|stockholm,gothenburg,malmö
Norway||norwegian|no|oslo
Denmark||danish|dk|copenhagen,aarhus
Finland||finnish|fi|helsinki
Iceland||icelandic||reykjavik
Estonia||estonian|ee|tallinn
Latvia||latvian|lv|riga
Lithuania||lithuanian|lt|vilnius,kaunas
Poland||polish|pl|warsaw,krakow,kraków,wroclaw,gdansk
Czech Republic|czechia|czech|cz|prague,brno
Hungary||hungarian|hu|budapest
Romania||romanian|ro|bucharest,cluj
Bulgaria||bulgarian|bg|sofia
Greece||greek|gr|athens,thessaloniki
Ukraine||ukrainian|ua|kyiv,lviv
Turkey|türkiye,turkiye|turkish|tr|istanbul,ankara
Israel||israeli|il|tel aviv,tel aviv-yafo,jerusalem,haifa,herzliya
United Arab Emirates|uae,u.a.e.,emirates|emirati,uae|ae|dubai,abu dhabi
Saudi Arabia|ksa,kingdom of saudi arabia|saudi|sa|riyadh,jeddah
Qatar||qatari|qa|doha
Bahrain||bahraini|bh|manama
Jordan||jordanian||amman
Egypt||egyptian|eg|cairo
Nigeria||nigerian|ng|lagos,abuja
Ghana||ghanaian|gh|accra
Kenya||kenyan|ke|nairobi
South Africa||south african|za|cape town,johannesburg
Morocco||moroccan|ma|casablanca
Algeria||algerian||algiers
"""
_US_STATE = re.compile(r",\s*(?:A[LKZR]|C[AOT]|D[CE]|FL|GA|HI|I[DLNA]|K[SY]|LA|M[EDAINSOT]|N[EVHJMYCD]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[TA]|W[AVIY])\b")
_NAMES, _SPELLING, _DEMONYM, _TLD, _CITY = [], {}, {}, {}, {}
for _line in _TABLE.strip().splitlines():
    _n, _alt, _dem, _tld, _cit = _line.split("|")
    _NAMES.append(_n)
    for _x in [_n.lower(), *filter(None, _alt.split(","))]:
        _SPELLING[_x] = _n
    _DEMONYM.update({x: _n for x in _dem.split(",") if x})
    _TLD.update({x: _n for x in _tld.split(",") if x})
    _CITY.update({x: _n for x in _cit.split(",") if x})


def _words(keys) -> re.Pattern:
    return re.compile(r"(?<![\w.])(" + "|".join(sorted(map(re.escape, keys), key=len, reverse=True)) + r")(?!\w)", re.I)


_COUNTRY_RX = _words(k for k in _SPELLING if k not in ("us", "america", "in"))
_CITY_RX = _words(_CITY)
_PLACE_BASED = re.compile(r"(?<![\w.])(" + "|".join(sorted(map(re.escape, [*_SPELLING, *_CITY]), key=len, reverse=True)) + r")[\s-]+(?:based|headquartered)\b", re.I)
_LEADING_DEMONYM = re.compile(r"^(?:exclusive:\s*)?(" + "|".join(sorted(map(re.escape, _DEMONYM), key=len, reverse=True)) + r")\s+[a-z]", re.I)


def norm_country(value: str | None) -> str | None:
    """'USA', 'US', 'U.S.' -> 'United States'. Unknown text is kept as it is."""
    v = re.sub(r"\s+", " ", value or "").strip()
    return _SPELLING.get(v.lower(), v) or None


@lru_cache(maxsize=20_000)
def country_of_location(location: str) -> str | None:
    """The country of a job location ("Bengaluru, IN", "Austin, TX", "Remote - UK"), or None when it does not say."""
    loc = location or ""
    if m := _COUNTRY_RX.search(loc):
        return _SPELLING[m.group(1).lower()]
    if m := _CITY_RX.search(loc):
        return _CITY[m.group(1).lower()]
    if _US_STATE.search(loc) or re.search(r"\bUS\b", loc):
        return "United States"
    return None


def guess_country(name: str, domain: str | None, headlines: list[str], locations: list[str]) -> dict | None:
    """{"country", "why"} from, in order: the headline itself, the web address, where most of the open roles are.
    The report always shows it as a guess; it is never stored as the company's stated country."""
    for h in headlines:
        if m := _PLACE_BASED.search(h or ""):
            key = m.group(1).lower()
            return {"country": _SPELLING.get(key) or _CITY[key], "why": f"the news says \"{m.group(0)}\""}
        if (m := _LEADING_DEMONYM.search(h or "")) and not (name or "").lower().startswith(m.group(1).lower()):
            return {"country": _DEMONYM[m.group(1).lower()], "why": f"the headline says \"{m.group(1)}\""}
        if m := re.match(rf"({_COUNTRY_RX.pattern})['’]s\s", h or "", re.I):
            return {"country": norm_country(m.group(1)), "why": f"the headline says \"{m.group(1)}'s\""}
    suffix = (domain or "").rsplit(".", 1)[-1].lower()
    if suffix in _TLD:
        return {"country": _TLD[suffix], "why": f"its website ends in .{suffix}"}
    found = Counter(c for c in map(country_of_location, locations) if c)
    if found:
        top, n = found.most_common(1)[0]
        if n >= 3 and n >= 0.6 * sum(found.values()):
            return {"country": top, "why": f"{n} of its {len(locations)} open roles are there"}
    return None
