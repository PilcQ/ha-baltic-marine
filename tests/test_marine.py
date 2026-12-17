"""Tests for marine logic, FMI parsing and weather entities."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
import pytest

from custom_components.baltic_marine.api.fmi import FmiError, nearest, parse_simple
from custom_components.baltic_marine.const import CONF_PIER_HEIGHT
from custom_components.baltic_marine.marine import (
    BoatingCondition,
    Thresholds,
    boating_condition,
    pier_status,
)

from .conftest import MAREOGRAPH, WAVES, WFS, mock_fmi, mock_ilmateenistus, mock_smhi


@pytest.mark.parametrize(
    ("wind", "gust", "wave", "expected"),
    [
        (3, 5, 0.2, BoatingCondition.GOOD),
        (7, 9, 0.2, BoatingCondition.WINDY),
        (3, 5, 0.7, BoatingCondition.WINDY),
        (11, 13, 0.2, BoatingCondition.WARNING),
        (5, 15, 0.2, BoatingCondition.WARNING),
        (3, 5, 1.3, BoatingCondition.WARNING),
        (None, None, None, BoatingCondition.UNKNOWN),
        (3, None, None, BoatingCondition.GOOD),
    ],
)
def test_boating_condition(wind, gust, wave, expected) -> None:
    """Thresholds classify conditions."""
    assert boating_condition(wind, gust, wave, Thresholds()).condition is expected


def test_boating_reasons() -> None:
    """Reasons explain the result."""
    result = boating_condition(11, 15, 1.2, Thresholds())
    assert result.reasons == ["wind_strong", "gusts_strong", "waves_high"]


def test_pier_status() -> None:
    """Pier clearance and flood risk."""
    assert pier_status(None, 10, 20).flood_risk is False
    status = pier_status(80, 20, 75)
    assert status.clearance_cm == 60
    assert status.forecast_min_clearance_cm == 5
    assert status.flood_risk is True
    assert pier_status(80, 20, 30).flood_risk is False
    assert pier_status(80, None, None).flood_risk is None
    assert pier_status(80, None, 75).flood_risk is True


def test_parse_simple_and_nearest() -> None:
    """Simple feature XML parses into per-station series; NaN dropped."""
    series = parse_simple(MAREOGRAPH)
    assert len(series) == 2
    helsinki, dist = nearest(series, 60.15, 24.98, "WATLEV")
    assert dist < 2
    assert helsinki.latest("WATLEV")[1] == 230.0
    assert [v for _, v in helsinki.values["WATLEV"]] == [150.0, 230.0]
    buoys = parse_simple(WAVES)
    near, _ = nearest(buoys, 60.15, 24.98)
    assert "TWATER" not in near.values


def test_parse_exception_report() -> None:
    """FMI exception reports raise."""
    xml = (
        '<ExceptionReport xmlns="http://www.opengis.net/ows/1.1"><Exception>'
        "<ExceptionText>Invalid parameter</ExceptionText></Exception></ExceptionReport>"
    )
    with pytest.raises(FmiError, match="Invalid parameter"):
        parse_simple(xml)
    with pytest.raises(FmiError):
        parse_simple("not xml")


async def test_weather_sensors(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Weather sensors reflect the FMI fixtures."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    sea = hass.states.get("sensor.mokki_water_level")
    assert float(sea.state) == 23.0  # 230 mm
    assert sea.attributes["station_distance_km"] < 2
    assert sea.attributes["forecast_max_24h"] is not None
    assert float(hass.states.get("sensor.mokki_water_temperature").state) == 4.2
    assert float(hass.states.get("sensor.mokki_wave_height").state) == 0.3
    assert float(hass.states.get("sensor.mokki_wave_height_forecast").state) == 0.4
    assert float(hass.states.get("sensor.mokki_wind_speed").state) == 4.0
    assert hass.states.get("sensor.mokki_wind_direction").attributes["compass"] == "SW"

    condition = hass.states.get("sensor.mokki_boating_condition")
    assert condition.state == "good"
    # Wind 8 m/s and 1.2 m waves after 3 h -> warning ahead (wave >= 1.0)
    assert hass.states.get("sensor.mokki_boating_condition_ahead").state == "warning"
    assert "waves_high" in condition.attributes["reasons_ahead"]

    # No pier configured -> no pier entities
    assert hass.states.get("sensor.mokki_pier_clearance") is None
    assert hass.states.get("binary_sensor.mokki_pier_flood_risk") is None


async def test_pier_entities(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Pier entities appear when a pier height is set."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(config_entry, options={CONF_PIER_HEIGHT: 100.0})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.mokki_pier_clearance").state) == 77.0
    # Forecast rises 5 cm/h from 20 cm -> 135 cm within 24 h, above the pier
    assert hass.states.get("binary_sensor.mokki_pier_flood_risk").state == "on"


async def test_partial_fmi_failure(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """One failing FMI query leaves the other sensors working."""
    from .conftest import BASE, HYDRO, load

    aioclient_mock.get(f"{HYDRO}/Paikka", status=503)
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    mock_fmi(aioclient_mock, **{"fmi::forecast::wam::point::simple": 400})
    mock_smhi(aioclient_mock, status=503)
    mock_ilmateenistus(aioclient_mock, status=503)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mokki_wave_height_forecast").state == "unknown"
    # Falls back to the nearby buoy (0.3 m) for the condition
    assert hass.states.get("sensor.mokki_boating_condition").attributes["wave_height"] == 0.3
    assert WFS  # silence unused import
