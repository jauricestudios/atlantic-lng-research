
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
from collections import Counter, defaultdict
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

sources = list(RAW_DIR.glob("*.xlsx"))

if len(sources) != 1:
    raise RuntimeError("Expected exactly one DOE workbook.")

wb = load_workbook(
    sources[0],
    read_only=True,
    data_only=True
)

ws = wb["By Vessel and ISO Container"]

rows = ws.iter_rows(values_only=True)
headers = next(rows)

columns = {
    str(name).strip(): i
    for i, name in enumerate(headers)
    if name is not None
}

required = [
    "Arrival/Departure Date",
    "Activity",
    "Gas Type",
    "Mode of Transport",
    "Volume (MMCF)",
]

for name in required:
    if name not in columns:
        raise ValueError(f"Missing column: {name}")

counts = Counter()
volumes = defaultdict(lambda: Decimal("0"))
total_volume = Decimal("0")
eligible_rows = 0
excluded_locations = Counter()
excluded_volume = Decimal("0")


start = date(2024, 1, 1)
end = date(2026, 8, 31)

for source_row_number, row in enumerate(rows, start=2):

    def get(column):
        return row[columns[column]]

    # Define the transaction population first.
    if get("Activity") != "Exports":
        continue

    if get("Gas Type") != "LNG":
        continue

    if get("Mode of Transport") != "Vessel":
        continue

    raw_date = get("Arrival/Departure Date")

    if isinstance(raw_date, datetime):
        departure = raw_date.date()
    elif isinstance(raw_date, date):
        departure = raw_date
    else:
        raise ValueError(
            f"Invalid date in Excel row {source_row_number}"
        )

    if not start <= departure <= end:
        continue

    raw_volume = get("Volume (MMCF)")

    if isinstance(raw_volume, bool) or not isinstance(
        raw_volume, (int, float, Decimal)
    ):
        raise ValueError(
            f"Invalid volume in Excel row {source_row_number}"
        )

    volume = Decimal(str(raw_volume))

    if not volume.is_finite() or volume <= 0:
        raise ValueError(
            f"Nonpositive or nonfinite volume in row "
            f"{source_row_number}"
        )


    # Apply the frozen research geography.
    # These are the states used in our original DOE study.
    location = get("Point of Entry or Exit")

    if not isinstance(location, str) or not location.strip():
        raise ValueError(
            f"Missing exit location in Excel row {source_row_number}"
        )

    exit_region = location.rsplit(",", 1)[-1].strip()

    if exit_region not in {"LA", "TX", "MD", "GA"}:
        excluded_locations[location] += 1
        excluded_volume += volume
        continue


    # Keep every qualifying reporting observation.
    # Do not deduplicate by vessel name.
    eligible_rows += 1
    counts[departure.year] += 1
    volumes[departure.year] += volume
    total_volume += volume

wb.close()

print("\nFROZEN DOE EXPORT POPULATION")
print("-" * 55)
print("Window:", start, "to", end)
print("Eligible reporting rows:", eligible_rows)
print("Total volume (MMcf):", total_volume)

for year in sorted(counts):
    print(
        f"{year}: {counts[year]:,} rows, "
        f"{volumes[year]:,.2f} MMcf"
    )

expected_rows = 4360
expected_volume = Decimal("14009552.21")

print("\nEXCLUDED EXIT LOCATIONS")
print("-" * 55)

for location, count in sorted(excluded_locations.items()):
    print(f"{location}: {count} rows")

print("Excluded volume (MMcf):", excluded_volume)

print("\nREPRODUCTION CHECKS")
print("-" * 55)

rows_match = eligible_rows == expected_rows
volume_match = total_volume == expected_volume

print("Row count matches:", rows_match)
print("Volume total matches:", volume_match)

if not rows_match or not volume_match:
    raise AssertionError(
        "Frozen population differs from previous research. "
        "Investigate before proceeding."
    )

print("\nFROZEN POPULATION: REPRODUCED")

