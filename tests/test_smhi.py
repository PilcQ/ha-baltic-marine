"""Tests for Swedish (SMHI) observations and the coverage area."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.api.smhi import parse_station_set
from custom_components.baltic_marine.const import (
    CONF_ALERT_RADIUS,
    CONF_RADIUS,
    COVERAGE_AREA,
    DOMAIN,
)
from custom_components.baltic_marine.geo import in_polygon

from .conftest import smhi_station_set


def test_parse_station_set() -> None:
    """Sea level cm is normalised to mm; name and source kept."""
    series = parse_station_set(smhi_station_set(-14.0), "WATLEV", 10.0)
    assert len(series) == 1
    s = series[0]
    assert s.name == "Holmsund"
    assert s.source == "SMHI"
    assert s.latest("WATLEV")[1] == -140.0
    # Too old samples are dropped
    assert parse_station_set(smhi_station_set(1.0, ago_h=12), "WATLEV", 10.0) == []


@pytest.mark.parametrize(
    ("lat", "lon", "inside"),
    [
        (60.17, 24.94, True),  # Helsinki
        (59.44, 24.75, True),  # Tallinn
        (60.10, 19.94, True),  # Mariehamn
        (63.83, 20.26, True),  # Umeå
        (68.90, 27.00, True),  # Inari
        (59.33, 18.07, False),  # Stockholm
        (57.64, 18.29, False),  # Visby
        (56.95, 24.10, False),  # Riga
    ],
)
def test_coverage(lat, lon, inside) -> None:
    """Coverage polygon follows the Digitraffic AIS area."""
    assert in_polygon(lat, lon, COVERAGE_AREA) is inside


async def test_outside_coverage_rejected(hass: HomeAssistant, mock_api) -> None:
    """Locations outside the coverage area get a clear error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Visby",
            CONF_LOCATION: {CONF_LATITUDE: 57.64, CONF_LONGITUDE: 18.29},
            CONF_RADIUS: 10.0,
            CONF_ALERT_RADIUS: 2.0,
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_LOCATION: "outside_coverage"}


async def test_swedish_station_used_when_nearest(hass: HomeAssistant, mock_api) -> None:
    """In Umeå the SMHI station beats the far-away FMI mareographs."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Umeå",
        unique_id="63.7000_20.3000",
        data={
            CONF_NAME: "Umeå",
            CONF_LATITUDE: 63.70,
            CONF_LONGITUDE: 20.30,
            CONF_RADIUS: 10.0,
            CONF_ALERT_RADIUS: 2.0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    sea = hass.states.get("sensor.umea_water_level")
    assert float(sea.state) == -14.0
    assert sea.attributes["source"] == "SMHI"
    assert sea.attributes["station"] == "Holmsund"
    temp = hass.states.get("sensor.umea_water_temperature")
    assert float(temp.state) == 2.5
    assert float(hass.states.get("sensor.umea_wave_height").state) == 0.4
