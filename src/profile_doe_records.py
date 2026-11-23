
from pathlib import Path
from collections import Counter
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"

files = list(RAW_DIR.glob("*.xlsx"))

if len(files) != 1:
    raise RuntimeError("Expected exactly one DOE workbook.")

wb = load_workbook(
    files[0],
    read_only=True,
    data_only=True
)

ws = wb["By Vessel and ISO Container"]

rows = ws.iter_rows(values_only=True)
headers = next(rows)

# Map each column name to its position.
columns = {
    str(name).strip(): index
    for index, name in enumerate(headers)
    if name is not None
}

print("\nCOLUMN DEFINITIONS")
print("-" * 55)

for name, index in columns.items():
    print(f"{index + 1:2}. {name}")

activity = Counter()
gas_type = Counter()
transport = Counter()

missing_dates = 0
missing_volumes = 0
total_rows = 0

for row in rows:
    if all(value is None for value in row):
        continue

    total_rows += 1

    activity[row[columns["Activity"]]] += 1
    gas_type[row[columns["Gas Type"]]] += 1
    transport[row[columns["Mode of Transport"]]] += 1

    if row[columns["Arrival/Departure Date"]] is None:
        missing_dates += 1

    if row[columns["Volume (MMCF)"]] is None:
        missing_volumes += 1

print("\nSOURCE RECORD PROFILE")
print("-" * 55)
print("Reporting rows:", total_rows)
print("Missing dates:", missing_dates)
print("Missing volumes:", missing_volumes)

for title, counter in [
    ("Activity", activity),
    ("Gas Type", gas_type),
    ("Mode of Transport", transport)
]:
    print(f"\n{title.upper()}")

    for category, count in counter.most_common():
        print(f"  {category}: {count:,}")

wb.close()

