"""Baltic Marine: AIS vessel traffic, marine weather and water quality."""

from __future__ import annotations

import asyncio
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import DigitrafficAisClient
from .api.fmi import FmiClient
from .api.ilmateenistus import IlmateenistusClient
from .api.smhi import SmhiClient
from .api.syke import SykeClient
from .api.traficom import TraficomClient
from .const import DOMAIN, MARKER_URL, SETUP_WAIT
from .coordinator import AisCoordinator
from .data import BalticMarineConfigEntry, BalticMarineData
from .markers import DirectionMarkerView
from .syke_coordinator import SykeCoordinator
from .warnings_coordinator import WarningsCoordinator
from .weather_coordinator import MarineWeatherCoordinator, pier_issue_id

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.GEO_LOCATION, Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_FILE = "baltic-marine-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILE}"
MAP_CARD_FILE = "baltic-marine-map-card.js"
MAP_CARD_URL = f"/{DOMAIN}/{MAP_CARD_FILE}"


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard cards and load them on every dashboard."""
    integration = await async_get_integration(hass, DOMAIN)
    frontend = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(CARD_URL, str(frontend / CARD_FILE), cache_headers=False),
            StaticPathConfig(MAP_CARD_URL, str(frontend / MAP_CARD_FILE), cache_headers=False),
            # Map markers for the vessel geo_location entities
            StaticPathConfig(MARKER_URL, str(frontend / "markers"), cache_headers=True),
        ]
    )
    hass.http.register_view(DirectionMarkerView())
    # Version query busts the browser cache after an update
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
    add_extra_js_url(hass, f"{MAP_CARD_URL}?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> bool:
    """Set up Baltic Marine from a config entry."""
    session = async_get_clientsession(hass)
    ais = AisCoordinator(hass, entry, DigitrafficAisClient(session))
    syke_client = SykeClient(session)
    weather = MarineWeatherCoordinator(
        hass,
        entry,
        FmiClient(session),
        SmhiClient(session),
        IlmateenistusClient(session),
        syke_client,
    )
    syke = SykeCoordinator(hass, entry, syke_client)
    warnings = WarningsCoordinator(hass, entry, TraficomClient(session))
    if weather.pier_height_cm is None:
        ir.async_delete_issue(hass, DOMAIN, pier_issue_id(entry.entry_id))
    # All at once, and no source can hold up Home Assistant's start or the other sources:
    # a slow one goes on in the background and its entities come alive when it answers
    first = {
        coordinator: entry.async_create_background_task(
            hass, coordinator.async_refresh(), f"{coordinator.name} first refresh"
        )
        for coordinator in (ais, weather, syke, warnings)
    }
    await asyncio.wait(first.values(), timeout=SETUP_WAIT)
    if all(first[c].done() and c.data is None for c in (ais, weather)):
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="update_failed",
            translation_placeholders={"error": "Digitraffic, FMI"},
        )
    entry.runtime_data = BalticMarineData(ais=ais, weather=weather, syke=syke, warnings=warnings)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> None:
    """Remove the repair issue of a deleted location."""
    ir.async_delete_issue(hass, DOMAIN, pier_issue_id(entry.entry_id))


async def _async_reload_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> None:
    """Reload when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
