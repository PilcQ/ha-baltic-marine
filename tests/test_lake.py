"""Tests for lake water level (SYKE) at lake locations."""

from __future__ import annotations

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import (
    CONF_ALERT_RADIUS,
    CONF_PIER_HEIGHT,
    CONF_RADIUS,
    CONF_WATER_BODY,
    DOMAIN,
)


def _entry(options: dict | None = None) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Kajaani",
        unique_id="64.2900_27.6000",
        data={
            CONF_NAME: "Kajaani",
            CONF_LATITUDE: 64.29,
            CONF_LONGITUDE: 27.60,
            CONF_RADIUS: 10.0,
            CONF_ALERT_RADIUS: 2.0,
        },
        options=options or {},
    )


async def test_lake_location_uses_syke(hass: HomeAssistant, mock_api) -> None:
    """By a lake the water level comes from the SYKE lake station, in N2000."""
    entry = _entry({CONF_PIER_HEIGHT: 12300})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    level = hass.states.get("sensor.kajaani_water_level")
    # 12220 cm in the station system + 15 cm correction = N2000
    assert float(level.state) == 12235.0
    a = level.attributes
    assert a["water_body"] == "lake"
    assert a["reference"] == "N2000"
    assert a["source"] == "SYKE"
    assert a["lake"] == "Oulujärvi"
    assert a["change_24h_cm"] == 2.0
    assert a["change_7d_cm"] == 10.0
    assert a["forecast"] == []
    assert len(a["history"]) == 3
    # Pier clearance uses the same (N2000) reference
    assert float(hass.states.get("sensor.kajaani_pier_clearance").state) == 65.0


async def test_coastal_location_keeps_sea(hass: HomeAssistant, config_entry, mock_api) -> None:
    """A coastal home far from lake stations keeps the sea gauge."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    level = hass.states.get("sensor.mokki_water_level")
    assert level.attributes["water_body"] == "sea"
    assert level.attributes["source"] == "FMI"


async def test_water_body_sea_forced(hass: HomeAssistant, mock_api) -> None:
    """Water body 'sea' never uses lake stations."""
    entry = _entry({CONF_WATER_BODY: "sea"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    level = hass.states.get("sensor.kajaani_water_level")
    assert level.attributes["water_body"] == "sea"
