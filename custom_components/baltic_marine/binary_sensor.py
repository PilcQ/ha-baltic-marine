"""Binary sensors for Baltic Marine."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ATTRIBUTION_FMI
from .coordinator import AisCoordinator
from .data import BalticMarineConfigEntry
from .entity import BalticMarineEntity
from .weather_coordinator import MarineWeatherCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BalticMarineConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    data = entry.runtime_data
    entities: list[BinarySensorEntity] = [
        VesselInAlertZoneBinarySensor(data.ais),
        VesselAbnormalStatusBinarySensor(data.ais),
    ]
    if data.weather.pier_height_cm is not None:
        entities.append(PierFloodRiskBinarySensor(data.weather))
    async_add_entities(entities)


class VesselInAlertZoneBinarySensor(BalticMarineEntity[AisCoordinator], BinarySensorEntity):
    """On when at least one vessel is inside the alert radius."""

    def __init__(self, coordinator: AisCoordinator) -> None:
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


class VesselAbnormalStatusBinarySensor(BalticMarineEntity[AisCoordinator], BinarySensorEntity):
    """On when a vessel in range reports trouble over AIS."""

    _attr_icon = "mdi:ferry-alert"

    def __init__(self, coordinator: AisCoordinator) -> None:
        """Initialise."""
        super().__init__(coordinator, "vessel_abnormal_status")

    @property
    def is_on(self) -> bool:
        """Return true if a vessel is aground, not under command or sends a distress signal."""
        return bool(self.coordinator.data.abnormal)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Vessels with an abnormal status."""
        return {"vessels": [v.as_dict() for v in self.coordinator.data.abnormal]}


class PierFloodRiskBinarySensor(BalticMarineEntity[MarineWeatherCoordinator], BinarySensorEntity):
    """On when the current or forecast (24 h) sea level nears the pier deck."""

    _attr_attribution = ATTRIBUTION_FMI
    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(self, coordinator: MarineWeatherCoordinator) -> None:
        """Initialise."""
        super().__init__(coordinator, "pier_flood_risk")

    @property
    def is_on(self) -> bool | None:
        """Return true if water is within the margin of the pier deck."""
        return self.coordinator.data.pier.flood_risk

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Pier details."""
        pier = self.coordinator.data.pier
        return {
            "pier_height": self.coordinator.pier_height_cm,
            "needs_measuring": self.coordinator.data.pier_needs_measuring,
            "margin": self.coordinator.pier_margin_cm,
            "clearance": pier.clearance_cm,
            "forecast_min_clearance_24h": pier.forecast_min_clearance_cm,
        }
