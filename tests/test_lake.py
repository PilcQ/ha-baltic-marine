"""Tests for lake water level (SYKE) at lake locations."""

from __future__ import annotations

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import (
    CONF_ALERT_RADIUS,
    CONF_PIER_HEIGHT,
    CONF_RADIUS,
    CONF_WATER_BODY,
    DOMAIN,
)

from .conftest import mock_fmi, mock_other_sources, wfs_simple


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


def _inland_entry(**options) -> MockConfigEntry:
    """Puumala by Lake Saimaa: far from the sea and from the mocked lake station."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Puumala",
        unique_id="61.5200_28.1700",
        data={
            CONF_NAME: "Puumala",
            CONF_LATITUDE: 61.52,
            CONF_LONGITUDE: 28.17,
            CONF_RADIUS: 10.0,
            CONF_ALERT_RADIUS: 2.0,
        },
        options={CONF_PIER_HEIGHT: 90.0, **options},
    )


# Hamina, the closest sea gauge, is about 120 km from Puumala
HAMINA = wfs_simple([(60.56, 27.18, 0, "WATLEV", 221.0), (60.56, 27.18, 0, "TW_PT1H_AVG", 0.3)])
SEA_SENSORS = (
    "water_level",
    "water_level_forecast_max",
    "pier_clearance",
    "water_temperature",
    "wave_height",
    "wave_height_forecast",
)


async def _set_up_inland(hass: HomeAssistant, mock_api, entry: MockConfigEntry) -> None:
    mock_fmi(mock_api, **{"fmi::observations::mareograph::simple": HAMINA})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("options", [{}, {CONF_WATER_BODY: "lake"}])
async def test_inland_without_station_shows_no_sea_data(
    hass: HomeAssistant, aioclient_mock, mock_api, options
) -> None:
    """A lake without a station close by must not show values of the sea."""
    aioclient_mock.clear_requests()
    mock_other_sources(aioclient_mock)
    await _set_up_inland(hass, aioclient_mock, _inland_entry(**options))
    for key in SEA_SENSORS:
        assert hass.states.get(f"sensor.puumala_{key}").state == "unknown", key
    assert hass.states.get("sensor.puumala_water_level").attributes["water_body"] == "lake"
    # An unknown water level is not the same as no risk
    assert hass.states.get("binary_sensor.puumala_pier_flood_risk").state == "unknown"


async def test_lake_location_has_no_sea_waves(hass: HomeAssistant, mock_api) -> None:
    """By a lake with a station only the sea's waves and temperature are left out."""
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kajaani_water_level").state != "unknown"
    for key in ("water_temperature", "wave_height", "wave_height_forecast"):
        assert hass.states.get(f"sensor.kajaani_{key}").state == "unknown", key


async def test_coast_stays_coast_when_gauge_drops_out(
    hass: HomeAssistant, config_entry, mock_api
) -> None:
    """A gap in the nearest gauge's data does not turn a coastal spot into a lake."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data.weather
    mock_api.clear_requests()
    mock_other_sources(mock_api)
    far = wfs_simple([(65.67, 24.52, 0, "WATLEV", -300.0)])
    empty = wfs_simple([])
    mock_fmi(
        mock_api,
        **{
            "fmi::observations::mareograph::simple": far,
            "fmi::forecast::sealevel::point::simple": empty,
        },
    )
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success
    assert hass.states.get("sensor.mokki_wave_height").state == "0.3"
    assert hass.states.get("sensor.mokki_water_level").attributes["water_body"] == "sea"
