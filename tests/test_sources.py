"""The parsers read the right number, and stop when month, table or wording do not fit."""
from datetime import date

import pytest

from sources import parse_national, parse_state

MAY_2026 = {
    "NW": ("Freitag, 29. Mai 2026 NRW-Inflationsrate liegt im Mai 2026 bei 2,4 %", 2.4),
    "BY": ("Fürth, den 29. Mai 2026 Inflation in Bayern geht im Mai 2026 auf 2,6 Prozent", 2.6),
    "BW": ("29.05.2026 Inflationsrate im Mai bei 2,4 %", 2.4),
    "HE": ("29.05.2026 Inflationsrate in Hessen im Mai 2026 bei 2,6 Prozent", 2.6),
    "SN": ("Kamenz, 29. Mai 2026 2025 Mai Apr. Mai Mai 2025 Apr. 2026 Promille "
           "Preisindex insgesamt 1.000 123,5 127,1 127,0 2,8 -0,1", 2.8),
}


@pytest.mark.parametrize("state", MAY_2026)
def test_state_release(state):
    text, rate = MAY_2026[state]
    assert parse_state(state, "2026-05", text.encode()) == (date(2026, 5, 29), rate)
    with pytest.raises(ValueError):
        parse_state(state, "2026-04", text.encode())
    with pytest.raises(ValueError):  # same month, wrong year
        parse_state(state, "2025-05", text.encode())


def test_december_release_gives_the_month_not_the_year():
    text = ("06.01.2026 Inflationsrate in Hessen im Jahr 2025 bei 2,4 Prozent. Im Vergleich zum Dezember 2024 stiegen "
            "die Verbraucherpreise im Dezember 2025 um 2,2 Prozent.")
    assert parse_state("HE", "2025-12", text.encode())[1] == 2.2


@pytest.mark.parametrize("state, old, new", [
    ("NW", "2,4 %", "2,4 Punkten"),                 # wrong unit
    ("NW", "2,4 %", "24,0 %"),                      # implausible
    ("BW", "bei 2,4 %", "bei 2,4 %. Inflationsrate im Mai 2026 bei 2,6 %"),  # contradicts itself
    ("SN", "2,8 -0,1", "-0,1 2,8"),                 # columns swapped
])
def test_unclear_releases_stop_the_run(state, old, new):
    text = MAY_2026[state][0]
    assert old in text
    with pytest.raises(ValueError):
        parse_state(state, "2026-05", text.replace(old, new).encode())


def test_national_flash_and_final():
    flash = parse_national("Pressemitteilung Nr. 182 vom 29. Mai 2026 "
                           "Inflationsrate im Mai 2026 voraussichtlich +2,6 %", "")
    final = parse_national("Pressemitteilung Nr. 199 vom 12. Juni 2026 Inflationsrate im Mai 2026 bei +2,6 %", "")
    assert (flash.month, flash.released, flash.rate, flash.is_flash) == ("2026-05", date(2026, 5, 29), 2.6, True)
    assert (final.month, final.is_flash) == ("2026-05", False)
    assert parse_national("Pressemitteilung Nr. 20 vom 16. Januar 2025 Inflationsrate im Jahr 2024 bei +2,2 %", "") is None
