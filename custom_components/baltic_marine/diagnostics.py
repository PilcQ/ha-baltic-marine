"""Diagnostics for Baltic Marine."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from .const import CONF_PIER_REFERENCE
from .data import BalticMarineConfigEntry

# The pier reference can name the lake
TO_REDACT = {CONF_LATITUDE, CONF_LONGITUDE, CONF_PIER_REFERENCE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BalticMarineConfigEntry
) -> dict[str, Any]:
    """Return diagnostics (home location redacted)."""
    coordinator = entry.runtime_data.ais
    data = coordinator.data
    weather = entry.runtime_data.weather.data
    syke = entry.runtime_data.syke.data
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
            "sea_level_cm": weather.sea_level_cm if weather else None,
            "wave_height": weather.wave_height if weather else None,
            "wind_speed": weather.wind_speed if weather else None,
            "condition": weather.condition.condition.value if weather else None,
            "sea_level_forecast_points": len(weather.sea_level_forecast) if weather else 0,
            "wave_forecast_points": len(weather.wave_forecast) if weather else 0,
        },
        "syke": {
            "errors": syke.errors if syke else None,
            "algae_observations": len(syke.algae) if syke else None,
            "water_temperature_station": (
                syke.water_temperature.station if syke and syke.water_temperature else None
            ),
        },
        "sample": [
            {k: v for k, v in vessel.as_dict().items() if k not in ("latitude", "longitude")}
            for vessel in (data.vessels[:5] if data else [])
        ],
    }
