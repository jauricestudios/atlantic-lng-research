
"""Frozen definitions for the Atlantic LNG historical study."""

from datetime import date

# Historical source and research window
SOURCE_RELEASE_DATE = date(2026, 11, 20)

FROZEN_START = date(2024, 1, 1)
FROZEN_END = date(2026, 8, 31)

VOLUME_UNIT = "MMcf"

# Geography used in the original frozen reconstruction
EXPORT_STATES = frozenset({
    "LA", "TX", "MD", "GA"
})

# Established five-terminal comparison cohort
FIVE_TERMINALS = frozenset({
    "Sabine Pass, LA",
    "Cameron, LA",
    "Cove Point, MD",
    "Freeport, TX",
    "Elba Island, GA",
})

# Broad Asian destination definition
BROAD_ASIA = frozenset({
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
})

# Descriptive comparison periods
EARLY_MONTHS = frozenset({1, 2})
LATER_MONTHS = frozenset({3, 4, 5, 6, 7, 8})

# Frozen source identity
SOURCE_SHA256 = (
    "40384b9a8821e10f6c3e98e6c192d5b"
    "af1d21ea472885249602173ffe0b27626"
)
