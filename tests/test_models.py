"""Tests for models and geo helpers."""

from datetime import UTC, datetime

import pytest

from custom_components.baltic_marine.geo import (
    bearing_deg,
    closest_point_of_approach,
    compass_point,
    haversine_km,
)
from custom_components.baltic_marine.models import (
    ShipCategory,
    clean_cog,
    clean_heading,
    clean_sog,
    decode_eta,
    nav_status_name,
    ship_category,
)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (60, ShipCategory.PASSENGER),
        (69, ShipCategory.PASSENGER),
        (70, ShipCategory.CARGO),
        (84, ShipCategory.TANKER),
        (52, ShipCategory.TUG),
        (37, ShipCategory.PLEASURE),
        (36, ShipCategory.SAILING),
        (51, ShipCategory.SEARCH_AND_RESCUE),
        (0, ShipCategory.UNKNOWN),
        (None, ShipCategory.UNKNOWN),
        (99, ShipCategory.OTHER),
        (150, ShipCategory.UNKNOWN),
    ],
)
def test_ship_category(code, expected) -> None:
    """Ship type codes map to categories."""
    assert ship_category(code) is expected


def test_eta_decoding() -> None:
    """Packed AIS ETA decodes to the next occurrence."""
    # month 12, day 24, 10:30 -> (12<<16)|(24<<11)|(10<<6)|30
    packed = (12 << 16) | (24 << 11) | (10 << 6) | 30
    now = datetime(2026, 12, 16, tzinfo=UTC)
    assert decode_eta(packed, now) == datetime(2026, 12, 24, 10, 30, tzinfo=UTC)
    # January ETA seen in December rolls to next year
    packed_jan = (1 << 16) | (2 << 11) | (8 << 6)
    assert decode_eta(packed_jan, now) == datetime(2027, 1, 2, 8, 0, tzinfo=UTC)
    assert decode_eta(0) is None
    assert decode_eta((13 << 16) | (1 << 11)) is None


def test_not_available_values() -> None:
    """AIS 'not available' sentinels become None."""
    assert clean_sog(102.3) is None
    assert clean_sog(12.34) == 12.3
    assert clean_cog(360) is None
    assert clean_heading(511) is None
    assert nav_status_name(5) == "moored"
    assert nav_status_name(None) == "undefined"


def test_geo() -> None:
    """Distance, bearing and CPA are sane."""
    # Helsinki -> Tallinn ~ 80 km, roughly south
    d = haversine_km(60.1699, 24.9384, 59.4370, 24.7536)
    assert 80 < d < 83
    assert 185 < bearing_deg(60.1699, 24.9384, 59.4370, 24.7536) < 195
    assert compass_point(10) == "N"
    assert compass_point(100) == "E"
    # Vessel 5 km east heading west at 10 kn passes right over home in ~16 min
    lon_offset = 5 / (111.32 * 0.5)  # cos(60°) = 0.5
    cpa, tcpa = closest_point_of_approach(60.0, 25.0, 60.0, 25.0 + lon_offset, 10, 270)
    assert cpa < 0.1
    assert 15 < tcpa < 18
    # Same vessel heading east is moving away
    _, tcpa = closest_point_of_approach(60.0, 25.0, 60.0, 25.0 + lon_offset, 10, 90)
    assert tcpa < 0
    assert closest_point_of_approach(60, 25, 60, 25.1, None, 90) is None
