"""Tests for setup, sensors and events."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.baltic_marine.const import (
    EVENT_VESSEL_ENTERED_ALERT_ZONE,
    EVENT_VESSEL_LEFT_ALERT_ZONE,
)

from .conftest import BASE, load


async def test_setup_and_sensors(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Entry sets up and sensors reflect the fixture data."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED

    # The vessel at 26.5E is ~85 km away and outside the 10 km radius
    count = hass.states.get("sensor.mokki_vessels_in_range")
    assert count.state == "2"
    assert len(count.attributes["vessels"]) == 2
    # The vessel map card centres on the location and draws the alert circle
    assert set(count.attributes["center"]) == {"latitude", "longitude"}
    assert count.attributes["alert_radius_km"] > 0

    nearest = hass.states.get("sensor.mokki_nearest_vessel")
    assert nearest.state == "Viking Grace"
    assert nearest.attributes["category"] == "passenger"
    assert nearest.attributes["destination"] == "FI TKU"
    assert nearest.attributes["length_m"] == 218
    assert nearest.attributes["speed_kn"] == 12.3

    assert float(hass.states.get("sensor.mokki_nearest_vessel_distance").state) < 2
    assert hass.states.get("sensor.mokki_moving_vessels").state == "1"
    assert hass.states.get("binary_sensor.mokki_vessel_in_alert_zone").state == "on"
    # Viking Grace is 1.1 km east heading west -> approaching, passes over home
    assert hass.states.get("sensor.mokki_next_passing_vessel").state == "Viking Grace"
    assert hass.states.get("sensor.mokki_next_pass_time").state not in ("unknown", "unavailable")

    # Unknown vessel falls back to MMSI
    names = [v["name"] for v in count.attributes["vessels"]]
    assert "MMSI 276001000" in names

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_alert_zone_events(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Leaving and entering the alert zone fires events (not on first refresh)."""
    entered = async_capture_events(hass, EVENT_VESSEL_ENTERED_ALERT_ZONE)
    left = async_capture_events(hass, EVENT_VESSEL_LEFT_ALERT_ZONE)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert not entered  # no startup flood

    # Viking Grace moves away
    data = load("locations.json")
    data["features"][0]["geometry"]["coordinates"] = [24.80, 60.15]
    mock_api.clear_requests()
    mock_api.get(f"{BASE}/locations", json=data)
    mock_api.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=2))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(left) == 1
    assert left[0].data["name"] == "Viking Grace"
    assert hass.states.get("binary_sensor.mokki_vessel_in_alert_zone").state == "off"

    # ...and comes back
    mock_api.clear_requests()
    mock_api.get(f"{BASE}/locations", json=load("locations.json"))
    mock_api.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=4))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(entered) == 1
    assert entered[0].data["mmsi"] == 230629000
    assert entered[0].data["location"] == "Mökki"


async def test_setup_retry_on_error(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """Connection errors put the entry into retry."""
    aioclient_mock.get(f"{BASE}/locations", status=503)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_diagnostics_redacts_location(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Diagnostics do not leak the home coordinates."""
    from custom_components.baltic_marine.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diag["entry"]["data"]["latitude"] == "**REDACTED**"
    assert diag["entry"]["data"]["name"] == "**REDACTED**"
    assert diag["vessel_count"] == 2
    assert [v["mmsi"] for v in diag["sample"]] == sorted(v["mmsi"] for v in diag["sample"])
    # The warnings are public too: only how many there are in all
    assert diag["warnings"] == {"last_update_success": True, "total": 4}
    # AIS positions are public, so nothing measured from the home may be left
    assert len(diag["sample"]) == 2
    for vessel in diag["sample"]:
        assert set(vessel) == {
            "mmsi",
            "name",
            "category",
            "ship_type",
            "destination",
            "eta",
            "imo",
            "call_sign",
            "length_m",
            "draught_m",
            "speed_kn",
            "course",
            "heading",
            "nav_status",
            "alert",
            "last_seen",
        }


async def test_card_is_served(hass: HomeAssistant, config_entry, mock_api, hass_client) -> None:
    """The dashboard card JS is served and registered as an extra module."""
    from homeassistant.components.frontend import DATA_EXTRA_JS_URL_ES5, DATA_EXTRA_MODULE_URL

    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_client()
    resp = await client.get("/baltic_marine/baltic-marine-card.js")
    assert resp.status == 200
    assert "baltic-marine-card" in await resp.text()
    urls = list(hass.data[DATA_EXTRA_MODULE_URL].urls) + list(hass.data[DATA_EXTRA_JS_URL_ES5].urls)
    assert any(u.startswith("/baltic_marine/baltic-marine-card.js?v=") for u in urls)
    # The vessel map card too
    resp = await client.get("/baltic_marine/baltic-marine-map-card.js")
    assert resp.status == 200
    assert "baltic-marine-map-card" in await resp.text()
    assert any(u.startswith("/baltic_marine/baltic-marine-map-card.js?v=") for u in urls)
