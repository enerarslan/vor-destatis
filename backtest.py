"""Backtest: the estimate on the morning of each release against the national flash of that afternoon.

Uses only what was public on that morning. Writes results/backtest.csv and results/race.png, prints the table.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from model import CONSUMPTION, FIRST_MONTH, LAST_MONTH, estimate, month_before

HERE = Path(__file__).parent
METHODS = {"estimate": "Letzte Rate plus gewichtete Länderveränderung",
           "state_mean": "Einfaches Mittel der fünf Länderraten",
           "last_month": "Nationale Rate des Vormonats"}
MONTH_NAMES = ["Jan.", "Feb.", "März", "April", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."]


def load(name):
    with open(HERE / "data" / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def known(row, day):
    """The rate as it was public on the morning of `day`, or None.

    State offices publish at about 10:00 and Destatis at 14:00, so a state release of the same day counts.
    A revision counts only from the day after.
    """
    if row["released"] > day:
        return None
    if row["revised_on"] and row["revised_on"] < day:
        return float(row["revised_rate"])
    return float(row["rate"])


def backtest(states, national):
    """One row per month; the three forecasts stay empty if a state reported only after the flash."""
    states = {(row["state"], row["month"]): row for row in states}
    national = {row["month"]: row for row in national}
    rows = []
    for month in sorted(month for month in national if FIRST_MONTH <= month <= LAST_MONTH):
        day, before = national[month]["released"], month_before(month)
        rates = {state: known(states[state, month], day) for state in CONSUMPTION}
        previous = {state: known(states[state, before], day) for state in CONSUMPTION}
        row = {"month": month, "released": day, "flash": float(national[month]["rate"])}
        if None not in rates.values():
            row["last_month"] = known(national[before], day)
            row["estimate"] = round(estimate(row["last_month"], rates, previous), 4)
            row["state_mean"] = round(sum(rates.values()) / len(rates), 4)
        rows.append(row)
    return rows


def score(rows, method):
    """Mean absolute error, months in which the rounded forecast equals the flash, worst error and its month."""
    errors = {row["month"]: row[method] - row["flash"] for row in rows if method in row}
    hits = sum(round(row[method], 1) == row["flash"] for row in rows if method in row)
    worst = max(errors, key=lambda month: abs(errors[month]))
    return sum(abs(error) for error in errors.values()) / len(errors), hits, errors[worst], worst


def german(value, digits, sign=""):
    return f"{value:{sign}.{digits}f}".replace(".", ",").replace("-", "−")


def month_label(month):
    return f"{MONTH_NAMES[int(month[5:]) - 1]} {month[:4]}"


def summary_table(rows):
    months = sum("estimate" in row for row in rows)
    lines = ["| Verfahren | Mittlerer Fehler | Auf die Nachkommastelle richtig | Größter Fehler |", "|---|---|---|---|"]
    for method, name in METHODS.items():
        mean, hits, worst, month = score(rows, method)
        lines.append(f"| {name} | {german(mean, 2)} Punkte | {hits} von {months} Monaten | "
                     f"{german(worst, 2, '+')} ({month_label(month)}) |")
    return "\n".join(lines)


def draw_race(rows, path):
    """Change against the month before: bars for what Destatis published, dots for what the states implied earlier."""
    ink, muted, accent, grey = "#191919", "#666666", "#257de0", "#c9c9c9"
    plt.rcParams.update({"font.size": 11, "text.color": ink, "axes.labelcolor": muted,
                         "xtick.color": muted, "ytick.color": muted})
    figure, axes = plt.subplots(figsize=(10, 5.4), dpi=150)
    covered = [(x, row) for x, row in enumerate(rows) if "estimate" in row]
    places = [x for x, _ in covered]
    bars = axes.bar(places, [row["flash"] - row["last_month"] for _, row in covered], width=0.62, color=grey,
                    label="Um 14 Uhr veröffentlicht (Destatis)")
    dots, = axes.plot(places, [row["estimate"] - row["last_month"] for _, row in covered], "o", color=accent,
                      markersize=7.5, markeredgecolor="white", markeredgewidth=1.2, label="Vorher aus fünf Ländern geschätzt")
    missing = [x for x, row in enumerate(rows) if "estimate" not in row]
    crosses, = axes.plot(missing, [0] * len(missing), "x", color=muted, markersize=7,
                         label="Keine Schätzung: nicht alle Länder waren vorher da")
    axes.axhline(0, color=muted, linewidth=0.8)

    axes.set_xticks([x for x, row in enumerate(rows) if row["month"][5:] in ("01", "07")],
                    [month_label(row["month"]) for row in rows if row["month"][5:] in ("01", "07")])
    axes.yaxis.set_major_formatter(lambda value, _: german(value, 1, "+") if round(value, 1) else "0")
    axes.set_axisbelow(True)
    axes.grid(axis="y", color="#e8e8e8", linewidth=0.8)
    axes.tick_params(length=0)
    axes.spines[:].set_visible(False)
    axes.margins(x=0.015)
    axes.legend(handles=[bars, dots, crosses], loc="lower right", facecolor="white", edgecolor="none", framealpha=1)
    mean = german(score(rows, "estimate")[0], 2)
    figure.suptitle(f"Schon vor 14 Uhr im Schnitt auf {mean} Prozentpunkte an der amtlichen Zahl", x=0.012, y=0.975,
                    ha="left", fontsize=15, fontweight="bold")
    figure.text(0.012, 0.895, "Um wie viele Prozentpunkte änderte sich die deutsche Inflationsrate von einem Monat zum "
                "nächsten?", color=muted, va="center")
    figure.subplots_adjust(left=0.06, right=0.99, top=0.85, bottom=0.07)
    figure.savefig(path)


if __name__ == "__main__":
    rows = backtest(load("states.csv"), load("national.csv"))
    with open(HERE / "results" / "backtest.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, ["month", "released", "flash", *METHODS], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(summary_table(rows))
    draw_race(rows, HERE / "results" / "race.png")
