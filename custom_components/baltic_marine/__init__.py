"""Baltic Marine: AIS vessel traffic, marine weather and water quality."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DigitrafficAisClient
from .api.fmi import FmiClient
from .coordinator import AisCoordinator
from .data import BalticMarineConfigEntry, BalticMarineData
from .weather_coordinator import MarineWeatherCoordinator

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> bool:
    """Set up Baltic Marine from a config entry."""
    session = async_get_clientsession(hass)
    ais = AisCoordinator(hass, entry, DigitrafficAisClient(session))
    weather = MarineWeatherCoordinator(hass, entry, FmiClient(session))
    await ais.async_config_entry_first_refresh()
    await weather.async_config_entry_first_refresh()
    entry.runtime_data = BalticMarineData(ais=ais, weather=weather)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_entry(hass: HomeAssistant, entry: BalticMarineConfigEntry) -> None:
    """Reload when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
