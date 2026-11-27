"""Independent audit of physical LNG allocation outputs."""

import csv
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]

PANEL = (
    ROOT / "data" / "processed"
    / "doe_terminal_country_month_2024_aug2026.csv"
)

OUTPUT = ROOT / "outputs" / "tables"

TOL = F("0.00000001")

# Independent reference definitions.
FIVE = {
    "Sabine Pass, LA",
    "Cameron, LA",
    "Cove Point, MD",
    "Freeport, TX",
    "Elba Island, GA",
}

ADDITIONAL = {
    "Corpus Christi, TX",
    "Cameron (Calcasieu Pass), LA",
}

LATER = {
    "Plaquemines, LA",
    "Golden Pass, TX",
}

ASIA = {
    "Bangladesh", "China", "India",
    "Indonesia", "Japan", "Malaysia",
    "Pakistan", "Philippines", "Singapore",
    "South Korea", "Taiwan", "Thailand",
}

EU_UK = {
    "Austria", "Belgium", "Bulgaria",
    "Croatia", "Cyprus", "Czechia",
    "Denmark", "Estonia", "Finland",
    "France", "Germany", "Greece",
    "Hungary", "Ireland", "Italy",
    "Latvia", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Poland",
    "Portugal", "Romania", "Slovakia",
    "Slovenia", "Spain", "Sweden",
    "United Kingdom",
}

REGIONS = [
    "Asia", "EU+UK", "Turkiye",
    "Egypt", "Other"
]

COHORTS = {
    "Original five": FIVE,
    "Continuous seven": FIVE | ADDITIONAL,
    "Frozen nine": FIVE | ADDITIONAL | LATER,
}

GROUPS = {
    "Original five": FIVE,
    "Additional continuous two": ADDITIONAL,
    "Later-entry two": LATER,
}

DAYS = {
    (2024, "Jan-Feb"): 60,
    (2025, "Jan-Feb"): 59,
    (2026, "Jan-Feb"): 59,
    (2024, "Mar-Aug"): 184,
    (2025, "Mar-Aug"): 184,
    (2026, "Mar-Aug"): 184,
}

YEARS = [2024, 2025, 2026]
PERIODS = ["Jan-Feb", "Mar-Aug"]


def region(country):
    if country in ASIA:
        return "Asia"
    if country in EU_UK:
        return "EU+UK"
    if country in ("Egypt", "Turkiye"):
        return country
    return "Other"


def check(actual, expected, context):
    if abs(actual - expected) >= TOL:
        raise AssertionError(
            f"{context}: {actual} != {expected}"
        )


# 1. Reconstruct underlying quantities independently.

with PANEL.open(newline="", encoding="utf-8") as f:
    panel = list(csv.DictReader(f))

assert len(panel) == 2439

assert sum(
    F(r["volume_mmcf"]) for r in panel
) == F("14009552.21")

assert sum(
    int(r["reporting_rows"]) for r in panel
) == 4360

keys = {
    (
        r["year"], r["month"],
        r["terminal"], r["country"]
    )
    for r in panel
}

assert len(keys) == len(panel)

assert {
    r["terminal"] for r in panel
} == COHORTS["Frozen nine"]

assert len({
    r["country"] for r in panel
}) == 45

assert all(
    F(r["volume_mmcf"]) > 0 for r in panel
)

for i, a in enumerate(GROUPS.values()):
    for j, b in enumerate(GROUPS.values()):
        if i != j:
            assert not a & b

print("Underlying panel reconciliation: PASS")


def rates(terminals, year, period):

    months = (
        {1, 2}
        if period == "Jan-Feb"
        else {3, 4, 5, 6, 7, 8}
    )

    result = {r: F(0) for r in REGIONS}

    for row in panel:

        if row["terminal"] not in terminals:
            continue

        if int(row["year"]) != year:
            continue

        if int(row["month"]) not in months:
            continue

        result[region(row["country"])] += F(
            row["volume_mmcf"]
        )

    return {
        k: v / DAYS[(year, period)]
        for k, v in result.items()
    }


# 2. Generic output-table comparison.

def audit_table(filename, key_fields, expected):

    path = OUTPUT / filename

    with path.open(
        newline="", encoding="utf-8"
    ) as f:
        actual = list(csv.DictReader(f))

    seen = set()

    for row in actual:

        key = tuple(row[k] for k in key_fields)

        assert key not in seen, ("Duplicate", key)
        assert key in expected, ("Unexpected", key)

        seen.add(key)

        for field, value in expected[key].items():
            check(
                F(row[field]), value,
                (filename, key, field)
            )

    assert seen == set(expected), (
        "Missing records",
        set(expected) - seen
    )

    print(f"{filename}: {len(seen)} records PASS")


# 3. Audit all regional rates and shares.

expected = {}

for name, terminals in COHORTS.items():
    for year in YEARS:
        for period in PERIODS:

            r = rates(terminals, year, period)
            q = sum(r.values())

            for destination, value in r.items():

                key = (
                    name, str(year),
                    period, destination
                )

                expected[key] = {
                    "days": F(DAYS[(year, period)]),
                    "total_mmcf_day": q,
                    "region_mmcf_day": value,
                    "share_pct": 100 * value / q,
                }

assert len(expected) == 90

audit_table(
    "physical_export_rates.csv",
    ["cohort", "year", "period", "region"],
    expected
)


# 4. Audit the decomposition using two
#    alternative sequences of changes.

expected = {}

comparisons = [
    ("seasonal", y, "Jan-Feb", y, "Mar-Aug")
    for y in YEARS
]

comparisons += [
    ("matched-period", y, p, 2026, p)
    for y in (2024, 2025)
    for p in PERIODS
]

for name, terminals in COHORTS.items():

    for label, y0, p0, y1, p1 in comparisons:

        r0 = rates(terminals, y0, p0)
        r1 = rates(terminals, y1, p1)

        q0 = sum(r0.values())
        q1 = sum(r1.values())

        supply_total = F(0)
        allocation_total = F(0)

        for destination in REGIONS:

            a0 = r0[destination]
            a1 = r1[destination]

            s0 = a0 / q0
            s1 = a1 / q1

            # Change quantity first.
            supply_a = q1 * s0 - a0
            allocation_a = a1 - q1 * s0

            # Change destination share first.
            allocation_b = q0 * s1 - a0
            supply_b = a1 - q0 * s1

            supply = (supply_a + supply_b) / 2
            allocation = (
                allocation_a + allocation_b
            ) / 2

            assert supply + allocation == a1 - a0

            supply_total += supply
            allocation_total += allocation

            key = (
                name, label,
                str(y0), p0,
                str(y1), p1,
                destination
            )

            expected[key] = {
                "total_change_mmcf_day": q1 - q0,
                "actual_change_mmcf_day": a1 - a0,
                "supply_effect_mmcf_day": supply,
                "allocation_effect_mmcf_day": allocation,
                "share_change_pp": 100 * (s1 - s0),
            }

        assert supply_total == q1 - q0
        assert allocation_total == 0

assert len(expected) == 105

audit_table(
    "physical_allocation_decomposition.csv",
    [
        "cohort", "comparison",
        "from_year", "from_period",
        "to_year", "to_period", "region"
    ],
    expected
)


# 5. Audit disjoint terminal-group contributions.

expected = {}

group_comparisons = [
    ("seasonal-2026",
     2026, "Jan-Feb", 2026, "Mar-Aug"),
    ("later-vs-2024",
     2024, "Mar-Aug", 2026, "Mar-Aug"),
    ("later-vs-2025",
     2025, "Mar-Aug", 2026, "Mar-Aug"),
]

for label, y0, p0, y1, p1 in group_comparisons:

    accumulated = defaultdict(F)

    for name, terminals in GROUPS.items():

        r0 = rates(terminals, y0, p0)
        r1 = rates(terminals, y1, p1)

        for destination in REGIONS:

            change = (
                r1[destination] - r0[destination]
            )

            accumulated[destination] += change

            expected[(label, name, destination)] = {
                "from_mmcf_day": r0[destination],
                "to_mmcf_day": r1[destination],
                "change_mmcf_day": change,
            }

    full0 = rates(
        COHORTS["Frozen nine"], y0, p0
    )
    full1 = rates(
        COHORTS["Frozen nine"], y1, p1
    )

    for destination in REGIONS:
        assert accumulated[destination] == (
            full1[destination] - full0[destination]
        )

assert len(expected) == 45

audit_table(
    "physical_terminal_group_attribution.csv",
    ["comparison", "group", "region"],
    expected
)

print("\nTotal independently audited records: 240")
print("INDEPENDENT PHYSICAL ALLOCATION AUDIT: PASSED")
