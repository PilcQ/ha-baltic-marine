"""Diagnostics for Baltic Marine."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import REDACTED, async_redact_data
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant

from .const import CONF_PIER_HEIGHT, CONF_PIER_REFERENCE, CONF_WATCH_AREA
from .data import BalticMarineConfigEntry

# The name and the pier reference can name the place, and a pier height
# above sea level (N2000) tells which lake it is on
TO_REDACT = {
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_PIER_HEIGHT,
    CONF_PIER_REFERENCE,
    CONF_WATCH_AREA,
}

# AIS positions are public: anything measured from the home location to a vessel
# can be used to work out where the home is
VESSEL_LOCATION_KEYS = {
    "latitude",
    "longitude",
    "distance_km",
    "bearing",
    "approaching",
    "cpa_km",
    "tcpa_min",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BalticMarineConfigEntry
) -> dict[str, Any]:
    """Return diagnostics (home location redacted)."""
    coordinator = entry.runtime_data.ais
    data = coordinator.data
    weather = entry.runtime_data.weather.data
    syke = entry.runtime_data.syke.data
    warnings = entry.runtime_data.warnings
    # Not the nearest ones: which vessels are nearest also hints at the location
    sample = sorted(data.vessels, key=lambda vessel: vessel.mmsi)[:5] if data else []
    sea_level = weather.sea_level_cm if weather else None
    if weather and weather.lake and sea_level is not None:
        sea_level = REDACTED  # the level above sea level tells which lake it is
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "last_update_success": coordinator.last_update_success,
        "vessel_count": len(data.vessels) if data else None,
        "alert_zone_count": len(data.alert_zone) if data else None,
        "weather": {
            "errors": weather.errors if weather else None,
            "water_body": weather.water_body if weather else None,
            "pier_needs_measuring": weather.pier_needs_measuring if weather else None,
            "sea_level_cm": sea_level,
            "wave_height": weather.wave_height if weather else None,
            "wind_speed": weather.wind_speed if weather else None,
            "condition": weather.condition.condition.value if weather else None,
            "sea_level_forecast_points": len(weather.sea_level_forecast) if weather else 0,
            "wave_forecast_points": len(weather.wave_forecast) if weather else 0,
        },
        "syke": {
            "errors": syke.errors if syke else None,
            "algae_observations": len(syke.algae) if syke else None,
            "water_temperature_station": (REDACTED if syke and syke.water_temperature else None),
        },
        # Not how many are nearby: the warnings are public, so that would hint at the location
        "warnings": {
            "last_update_success": warnings.last_update_success,
            "total": warnings.data.total if warnings.data else None,
        },
        "sample": [
            {k: v for k, v in vessel.as_dict().items() if k not in VESSEL_LOCATION_KEYS}
            for vessel in sample
        ],
    }
