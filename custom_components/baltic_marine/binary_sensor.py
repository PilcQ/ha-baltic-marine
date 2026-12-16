"""Binary sensors for Baltic Marine."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import BalticMarineConfigEntry
from .entity import BalticMarineEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BalticMarineConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    async_add_entities([VesselInAlertZoneBinarySensor(entry.runtime_data)])


class VesselInAlertZoneBinarySensor(BalticMarineEntity, BinarySensorEntity):
    """On when at least one vessel is inside the alert radius."""

    def __init__(self, coordinator) -> None:
        """Initialise."""
        super().__init__(coordinator, "vessel_in_alert_zone")

    @property
    def is_on(self) -> bool:
        """Return true if a vessel is within the alert radius."""
        return bool(self.coordinator.data.alert_zone)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Vessels inside the alert zone."""
        return {
            "alert_radius_km": self.coordinator.alert_radius_km,
            "vessels": [v.as_dict() for v in self.coordinator.data.alert_zone],
        }
