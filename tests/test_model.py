"""Mistakes that could really happen here: lookahead, a wrong month or sign, a stale README."""
import csv

import pytest

from backtest import HERE, METHODS, backtest, german, known, load, score, summary_table
from model import CONSUMPTION, CONSUMPTION_GERMANY, estimate

STATES, NATIONAL = load("states.csv"), load("national.csv")
ROWS = backtest(STATES, NATIONAL)


def test_may_2026_by_hand():
    may = {"NW": 2.4, "BY": 2.6, "BW": 2.4, "HE": 2.6, "SN": 2.8}
    april = {"NW": 2.7, "BY": 2.9, "BW": 2.6, "HE": 2.8, "SN": 2.9}
    # 2.9 - (0.3 * 360479 + 0.3 * 288815 + 0.2 * 240798 + 0.2 * 131925 + 0.1 * 78832) / 1100849 = 2.6482
    assert estimate(2.9, may, april) == pytest.approx(2.6482, abs=1e-4)
    row = next(row for row in ROWS if row["month"] == "2026-05")
    assert (row["last_month"], row["estimate"], row["flash"]) == (2.9, pytest.approx(2.6482, abs=1e-4), 2.6)


def test_a_figure_counts_only_once_it_is_public():
    row = {"released": "2023-04-28", "rate": "6.8", "revised_on": "2023-05-23", "revised_rate": "6.7"}
    assert known(row, "2023-04-27") is None
    assert known(row, "2023-04-28") == 6.8
    assert known(row, "2023-05-23") == 6.8
    assert known(row, "2023-05-31") == 6.7


def test_later_figures_do_not_change_an_estimate():
    day = "2025-01-31"
    states = [dict(row, rate="99", revised_on="", revised_rate="") if row["released"] > day else
              dict(row, revised_rate="99") if row["revised_on"] > day else row for row in STATES]
    national = [dict(row, rate="99") if row["released"] > day else row for row in NATIONAL]
    until = [row for row in ROWS if row["released"] <= day]
    assert [row for row in backtest(states, national) if row["released"] <= day] == until


def test_months_with_late_states_have_no_estimate():
    assert [row["month"] for row in ROWS if "estimate" not in row] == ["2024-12", "2025-12"]
    flash_day = {row["month"]: row["released"] for row in NATIONAL}
    late = [row["month"] for row in STATES if row["month"] > "2023-01" and row["released"] > flash_day[row["month"]]]
    assert (late.count("2024-12"), late.count("2025-12"), len(late)) == (4, 2, 6)


def test_data_files_are_complete():
    assert len({(row["state"], row["month"]) for row in STATES}) == len(STATES) == 5 * len(NATIONAL) == 5 * 47
    assert len({row["url"] for row in NATIONAL}) == 47
    assert sum(bool(row["revised_on"]) for row in STATES) == 3  # as the README says


def test_results_file_and_readme_match_the_code():
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    assert summary_table(ROWS) in readme
    with open(HERE / "results" / "backtest.csv", encoding="utf-8", newline="") as file:
        stored = list(csv.DictReader(file))
    assert [[row["month"], *(row[method] for method in METHODS)] for row in stored] == [
        [row["month"], *(str(row.get(method, "")) for method in METHODS)] for row in ROWS]
    covered = [row for row in ROWS if "estimate" in row]
    mean, hits, _, _ = score(ROWS, "estimate")
    off = [round(abs(round(row["estimate"], 1) - row["flash"]), 1) for row in covered]
    share = sum(CONSUMPTION.values()) / CONSUMPTION_GERMANY
    for statement in (f"im Mittel um {german(mean, 2)} Prozentpunkte", f"in {hits} von {len(covered)} Monaten genau",
                      f"in {off.count(0.1)} Monaten um 0,1 und in {off.count(0.2)} um 0,2 Punkte",
                      f"{len(covered)} von {len(ROWS)} Monaten", f"{100 * share:.0f} Prozent",
                      f"im Mittel {german(score(ROWS, 'last_month')[0], 2)} Punkte daneben",
                      f"einfache Mittel kommt auf {german(score(ROWS, 'state_mean')[0], 2)} Punkte"):
        assert statement in readme, statement
    assert max(off) == 0.2
