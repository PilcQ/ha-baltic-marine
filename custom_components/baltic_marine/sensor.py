"""Sensors for Baltic Marine."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import MAX_VESSELS_IN_ATTRIBUTES
from .coordinator import AisCoordinator, AisData, BalticMarineConfigEntry
from .entity import BalticMarineEntity
from .geo import compass_point
from .models import Vessel

PARALLEL_UPDATES = 0


def next_passing(coordinator: AisCoordinator, data: AisData) -> Vessel | None:
    """Return the approaching vessel that will pass closest soonest.

    A vessel counts as "passing" when it is approaching and its predicted
    closest point of approach is within the alert radius.
    """
    candidates = [
        v
        for v in data.vessels
        if v.approaching
        and v.cpa_km is not None
        and v.cpa_km <= coordinator.alert_radius_km
        and (v.speed_kn or 0) >= coordinator.min_speed
    ]
    return min(candidates, key=lambda v: v.tcpa_min or 0, default=None)


def _vessel_attrs(vessel: Vessel | None) -> dict[str, Any]:
    if vessel is None:
        return {}
    attrs = vessel.as_dict()
    attrs["direction"] = compass_point(vessel.bearing_deg)
    return attrs


@dataclass(frozen=True, kw_only=True)
class BalticMarineSensorDescription(SensorEntityDescription):
    """Sensor description with value/attribute callbacks."""

    value_fn: Callable[[AisCoordinator, AisData], Any]
    attrs_fn: Callable[[AisCoordinator, AisData], dict[str, Any]] | None = None


def _list_attrs(coordinator: AisCoordinator, data: AisData) -> dict[str, Any]:
    return {
        "radius_km": coordinator.radius_km,
        "vessels": [v.as_dict() for v in data.vessels[:MAX_VESSELS_IN_ATTRIBUTES]],
    }


def _moving(coordinator: AisCoordinator, data: AisData) -> list[Vessel]:
    return [v for v in data.vessels if (v.speed_kn or 0) >= coordinator.min_speed]


def _pass_time(coordinator: AisCoordinator, data: AisData) -> datetime | None:
    vessel = next_passing(coordinator, data)
    if vessel is None or vessel.tcpa_min is None or data.updated is None:
        return None
    return data.updated + timedelta(minutes=vessel.tcpa_min)


SENSORS: tuple[BalticMarineSensorDescription, ...] = (
    BalticMarineSensorDescription(
        key="vessels_in_range",
        icon="mdi:ferry",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="vessels",
        value_fn=lambda c, d: len(d.vessels),
        attrs_fn=_list_attrs,
    ),
    BalticMarineSensorDescription(
        key="moving_vessels",
        icon="mdi:sail-boat",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="vessels",
        value_fn=lambda c, d: len(_moving(c, d)),
    ),
    BalticMarineSensorDescription(
        key="nearest_vessel",
        icon="mdi:ship-wheel",
        value_fn=lambda c, d: d.nearest.name if d.nearest else None,
        attrs_fn=lambda c, d: _vessel_attrs(d.nearest),
    ),
    BalticMarineSensorDescription(
        key="nearest_vessel_distance",
        icon="mdi:map-marker-distance",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        suggested_display_precision=2,
        value_fn=lambda c, d: round(d.nearest.distance_km, 3) if d.nearest else None,
    ),
    BalticMarineSensorDescription(
        key="nearest_moving_vessel",
        icon="mdi:ferry",
        value_fn=lambda c, d: v.name if (v := d.nearest_moving(c.min_speed)) else None,
        attrs_fn=lambda c, d: _vessel_attrs(d.nearest_moving(c.min_speed)),
    ),
    BalticMarineSensorDescription(
        key="next_passing_vessel",
        icon="mdi:ship-wheel",
        value_fn=lambda c, d: v.name if (v := next_passing(c, d)) else None,
        attrs_fn=lambda c, d: _vessel_attrs(next_passing(c, d)),
    ),
    BalticMarineSensorDescription(
        key="next_passing_time",
        icon="mdi:clock-fast",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_pass_time,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BalticMarineConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors."""
    coordinator = entry.runtime_data
    async_add_entities(BalticMarineSensor(coordinator, desc) for desc in SENSORS)


class BalticMarineSensor(BalticMarineEntity, SensorEntity):
    """A Baltic Marine sensor."""

    entity_description: BalticMarineSensorDescription

    def __init__(
        self, coordinator: AisCoordinator, description: BalticMarineSensorDescription
    ) -> None:
        """Initialise."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the state."""
        return self.entity_description.value_fn(self.coordinator, self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator, self.coordinator.data)
