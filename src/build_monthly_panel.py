
"""
Atlantic LNG Research — Frozen DOE Monthly Panel

Purpose:
    Reconstruct US LNG vessel export observations from the
    November 2026 DOE release.

    Aggregate reporting observations by:
        - Year
        - Month
        - US exit location
        - Reported destination country

    Reproduce the accepted five-terminal Asian allocation shares.

Research window:
    January 2024 to August 2026

Important:
    Reporting observations are not necessarily unique cargoes.
    This script is for the frozen historical study, not
    automatic processing of future DOE releases.
"""

import csv
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from openpyxl import load_workbook

from research_config import (
    FIVE_TERMINALS,
    BROAD_ASIA,
    SOURCE_SHA256,
    FROZEN_START,
    FROZEN_END,
    EXPORT_STATES,
    EARLY_MONTHS,
    LATER_MONTHS,
)


# ------------------------------------------------------------
# 1. PROJECT PATHS AND SOURCE VALIDATION
# ------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

sources = sorted(RAW.glob("*.xlsx"))

if len(sources) != 1:
    raise RuntimeError(
        f"Expected exactly one DOE workbook, found {len(sources)}"
    )

source = sources[0]

actual_hash = sha256(source.read_bytes()).hexdigest()

if actual_hash != SOURCE_SHA256:
    raise RuntimeError(
        "DOE source fingerprint changed.\n"
        f"Expected: {SOURCE_SHA256}\n"
        f"Actual:   {actual_hash}\n"
        "Investigate the source before proceeding."
    )


# ------------------------------------------------------------
# 2. INDEPENDENT HISTORICAL BENCHMARKS
# ------------------------------------------------------------

# These accepted results are deliberately kept separate
# from research_config.py.

EXPECTED_SHARES = {
    (2024, "Jan-Feb"): Decimal("26.98"),
    (2024, "Mar-Aug"): Decimal("45.80"),
    (2025, "Jan-Feb"): Decimal("10.92"),
    (2025, "Mar-Aug"): Decimal("26.52"),
    (2026, "Jan-Feb"): Decimal("14.63"),
    (2026, "Mar-Aug"): Decimal("40.62"),
}

EXPECTED_ROWS = 4360
EXPECTED_VOLUME = Decimal("14009552.21")
EXPECTED_PANEL_RECORDS = 2439


# ------------------------------------------------------------
# 3. INITIALISE AGGREGATION STRUCTURES
# ------------------------------------------------------------

# Key:
# (year, month, exact DOE terminal, exact destination country)
#
# Value:
# [total MMcf, number of underlying reporting observations]

panel = defaultdict(lambda: [Decimal("0"), 0])

# Key: (year, comparison window)
# Value: [total five-terminal volume, Asian volume]

shares = defaultdict(
    lambda: [Decimal("0"), Decimal("0")]
)

rows_selected = 0
volume_selected = Decimal("0")


# ------------------------------------------------------------
# 4. READ ORIGINAL DOE WORKBOOK
# ------------------------------------------------------------

wb = load_workbook(
    source,
    read_only=True,
    data_only=True
)

try:
    ws = wb["By Vessel and ISO Container"]

    iterator = ws.iter_rows(values_only=True)

    headers = next(iterator)

    columns = {
        str(name).strip(): index
        for index, name in enumerate(headers)
        if name is not None
    }

    required_columns = {
        "Arrival/Departure Date",
        "Activity",
        "Gas Type",
        "Mode of Transport",
        "Point of Entry or Exit",
        "Country",
        "Volume (MMCF)",
    }

    missing_columns = required_columns - set(columns)

    if missing_columns:
        raise ValueError(
            f"Missing DOE columns: {sorted(missing_columns)}"
        )

    # --------------------------------------------------------
    # 5. APPLY FROZEN RESEARCH SELECTION RULES
    # --------------------------------------------------------

    for excel_row, values in enumerate(iterator, start=2):

        def get(column):
            return values[columns[column]]

        # Include direct LNG exports transported by vessel.
        if (
            get("Activity"),
            get("Gas Type"),
            get("Mode of Transport")
        ) != ("Exports", "LNG", "Vessel"):
            continue

        # Validate reported departure date.
        departure = get("Arrival/Departure Date")

        if isinstance(departure, datetime):
            departure = departure.date()

        if not isinstance(departure, date):
            raise ValueError(
                f"Invalid departure date in row {excel_row}"
            )

        # Preserve the frozen historical window.
        if not FROZEN_START <= departure <= FROZEN_END:
            continue

        # Validate exit location.
        terminal = get("Point of Entry or Exit")

        if not isinstance(terminal, str) or not terminal.strip():
            raise ValueError(
                f"Missing exit location in row {excel_row}"
            )

        region = terminal.rsplit(",", 1)[-1].strip()

        # Original study's geographic inclusion rule.
        if region not in EXPORT_STATES:
            continue

        # Validate reported destination country.
        country = get("Country")

        if not isinstance(country, str) or not country.strip():
            raise ValueError(
                f"Missing destination country in row {excel_row}"
            )

        # Validate reported volume.
        raw_volume = get("Volume (MMCF)")

        if isinstance(raw_volume, bool) or not isinstance(
            raw_volume, (int, float, Decimal)
        ):
            raise ValueError(
                f"Invalid volume in row {excel_row}"
            )

        volume = Decimal(str(raw_volume))

        if not volume.is_finite() or volume <= 0:
            raise ValueError(
                f"Nonpositive/nonfinite volume in row {excel_row}"
            )

        # ----------------------------------------------------
        # 6. BUILD TERMINAL-COUNTRY-MONTH PANEL
        # ----------------------------------------------------

        key = (
            departure.year,
            departure.month,
            terminal,
            country,
        )

        panel[key][0] += volume
        panel[key][1] += 1

        rows_selected += 1
        volume_selected += volume

        # ----------------------------------------------------
        # 7. CALCULATE FIVE-TERMINAL ASIAN ALLOCATION
        # ----------------------------------------------------

        if terminal not in FIVE_TERMINALS:
            continue

        if departure.month in EARLY_MONTHS:
            window = "Jan-Feb"

        elif departure.month in LATER_MONTHS:
            window = "Mar-Aug"

        else:
            # September-December observations remain in the
            # panel but are excluded from matched comparisons.
            continue

        tally = shares[(departure.year, window)]

        # Denominator: all five-terminal exports.
        tally[0] += volume

        # Numerator: exports to broad Asian destinations.
        if country in BROAD_ASIA:
            tally[1] += volume

finally:
    wb.close()


# ------------------------------------------------------------
# 8. VALIDATE SOURCE-LEVEL RECONCILIATION
# ------------------------------------------------------------

if rows_selected != EXPECTED_ROWS:
    raise AssertionError(
        f"Expected {EXPECTED_ROWS} source rows, "
        f"found {rows_selected}"
    )

if volume_selected != EXPECTED_VOLUME:
    raise AssertionError(
        f"Expected {EXPECTED_VOLUME} MMcf, "
        f"found {volume_selected}"
    )

grouped_rows = sum(
    record[1] for record in panel.values()
)

grouped_volume = sum(
    (record[0] for record in panel.values()),
    Decimal("0")
)

if grouped_rows != rows_selected:
    raise AssertionError(
        "Grouped reporting counts failed to reconcile"
    )

if grouped_volume != volume_selected:
    raise AssertionError(
        "Grouped export volumes failed to reconcile"
    )

if len(panel) != EXPECTED_PANEL_RECORDS:
    raise AssertionError(
        f"Expected {EXPECTED_PANEL_RECORDS} panel records, "
        f"found {len(panel)}"
    )


# ------------------------------------------------------------
# 9. VALIDATE DESTINATION SHARES
# ------------------------------------------------------------

print("\nFIVE-TERMINAL ASIAN DESTINATION SHARES")
print("-" * 60)

for key, target in EXPECTED_SHARES.items():

    total, asian = shares[key]

    if total <= 0:
        raise AssertionError(
            f"Missing export volume for {key}"
        )

    actual = (
        asian / total * Decimal("100")
    ).quantize(Decimal("0.01"))

    print(
        f"{key[0]} {key[1]:<7}: "
        f"{actual}%  (target: {target}%)"
    )

    if actual != target:
        raise AssertionError(
            f"Asian destination share mismatch for {key}"
        )


# ------------------------------------------------------------
# 10. EXPORT VALIDATED MONTHLY PANEL
# ------------------------------------------------------------

output_dir = ROOT / "data" / "processed"
output_dir.mkdir(parents=True, exist_ok=True)

output_file = (
    output_dir
    / "doe_terminal_country_month_2024_aug2026.csv"
)

with output_file.open(
    "w",
    newline="",
    encoding="utf-8"
) as f:

    writer = csv.writer(f)

    writer.writerow([
        "year",
        "month",
        "terminal",
        "country",
        "volume_mmcf",
        "reporting_rows",
    ])

    for (
        year,
        month,
        terminal,
        country
    ), (volume, count) in sorted(panel.items()):

        writer.writerow([
            year,
            f"{month:02d}",
            terminal,
            country,
            f"{volume:.2f}",
            count,
        ])


# ------------------------------------------------------------
# 11. FINAL RELEASE SUMMARY
# ------------------------------------------------------------

print("-" * 60)

print("Source:", source.name)
print("Source SHA-256:", actual_hash)
print("Source reporting rows:", rows_selected)
print("Source total MMcf:", volume_selected)
print("Aggregated panel records:", len(panel))
print("Saved:", output_file.relative_to(ROOT))

print("\nMONTHLY PANEL: REPRODUCED")
