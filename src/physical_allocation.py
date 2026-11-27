"""Descriptive physical LNG allocation and volume decomposition."""

import csv
from pathlib import Path
from collections import defaultdict
from decimal import Decimal, getcontext
from calendar import monthrange

from research_config import (
    FIVE_TERMINALS,
    BROAD_ASIA,
    EARLY_MONTHS,
    LATER_MONTHS,
)

getcontext().prec = 40

ROOT = Path(__file__).resolve().parents[1]
PANEL = (
    ROOT / "data" / "processed"
    / "doe_terminal_country_month_2024_aug2026.csv"
)

ZERO = Decimal("0")
TOL = Decimal("0.00000001")

YEARS = (2024, 2025, 2026)

PERIODS = {
    "Jan-Feb": EARLY_MONTHS,
    "Mar-Aug": LATER_MONTHS,
}

EU_UK = frozenset({
    "Netherlands", "France", "Italy",
    "United Kingdom", "Spain", "Germany",
    "Poland", "Belgium", "Greece", "Portugal",
    "Lithuania", "Croatia", "Finland", "Malta",
})

REGIONS = (
    "Asia", "EU+UK", "Turkiye", "Egypt", "Other"
)

assert not EU_UK & BROAD_ASIA


def classify(country):
    if country in BROAD_ASIA:
        return "Asia"
    if country in EU_UK:
        return "EU+UK"
    if country in {"Turkiye", "Egypt"}:
        return country
    return "Other"


def days(year, period):
    return Decimal(sum(
        monthrange(year, m)[1]
        for m in PERIODS[period]
    ))


# 1. Validate and aggregate the frozen panel.

coverage = defaultdict(set)
volumes = defaultdict(lambda: ZERO)
keys = set()
grand_total = ZERO

with PANEL.open(newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):

        y = int(row["year"])
        m = int(row["month"])
        t = row["terminal"]
        c = row["country"]
        v = Decimal(row["volume_mmcf"])

        key = (y, m, t, c)

        assert key not in keys
        assert y in YEARS
        assert 1 <= m <= 12
        assert (y, m) <= (2026, 8)
        assert v.is_finite() and v > ZERO

        keys.add(key)
        coverage[t].add((y, m))
        grand_total += v

        for period, months in PERIODS.items():
            if m in months:
                volumes[(t, y, period, classify(c))] += v

assert len(keys) == 2439
assert len(coverage) == 9
assert grand_total == Decimal("14009552.21")


# 2. Define overlapping cohorts and disjoint groups.

expected_months = {
    (y, m)
    for y in YEARS
    for m in range(1, 13)
    if (y, m) <= (2026, 8)
}

continuous = frozenset(
    t for t, observed in coverage.items()
    if observed == expected_months
)

all_locations = frozenset(coverage)
additional_two = continuous - FIVE_TERMINALS
later_entry = all_locations - continuous

assert FIVE_TERMINALS <= continuous
assert len(continuous) == 7
assert len(additional_two) == 2
assert len(later_entry) == 2

COHORTS = {
    "Original five": FIVE_TERMINALS,
    "Continuous seven": continuous,
    "Frozen nine": all_locations,
}

GROUPS = {
    "Original five": FIVE_TERMINALS,
    "Additional continuous two": additional_two,
    "Later-entry two": later_entry,
}

assert sum(map(len, GROUPS.values())) == 9
assert frozenset().union(*GROUPS.values()) == all_locations


def rates(terminals, year, period):
    """Regional daily-average export volumes in MMcf/day."""
    return {
        r: sum(
            (
                volumes[(t, year, period, r)]
                for t in terminals
            ),
            ZERO
        ) / days(year, period)
        for r in REGIONS
    }


def near(a, b):
    assert abs(a - b) < TOL, (a, b)


# 3. Regional rates and shares.

level_rows = []

for name, terminals in COHORTS.items():
    for year in YEARS:
        for period in PERIODS:

            regional = rates(terminals, year, period)
            total = sum(regional.values(), ZERO)

            assert total > ZERO

            near(
                sum(v / total for v in regional.values()),
                Decimal("1")
            )

            for region, rate in regional.items():

                level_rows.append({
                    "cohort": name,
                    "year": year,
                    "period": period,
                    "days": int(days(year, period)),
                    "region": region,
                    "total_mmcf_day": total,
                    "region_mmcf_day": rate,
                    "share_pct": 100 * rate / total,
                })


# 4. Exact midpoint decomposition.

comparison_rows = []


def compare(name, terminals, label, y0, p0, y1, p1):

    r0 = rates(terminals, y0, p0)
    r1 = rates(terminals, y1, p1)

    q0 = sum(r0.values(), ZERO)
    q1 = sum(r1.values(), ZERO)

    dq = q1 - q0
    qbar = (q0 + q1) / 2

    supplies = []
    allocations = []

    for region in REGIONS:

        s0 = r0[region] / q0
        s1 = r1[region] / q1

        supply = ((s0 + s1) / 2) * dq
        allocation = qbar * (s1 - s0)
        actual = r1[region] - r0[region]

        near(actual, supply + allocation)

        supplies.append(supply)
        allocations.append(allocation)

        comparison_rows.append({
            "cohort": name,
            "comparison": label,
            "from_year": y0,
            "from_period": p0,
            "to_year": y1,
            "to_period": p1,
            "region": region,
            "total_change_mmcf_day": dq,
            "actual_change_mmcf_day": actual,
            "supply_effect_mmcf_day": supply,
            "allocation_effect_mmcf_day": allocation,
            "share_change_pp": 100 * (s1 - s0),
        })

    near(sum(supplies, ZERO), dq)
    near(sum(allocations, ZERO), ZERO)


for name, terminals in COHORTS.items():

    for year in YEARS:
        compare(
            name, terminals, "seasonal",
            year, "Jan-Feb", year, "Mar-Aug"
        )

    for baseline in (2024, 2025):
        for period in PERIODS:
            compare(
                name, terminals, "matched-period",
                baseline, period, 2026, period
            )


# 5. Terminal-group attribution.

group_rows = []

comparisons = [
    ("seasonal-2026", 2026, "Jan-Feb", 2026, "Mar-Aug"),
    ("later-vs-2024", 2024, "Mar-Aug", 2026, "Mar-Aug"),
    ("later-vs-2025", 2025, "Mar-Aug", 2026, "Mar-Aug"),
]

print("\n=== TERMINAL-GROUP ATTRIBUTION ===")

for label, y0, p0, y1, p1 in comparisons:

    print(f"\n{label}")

    full0 = rates(all_locations, y0, p0)
    full1 = rates(all_locations, y1, p1)

    accumulated = defaultdict(lambda: ZERO)

    for group, terminals in GROUPS.items():

        r0 = rates(terminals, y0, p0)
        r1 = rates(terminals, y1, p1)

        changes = {
            r: r1[r] - r0[r]
            for r in REGIONS
        }

        for r in REGIONS:

            accumulated[r] += changes[r]

            group_rows.append({
                "comparison": label,
                "group": group,
                "region": r,
                "from_mmcf_day": r0[r],
                "to_mmcf_day": r1[r],
                "change_mmcf_day": changes[r],
            })

        print(
            f"{group:<27}"
            f" Total: {sum(changes.values()):+10.2f}"
            f" Asia: {changes['Asia']:+10.2f}"
            f" EU+UK: {changes['EU+UK']:+10.2f}"
        )

    for r in REGIONS:
        near(accumulated[r], full1[r] - full0[r])


# 6. Protect accepted historical results.

expected = {
    (2024, "Jan-Feb"): "26.98",
    (2024, "Mar-Aug"): "45.80",
    (2025, "Jan-Feb"): "10.92",
    (2025, "Mar-Aug"): "26.52",
    (2026, "Jan-Feb"): "14.63",
    (2026, "Mar-Aug"): "40.62",
}

for row in level_rows:

    if (
        row["cohort"] == "Original five"
        and row["region"] == "Asia"
    ):
        key = (row["year"], row["period"])

        assert row["share_pct"].quantize(
            Decimal("0.01")
        ) == Decimal(expected[key])

print("\nOriginal six shares: PASS")

benchmarks = {
    "Original five": ("2258.81", "2382.75"),
    "Continuous seven": ("3358.76", "3446.28"),
    "Frozen nine": ("4066.14", "4133.02"),
}

for row in comparison_rows:

    if (
        row["comparison"] == "seasonal"
        and row["to_year"] == 2026
        and row["region"] == "Asia"
    ):

        actual, allocation = benchmarks[row["cohort"]]

        assert abs(
            row["actual_change_mmcf_day"]
            - Decimal(actual)
        ) < Decimal("0.01")

        assert abs(
            row["allocation_effect_mmcf_day"]
            - Decimal(allocation)
        ) < Decimal("0.01")

print("Exploratory decomposition benchmarks: PASS")


# 7. Print matched-period results.

print("\n=== MATCHED-PERIOD COMPARISONS ===")
print("Units: MMcf/day")

for row in comparison_rows:

    if (
        row["comparison"] == "matched-period"
        and row["to_period"] == "Mar-Aug"
        and row["region"] in {"Asia", "EU+UK"}
    ):

        print(
            f"{row['cohort']:<18}"
            f" 2026 vs {row['from_year']}"
            f" {row['region']:<6}"
            f" Actual: {row['actual_change_mmcf_day']:+10.2f}"
            f" Supply: {row['supply_effect_mmcf_day']:+10.2f}"
            f" Allocation: {row['allocation_effect_mmcf_day']:+10.2f}"
        )


# 8. Save publication-ready analytical tables.

OUTPUT = ROOT / "outputs" / "tables"
OUTPUT.mkdir(parents=True, exist_ok=True)

tables = {
    "physical_export_rates.csv": level_rows,
    "physical_allocation_decomposition.csv": comparison_rows,
    "physical_terminal_group_attribution.csv": group_rows,
}

for filename, rows in tables.items():

    path = OUTPUT / filename

    with path.open("w", newline="", encoding="utf-8") as f:

        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )

        writer.writeheader()

        for row in rows:
            writer.writerow({
                k: format(v, "f")
                if isinstance(v, Decimal)
                else v
                for k, v in row.items()
            })

    print(f"Saved: {path.relative_to(ROOT)}")
    print(f"Records: {len(rows)}")

print("\nPHYSICAL ALLOCATION ANALYSIS: PASSED")
