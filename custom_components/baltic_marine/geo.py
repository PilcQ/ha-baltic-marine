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


def distance_to_path_km(lat: float, lon: float, points: list[tuple[float, float]]) -> float:
    """Shortest distance from a spot to a path of (lat, lon) points.

    Uses the same local flat-earth approximation as the closest point of approach.
    """
    k = math.cos(math.radians(lat))
    xy = [
        (
            math.radians(p_lon - lon) * EARTH_RADIUS_KM * k,
            math.radians(p_lat - lat) * EARTH_RADIUS_KM,
        )
        for p_lat, p_lon in points
    ]
    best = min(math.hypot(x, y) for x, y in xy)
    for (x1, y1), (x2, y2) in zip(xy, xy[1:], strict=False):
        dx, dy = x2 - x1, y2 - y1
        if length2 := dx * dx + dy * dy:
            t = max(0.0, min(1.0, -(x1 * dx + y1 * dy) / length2))
            best = min(best, math.hypot(x1 + t * dx, y1 + t * dy))
    return best


def in_polygon(lat: float, lon: float, polygon: tuple[tuple[float, float], ...]) -> bool:
    """Ray casting point-in-polygon test; polygon points are (lon, lat)."""
    inside = False
    j = len(polygon) - 1
    for i, (xi, yi) in enumerate(polygon):
        xj, yj = polygon[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def compass_point(deg: float) -> str:
    """Return an 8-point compass direction for a bearing."""
    points = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return points[round(deg / 45.0) % 8]


def tm35fin_to_wgs84(northing: float, easting: float) -> tuple[float, float]:
    """Convert ETRS-TM35FIN (EPSG:3067) to WGS84 lat/lon (degrees).

    TM35FIN is transverse Mercator on GRS80 with central meridian 27°E,
    scale 0.9996 and false easting 500 000 m. GRS80 and WGS84 differ by
    well under a metre here.
    """
    a = 6378137.0
    f = 1 / 298.257222101
    k0 = 0.9996
    lon0 = math.radians(27.0)
    e2 = f * (2 - f)
    n = f / (2 - f)
    big_a = a / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    xi = northing / (k0 * big_a)
    eta = (easting - 500000.0) / (k0 * big_a)
    b1 = n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96
    b2 = n**2 / 48 + n**3 / 15
    b3 = 17 * n**3 / 480
    xi_p = (
        xi
        - b1 * math.sin(2 * xi) * math.cosh(2 * eta)
        - b2 * math.sin(4 * xi) * math.cosh(4 * eta)
        - b3 * math.sin(6 * xi) * math.cosh(6 * eta)
    )
    eta_p = (
        eta
        - b1 * math.cos(2 * xi) * math.sinh(2 * eta)
        - b2 * math.cos(4 * xi) * math.sinh(4 * eta)
        - b3 * math.cos(6 * xi) * math.sinh(6 * eta)
    )
    chi = math.asin(math.sin(xi_p) / math.cosh(eta_p))
    lat = (
        chi
        + (e2 / 2 + 5 * e2**2 / 24 + e2**3 / 12) * math.sin(2 * chi)
        + (7 * e2**2 / 48 + 29 * e2**3 / 240) * math.sin(4 * chi)
        + (7 * e2**3 / 120) * math.sin(6 * chi)
    )
    lon = lon0 + math.atan2(math.sinh(eta_p), math.cos(xi_p))
    return math.degrees(lat), math.degrees(lon)
