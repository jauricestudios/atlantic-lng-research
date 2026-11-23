
import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PANEL = (
    ROOT / "data" / "processed"
    / "doe_terminal_country_month_2024_aug2026.csv"
)

OUTPUT = ROOT / "outputs" / "tables"
OUTPUT.mkdir(parents=True, exist_ok=True)

FIVE_TERMINALS = {
    "Sabine Pass, LA",
    "Cameron, LA",
    "Cove Point, MD",
    "Freeport, TX",
    "Elba Island, GA",
}

ASIA = {
    "Bangladesh",
    "China",
    "India",
    "Indonesia",
    "Japan",
    "Malaysia",
    "Pakistan",
    "Philippines",
    "Singapore",
    "South Korea",
    "Taiwan",
    "Thailand",
}

ZERO = Decimal("0")
HUNDRED = Decimal("100")

# Total exports and country exports by year and period.
total = defaultdict(lambda: ZERO)
country_volume = defaultdict(lambda: ZERO)

with PANEL.open(newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        terminal = row["terminal"]

        if terminal not in FIVE_TERMINALS:
            continue

        year = int(row["year"])
        month = int(row["month"])
        country = row["country"]
        volume = Decimal(row["volume_mmcf"])

        if year not in (2024, 2025, 2026):
            continue

        if 1 <= month <= 2:
            period = "pre"
        elif 3 <= month <= 8:
            period = "post"
        else:
            continue

        if not volume.is_finite() or volume <= ZERO:
            raise ValueError("Invalid volume")

        total[(year, period)] += volume
        country_volume[(year, period, country)] += volume


def contribution(year, country):
    """Country's change in share of all cohort exports."""

    pre_total = total[(year, "pre")]
    post_total = total[(year, "post")]

    if pre_total <= ZERO or post_total <= ZERO:
        raise ValueError("Missing period volume")

    pre_share = (
        HUNDRED
        * country_volume[(year, "pre", country)]
        / pre_total
    )

    post_share = (
        HUNDRED
        * country_volume[(year, "post", country)]
        / post_total
    )

    return post_share - pre_share


results = []

for country in sorted(ASIA):
    change_2024 = contribution(2024, country)
    change_2025 = contribution(2025, country)
    change_2026 = contribution(2026, country)

    results.append({
        "country": country,
        "change_2024_pp": change_2024,
        "change_2025_pp": change_2025,
        "change_2026_pp": change_2026,
        "excess_vs_2024_pp": change_2026 - change_2024,
        "excess_vs_2025_pp": change_2026 - change_2025,
    })

results.sort(
    key=lambda row: row["excess_vs_2024_pp"],
    reverse=True
)

destination = OUTPUT / "country_attribution.csv"

with destination.open(
    "w", newline="", encoding="utf-8"
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(results[0].keys())
    )
    writer.writeheader()

    for row in results:
        writer.writerow({
            k: str(v) for k, v in row.items()
        })

print("\nCOUNTRY ATTRIBUTION — 2026 VS 2024")
print("-" * 55)

for row in results:
    print(
        f"{row['country']:<16} "
        f"{row['excess_vs_2024_pp']:+.4f} pp"
    )

print("-" * 55)

total_excess = sum(
    (r["excess_vs_2024_pp"] for r in results),
    ZERO
)

print(f"Total excess change: {total_excess:+.4f} pp")

if abs(total_excess - Decimal("7.170440")) > Decimal("0.02"):
    raise AssertionError(
        "Country decomposition does not match research benchmark"
    )

print("Country decomposition: REPRODUCED")
print("Saved:", destination.relative_to(ROOT))
