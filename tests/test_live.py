"""The live record: nothing after the release, nothing changed later, nothing from the backtest."""
import json
import subprocess
from datetime import date, datetime

import pytest

import live
from model import LAST_MONTH
from sources import National

DAY = date(2027, 1, 5)
NOVEMBER = National("2026-11", date(2026, 12, 10), False, 2.6, "final")
DECEMBER = National("2026-12", DAY, True, 2.4, "flash")
RATES = {state: {"2026-12": (2.3, "new"), "2026-11": (2.5, "old")} for state in live.CONSUMPTION}


def at(clock):
    return datetime.fromisoformat(f"2027-01-05T{clock}:00+01:00")


def line(event):
    return json.dumps(event) + "\n"


FORECAST = live.make_forecast("2026-12", at("10:30"), [NOVEMBER], RATES)


def test_forecast_uses_the_change_in_the_state_rates():
    assert FORECAST["estimate"] == 2.4
    assert FORECAST["last_national"]["rate"] == 2.6
    assert FORECAST["states"]["NW"] == {"rate": 2.3, "url": "new", "previous_rate": 2.5, "previous_url": "old"}


def test_late_forecasts_are_refused():
    live.refuse_if_late("2026-12", DAY, at("13:44"), [NOVEMBER])
    with pytest.raises(SystemExit):
        live.refuse_if_late("2026-12", DAY, at("13:45"), [NOVEMBER])
    with pytest.raises(SystemExit):  # the figure is already out, whatever the clock says
        live.refuse_if_late("2026-12", DAY, at("10:30"), [DECEMBER, NOVEMBER])


def test_result_and_missed_month():
    result = live.make_result("2026-12", DAY, at("15:20"), [DECEMBER, NOVEMBER], [FORECAST])
    assert (result["event"], result["official"], result["error"]) == ("result", 2.4, 0.0)
    assert live.make_result("2026-12", DAY, at("15:20"), [DECEMBER, NOVEMBER], [])["event"] == "missed"


def test_history_check_finds_changed_late_and_double_lines():
    days = {"2026-12": DAY}
    result = live.make_result("2026-12", DAY, at("15:20"), [DECEMBER], [FORECAST])
    good = [(at("10:31"), line(FORECAST)), (at("15:21"), line(FORECAST) + line(result))]
    live.check_history(good, days)
    changed = line({**FORECAST, "estimate": 2.3})
    for versions in ([good[0], (at("15:21"), changed + line(result))],
                     [(at("14:01"), line(FORECAST))],
                     [(at("10:31"), line(FORECAST) * 2)],
                     [(at("15:21"), line(result))]):
        with pytest.raises(SystemExit):
            live.check_history(versions, days)


def test_publish_sends_only_the_record_and_retries_a_failed_push(tmp_path, monkeypatch):
    def git(*arguments):
        return subprocess.run(["git", *arguments], check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout

    remote, copy = tmp_path / "remote", tmp_path / "copy"
    record, other = copy / "live" / "record.jsonl", copy / "other.txt"
    git("init", "-q", "--bare", "-b", "main", remote)
    git("init", "-q", "-b", "main", copy)
    for name, value in {"user.name": "test", "user.email": "test@example.invalid"}.items():
        git("-C", copy, "config", name, value)
    record.parent.mkdir()
    record.write_text("", encoding="utf-8")
    other.write_text("old", encoding="utf-8")
    git("-C", copy, "add", ".")
    git("-C", copy, "commit", "-q", "-m", "start")
    git("-C", copy, "remote", "add", "origin", remote)
    git("-C", copy, "push", "-q", "-u", "origin", "main")
    monkeypatch.setattr(live, "HERE", copy)
    monkeypatch.setattr(live, "RECORD", record)

    record.write_text(line(FORECAST), encoding="utf-8", newline="\n")
    other.write_text("new", encoding="utf-8")
    remote.rename(tmp_path / "offline")
    with pytest.raises(subprocess.CalledProcessError):
        live.publish()
    (tmp_path / "offline").rename(remote)
    live.publish()
    assert git("-C", remote, "show", "main:live/record.jsonl") == line(FORECAST)
    assert git("-C", remote, "show", "main:other.txt") == "old"
    assert git("-C", remote, "rev-list", "--count", "main").strip() == "2"


def test_record_holds_no_backtest_months():
    record = live.read_record(live.RECORD.read_text(encoding="utf-8"))
    assert all(event["month"] > LAST_MONTH for event in record)
