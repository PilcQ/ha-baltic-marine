"""Tests for the config and options flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import (
    CONF_ALERT_RADIUS,
    CONF_MAX_AGE,
    CONF_MIN_SPEED,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_SHIP_CATEGORIES,
    DOMAIN,
)

from .conftest import BASE, HOME

USER_INPUT = {
    CONF_NAME: "Mökki",
    CONF_LOCATION: dict(HOME),
    CONF_RADIUS: 10.0,
    CONF_ALERT_RADIUS: 2.0,
}


async def test_user_flow(hass: HomeAssistant, mock_api) -> None:
    """Happy path creates an entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Mökki"
    assert result["data"][CONF_LATITUDE] == HOME[CONF_LATITUDE]
    assert result["data"][CONF_LONGITUDE] == HOME[CONF_LONGITUDE]
    assert result["result"].unique_id == "60.1500_24.9800"


async def test_user_flow_errors(hass: HomeAssistant, aioclient_mock) -> None:
    """Validation and connection errors are shown."""
    aioclient_mock.get(f"{BASE}/locations", status=500)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_ALERT_RADIUS: 20.0}
    )
    assert result["errors"] == {CONF_ALERT_RADIUS: "alert_radius_too_large"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_duplicate_aborts(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Same location twice aborts."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Options are saved and applied."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    options = {
        CONF_RADIUS: 5.0,
        CONF_ALERT_RADIUS: 1.0,
        CONF_SCAN_INTERVAL: 120,
        CONF_MAX_AGE: 30,
        CONF_MIN_SPEED: 1.0,
        CONF_SHIP_CATEGORIES: ["passenger"],
    }
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert config_entry.options[CONF_SHIP_CATEGORIES] == ["passenger"]
    # Only the passenger ship remains after the category filter
    assert hass.states.get("sensor.mokki_vessels_in_range").state == "1"


async def _set_up(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _entities(hass: HomeAssistant, entry) -> dict[str, str]:
    found = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return {e.entity_id: e.unique_id for e in found}


async def test_reconfigure_keeps_entities(hass: HomeAssistant, config_entry, mock_api) -> None:
    """A new spot keeps the entry, its entities and its other settings."""
    await _set_up(hass, config_entry)
    before = _entities(hass, config_entry)
    assert before
    old = dict(config_entry.data)
    old_runtime = config_entry.runtime_data

    result = await config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    new = {CONF_LATITUDE: 60.2, CONF_LONGITUDE: 25.1}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "Kotisatama", CONF_LOCATION: new}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.state is config_entries.ConfigEntryState.LOADED
    assert hass.config_entries.async_entries(DOMAIN) == [config_entry]
    assert config_entry.title == "Kotisatama"
    assert config_entry.unique_id == "60.2000_25.1000"
    assert dict(config_entry.data) == {**old, CONF_NAME: "Kotisatama", **new}
    assert config_entry.runtime_data is not old_runtime
    assert config_entry.runtime_data.ais.location_name == "Kotisatama"
    assert _entities(hass, config_entry) == before
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), config_entry.entry_id)
    assert device.name == "Kotisatama"


async def test_reconfigure_rejects_bad_spots(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Spots outside the coverage or in use by another entry are refused."""
    await _set_up(hass, config_entry)
    data = dict(config_entry.data)
    MockConfigEntry(domain=DOMAIN, unique_id="60.2000_25.1000").add_to_hass(hass)

    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Pariisi", CONF_LOCATION: {CONF_LATITUDE: 48.9, CONF_LONGITUDE: 2.4}},
    )
    assert result["errors"] == {CONF_LOCATION: "outside_coverage"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Satama", CONF_LOCATION: {CONF_LATITUDE: 60.2, CONF_LONGITUDE: 25.1}},
    )
    assert result["reason"] == "already_configured"
    assert dict(config_entry.data) == data


async def test_reconfigure_rename_only(hass: HomeAssistant, config_entry, mock_api) -> None:
    """The name can be changed without moving the spot."""
    await _set_up(hass, config_entry)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "Uusi nimi", CONF_LOCATION: dict(HOME)}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.title == "Uusi nimi"
