"""Read inflation rates from the press releases of Destatis and of five state statistical offices.

A parser returns a rate only if month, release date and rate all stand in the release and agree with each other.
Otherwise it raises: a missing forecast is better than a wrong number.
"""
import html
import io
import re
import time
import urllib.request
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from typing import NamedTuple
from urllib.parse import urljoin

from pypdf import PdfReader

MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]
PLAUSIBLE = (-3.0, 12.0)  # percent
DESTATIS_DELAY = 30  # seconds between two requests, as asked for in destatis.de/robots.txt

DESTATIS_SEARCH = ("https://www.destatis.de/SiteGlobals/Forms/Suche/Expertensuche_Formular.html"
                   "?documentType_=pressrelease&resultsPerPage=30&sortOrder=dateOfIssue_dt+desc"
                   "&cl2Taxonomies_Themen_0=preise&cl2Taxonomies_Themen_1=verbraucherpreisindex")

# Per state: the pages that list its releases, and what "url label" of a release on consumer prices looks like.
# Bavaria lists 10 releases of all kinds per page, 30 to 60 between two inflation figures; reading stops at the hit.
LISTINGS = {
    "NW": (["https://www.it.nrw/sitemap.xml"],
           r"it\.nrw/\S*inflationsrate"),
    "BY": ([f"https://www.statistik.bayern.de/presse/mitteilungen/?page={page}" for page in range(1, 13)],
           r"bayern\.de/presse/mitteilungen/20\S+ .*(Inflation|Verbraucherpreis)"),
    "BW": (["https://www.statistik-bw.de/volkswirtschaft-und-branchen/preise/verbraucherpreise/"],
           r"statistik-bw\.de/presse/\S*verbraucherpreisindex-im"),
    "HE": (["https://statistik.hessen.de/Themen-A-Z/Verbraucherpreise"],
           r"hessen\.de/presse/\S*inflationsrate"),
    "SN": (["https://www.statistik.sachsen.de/html/presse.html",
            "https://www.statistik.sachsen.de/html/veroeffentlichte-medieninformationen-im-jahr-{year}.html"],
           r"sachsen\.de/download/presse-\S*(verbraucherpreis|teuerung)"),
}

# How the four HTML releases word the rate. {m} is the name of the month, {y} its year, {py} the year before.
RATE = r"(?:plus |Plus |\+ ?)?(-?\d{{1,2}},\d)(?: r)? ?(?:%|Prozent)"
WORDING = {
    "NW": [r"NRW-Inflationsrate (?:liegt|lag) im {m} {y} bei " + RATE],
    "BY": [r"Inflation(?:srate)?(?: in Bayern)?(?: liegt| steigt| geht)?(?: in Bayern)? im {m}(?: {y})?"
           r" (?:bei|auf) " + RATE,
           r"Inflation in Bayern bei " + RATE + r" im {m}",
           r"steigen die Verbraucherpreise im {m}(?: {y})? gegenüber dem Vorjahresmonat um " + RATE],
    "BW": [r"Teuerungsrate im Vergleich zum entsprechenden Vorjahresmonat, {m} {py}, betrug " + RATE,
           r"Inflationsrate (?:lag )?im {m}(?: {y})?[^.%]{{0,160}}? bei " + RATE,
           r"Vorjahresmonat – lag [^.%]{{0,90}}?im {m}(?: {y})? bei " + RATE],
    "HE": [r"Inflationsrate in Hessen [^.%]{{0,20}}?im {m} {y}[^.%]{{0,20}}? (?:bei|auf) " + RATE,
           r"Im Vergleich zum {m} {py} stiegen die Verbraucherpreise im {m} {y} um " + RATE,
           r"stiegen die Verbraucherpreise im {m} {y} in Hessen voraussichtlich um " + RATE],
}
RELEASED = {
    "NW": r"(?:tag|Mittwoch), (\d+\. \w+ \d{4})",
    "BY": r"Fürth, den (\d+\. \w+ \d{4})",
    "BW": r"(\d\d\.\d\d\.\d{4})",
    "HE": r"(\d\d\.\d\d\.\d{4})",
    "SN": r"Kamenz, (\d+\. \w+ \d{4})",
}
NATIONAL = re.compile(r"Pressemitteilung Nr\. \d+ vom (\d+\. \w+ \d{4}) (?:KORREKTUR: )?"
                      r"Inflationsrate im (" + "|".join(MONTHS) + r") (\d{4}) (voraussichtlich|bei) ([+-]\d+,\d) %")

_last_destatis_request = -DESTATIS_DELAY


class National(NamedTuple):
    month: str       # "2026-11"
    released: date
    is_flash: bool
    rate: float      # change on the same month of the previous year, in percent
    url: str


def fetch(url):
    """Body of a page and the clock of the server that sent it."""
    global _last_destatis_request
    if "destatis.de" in url:
        time.sleep(max(0, _last_destatis_request + DESTATIS_DELAY - time.monotonic()))
        _last_destatis_request = time.monotonic()
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; statistics-research)"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read(), parsedate_to_datetime(response.headers["Date"]).astimezone(timezone.utc)


def to_text(body):
    if body.startswith(b"%PDF-"):
        text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(body)).pages)
    else:
        text = re.sub(r"(?is)<(script|style|nav|footer)\b.*?</\1>", " ", body.decode("utf-8"))
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text.replace("\u00ad", ""))


def links(body, base_url):
    """(absolute url, label) for every link of a page; for a sitemap, the pages changed last come first."""
    page = body.decode("utf-8")
    if page.lstrip().startswith("<?xml"):
        entries = re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", page)
        return [(url, "") for url, _ in sorted(entries, key=lambda entry: entry[1], reverse=True)]
    return [(urljoin(base_url, html.unescape(url)), to_text(label.encode()).strip())
            for url, label in re.findall(r'(?s)<a\s[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', page)]


def number(text):
    return float(text.replace("−", "-").replace("–", "-").replace(",", "."))


def to_date(text):
    """Read "30. November 2026" or "30.11.2026"."""
    if text.count(".") == 2:
        return datetime.strptime(text, "%d.%m.%Y").date()
    day, name, year = text.split()
    return date(int(year), MONTHS.index(name) + 1, int(day.rstrip(".")))


def check(month, released, rate):
    if not PLAUSIBLE[0] <= rate <= PLAUSIBLE[1]:
        raise ValueError(f"{month}: rate {rate} is not plausible")
    if not 20 <= (released - date.fromisoformat(month + "-01")).days <= 55:
        raise ValueError(f"{month}: a release dated {released} cannot be about this month")


def saxon_rate(text, month):
    """Rate from the table row: index a year ago, last month, this month, change on the year, change on the month."""
    header, _, row = text.partition("Preisindex insgesamt 1")
    this, last = (MONTHS[(int(month[5:]) - back) % 12][:3] for back in (1, 2))
    if re.findall("|".join(name[:3] for name in MONTHS), header[-200:])[-5:] != [this, last, this, this, last]:
        raise ValueError(f"SN {month}: the table is about other months")
    year_ago, _, now, rate = (number(value) for value in re.findall(r"-?\d+,\d", row)[:4])
    if abs(100 * (now / year_ago - 1) - rate) > 0.15:
        raise ValueError(f"SN {month}: rate {rate} does not follow from the index, {year_ago} to {now}")
    return rate


def parse_state(state, month, body):
    """Release date and rate from one release, checked against the month it should be about."""
    text = to_text(body)
    if state == "SN":
        rate = saxon_rate(text, month)
    else:
        year, name = int(month[:4]), MONTHS[int(month[5:]) - 1]
        rates = {number(match[1]) for wording in WORDING[state]
                 for match in re.finditer(wording.format(m=name, y=year, py=year - 1), text)}
        if len(rates) != 1:
            raise ValueError(f"{state} {month}: expected one rate, found {sorted(rates)}")
        rate = rates.pop()
    date_line = re.search(RELEASED[state], text)
    if not date_line:
        raise ValueError(f"{state} {month}: no release date found")
    released = to_date(date_line[1])
    check(month, released, rate)
    return released, rate


def find_state_rates(state, months):
    """{month: (rate, url)} from the newest releases of a state that cover the given months."""
    pages, pattern = LISTINGS[state]
    years = sorted({month[:4] for month in months}, reverse=True)
    found = {}
    for page in dict.fromkeys(page.format(year=year) for page in pages for year in years):
        for url, label in links(fetch(page)[0], page):
            if not re.search(pattern, f"{url} {label}"):
                continue
            body, _ = fetch(url)
            for month in set(months) - set(found):
                try:
                    found[month] = (parse_state(state, month, body)[1], url)
                except ValueError:
                    pass  # a release about another month
            if len(found) == len(months):
                return found
    raise LookupError(f"{state}: no readable release for {sorted(set(months) - set(found))}")


def parse_national(text, url):
    """The national figure named in a headline of Destatis, or None."""
    match = NATIONAL.search(text)
    if not match:
        return None
    month = f"{match[3]}-{MONTHS.index(match[2]) + 1:02d}"
    release = National(month, to_date(match[1]), match[4] == "voraussichtlich", number(match[5]), url)
    check(month, release.released, release.rate)
    return release


def find_national():
    """Flash and final releases of about the last year, newest first, and the clock of the Destatis server."""
    body, server_time = fetch(DESTATIS_SEARCH)
    releases = [parse_national(label, url) for url, label in links(body, DESTATIS_SEARCH)]
    return [release for release in releases if release], server_time
