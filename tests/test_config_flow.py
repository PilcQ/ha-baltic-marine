"""Tests for the config and options flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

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
