"""Tests for vessels on the map (geo_location)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import CONF_SHOW_ON_MAP, DOMAIN
from custom_components.baltic_marine.models import ShipCategory


def _vessels_on_map(hass: HomeAssistant) -> dict[str, object]:
    return {
        s.name: s
        for s in hass.states.async_all("geo_location")
        if s.attributes.get("source") == DOMAIN
    }


async def test_vessels_on_map(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Each vessel in range is a geo_location entity; gone vessels are removed."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    on_map = _vessels_on_map(hass)
    assert set(on_map) == {"Viking Grace", "MMSI 276001000"}
    grace = on_map["Viking Grace"]
    assert float(grace.state) < 2  # distance in km
    assert grace.attributes["unit_of_measurement"] == "km"
    assert grace.attributes["entity_picture"] == "/baltic_marine/markers/passenger.svg"
    assert grace.attributes["category"] == "passenger"
    assert grace.attributes["destination"] == "FI TKU"
    assert grace.attributes["location"] == "Mökki"
    assert "latitude" in grace.attributes

    # A vessel that leaves the radius disappears from the map
    ais = config_entry.runtime_data.ais
    keep = [v for v in ais.data.vessels if v.name == "Viking Grace"]
    ais.async_set_updated_data(dataclasses.replace(ais.data, vessels=keep))
    await hass.async_block_till_done()
    assert set(_vessels_on_map(hass)) == {"Viking Grace"}

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert not _vessels_on_map(hass)


def test_marker_for_every_category() -> None:
    """Every ship category has a marker image."""
    markers = Path(__file__).parent.parent / "custom_components/baltic_marine/frontend/markers"
    for category in ShipCategory:
        assert (markers / f"{category.value}.svg").is_file(), category


async def test_map_option_off(hass: HomeAssistant, config_entry, mock_api) -> None:
    """The map entities can be turned off in the options."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data=dict(config_entry.data),
        options={CONF_SHOW_ON_MAP: False},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not _vessels_on_map(hass)
