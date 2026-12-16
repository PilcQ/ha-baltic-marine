"""Diagnostics for Baltic Marine."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant

from .coordinator import BalticMarineConfigEntry

TO_REDACT = {CONF_LATITUDE, CONF_LONGITUDE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BalticMarineConfigEntry
) -> dict[str, Any]:
    """Return diagnostics (home location redacted)."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "last_update_success": coordinator.last_update_success,
        "vessel_count": len(data.vessels) if data else None,
        "alert_zone_count": len(data.alert_zone) if data else None,
        "sample": [
            {k: v for k, v in vessel.as_dict().items() if k not in ("latitude", "longitude")}
            for vessel in (data.vessels[:5] if data else [])
        ],
    }
