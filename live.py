"""The live record: one forecast per release, written before 14:00 and never changed.

python live.py forecast   on a release day until 13:45: append the forecast, commit and push it
python live.py result     after a release: the same with the official figure and the error, or that the month was missed
python live.py verify     check the record against its git history

The first two run on a normal computer: Destatis and IT.NRW do not answer requests from GitHub's servers.
"""
import json
import subprocess
import sys
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

import sources
from backtest import HERE, load
from model import CONSUMPTION, estimate, month_before

RECORD = HERE / "live" / "record.jsonl"
BERLIN = ZoneInfo("Europe/Berlin")
RELEASE_TIME = time(14, 0)
CUTOFF = time(13, 45)  # leaves a quarter of an hour to commit and push before the release


def calendar():
    return {row["month"]: date.fromisoformat(row["released"]) for row in load("calendar.csv")}


def moment(day, clock):
    return datetime.combine(day, clock, BERLIN)


def berlin_time(server_time):
    """The later of the local clock and the clock of the Destatis server: a slow clock cannot win time."""
    return max(datetime.now(timezone.utc), server_time).astimezone(BERLIN)


def read_record(text):
    return [json.loads(line) for line in text.splitlines()]


def append(event):
    with open(RECORD, "a", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(event) + "\n")
    print(event)


def refuse_if_late(month, day, now, national):
    if now >= moment(day, CUTOFF):
        raise SystemExit(f"{month}: too late, forecasts close at {CUTOFF:%H:%M} on {day}")
    if any(release.month == month for release in national):
        raise SystemExit(f"{month}: too late, Destatis has already published this month")


def last_national(month, national):
    """The figure for `month`: the final one if it is out, else the flash.

    The December final has the annual average in its headline and is not read, so the flash stands for December.
    """
    releases = sorted((release for release in national if release.month == month), key=lambda r: r.is_flash)
    if not releases:
        raise LookupError(f"Destatis: no figure found for {month}")
    return releases[0]


def make_forecast(month, now, national, rates):
    before = last_national(month_before(month), national)
    value = estimate(before.rate, {state: rates[state][month][0] for state in rates},
                     {state: rates[state][month_before(month)][0] for state in rates})
    return {"event": "forecast", "month": month, "made_at": now.isoformat(timespec="seconds"),
            "estimate": round(value, 2), "last_national": {"rate": before.rate, "url": before.url},
            "states": {state: {"rate": rates[state][month][0], "url": rates[state][month][1],
                               "previous_rate": rates[state][month_before(month)][0],
                               "previous_url": rates[state][month_before(month)][1]} for state in rates}}


def forecast():
    days = calendar()
    today = datetime.now(BERLIN).date()
    if today > max(days.values()):
        raise SystemExit("data/calendar.csv has run out, add the next release dates")
    month = next((month for month, day in days.items() if day == today), None)
    if month is None or any(event["month"] == month for event in read_record(RECORD.read_text(encoding="utf-8"))):
        print("nothing to forecast")
        return
    rates = {state: sources.find_state_rates(state, [month, month_before(month)]) for state in CONSUMPTION}
    national, server_time = sources.find_national()
    now = berlin_time(server_time)
    refuse_if_late(month, today, now, national)
    append(make_forecast(month, now, national, rates))


def make_result(month, day, now, national, record):
    flash = next((release for release in national if release.month == month and release.is_flash), None)
    if flash is None:
        raise LookupError(f"Destatis: no flash found for {month}")
    if flash.released < day:
        raise ValueError(f"{month}: published on {flash.released}, before the {day} of data/calendar.csv")
    result = {"month": month, "recorded_at": now.isoformat(timespec="seconds"),
              "official": flash.rate, "url": flash.url}
    made = next((event for event in record if event["event"] == "forecast" and event["month"] == month), None)
    if made is None:
        return {"event": "missed", **result}
    return {"event": "result", **result, "error": round(made["estimate"] - flash.rate, 2)}


def result():
    record = read_record(RECORD.read_text(encoding="utf-8"))
    closed = {event["month"] for event in record if event["event"] != "forecast"}
    due = {month: day for month, day in calendar().items()
           if month not in closed and datetime.now(BERLIN) >= moment(day, RELEASE_TIME)}
    if not due:
        print("nothing to record")
        return
    national, server_time = sources.find_national()
    for month, day in due.items():
        append(make_result(month, day, berlin_time(server_time), national, record))


def check_history(versions, days):
    """Stop unless every version only adds lines and every forecast was committed before its release.

    `versions` lists (commit time, text of the record), oldest first.
    """
    before, forecasts, closed = "", set(), set()
    for committed, text in versions:
        if not text.startswith(before):
            raise SystemExit(f"commit of {committed}: an earlier line was changed or removed")
        for event in read_record(text[len(before):]):
            month = event["month"]
            if month in closed or event["event"] == "forecast" and month in forecasts:
                raise SystemExit(f"{month}: recorded twice")
            if event["event"] == "forecast":
                if committed >= moment(days[month], RELEASE_TIME):
                    raise SystemExit(f"{month}: forecast committed after the release")
                forecasts.add(month)
            else:
                if (event["event"] == "result") != (month in forecasts):
                    raise SystemExit(f"{month}: {event['event']} does not fit the forecasts on record")
                closed.add(month)
        before = text


def git(*arguments):
    return subprocess.run(["git", "-C", HERE, *arguments], check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout


def publish():
    """Commit a new line and push. Without a new line, push what an earlier attempt could not send."""
    if git("status", "--porcelain", "--", RECORD):
        event = read_record(RECORD.read_text(encoding="utf-8"))[-1]
        git("commit", "-q", "-m", f"Live record: {event['event']} for {event['month']}", "--", RECORD)
    git("push", "-q")


def verify():
    commits = git("log", "--first-parent", "--reverse", "--format=%H %cI", "--", "live/record.jsonl").splitlines()
    versions = [(datetime.fromisoformat(committed), git("show", f"{commit}:./live/record.jsonl"))
                for commit, committed in map(str.split, commits)]
    check_history(versions, calendar())
    if not RECORD.read_text(encoding="utf-8").startswith(versions[-1][1] if versions else ""):
        raise SystemExit("the working copy changes a committed line")
    print(f"record intact, {len(versions)} commits checked")


if __name__ == "__main__":
    commands = {"forecast": forecast, "result": result, "verify": verify}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit(__doc__)
    commands[sys.argv[1]]()
    if sys.argv[1] != "verify":
        publish()
