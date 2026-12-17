"""Tests for Estonian (Ilmateenistus) coastal observations."""

from __future__ import annotations

from datetime import UTC, datetime

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.api.ilmateenistus import (
    P_SEA_LEVEL_EH2000_MM,
    is_sea_station,
    parse_observations,
)
from custom_components.baltic_marine.const import (
    CONF_ALERT_RADIUS,
    CONF_PIER_HEIGHT,
    CONF_RADIUS,
    DOMAIN,
)

from .conftest import ilmateenistus_xml


def test_parse_observations() -> None:
    """Only sea stations are kept; sea level cm -> mm vs. EH2000."""
    series = parse_observations(ilmateenistus_xml())
    assert [s.name for s in series] == ["Pirita"]
    s = series[0]
    assert s.source == "Ilmateenistus"
    assert s.latest(P_SEA_LEVEL_EH2000_MM)[1] == 170.0
    assert s.latest("TW_PT1H_AVG")[1] == 3.9
    # A stale document is ignored
    assert parse_observations(ilmateenistus_xml(ago_h=6), datetime.now(UTC)) == []


def test_is_sea_station() -> None:
    """Coastal stations match by name prefix, inland ones don't."""
    assert is_sea_station("Paldiski (Põhjasadam)")
    assert is_sea_station("Narva-Jõesuu")
    assert not is_sea_station("Tartu")
    assert not is_sea_station(None)


async def test_estonian_station_used_on_north_coast(hass: HomeAssistant, mock_api) -> None:
    """In Tallinn the Pirita station beats the FMI mareographs across the gulf."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Tallinn",
        unique_id="59.4700_24.8000",
        data={
            CONF_NAME: "Tallinn",
            CONF_LATITUDE: 59.47,
            CONF_LONGITUDE: 24.80,
            CONF_RADIUS: 10.0,
            CONF_ALERT_RADIUS: 2.0,
        },
        options={CONF_PIER_HEIGHT: 100},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    sea = hass.states.get("sensor.tallinn_water_level")
    assert float(sea.state) == 17.0
    assert sea.attributes["source"] == "Ilmateenistus"
    assert sea.attributes["station"] == "Pirita"
    assert sea.attributes["reference"] == "EH2000"
    assert float(hass.states.get("sensor.tallinn_water_temperature").state) == 3.9
    assert float(hass.states.get("sensor.tallinn_pier_clearance").state) == 83.0


async def test_finnish_home_keeps_fmi(hass: HomeAssistant, mock_api, config_entry) -> None:
    """A Helsinki home keeps the FMI mean-water reference."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    sea = hass.states.get("sensor.mokki_water_level")
    assert sea.attributes["source"] == "FMI"
    assert sea.attributes["reference"] == "theoretical_mean_water"
