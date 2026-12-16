"""Tests for vessels on the map (geo_location)."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import CONF_SHOW_ON_MAP, DOMAIN
from custom_components.baltic_marine.markers import marker_url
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
    # Moving: marker with a direction arrow (course rounded to 10 degrees)
    assert grace.attributes["entity_picture"].startswith("/baltic_marine/marker/passenger/")
    # Not moving: plain category marker
    assert (
        on_map["MMSI 276001000"].attributes["entity_picture"].startswith("/baltic_marine/markers/")
    )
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


async def test_direction_marker_view(
    hass: HomeAssistant, hass_client, config_entry, mock_api
) -> None:
    """Direction markers are served as SVG; bad paths are 404."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_client()
    resp = await client.get("/baltic_marine/marker/tug/90.svg")
    assert resp.status == 200
    assert resp.content_type == "image/svg+xml"
    body = await resp.text()
    assert "rotate(90 32 32)" in body
    resp = await client.get("/baltic_marine/marker/cargo/still.svg?highlight=1")
    assert resp.status == 200
    body = await resp.text()
    assert "#ffc400" in body
    assert "rotate(" not in body
    for bad in ("/baltic_marine/marker/tug/95.svg", "/baltic_marine/marker/whale/90.svg"):
        assert (await client.get(bad)).status == 404


def test_marker_url_rounding() -> None:
    """Directions are rounded to 10 degrees and wrap at 360."""
    assert marker_url(ShipCategory.CARGO, None) == "/baltic_marine/markers/cargo.svg"
    assert marker_url(ShipCategory.CARGO, 44) == "/baltic_marine/marker/cargo/40.svg"
    assert marker_url(ShipCategory.CARGO, 357) == "/baltic_marine/marker/cargo/0.svg"


async def test_nearest_sensors_have_highlighted_marker(
    hass: HomeAssistant, config_entry, mock_api
) -> None:
    """Nearest-vessel sensors show a gold-ringed marker on the map, not initials."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    nearest = hass.states.get("sensor.mokki_nearest_vessel")
    assert nearest.attributes["entity_picture"].startswith("/baltic_marine/marker/passenger/")
    assert nearest.attributes["entity_picture"].endswith("?highlight=1")
    moving = hass.states.get("sensor.mokki_nearest_moving_vessel")
    assert moving.attributes["entity_picture"].endswith("?highlight=1")
    # Sensors without a vessel have no picture
    assert "entity_picture" not in hass.states.get("sensor.mokki_vessels_in_range").attributes


def test_marker_url_highlight() -> None:
    """Highlighted markers always come from the view."""
    assert (
        marker_url(ShipCategory.TUG, None, highlight=True)
        == "/baltic_marine/marker/tug/still.svg?highlight=1"
    )
    assert (
        marker_url(ShipCategory.TUG, 91, highlight=True)
        == "/baltic_marine/marker/tug/90.svg?highlight=1"
    )
