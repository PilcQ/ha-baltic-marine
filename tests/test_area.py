"""The watched area and its sensor."""

from __future__ import annotations

import copy

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.baltic_marine.area import AreaSituation, WatchArea
from custom_components.baltic_marine.const import CONF_ALERT_RADIUS, CONF_RADIUS, CONF_WATCH_AREA
from custom_components.baltic_marine.diagnostics import async_get_config_entry_diagnostics

from .conftest import BASE, HOME, load, mock_fmi, mock_other_sources, mock_traficom
from .test_incidents import incident, later, setup

SENSOR = "sensor.mokki_area_situation"
KOTKA = {"latitude": 60.35, "longitude": 26.95, "radius": 20000}


def vessels(**changes) -> dict:
    """The saved vessels, the first one changed."""
    data = copy.deepcopy(load("locations.json"))
    data["features"][0]["properties"] |= changes
    return data


async def test_default_area(hass: HomeAssistant, config_entry, mock_api) -> None:
    """The search radius is watched, without another vessel request."""
    await setup(hass, config_entry)
    state = hass.states.get(SENSOR)
    assert state.state == "navigational_warning"  # Sompasaari
    assert state.attributes["area"]["radius_km"] == 10
    assert state.attributes["warning_count"] == 1
    assert state.attributes["vessel_count"] == 0
    assert sum("/locations" in str(c[1]) for c in mock_api.mock_calls) == 1
    assert set(state.attributes["options"]) == {s.value for s in AreaSituation}


async def test_most_serious_first(hass: HomeAssistant, config_entry, mock_api) -> None:
    """The state is the most serious situation, and the rest are listed."""
    await setup(hass, config_entry)
    everything = ["incident", "navigational_warning"]
    for minutes, changes, state in (
        (16, {"navStat": 2}, "not_under_command"),
        (32, {"navStat": 6, "sog": 0}, "aground"),
        (48, {"navStat": 14}, "distress"),
        (64, {}, "incident"),
    ):
        mock_api.clear_requests()
        mock_api.get(f"{BASE}/locations", json=vessels(**changes))
        mock_traficom(mock_api, p=incident())
        await later(hass, minutes)
        assert hass.states.get(SENSOR).state == state
        situations = hass.states.get(SENSOR).attributes["situations"]
        assert situations == ([state] if changes else []) + everything


async def test_picked_area(hass: HomeAssistant, config_entry, mock_api) -> None:
    """An area far from the location has its own vessels and warnings."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(config_entry, options={CONF_WATCH_AREA: KOTKA})
    mock_api.clear_requests()
    data = vessels()
    data["features"][0]["geometry"]["coordinates"] = [26.9, 60.3]
    data["features"][0]["properties"] |= {"navStat": 6, "sog": 0}
    mock_api.get(f"{BASE}/locations", json=data)
    mock_other_sources(mock_api)
    mock_fmi(mock_api)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(SENSOR)
    assert state.state == "aground"
    assert [v["name"] for v in state.attributes["vessels"]] == ["Viking Grace"]
    assert [w["number"] for w in state.attributes["warnings"]] == ["657/2026"]
    # Not near the location, so the location's own sensor stays off
    assert hass.states.get("binary_sensor.mokki_vessel_in_abnormal_state").state == "off"
    calls = [c[1].query for c in mock_api.mock_calls if "/locations" in str(c[1])]
    assert [c["radius"] for c in calls] == ["10.0", "20.0"]
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diagnostics["entry"]["options"] == {CONF_WATCH_AREA: "**REDACTED**"}


async def test_missing_source_is_not_normal(hass: HomeAssistant, config_entry, mock_api) -> None:
    """Without the warnings the state is unknown, but trouble is still told."""
    mock_api.clear_requests()
    mock_traficom(mock_api, status=503)
    mock_other_sources(mock_api)
    mock_fmi(mock_api)
    await setup(hass, config_entry)
    assert hass.states.get(SENSOR).state == "unknown"
    mock_api.clear_requests()
    mock_api.get(f"{BASE}/locations", json=vessels(navStat=2))
    await later(hass, 2)
    assert hass.states.get(SENSOR).state == "not_under_command"
    mock_api.clear_requests()
    mock_api.get(f"{BASE}/locations", status=503)
    await later(hass, 4)
    assert hass.states.get(SENSOR).state == "unavailable"


async def test_nothing_reported(hass: HomeAssistant, config_entry, mock_api) -> None:
    """A quiet area is normal."""
    config_entry.add_to_hass(hass)
    quiet = {"latitude": 60.0, "longitude": 24.9, "radius": 3000}
    hass.config_entries.async_update_entry(config_entry, options={CONF_WATCH_AREA: quiet})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(SENSOR).state == "normal"


async def submit(hass: HomeAssistant, entry, **changes) -> dict:
    """Send the options form as the user interface does."""
    form = await hass.config_entries.options.async_init(entry.entry_id)
    shown = {
        str(key): key.description["suggested_value"]
        for key in form["data_schema"].schema
        if (key.description or {}).get("suggested_value") is not None
    }
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_RADIUS: 10.0, CONF_ALERT_RADIUS: 2.0, **shown, **changes}
    )
    await hass.async_block_till_done()
    return result


async def test_options(hass: HomeAssistant, config_entry, mock_api) -> None:
    """A picked area is saved; the default keeps following the search radius."""
    await setup(hass, config_entry)
    await submit(hass, config_entry, **{CONF_RADIUS: 5.0})
    assert CONF_WATCH_AREA not in config_entry.options
    assert hass.states.get(SENSOR).attributes["area"]["radius_km"] == 5

    result = await submit(hass, config_entry, **{CONF_WATCH_AREA: KOTKA})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_WATCH_AREA] == KOTKA
    await submit(hass, config_entry)  # saving again keeps it
    assert config_entry.options[CONF_WATCH_AREA] == KOTKA
    # Back to the circle around the location: the default again
    await submit(hass, config_entry, **{CONF_WATCH_AREA: {**HOME, "radius": 10000}})
    assert CONF_WATCH_AREA not in config_entry.options


@pytest.mark.parametrize(
    ("area", "error"),
    [
        ({"latitude": 52.0, "longitude": 4.0, "radius": 5000}, "area_outside_coverage"),
        ({**KOTKA, "radius": 0}, "area_size"),
        ({**KOTKA, "radius": 400000}, "area_size"),
    ],
)
async def test_bad_area(hass: HomeAssistant, config_entry, mock_api, area, error) -> None:
    """Areas without data are refused."""
    await setup(hass, config_entry)
    result = await submit(hass, config_entry, **{CONF_WATCH_AREA: area})
    assert result["errors"] == {CONF_WATCH_AREA: error}


def test_circles() -> None:
    """A smaller circle inside another needs no request of its own."""
    big = WatchArea(60.0, 25.0, 10)
    assert WatchArea(60.0, 25.0, 10).is_within(big)
    assert WatchArea(60.05, 25.0, 4).is_within(big)
    assert not WatchArea(60.05, 25.0, 5).is_within(big)
