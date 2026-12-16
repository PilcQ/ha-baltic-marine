"""Vessels as geo_location entities, so they show on the Home Assistant map.

One entity per vessel within the search radius. Entities come and go with the
vessels and have no unique ID (like other geo_location feeds), so they never
fill the entity registry. Show them on a map card with
``geo_location_sources: [baltic_marine]``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ATTRIBUTION, CONF_SHOW_ON_MAP, DEFAULT_SHOW_ON_MAP, DOMAIN
from .coordinator import AisCoordinator
from .data import BalticMarineConfigEntry
from .markers import marker_url
from .models import ShipCategory, Vessel

PARALLEL_UPDATES = 0

CATEGORY_ICON = {
    ShipCategory.FISHING: "mdi:fish",
    ShipCategory.SAILING: "mdi:sail-boat",
    ShipCategory.PLEASURE: "mdi:sail-boat",
    ShipCategory.PILOT: "mdi:ship-wheel",
    ShipCategory.SEARCH_AND_RESCUE: "mdi:lifebuoy",
    ShipCategory.AUTHORITY: "mdi:shield-account",
    ShipCategory.SPECIAL: "mdi:anchor",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BalticMarineConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Keep one map entity per vessel in range."""
    if not {**entry.data, **entry.options}.get(CONF_SHOW_ON_MAP, DEFAULT_SHOW_ON_MAP):
        return
    coordinator = entry.runtime_data.ais
    tracked: dict[int, VesselLocationEntity] = {}

    @callback
    def _sync() -> None:
        vessels = {v.mmsi: v for v in coordinator.data.vessels} if coordinator.data else {}
        for mmsi in set(tracked) - set(vessels):
            hass.async_create_task(tracked.pop(mmsi).async_remove(force_remove=True))
        new: list[VesselLocationEntity] = []
        for mmsi, vessel in vessels.items():
            if entity := tracked.get(mmsi):
                entity.update_vessel(vessel)
            else:
                tracked[mmsi] = entity = VesselLocationEntity(coordinator, vessel)
                new.append(entity)
        if new:
            async_add_entities(new)

    _sync()
    entry.async_on_unload(coordinator.async_add_listener(_sync))


class VesselLocationEntity(GeolocationEvent):
    """A vessel on the map."""

    _attr_should_poll = False
    _attr_source = DOMAIN
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: AisCoordinator, vessel: Vessel) -> None:
        """Initialise."""
        self._coordinator = coordinator
        self._vessel = vessel

    @callback
    def update_vessel(self, vessel: Vessel) -> None:
        """New position report."""
        self._vessel = vessel
        if self.hass is not None:
            self.async_write_ha_state()

    @property
    def name(self) -> str:
        """Vessel name."""
        return self._vessel.name

    @property
    def latitude(self) -> float:
        """Latitude."""
        return self._vessel.location.latitude

    @property
    def longitude(self) -> float:
        """Longitude."""
        return self._vessel.location.longitude

    @property
    def distance(self) -> float:
        """Distance from the configured location (km)."""
        return round(self._vessel.distance_km, 2)

    @property
    def icon(self) -> str:
        """Icon (the map shows the entity picture)."""
        return CATEGORY_ICON.get(self._vessel.category, "mdi:ferry")

    @property
    def direction(self) -> float | None:
        """Direction of travel: course over ground (or heading) when moving."""
        if (self._vessel.speed_kn or 0) < self._coordinator.min_speed:
            return None
        loc = self._vessel.location
        return loc.cog if loc.cog is not None else loc.heading

    @property
    def entity_picture(self) -> str:
        """Category marker for the map, with an arrow when the vessel is moving."""
        return marker_url(self._vessel.category, self.direction)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Vessel details."""
        d = self._vessel.as_dict()
        keys = (
            "mmsi", "category", "speed_kn", "course", "heading",
            "destination", "eta", "nav_status", "length_m", "approaching",
        )  # fmt: skip
        return {"location": self._coordinator.config_entry.title} | {
            k: d.get(k) for k in keys if d.get(k) is not None
        }
