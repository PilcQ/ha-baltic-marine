"""Small geodesy helpers (no external dependencies)."""

from __future__ import annotations

import math

EARTH_RADIUS_KM = 6371.0088
KNOT_KMH = 1.852


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing from point 1 to point 2, degrees 0-360."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def closest_point_of_approach(
    home_lat: float,
    home_lon: float,
    lat: float,
    lon: float,
    sog_kn: float | None,
    cog_deg: float | None,
) -> tuple[float, float] | None:
    """Return (cpa_km, tcpa_minutes) of a vessel relative to a fixed point.

    Uses a local flat-earth approximation, accurate enough for the
    tens-of-kilometres ranges this integration works with. Returns None when
    the vessel has no usable speed/course. A negative TCPA means the closest
    point has already passed (the vessel is moving away).
    """
    if sog_kn is None or cog_deg is None or sog_kn < 0.1:
        return None
    k = math.cos(math.radians(home_lat))
    # Vessel position relative to home, km (x = east, y = north)
    px = math.radians(lon - home_lon) * EARTH_RADIUS_KM * k
    py = math.radians(lat - home_lat) * EARTH_RADIUS_KM
    speed_kmh = sog_kn * KNOT_KMH
    vx = speed_kmh * math.sin(math.radians(cog_deg))
    vy = speed_kmh * math.cos(math.radians(cog_deg))
    v2 = vx * vx + vy * vy
    t_h = -(px * vx + py * vy) / v2
    cx, cy = px + vx * t_h, py + vy * t_h
    return math.hypot(cx, cy), t_h * 60.0


def compass_point(deg: float) -> str:
    """Return an 8-point compass direction for a bearing."""
    points = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return points[round(deg / 45.0) % 8]
