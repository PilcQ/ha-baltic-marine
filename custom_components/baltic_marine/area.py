"""The watched area: a circle picked on the map, and what is going on inside it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_RADIUS as CONF_CIRCLE_RADIUS

from .const import CONF_RADIUS, CONF_WATCH_AREA, DEFAULT_RADIUS_KM
from .geo import haversine_km
from .models import VesselAlert


class AreaSituation(StrEnum):
    """What the area sensor says, the most serious first."""

    DISTRESS = "distress"
    AGROUND = "aground"
    NOT_UNDER_COMMAND = "not_under_command"
    INCIDENT = "incident"
    NAVIGATIONAL_WARNING = "navigational_warning"
    NORMAL = "normal"


VESSEL_SITUATION = {
    VesselAlert.MAN_OVERBOARD: AreaSituation.DISTRESS,
    VesselAlert.DISTRESS_BEACON: AreaSituation.DISTRESS,
    VesselAlert.AGROUND: AreaSituation.AGROUND,
    VesselAlert.NOT_UNDER_COMMAND: AreaSituation.NOT_UNDER_COMMAND,
}


@dataclass(frozen=True, slots=True)
class WatchArea:
    """A circle on the map."""

    latitude: float
    longitude: float
    radius_km: float

    @classmethod
    def around_location(cls, opts: Mapping[str, Any]) -> WatchArea:
        """The default: the search radius around the location."""
        return cls(
            opts[CONF_LATITUDE], opts[CONF_LONGITUDE], opts.get(CONF_RADIUS, DEFAULT_RADIUS_KM)
        )

    @classmethod
    def from_options(cls, opts: Mapping[str, Any]) -> WatchArea:
        """The area picked in the options, or the default."""
        if picked := opts.get(CONF_WATCH_AREA):
            return cls.from_selector(picked)
        return cls.around_location(opts)

    @classmethod
    def from_selector(cls, value: Mapping[str, float]) -> WatchArea:
        """From the map selector, which has the radius in metres."""
        return cls(
            value[CONF_LATITUDE], value[CONF_LONGITUDE], value.get(CONF_CIRCLE_RADIUS, 0) / 1000
        )

    def as_selector(self) -> dict[str, float]:
        """For the map selector."""
        return {
            CONF_LATITUDE: self.latitude,
            CONF_LONGITUDE: self.longitude,
            CONF_CIRCLE_RADIUS: self.radius_km * 1000,
        }

    def contains(self, latitude: float, longitude: float) -> bool:
        """Whether a spot is inside."""
        return haversine_km(self.latitude, self.longitude, latitude, longitude) <= self.radius_km

    def is_within(self, other: WatchArea) -> bool:
        """Whether the whole circle is inside another one."""
        distance = haversine_km(self.latitude, self.longitude, other.latitude, other.longitude)
        return distance + self.radius_km <= other.radius_km + 0.001

    def same_as(self, other: WatchArea) -> bool:
        """Equal to the accuracy of the map, about 10 m."""
        return (
            haversine_km(self.latitude, self.longitude, other.latitude, other.longitude) < 0.01
            and abs(self.radius_km - other.radius_km) < 0.01
        )
