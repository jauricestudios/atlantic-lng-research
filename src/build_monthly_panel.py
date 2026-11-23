from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import csv

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SOURCES = list(RAW.glob("*.xlsx"))
if len(SOURCES) != 1:
    raise RuntimeError(f"Expected exactly one DOE workbook, found {len(SOURCES)}")
SOURCE = SOURCES[0]
EXPECTED_HASH = "40384b9a8821e10f6c3e98e6c192d5baf1d21ea472885249602173ffe0b27626"
if sha256(SOURCE.read_bytes()).hexdigest() != EXPECTED_HASH:
    raise RuntimeError("Source fingerprint changed; investigate before proceeding")

FIVE = {
    "Sabine Pass, LA", "Cameron, LA", "Cove Point, MD",
    "Freeport, TX", "Elba Island, GA",
}
ASIA = {
    "Bangladesh", "China", "India", "Indonesia", "Japan", "Malaysia",
    "Pakistan", "Philippines", "Singapore", "South Korea", "Taiwan", "Thailand",
}
EXPECTED_SHARES = {
    (2024, "Jan-Feb"): Decimal("26.98"),
    (2024, "Mar-Aug"): Decimal("45.80"),
    (2025, "Jan-Feb"): Decimal("10.92"),
    (2025, "Mar-Aug"): Decimal("26.52"),
    (2026, "Jan-Feb"): Decimal("14.63"),
    (2026, "Mar-Aug"): Decimal("40.62"),
}

# Key: calendar year, month, exact DOE terminal label, exact reported country.
panel = defaultdict(lambda: [Decimal("0"), 0])
shares = defaultdict(lambda: [Decimal("0"), Decimal("0")])
rows_selected = 0
volume_selected = Decimal("0")

wb = load_workbook(SOURCE, read_only=True, data_only=True)
try:
    sheet = wb["By Vessel and ISO Container"]
    iterator = sheet.iter_rows(values_only=True)
    cols = {str(h).strip(): i for i, h in enumerate(next(iterator)) if h is not None}
    required = [
        "Arrival/Departure Date", "Activity", "Gas Type", "Mode of Transport",
        "Point of Entry or Exit", "Country", "Volume (MMCF)",
    ]
    if set(required) - set(cols):
        raise ValueError(f"Missing required columns: {set(required) - set(cols)}")

    for excel_row, values in enumerate(iterator, start=2):
        get = lambda name: values[cols[name]]
        if (get("Activity"), get("Gas Type"), get("Mode of Transport")) != ("Exports", "LNG", "Vessel"):
            continue
        departure = get("Arrival/Departure Date")
        if isinstance(departure, datetime):
            departure = departure.date()
        if not isinstance(departure, date):
            raise ValueError(f"Invalid departure date, row {excel_row}")
        if not date(2024, 1, 1) <= departure <= date(2026, 8, 31):
            continue

        terminal = get("Point of Entry or Exit")
        if not isinstance(terminal, str) or not terminal.strip():
            raise ValueError(f"Missing exit location, row {excel_row}")
        if terminal.rsplit(",", 1)[-1].strip() not in {"LA", "TX", "MD", "GA"}:
            continue
        country = get("Country")
        if not isinstance(country, str) or not country.strip():
            raise ValueError(f"Missing destination country, row {excel_row}")
        raw = get("Volume (MMCF)")
        if isinstance(raw, bool) or not isinstance(raw, (int, float, Decimal)):
            raise ValueError(f"Invalid volume, row {excel_row}")
        volume = Decimal(str(raw))
        if not volume.is_finite() or volume <= 0:
            raise ValueError(f"Nonpositive/nonfinite volume, row {excel_row}")

        row = panel[departure.year, departure.month, terminal, country]
        row[0] += volume
        row[1] += 1
        rows_selected += 1
        volume_selected += volume

        # Match Jan-Aug windows across ALL three years, not full-year 2024/2025.
        if terminal in FIVE and departure.month <= 8:
            window = "Jan-Feb" if departure.month <= 2 else "Mar-Aug"
            tally = shares[departure.year, window]
            tally[0] += volume
            if country in ASIA:
                tally[1] += volume
finally:
    wb.close()

if rows_selected != 4360 or volume_selected != Decimal("14009552.21"):
    raise AssertionError("Frozen DOE population failed to reconcile")
if sum(x[1] for x in panel.values()) != rows_selected:
    raise AssertionError("Grouped observation counts failed to reconcile")
if sum((x[0] for x in panel.values()), Decimal("0")) != volume_selected:
    raise AssertionError("Grouped volumes failed to reconcile")

print("FIVE-TERMINAL ASIAN DESTINATION SHARES")
print("-" * 60)
for key, target in EXPECTED_SHARES.items():
    total, asian = shares[key]
    result = (asian / total * 100).quantize(Decimal("0.01"))
    print(f"{key[0]} {key[1]:<7}: {result}%  (target: {target}%)")
    if result != target:
        raise AssertionError(f"Unexpected Asian share for {key}")

output_dir = ROOT / "data" / "processed"
output_dir.mkdir(parents=True, exist_ok=True)
output_file = output_dir / "doe_terminal_country_month_2024_aug2026.csv"
with output_file.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["year", "month", "terminal", "country", "volume_mmcf", "reporting_rows"])
    for (year, month, terminal, country), (volume, count) in sorted(panel.items()):
        writer.writerow([year, f"{month:02d}", terminal, country, f"{volume:.2f}", count])

print("-" * 60)
print("Source reporting rows:", rows_selected)
print("Source total MMcf:", volume_selected)
print("Aggregated panel records:", len(panel))
print("Saved:", output_file.relative_to(ROOT))
print("MONTHLY PANEL: REPRODUCED")
