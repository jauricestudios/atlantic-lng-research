
import csv
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PANEL = (
    ROOT / "data" / "processed"
    / "doe_terminal_country_month_2024_aug2026.csv"
)

expected_years = {
    2024: (1399, Decimal("4358585.27")),
    2025: (1653, Decimal("5480891.91")),
    2026: (1308, Decimal("4170075.03")),
}

year_rows = Counter()
year_volumes = defaultdict(lambda: Decimal("0"))
unique_keys = set()
terminals = set()
panel_rows = 0

with PANEL.open(newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)

    for row in reader:
        panel_rows += 1

        year = int(row["year"])
        month = int(row["month"])
        terminal = row["terminal"]
        country = row["country"]
        volume = Decimal(row["volume_mmcf"])
        count = int(row["reporting_rows"])

        if year not in expected_years:
            raise ValueError(f"Unexpected year: {year}")

        if not 1 <= month <= (8 if year == 2026 else 12):
            raise ValueError("Month outside frozen study window")

        if not volume.is_finite() or volume <= 0 or count <= 0:
            raise ValueError("Invalid panel volume or count")

        key = (year, month, terminal, country)

        if key in unique_keys:
            raise ValueError(f"Duplicate panel key: {key}")

        unique_keys.add(key)
        terminals.add(terminal)

        year_rows[year] += count
        year_volumes[year] += volume

print("\nINDEPENDENT MONTHLY PANEL AUDIT")
print("-" * 50)

for year, (expected_count, expected_volume) in expected_years.items():
    actual_count = year_rows[year]
    actual_volume = year_volumes[year]

    print(f"{year}: {actual_count:,} rows, {actual_volume:,.2f} MMcf")

    if actual_count != expected_count:
        raise AssertionError(f"{year}: reporting count mismatch")

    if actual_volume != expected_volume:
        raise AssertionError(f"{year}: volume mismatch")

if panel_rows != 2439:
    raise AssertionError("Incorrect number of panel records")

if len(terminals) != 9:
    raise AssertionError("Unexpected number of exit locations")

if sum(year_rows.values()) != 4360:
    raise AssertionError("Overall reporting count mismatch")

if sum(year_volumes.values()) != Decimal("14009552.21"):
    raise AssertionError("Overall volume mismatch")

print("-" * 50)
print("Panel records:", panel_rows)
print("Unique panel keys:", len(unique_keys))
print("Exit locations:", len(terminals))
print("INDEPENDENT PANEL AUDIT: PASSED")
