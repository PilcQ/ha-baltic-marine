"""Data models and AIS code tables for Baltic Marine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
import math

# Sentinel "not available" values defined by the AIS standard
SOG_NOT_AVAILABLE = 102.3
COG_NOT_AVAILABLE = 360.0
HEADING_NOT_AVAILABLE = 511


class ShipCategory(StrEnum):
    """Simplified ship categories derived from the AIS ship type code."""

    PASSENGER = "passenger"
    CARGO = "cargo"
    TANKER = "tanker"
    HIGH_SPEED = "high_speed"
    TUG = "tug"
    FISHING = "fishing"
    SAILING = "sailing"
    PLEASURE = "pleasure"
    PILOT = "pilot"
    SEARCH_AND_RESCUE = "search_and_rescue"
    AUTHORITY = "authority"
    SPECIAL = "special"
    OTHER = "other"
    UNKNOWN = "unknown"


def ship_category(ship_type: int | None) -> ShipCategory:
    """Map an AIS ship type code (0-99) to a category."""
    if ship_type is None or ship_type <= 0 or ship_type > 99:
        return ShipCategory.UNKNOWN
    if 60 <= ship_type <= 69:
        return ShipCategory.PASSENGER
    if 70 <= ship_type <= 79:
        return ShipCategory.CARGO
    if 80 <= ship_type <= 89:
        return ShipCategory.TANKER
    if 40 <= ship_type <= 49:
        return ShipCategory.HIGH_SPEED
    if ship_type in (31, 32, 52):
        return ShipCategory.TUG
    if ship_type == 30:
        return ShipCategory.FISHING
    if ship_type == 36:
        return ShipCategory.SAILING
    if ship_type == 37:
        return ShipCategory.PLEASURE
    if ship_type == 50:
        return ShipCategory.PILOT
    if ship_type == 51:
        return ShipCategory.SEARCH_AND_RESCUE
    if ship_type in (35, 55):
        return ShipCategory.AUTHORITY
    if ship_type in (33, 34, 53, 54, 58, 59):
        return ShipCategory.SPECIAL
    return ShipCategory.OTHER


NAV_STATUS: dict[int, str] = {
    0: "under_way_using_engine",
    1: "at_anchor",
    2: "not_under_command",
    3: "restricted_manoeuvrability",
    4: "constrained_by_draught",
    5: "moored",
    6: "aground",
    7: "engaged_in_fishing",
    8: "under_way_sailing",
    14: "ais_sart",
}


def nav_status_name(code: int | None) -> str:
    """Return a slug for an AIS navigational status code."""
    if code is None:
        return "undefined"
    return NAV_STATUS.get(code, "undefined")


class VesselAlert(StrEnum):
    """What an abnormal AIS signal says. It is a signal, not proof of an accident."""

    AGROUND = "aground"
    NOT_UNDER_COMMAND = "not_under_command"
    MAN_OVERBOARD = "man_overboard"
    DISTRESS_BEACON = "distress_beacon"


# A vessel making way is not aground: its crew has left an old status on
AGROUND_MAX_SPEED_KN = 1.0
# MMSI prefixes of emergency transmitters: AIS-SART, man overboard device, EPIRB
_BEACON_PREFIX = {
    970: VesselAlert.DISTRESS_BEACON,
    972: VesselAlert.MAN_OVERBOARD,
    974: VesselAlert.DISTRESS_BEACON,
}


def vessel_alert(mmsi: int, nav_status: int | None, sog: float | None) -> VesselAlert | None:
    """Return the abnormal state an AIS position reports, if any.

    Restricted manoeuvrability is left out on purpose: cable ferries, dredgers
    and buoy tenders use it in their daily work.
    """
    if nav_status == 14:  # active; emergency transmitters under test send 15
        return _BEACON_PREFIX.get(mmsi // 1_000_000, VesselAlert.DISTRESS_BEACON)
    if nav_status == 6 and (sog or 0) < AGROUND_MAX_SPEED_KN:
        return VesselAlert.AGROUND
    if nav_status == 2:
        return VesselAlert.NOT_UNDER_COMMAND
    return None


def decode_eta(eta: int | None, now: datetime | None = None) -> datetime | None:
    """Decode the packed AIS ETA (bits: month<<16 | day<<11 | hour<<6 | minute).

    Digitraffic delivers ETA as this packed integer. The year is not part of
    AIS, so we pick the next occurrence relative to ``now``.
    """
    if not eta:
        return None
    minute = eta & 0x3F
    hour = (eta >> 6) & 0x1F
    day = (eta >> 11) & 0x1F
    month = (eta >> 16) & 0x0F
    if not (1 <= month <= 12 and 1 <= day <= 31 and hour <= 23 and minute <= 59):
        return None
    now = now or datetime.now(UTC)
    for year in (now.year, now.year + 1):
        try:
            candidate = datetime(year, month, day, hour, minute, tzinfo=UTC)
        except ValueError:
            return None
        # Allow ETAs up to ~2 days in the past (vessel hasn't updated yet)
        if (candidate - now).total_seconds() > -2 * 86400:
            return candidate
    return None


@dataclass(slots=True)
class VesselMetadata:
    """Static/voyage data of a vessel."""

    mmsi: int
    name: str | None = None
    call_sign: str | None = None
    imo: int | None = None
    ship_type: int | None = None
    destination: str | None = None
    draught_m: float | None = None
    eta: datetime | None = None
    length_m: int | None = None
    width_m: int | None = None


@dataclass(slots=True)
class VesselLocation:
    """Latest position report of a vessel."""

    mmsi: int
    latitude: float
    longitude: float
    sog: float | None
    cog: float | None
    heading: int | None
    nav_status: int | None
    timestamp: datetime


@dataclass(slots=True)
class Vessel:
    """A vessel near the configured location (location + metadata + geometry)."""

    location: VesselLocation
    metadata: VesselMetadata | None
    distance_km: float
    bearing_deg: float
    approaching: bool | None = None
    cpa_km: float | None = None
    tcpa_min: float | None = None
    extra: dict = field(default_factory=dict)

    @property
    def mmsi(self) -> int:
        """Return MMSI."""
        return self.location.mmsi

    @property
    def name(self) -> str:
        """Return a display name (falls back to MMSI)."""
        if self.metadata and self.metadata.name:
            return self.metadata.name.strip().title()
        return f"MMSI {self.mmsi}"

    @property
    def category(self) -> ShipCategory:
        """Return the ship category."""
        return ship_category(self.metadata.ship_type if self.metadata else None)

    @property
    def alert(self) -> VesselAlert | None:
        """Abnormal state reported over AIS."""
        return vessel_alert(self.mmsi, self.location.nav_status, self.location.sog)

    @property
    def speed_kn(self) -> float | None:
        """Speed over ground in knots."""
        return self.location.sog

    def as_dict(self) -> dict:
        """Compact representation for state attributes and the card."""
        meta = self.metadata
        return {
            "mmsi": self.mmsi,
            "name": self.name,
            "category": self.category.value,
            "ship_type": meta.ship_type if meta else None,
            "destination": (meta.destination or None) if meta else None,
            "eta": meta.eta.isoformat() if meta and meta.eta else None,
            "imo": meta.imo if meta and meta.imo else None,
            "call_sign": meta.call_sign if meta else None,
            "length_m": meta.length_m if meta else None,
            "draught_m": meta.draught_m if meta else None,
            "latitude": round(self.location.latitude, 5),
            "longitude": round(self.location.longitude, 5),
            "speed_kn": self.location.sog,
            "course": self.location.cog,
            "heading": self.location.heading,
            "nav_status": nav_status_name(self.location.nav_status),
            "alert": self.alert.value if self.alert else None,
            "distance_km": round(self.distance_km, 2),
            "bearing": round(self.bearing_deg),
            "approaching": self.approaching,
            "cpa_km": round(self.cpa_km, 2) if self.cpa_km is not None else None,
            "tcpa_min": round(self.tcpa_min, 1) if self.tcpa_min is not None else None,
            "last_seen": self.location.timestamp.isoformat(),
        }


def clean_sog(value: float | None) -> float | None:
    """Return SOG or None when 'not available'."""
    if value is None or value >= SOG_NOT_AVAILABLE or value < 0:
        return None
    return round(float(value), 1)


def clean_cog(value: float | None) -> float | None:
    """Return COG or None when 'not available'."""
    if value is None or value >= COG_NOT_AVAILABLE or value < 0 or math.isnan(value):
        return None
    return round(float(value), 1)


def clean_heading(value: int | None) -> int | None:
    """Return heading or None when 'not available'."""
    if value is None or value >= 360 or value < 0:
        return None
    return int(value)
