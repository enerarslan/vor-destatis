"""The forecast rule. Sample, states, weights and rule were fixed before the first error was computed.

Main model: last known national rate plus the weighted change in the state rates. No other variant was tried.
Benchmarks: the last known national rate alone, and the simple mean of the state rates.
"""
# Every month since the index moved to its present base (2020 = 100) in which state releases came before a flash.
# For January 2023 there were none: the states reported on 22 February, after the flash.
FIRST_MONTH, LAST_MONTH = "2023-02", "2026-11"

# The national index weights its states by household consumption, but Destatis does not publish the weights.
# Household consumption 2020 in million euros stands in for them; source: Statistical Office Berlin-Brandenburg,
# report P I 8 - j/20 (June 2022), table 7.
CONSUMPTION = {"NW": 360_479, "BY": 288_815, "BW": 240_798, "HE": 131_925, "SN": 78_832}
CONSUMPTION_GERMANY = 1_707_978


def estimate(last_national, rates, previous_rates):
    """National rate in percent, from the state rates of this month and of the month before."""
    change = sum(weight * (rates[state] - previous_rates[state]) for state, weight in CONSUMPTION.items())
    return last_national + change / sum(CONSUMPTION.values())


def month_before(month):
    year, number = int(month[:4]), int(month[5:])
    return f"{year}-{number - 1:02d}" if number > 1 else f"{year - 1}-12"
