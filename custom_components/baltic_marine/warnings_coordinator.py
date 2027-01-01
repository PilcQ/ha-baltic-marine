"""Navigational warnings near the location (Traficom)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from .api.traficom import NavigationalWarning, Shape, TraficomClient, TraficomError
from .area import WatchArea
from .base_coordinator import SlowPollCoordinator
from .const import (
    CONF_WARNING_RADIUS,
    DEFAULT_WARNING_RADIUS_KM,
    DOMAIN,
    EVENT_NAVIGATIONAL_WARNING,
    WARNINGS_SCAN_INTERVAL,
)
from .geo import distance_to_path_km, in_polygon

if TYPE_CHECKING:
    from .data import BalticMarineConfigEntry

_LOGGER = logging.getLogger(__name__)

# Enough for a map; keeps detailed areas from filling the state attributes
MAX_POINTS = 80


@dataclass(slots=True)
class NearbyWarning:
    """A warning and its distance from the location (0 inside an area)."""

    warning: NavigationalWarning
    distance_km: float

    def as_dict(self) -> dict[str, Any]:
        """For the event and, with the shapes, for the cards."""
        w = self.warning
        return {
            "id": w.warning_id,
            "number": w.number,
            "incident": w.incident,
            "type": w.type_en,
            "type_fi": w.type_fi,
            "area": w.area_en,
            "area_fi": w.area_fi,
            "text": w.text_en,
            "text_fi": w.text_fi,
            "published": w.published,
            "distance_km": round(self.distance_km, 1),
        }

    def shapes(self) -> list[dict[str, Any]]:
        """Shapes for the map card."""
        return [
            {"kind": s.kind, "points": [[round(a, 5), round(b, 5)] for a, b in _thin(s.points)]}
            for s in self.warning.shapes
        ]


@dataclass(slots=True)
class WarningsData:
    """Snapshot of the warnings."""

    nearby: list[NearbyWarning] = field(default_factory=list)  # sorted by distance
    area: list[NearbyWarning] = field(default_factory=list)  # touching the watched area
    total: int = 0
    # Warnings the source gave no position for: they can't be placed near or far
    without_position: list[NavigationalWarning] = field(default_factory=list)


def _thin(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if len(points) <= MAX_POINTS:
        return points
    step = (len(points) - 1) / (MAX_POINTS - 1)
    return [points[round(i * step)] for i in range(MAX_POINTS)]


def shape_distance_km(lat: float, lon: float, shape: Shape) -> float:
    """Distance from a spot to a shape; 0 inside an area."""
    if shape.kind == "area" and in_polygon(lat, lon, tuple((b, a) for a, b in shape.points)):
        return 0.0
    return distance_to_path_km(lat, lon, shape.points)


def nearby_warnings(
    warnings: list[NavigationalWarning],
    lat: float,
    lon: float,
    radius_km: float,
    area: WatchArea | None = None,
) -> WarningsData:
    """Pick the warnings within the radius, and those that touch the watched area."""
    data = WarningsData(total=len(warnings))
    for warning in warnings:
        shapes = [s for s in warning.shapes if s.points]
        if not shapes:
            data.without_position.append(warning)
            continue
        distance = min(shape_distance_km(lat, lon, s) for s in shapes)
        if distance <= radius_km:
            data.nearby.append(NearbyWarning(warning, distance))
        if area and any(
            shape_distance_km(area.latitude, area.longitude, s) <= area.radius_km for s in shapes
        ):
            data.area.append(NearbyWarning(warning, distance))
    data.nearby.sort(key=lambda n: n.distance_km)
    data.area.sort(key=lambda n: n.distance_km)
    return data


class WarningsCoordinator(SlowPollCoordinator[WarningsData]):
    """Polls the warnings in force."""

    config_entry: BalticMarineConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: BalticMarineConfigEntry, client: TraficomClient
    ) -> None:
        """Initialise."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} warnings {entry.title}",
            update_interval=timedelta(minutes=WARNINGS_SCAN_INTERVAL),
        )
        opts = {**entry.data, **entry.options}
        self.client = client
        self.location_name: str = opts.get(CONF_NAME, entry.title)
        self.latitude: float = opts[CONF_LATITUDE]
        self.longitude: float = opts[CONF_LONGITUDE]
        self.radius_km: float = opts.get(CONF_WARNING_RADIUS, DEFAULT_WARNING_RADIUS_KM)
        self.area = WatchArea.from_options(opts)
        self._known: set[str] | None = None

    async def _async_fetch(self) -> WarningsData:
        try:
            warnings = await self.client.async_get_warnings()
        except TraficomError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="warnings_failed",
                translation_placeholders={"error": str(err)},
            ) from None
        # Shapes can be detailed, so measure them outside the event loop
        data = await self.hass.async_add_executor_job(
            nearby_warnings, warnings, self.latitude, self.longitude, self.radius_km, self.area
        )
        self._fire_events(data)
        return data

    def _fire_events(self, data: WarningsData) -> None:
        """Fire an event for each new warning, but not for those found at startup."""
        current = {n.warning.warning_id for n in data.nearby}
        if self._known is not None:
            for near in data.nearby:
                if near.warning.warning_id not in self._known:
                    self.hass.bus.async_fire(
                        EVENT_NAVIGATIONAL_WARNING,
                        {
                            "config_entry_id": self.config_entry.entry_id,
                            "location": self.location_name,
                            **near.as_dict(),
                        },
                    )
        self._known = current
