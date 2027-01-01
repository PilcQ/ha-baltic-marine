"""Sensors for Baltic Marine."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import DEGREE, UnitOfLength, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.syke import AlgaeLevel
from .area import VESSEL_SITUATION, AreaSituation
from .const import (
    ATTRIBUTION,
    ATTRIBUTION_FMI,
    ATTRIBUTION_SYKE,
    ATTRIBUTION_TRAFICOM,
    MAX_VESSELS_IN_ATTRIBUTES,
    MAX_WARNINGS_IN_ATTRIBUTES,
)
from .coordinator import AisCoordinator, AisData
from .data import BalticMarineConfigEntry
from .entity import BalticMarineEntity
from .geo import compass_point
from .marine import BoatingCondition
from .markers import marker_url, vessel_direction
from .models import Vessel
from .syke_coordinator import NO_OBSERVATIONS, SykeCoordinator, SykeData
from .warnings_coordinator import NearbyWarning, WarningsCoordinator
from .weather_coordinator import MarineWeather, MarineWeatherCoordinator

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
    # Vessel shown with a highlighted map marker (entity picture)
    vessel_fn: Callable[[AisCoordinator, AisData], Vessel | None] | None = None


def _list_attrs(coordinator: AisCoordinator, data: AisData) -> dict[str, Any]:
    return {
        "radius_km": coordinator.radius_km,
        # For the vessel map card: centre and circles of the map
        "alert_radius_km": coordinator.alert_radius_km,
        "min_speed_kn": coordinator.min_speed,
        "center": {
            "latitude": round(coordinator.latitude, 5),
            "longitude": round(coordinator.longitude, 5),
        },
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
        vessel_fn=lambda c, d: d.nearest,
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
        vessel_fn=lambda c, d: d.nearest_moving(c.min_speed),
    ),
    BalticMarineSensorDescription(
        key="next_passing_vessel",
        icon="mdi:ship-wheel",
        value_fn=lambda c, d: v.name if (v := next_passing(c, d)) else None,
        attrs_fn=lambda c, d: _vessel_attrs(next_passing(c, d)),
        vessel_fn=next_passing,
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
    data = entry.runtime_data
    entities: list[SensorEntity] = [BalticMarineSensor(data.ais, desc) for desc in SENSORS]
    entities.extend(
        MarineWeatherSensor(data.weather, desc)
        for desc in WEATHER_SENSORS
        if not desc.requires_pier or data.weather.pier_height_cm is not None
    )
    entities.extend(SykeSensor(data.syke, desc) for desc in SYKE_SENSORS)
    entities.append(NavigationalWarningsSensor(data.warnings))
    entities.append(AreaSituationSensor(data.ais, data.warnings))
    async_add_entities(entities)


class BalticMarineSensor(BalticMarineEntity[AisCoordinator], SensorEntity):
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

    @property
    def entity_picture(self) -> str | None:
        """Highlighted vessel marker, so the map shows a ship instead of initials."""
        # Home Assistant asks for the picture of an unavailable sensor too
        if self.entity_description.vessel_fn is None or self.coordinator.data is None:
            return None
        vessel = self.entity_description.vessel_fn(self.coordinator, self.coordinator.data)
        if vessel is None:
            return None
        direction = vessel_direction(vessel, self.coordinator.min_speed)
        return marker_url(vessel.category, direction, highlight=True)


# ---------------------------------------------------------------------------
# Marine weather (FMI)
# ---------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class MarineWeatherSensorDescription(SensorEntityDescription):
    """Weather sensor description."""

    value_fn: Callable[[MarineWeatherCoordinator, MarineWeather], Any]
    attrs_fn: Callable[[MarineWeatherCoordinator, MarineWeather], dict[str, Any]] | None = None
    requires_pier: bool = False


def _series_attr(points: list[tuple[datetime, float]], limit: int = 48) -> list[dict[str, Any]]:
    return [{"datetime": t.isoformat(), "value": v} for t, v in points[:limit]]


def _condition_attrs(c: MarineWeatherCoordinator, w: MarineWeather) -> dict[str, Any]:
    t = c.thresholds
    return {
        "reasons": w.condition.reasons,
        "condition_ahead": w.condition_ahead.condition.value,
        "reasons_ahead": w.condition_ahead.reasons,
        "forecast_hours": c.forecast_hours,
        "wind_speed": w.wind_speed,
        "wind_gust": w.wind_gust,
        "wave_height": w.wave_now,
        "thresholds": {
            "wind_windy": t.wind_windy,
            "wind_warning": t.wind_warning,
            "gust_warning": t.gust_warning,
            "wave_windy": t.wave_windy,
            "wave_warning": t.wave_warning,
        },
    }


def _sea_level_attrs(c: MarineWeatherCoordinator, w: MarineWeather) -> dict[str, Any]:
    start = datetime.now(UTC) - timedelta(minutes=30)
    fc_max = w.forecast_max(w.sea_level_forecast, start, 24)
    attrs: dict[str, Any] = {
        "reference": w.sea_level_datum,
        "observed_at": w.sea_level_time.isoformat() if w.sea_level_time else None,
        "forecast_max_24h": fc_max[1] if fc_max else None,
        "forecast_max_24h_at": fc_max[0].isoformat() if fc_max else None,
        "forecast": _series_attr(w.sea_level_forecast),
    }
    if w.sea_level_station:
        attrs.update(w.sea_level_station.as_dict())
    attrs["water_body"] = w.water_body
    if w.lake:
        attrs.update(
            {
                "lake": w.lake.lake,
                "change_24h_cm": w.lake.change_cm(1),
                "change_7d_cm": w.lake.change_cm(7),
                "history": _series_attr(w.lake.history),
            }
        )
    if c.pier_height_cm is not None and not w.pier_needs_measuring:
        attrs["pier_height"] = c.pier_height_cm
    return attrs


def _sea_level_max(c: MarineWeatherCoordinator, w: MarineWeather) -> float | None:
    fc_max = w.forecast_max(w.sea_level_forecast, datetime.now(UTC) - timedelta(minutes=30), 24)
    return fc_max[1] if fc_max else None


def _station_attrs(station_attr: str):
    def _fn(c: MarineWeatherCoordinator, w: MarineWeather) -> dict[str, Any]:
        station = getattr(w, station_attr)
        attrs = station.as_dict() if station else {}
        if station_attr == "wave_station":
            attrs.update({"wave_period": w.wave_period, "wave_direction": w.wave_direction})
        return attrs

    return _fn


CONDITION_OPTIONS = [c.value for c in BoatingCondition]

WEATHER_SENSORS: tuple[MarineWeatherSensorDescription, ...] = (
    MarineWeatherSensorDescription(
        key="boating_condition",
        icon="mdi:sail-boat",
        device_class=SensorDeviceClass.ENUM,
        options=CONDITION_OPTIONS,
        value_fn=lambda c, w: w.condition.condition.value,
        attrs_fn=_condition_attrs,
    ),
    MarineWeatherSensorDescription(
        key="boating_condition_ahead",
        icon="mdi:weather-windy",
        device_class=SensorDeviceClass.ENUM,
        options=CONDITION_OPTIONS,
        value_fn=lambda c, w: w.condition_ahead.condition.value,
        attrs_fn=lambda c, w: {
            "reasons": w.condition_ahead.reasons,
            "forecast_hours": c.forecast_hours,
        },
    ),
    MarineWeatherSensorDescription(
        key="sea_level",
        icon="mdi:waves-arrow-up",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
        value_fn=lambda c, w: w.sea_level_cm,
        attrs_fn=_sea_level_attrs,
    ),
    MarineWeatherSensorDescription(
        key="sea_level_forecast_max",
        icon="mdi:waves-arrow-up",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
        value_fn=_sea_level_max,
    ),
    MarineWeatherSensorDescription(
        key="pier_clearance",
        icon="mdi:bridge",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        suggested_display_precision=0,
        requires_pier=True,
        value_fn=lambda c, w: (
            round(w.pier.clearance_cm, 1) if w.pier.clearance_cm is not None else None
        ),
        attrs_fn=lambda c, w: {
            "pier_height": c.pier_height_cm,
            "needs_measuring": w.pier_needs_measuring,
            "forecast_min_clearance_24h": w.pier.forecast_min_clearance_cm,
        },
    ),
    MarineWeatherSensorDescription(
        key="water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value_fn=lambda c, w: w.water_temp,
        attrs_fn=_station_attrs("water_temp_station"),
    ),
    MarineWeatherSensorDescription(
        key="wave_height",
        icon="mdi:waves",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_display_precision=1,
        value_fn=lambda c, w: w.wave_height,
        attrs_fn=_station_attrs("wave_station"),
    ),
    MarineWeatherSensorDescription(
        key="wave_height_forecast",
        icon="mdi:waves",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.METERS,
        suggested_display_precision=1,
        value_fn=lambda c, w: next(
            (v for t, v in w.wave_forecast if t >= datetime.now(UTC) - timedelta(minutes=30)),
            None,
        ),
        attrs_fn=lambda c, w: {"forecast": _series_attr(w.wave_forecast, 24)},
    ),
    MarineWeatherSensorDescription(
        key="wind_speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        # Marine forecasts in the Baltic use m/s
        suggested_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        suggested_display_precision=1,
        value_fn=lambda c, w: w.wind_speed,
        attrs_fn=lambda c, w: {"forecast": w.wind_forecast[:24]},
    ),
    MarineWeatherSensorDescription(
        key="wind_gust",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        # Marine forecasts in the Baltic use m/s
        suggested_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        suggested_display_precision=1,
        value_fn=lambda c, w: w.wind_gust,
    ),
    MarineWeatherSensorDescription(
        key="wind_direction",
        device_class=SensorDeviceClass.WIND_DIRECTION,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        native_unit_of_measurement=DEGREE,
        suggested_display_precision=0,
        value_fn=lambda c, w: w.wind_direction,
        attrs_fn=lambda c, w: {
            "compass": compass_point(w.wind_direction) if w.wind_direction is not None else None
        },
    ),
)


class MarineWeatherSensor(BalticMarineEntity[MarineWeatherCoordinator], SensorEntity):
    """FMI marine weather sensor."""

    _attr_attribution = ATTRIBUTION_FMI
    entity_description: MarineWeatherSensorDescription

    def __init__(
        self, coordinator: MarineWeatherCoordinator, description: MarineWeatherSensorDescription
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


# ---------------------------------------------------------------------------
# SYKE: cyanobacteria and surface water temperature
# ---------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class SykeSensorDescription(SensorEntityDescription):
    """SYKE sensor description."""

    value_fn: Callable[[SykeCoordinator, SykeData], Any]
    attrs_fn: Callable[[SykeCoordinator, SykeData], dict[str, Any]] | None = None


def _algae_attrs(c: SykeCoordinator, d: SykeData) -> dict[str, Any]:
    nearest_obs = d.algae_nearest
    return {
        "radius_km": c.algae_radius_km,
        "days": c.algae_days,
        "observation_count": len(d.algae),
        "nearest": nearest_obs.as_dict() if nearest_obs else None,
        "latest": d.algae[0].as_dict() if d.algae else None,
        "observations": [o.as_dict() for o in d.algae[:15]],
    }


def _temp_attrs(c: SykeCoordinator, d: SykeData) -> dict[str, Any]:
    t = d.water_temperature
    if t is None:
        return {}
    return {
        "station": t.station,
        "observed_at": t.time.isoformat(),
        "station_distance_km": round(t.distance_km, 1),
        "station_latitude": round(t.latitude, 4),
        "station_longitude": round(t.longitude, 4),
    }


SYKE_SENSORS: tuple[SykeSensorDescription, ...] = (
    SykeSensorDescription(
        key="algae_situation",
        icon="mdi:bacteria-outline",
        device_class=SensorDeviceClass.ENUM,
        options=[*(lvl.value for lvl in AlgaeLevel), NO_OBSERVATIONS],
        value_fn=lambda c, d: d.algae_max.value if d.algae_max else NO_OBSERVATIONS,
        attrs_fn=_algae_attrs,
    ),
    SykeSensorDescription(
        key="surface_water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        value_fn=lambda c, d: d.water_temperature.value if d.water_temperature else None,
        attrs_fn=_temp_attrs,
    ),
)


class SykeSensor(BalticMarineEntity[SykeCoordinator], SensorEntity):
    """SYKE sensor."""

    _attr_attribution = ATTRIBUTION_SYKE
    entity_description: SykeSensorDescription

    def __init__(self, coordinator: SykeCoordinator, description: SykeSensorDescription) -> None:
        """Initialise."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the state."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator, self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra attributes."""
        if self.entity_description.attrs_fn is None or self.coordinator.data is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator, self.coordinator.data)


class NavigationalWarningsSensor(BalticMarineEntity[WarningsCoordinator], SensorEntity):
    """Number of navigational warnings in force near the location."""

    _attr_attribution = ATTRIBUTION_TRAFICOM
    _attr_icon = "mdi:alert-octagram-outline"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "warnings"
    # Texts and shapes are long and are not needed in the history
    _unrecorded_attributes = frozenset({"warnings", "without_position"})

    def __init__(self, coordinator: WarningsCoordinator) -> None:
        """Initialise."""
        super().__init__(coordinator, "navigational_warnings")

    @property
    def native_value(self) -> int:
        """Warnings within the warning radius."""
        return len(self.coordinator.data.nearby)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The warnings, nearest first."""
        data = self.coordinator.data
        return {
            "radius_km": self.coordinator.radius_km,
            "incidents": sum(n.warning.incident for n in data.nearby),
            "warnings": [
                {**n.as_dict(), "shapes": n.shapes()}
                for n in data.nearby[:MAX_WARNINGS_IN_ATTRIBUTES]
            ],
            "without_position": [
                {"number": w.number, "text": w.text_en, "text_fi": w.text_fi}
                for w in data.without_position[:MAX_WARNINGS_IN_ATTRIBUTES]
            ],
        }


class AreaSituationSensor(BalticMarineEntity[AisCoordinator], SensorEntity):
    """The most serious thing going on inside the watched area.

    Vessels come from the AIS coordinator and warnings from the warnings coordinator.
    """

    _attr_attribution = f"{ATTRIBUTION}. {ATTRIBUTION_TRAFICOM}"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [s.value for s in AreaSituation]
    _unrecorded_attributes = frozenset({"vessels", "warnings"})

    def __init__(self, coordinator: AisCoordinator, warnings: WarningsCoordinator) -> None:
        """Initialise."""
        super().__init__(coordinator, "area_situation")
        self._warnings = warnings

    async def async_added_to_hass(self) -> None:
        """Follow the warnings too."""
        await super().async_added_to_hass()
        self.async_on_remove(self._warnings.async_add_listener(self._handle_warnings))

    @callback
    def _handle_warnings(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """One working source is enough to tell about trouble."""
        return bool(self._vessels is not None or self._area_warnings is not None)

    @property
    def _vessels(self) -> list[Vessel] | None:
        source = self.coordinator
        return source.data.area_abnormal if source.last_update_success and source.data else None

    @property
    def _area_warnings(self) -> list[NearbyWarning] | None:
        source = self._warnings
        return source.data.area if source.last_update_success and source.data else None

    @property
    def _situations(self) -> list[AreaSituation]:
        """Everything going on, the most serious first."""
        found = {VESSEL_SITUATION[v.alert] for v in self._vessels or [] if v.alert}
        for near in self._area_warnings or []:
            found.add(
                AreaSituation.INCIDENT
                if near.warning.incident
                else AreaSituation.NAVIGATIONAL_WARNING
            )
        return [s for s in AreaSituation if s in found]

    @property
    def native_value(self) -> str | None:
        """The most serious situation. Unknown instead of normal when a source is missing."""
        if situations := self._situations:
            return situations[0].value
        if self._vessels is None or self._area_warnings is None:
            return None
        return AreaSituation.NORMAL.value

    @property
    def icon(self) -> str:
        """Icon by state."""
        value = self.native_value
        if value == AreaSituation.NORMAL:
            return "mdi:shield-check-outline"
        return "mdi:shield-off-outline" if value is None else "mdi:alert-octagram"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """What was found and where it was looked for."""
        area = self.coordinator.area
        vessels, warnings = self._vessels, self._area_warnings
        return {
            "area": {
                "latitude": round(area.latitude, 5),
                "longitude": round(area.longitude, 5),
                "radius_km": round(area.radius_km, 2),
            },
            "situations": [s.value for s in self._situations],
            "vessel_count": None if vessels is None else len(vessels),
            "warning_count": None if warnings is None else len(warnings),
            "vessels": [v.as_dict() for v in vessels or []],
            "warnings": [
                {**n.as_dict(), "shapes": n.shapes()}
                for n in (warnings or [])[:MAX_WARNINGS_IN_ATTRIBUTES]
            ],
        }
