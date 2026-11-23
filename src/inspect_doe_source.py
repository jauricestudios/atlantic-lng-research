
from pathlib import Path
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

files = list(RAW_DIR.glob("*.xlsx"))

if len(files) != 1:
    raise RuntimeError("Expected exactly one source workbook.")

source = files[0]

wb = load_workbook(
    filename=source,
    read_only=True,
    data_only=True
)

for ws in wb.worksheets:
    print(f"\n{'=' * 60}")
    print(f"WORKSHEET: {ws.title}")
    print(f"Rows: {ws.max_row}")
    print(f"Columns: {ws.max_column}")
    print("=" * 60)

    # Inspect the first 15 rows without changing the data.
    for row_number, row in enumerate(
        ws.iter_rows(min_row=1, max_row=15, values_only=True),
        start=1
    ):
        cells = [
            f"{i}: {str(value)[:90]}"
            for i, value in enumerate(row, start=1)
            if value is not None
        ]

        if cells:
            print(f"Row {row_number}: {' | '.join(cells[:12])}")

wb.close()


from pathlib import Path
from datetime import datetime, date
from decimal import Decimal
from collections import Counter, defaultdict

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
files = list((ROOT / "data" / "raw").glob("*.xlsx"))

if len(files) != 1:
    raise RuntimeError("Expected exactly one DOE workbook")

wb = load_workbook(
    files[0],
    read_only=True,
    data_only=True
)

ws = wb["By Vessel and ISO Container"]
rows = ws.iter_rows(values_only=True)
headers = next(rows)

cols = {
    name: i for i, name in enumerate(headers)
    if name is not None
}

terminal_rows = Counter()
terminal_volume = defaultdict(lambda: Decimal("0"))

for row_number, row in enumerate(rows, start=2):
    def get(name):
        return row[cols[name]]

    if get("Activity") != "Exports":
        continue
    if get("Gas Type") != "LNG":
        continue
    if get("Mode of Transport") != "Vessel":
        continue

    departure = get("Arrival/Departure Date")

    if isinstance(departure, datetime):
        departure = departure.date()

    if not isinstance(departure, date):
        raise ValueError(f"Invalid date in row {row_number}")

    if not date(2024, 1, 1) <= departure <= date(2026, 8, 31):
        continue

    location = get("Point of Entry or Exit")

    if not isinstance(location, str):
        raise ValueError(f"Invalid location in row {row_number}")

    state = location.rsplit(",", 1)[-1].strip()

    if state not in {"LA", "TX", "MD", "GA"}:
        continue

    raw_volume = get("Volume (MMCF)")

    if isinstance(raw_volume, bool) or not isinstance(
        raw_volume, (int, float, Decimal)
    ):
        raise ValueError(f"Invalid volume in row {row_number}")

    volume = Decimal(str(raw_volume))

    if not volume.is_finite() or volume <= 0:
        raise ValueError(f"Invalid volume in row {row_number}")

    terminal_rows[location] += 1
    terminal_volume[location] += volume

wb.close()

print("\nDOE TERMINAL INVENTORY")
print("=" * 65)

for terminal in sorted(terminal_rows):
    print(
        f"{terminal:<28} "
        f"{terminal_rows[terminal]:>5} rows | "
        f"{terminal_volume[terminal]:>14,.2f} MMcf"
    )

total_rows = sum(terminal_rows.values())
total_volume = sum(terminal_volume.values(), Decimal("0"))

print("=" * 65)
print("Number of exit locations:", len(terminal_rows))
print("Total reporting rows:", total_rows)
print("Total volume (MMcf):", total_volume)

if total_rows != 4360:
    raise AssertionError("Terminal row count does not reconcile")

if total_volume != Decimal("14009552.21"):
    raise AssertionError("Terminal volume does not reconcile")

print("\nTERMINAL INVENTORY: RECONCILED")
