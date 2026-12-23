"""Download every release behind the two data files again and stop if a date or a rate differs.

Pages are kept in raw/. The first run takes about half an hour, because Destatis asks for 30 seconds between requests.
Rows with a note cannot be checked by machine; they are listed for reading.
"""
import hashlib
import re

import sources
from backtest import HERE, load

NATIONAL_PAGE = (r"Pressemitteilung Nr\. \d+ vom (\d+\. \w+ \d{4}) "
                 r"Verbraucherpreisindex, (\w+) (\d{4}):? ([+-]\d+,\d) % zum Vorjahresmonat")


def download(url):
    path = HERE / "raw" / hashlib.sha256(url.encode()).hexdigest()[:16]
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(sources.fetch(url)[0])
    return path.read_bytes()


def read_release(row):
    if "state" in row:
        return sources.parse_state(row["state"], row["month"], download(row["url"]))
    released, name, year, rate = re.search(NATIONAL_PAGE, sources.to_text(download(row["url"]))).groups()
    if f"{year}-{sources.MONTHS.index(name) + 1:02d}" != row["month"]:
        raise ValueError(f"{row['url']} is about {name} {year}")
    return sources.to_date(released), sources.number(rate)


checked, by_hand = 0, []
for row in load("states.csv") + load("national.csv"):
    if row["note"]:
        by_hand.append(row)
        continue
    released, rate = read_release(row)
    # A corrected page shows the corrected rate; the first one is in its correction note.
    if str(released) != row["released"] or rate != float(row["revised_rate"] or row["rate"]):
        raise SystemExit(f"{row} does not match the release: {released}, {rate}")
    checked += 1
print(f"{checked} rows match their release. To be read by hand:")
for row in by_hand:
    print(f"  {row.get('state', 'DE')} {row['month']}: {row['rate']}, {row['note']}\n    {row['url']}")
