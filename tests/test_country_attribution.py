
import csv
from pathlib import Path
from decimal import Decimal
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]

panel_path = (
    ROOT / "data/processed/"
    "doe_terminal_country_month_2024_aug2026.csv"
)

result_path = (
    ROOT / "outputs/tables/country_attribution.csv"
)

five = {
    "Sabine Pass, LA", "Cameron, LA",
    "Cove Point, MD", "Freeport, TX",
    "Elba Island, GA"
}

asia = {
    "Bangladesh", "China", "India", "Indonesia",
    "Japan", "Malaysia", "Pakistan", "Philippines",
    "Singapore", "South Korea", "Taiwan", "Thailand"
}

zero = Decimal("0")
totals = defaultdict(lambda: zero)
country_totals = defaultdict(lambda: zero)

with panel_path.open(newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        if row["terminal"] not in five:
            continue

        year = int(row["year"])
        month = int(row["month"])

        if year not in (2024, 2025, 2026) or month > 8:
            continue

        period = "early" if month <= 2 else "later"
        volume = Decimal(row["volume_mmcf"])
        country = row["country"]

        totals[(year, period)] += volume
        country_totals[(year, period, country)] += volume


def country_change(year, country):
    early = (
        country_totals[(year, "early", country)]
        / totals[(year, "early")]
    )
    later = (
        country_totals[(year, "later", country)]
        / totals[(year, "later")]
    )
    return (later - early) * 100


with result_path.open(newline="", encoding="utf-8") as f:
    published = list(csv.DictReader(f))

assert len(published) == 12
assert {r["country"] for r in published} == asia

for row in published:
    country = row["country"]

    expected = (
        country_change(2026, country)
        - country_change(2024, country)
    )

    reported = Decimal(row["excess_vs_2024_pp"])

    assert abs(expected - reported) < Decimal("0.000001"), (
        f"Country mismatch: {country}"
    )

total_2024 = sum(
    (country_change(2024, c) for c in asia), zero
)

total_2026 = sum(
    (country_change(2026, c) for c in asia), zero
)

excess = total_2026 - total_2024

assert abs(excess - Decimal("7.170440")) < Decimal("0.001")

japan_korea = sum(
    (
        country_change(2026, c) - country_change(2024, c)
        for c in ("Japan", "South Korea")
    ),
    zero
)

remainder = excess - japan_korea

print("COUNTRY ATTRIBUTION VALIDATION")
print("-" * 45)
print(f"2024 change: {total_2024:+.4f} pp")
print(f"2026 change: {total_2026:+.4f} pp")
print(f"Excess: {excess:+.4f} pp")
print(f"Japan + South Korea: {japan_korea:+.4f} pp")
print(f"Other countries, net: {remainder:+.4f} pp")
print("-" * 45)
print("COUNTRY ATTRIBUTION AUDIT: PASSED")
