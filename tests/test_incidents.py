"""Vessels in trouble (AIS) and navigational warnings (Traficom)."""

from __future__ import annotations

import copy
from datetime import timedelta
import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.baltic_marine.api.traficom import Shape, parse_warnings
from custom_components.baltic_marine.const import (
    CONF_SHIP_CATEGORIES,
    EVENT_NAVIGATIONAL_WARNING,
    EVENT_VESSEL_ABNORMAL_STATUS,
)
from custom_components.baltic_marine.models import vessel_alert
from custom_components.baltic_marine.warnings_coordinator import (
    MAX_POINTS,
    nearby_warnings,
    shape_distance_km,
)

from .conftest import BASE, load, mock_traficom

ABNORMAL = "binary_sensor.mokki_vessel_in_abnormal_state"
WARNINGS = "sensor.mokki_navigational_warnings"


def bodies(**layers) -> list[bytes]:
    """The three layers as the service sends them."""
    return [json.dumps(layers.get(x) or load(f"traficom_{x}.json")).encode() for x in "pla"]


def incident(**props) -> dict:
    """The point layer with a written incident close to home."""
    layer = load("traficom_p.json")
    feature = copy.deepcopy(layer["features"][0])
    feature["id"] = "navigational_warnings_p.9999"
    feature["geometry"] = {"type": "Point", "coordinates": [25.0, 60.1]}
    feature["properties"] |= {
        "MESSAGESERIESIDENTIFIERINTEROPERABILITYIDENTIFIER": "urn:mrn:fin:navwarn:FI05:LC:2026:999",
        "NAVWARNTYPEGENERAL_EN": "Special operations",
        "WARNINGINFORMATIONNAVWARNTYPEDETAILS_EN": None,
        "WARNINGINFORMATION_EN": "MV EXAMPLE AGROUND IN POSITION 60-06N 025-00E",
        **props,
    }
    layer["features"].append(feature)
    return layer


async def setup(hass: HomeAssistant, entry) -> None:
    """Set up the entry."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def later(hass: HomeAssistant, minutes: int) -> None:
    """Let the coordinators poll."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.mark.parametrize(
    ("mmsi", "status", "speed", "alert"),
    [
        (230000001, 6, 0.0, "aground"),
        (230000001, 6, None, "aground"),
        (230000001, 6, 9.0, None),  # an old status left on
        (230000001, 2, 1.2, "not_under_command"),
        (230000001, 3, 0.0, None),  # cable ferries and dredgers at work
        (230000001, 0, 12.0, None),
        (230000001, None, None, None),
        (970123456, 14, 0.0, "distress_beacon"),
        (972123456, 14, 0.0, "man_overboard"),
        (974123456, 14, 0.0, "distress_beacon"),
        (972123456, 15, 0.0, None),  # under test
    ],
)
def test_vessel_alert(mmsi, status, speed, alert) -> None:
    """Only the states that tell about trouble."""
    assert vessel_alert(mmsi, status, speed) == alert


def test_parse_real_warnings() -> None:
    """Fields, positions and languages of the saved answer."""
    warnings = {w.number: w for w in parse_warnings(bodies())}
    light = next(w for w in warnings.values() if "BRUNSK" in w.text_en)
    assert light.shapes == [Shape("point", [(60.1266011, 25.6728451)])]
    assert light.text_fi and light.published.endswith("Z")
    boom = next(w for w in warnings.values() if "SOMPASAARI" in w.text_en)
    assert boom.shapes[0].kind == "area"
    assert not any(w.incident for w in warnings.values())


@pytest.mark.parametrize(
    ("props", "expected"),
    [
        ({}, True),
        ({"WARNINGINFORMATION_EN": "SEARCH AND\nRESCUE OPERATION IN PROGRESS"}, True),
        ({"WARNINGINFORMATION_EN": "DEPTH REDUCED, RISK OF RUNNING AGROUND"}, False),
        ({"WARNINGINFORMATION_EN": "BUOY MISSING NEAR WRECK"}, False),
        ({"WARNINGINFORMATION_EN": "", "NAVWARNTYPEGENERAL_EN": "Dangerous wreck"}, True),
        ({"WARNINGINFORMATION_EN": None, "NAVWARNTYPEGENERAL_EN": "Drifting hazard"}, True),
    ],
)
def test_incidents(props, expected) -> None:
    """Accidents are told apart from lights out of order."""
    found = {w.warning_id: w.incident for w in parse_warnings(bodies(p=incident(**props)))}
    assert found["urn:mrn:fin:navwarn:FI05:LC:2026:999"] is expected


def test_one_warning_in_many_layers() -> None:
    """The shapes of one warning are joined; one without a position is kept apart."""
    point = incident()
    area = load("traficom_a.json")
    area["features"][0]["properties"] = point["features"][-1]["properties"]
    point["features"][0]["geometry"] = None
    warnings = parse_warnings(bodies(p=point, a=area))
    assert len(warnings) == 4
    data = nearby_warnings(warnings, 60.15, 24.98, 50)
    assert (data.total, len(data.without_position)) == (4, 1)
    both = next(n for n in data.nearby if n.warning.incident)
    assert {s["kind"] for s in both.shapes()} == {"point", "area"}


def test_distances() -> None:
    """Inside an area is 0; a line is measured along its whole length."""
    square = Shape("area", [(60.0, 24.0), (60.0, 26.0), (61.0, 26.0), (61.0, 24.0), (60.0, 24.0)])
    assert shape_distance_km(60.5, 25.0, square) == 0
    assert shape_distance_km(59.9, 25.0, square) == pytest.approx(11.1, abs=0.1)
    line = Shape("line", [(60.0, 24.0), (60.0, 26.0)])
    assert shape_distance_km(60.1, 25.0, line) == pytest.approx(11.1, abs=0.1)


def test_detailed_areas_are_thinned() -> None:
    """A long outline fits in the attributes and still closes."""
    layer = load("traficom_a.json")
    ring = [[24.9 + i / 10000, 60.1] for i in range(500)] + [[24.9, 60.1]]
    layer["features"][0]["geometry"] = {"type": "Polygon", "coordinates": [ring]}
    data = nearby_warnings(parse_warnings(bodies(a=layer)), 60.15, 24.98, 300)
    points = max((s["points"] for n in data.nearby for s in n.shapes()), key=len)
    assert len(points) == MAX_POINTS
    assert points[0] == points[-1]


async def test_warnings_sensor_and_event(hass: HomeAssistant, config_entry, mock_api) -> None:
    """The nearby warnings are counted, and only new ones fire an event."""
    events = async_capture_events(hass, EVENT_NAVIGATIONAL_WARNING)
    await setup(hass, config_entry)
    state = hass.states.get(WARNINGS)
    assert state.state == "2"  # Brunskär and Sompasaari, not Kotka or Turku
    assert state.attributes["incidents"] == 0
    distances = [w["distance_km"] for w in state.attributes["warnings"]]
    assert distances == sorted(distances)
    assert not any(
        "60.15" in str(call[1]) for call in mock_api.mock_calls if "traficom" in str(call[1])
    )

    mock_api.clear_requests()
    mock_traficom(mock_api, p=incident())
    await later(hass, 16)
    assert hass.states.get(WARNINGS).attributes["incidents"] == 1
    assert [e.data["text"] for e in events] == ["MV EXAMPLE AGROUND IN POSITION 60-06N 025-00E"]
    assert events[0].data["incident"] is True
    assert events[0].data["location"] == "Mökki"
    await later(hass, 32)
    assert len(events) == 1


@pytest.mark.parametrize("answer", [{"status": 503}, {"a": {"error": "no features here"}}])
async def test_warnings_down(hass: HomeAssistant, config_entry, mock_api, answer) -> None:
    """Half a list is not shown as zero warnings, and the rest keeps working."""
    events = async_capture_events(hass, EVENT_NAVIGATIONAL_WARNING)
    mock_api.clear_requests()
    mock_traficom(mock_api, **answer)
    from .conftest import mock_fmi, mock_other_sources

    mock_other_sources(mock_api)
    mock_fmi(mock_api)
    await setup(hass, config_entry)
    assert hass.states.get(WARNINGS).state == "unavailable"
    assert hass.states.get("sensor.mokki_vessels_in_range").state == "2"
    # The first list after the break is the starting point, not news
    mock_api.clear_requests()
    mock_traficom(mock_api)
    await later(hass, 16)
    assert hass.states.get(WARNINGS).state == "2"
    assert events == []


async def test_vessel_in_trouble(hass: HomeAssistant, config_entry, mock_api) -> None:
    """The sensor turns on, one event is fired, and the type filter hides nothing."""
    events = async_capture_events(hass, EVENT_VESSEL_ABNORMAL_STATUS)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(config_entry, options={CONF_SHIP_CATEGORIES: ["cargo"]})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ABNORMAL).state == "off"
    normal = load("locations.json")
    aground = copy.deepcopy(normal)
    aground["features"][0]["properties"] |= {"navStat": 6, "sog": 0.0}
    for minutes, answer, state in ((2, aground, "on"), (4, normal, "off"), (6, aground, "on")):
        mock_api.clear_requests()
        mock_api.get(f"{BASE}/locations", json=answer)
        await later(hass, minutes)
        assert hass.states.get(ABNORMAL).state == state
    assert hass.states.get("sensor.mokki_vessels_in_range").state == "0"
    vessel = hass.states.get(ABNORMAL).attributes["vessels"][0]
    assert (vessel["name"], vessel["alert"]) == ("Viking Grace", "aground")
    # A short gap in the status does not notify again
    assert len(events) == 1
    assert events[0].data["alert"] == "aground"


def test_card_versions() -> None:
    """The cards carry the version of the integration."""
    root = Path(__file__).parents[1] / "custom_components/baltic_marine"
    version = json.loads((root / "manifest.json").read_text())["version"]
    for card in ("baltic-marine-card.js", "baltic-marine-map-card.js"):
        assert f'VERSION = "{version}"' in (root / "frontend" / card).read_text()
