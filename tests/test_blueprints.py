"""The blueprints load, notify when they should and stay quiet otherwise."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint.models import Blueprint
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict, substitute
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.baltic_marine.area import AreaSituation
from custom_components.baltic_marine.const import (
    DOMAIN,
    EVENT_NAVIGATIONAL_WARNING,
    EVENT_VESSEL_ABNORMAL_STATUS,
    EVENT_VESSEL_ENTERED_ALERT_ZONE,
)
from custom_components.baltic_marine.models import ShipCategory, VesselAlert

ROOT = Path(__file__).parents[1]
FOLDER = ROOT / "blueprints/automation/baltic_marine"
FILES = sorted(FOLDER.glob("*.yaml"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_blueprint_is_valid_and_documented(path: Path) -> None:
    """Home Assistant accepts it, and the README has its import link."""
    blueprint = Blueprint(
        load_yaml_dict(path), expected_domain="automation", schema=AUTOMATION_BLUEPRINT_SCHEMA
    )
    url = blueprint.metadata["source_url"]
    assert url.endswith(str(path.relative_to(ROOT)))
    assert f"blueprint_url={quote(url, safe='')}" in (ROOT / "README.md").read_text()


async def start(hass: HomeAssistant, name: str, **inputs: Any) -> list:
    """Run the blueprint. An event with the same content replaces the phone."""
    raw = load_yaml_dict(FOLDER / name)
    defaults = {
        key: value["default"]
        for key, value in raw.pop("blueprint")["input"].items()
        if "default" in value
    }
    config = substitute(raw, {**defaults, "notify_device": "phone", **inputs})
    notify = config["actions"][-1]
    assert notify["device_id"] == "phone"
    config["actions"][-1] = {
        "event": "notified",
        "event_data": {"title": notify["title"], "message": notify["message"], **notify["data"]},
    }
    assert await async_setup_component(hass, "automation", {"automation": config})
    await hass.async_block_till_done()
    assert len(hass.states.async_entity_ids("automation")) == 1
    return async_capture_events(hass, "notified")


def add_location(hass: HomeAssistant, title: str) -> tuple[str, str]:
    """A location as the integration creates it: (device id, config entry id)."""
    entry = MockConfigEntry(domain=DOMAIN, title=title)
    entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.entry_id)}, name=title
    )
    return device.id, entry.entry_id


def enter(hass: HomeAssistant, **data: Any) -> None:
    """A vessel enters the alert zone."""
    hass.bus.async_fire(
        EVENT_VESSEL_ENTERED_ALERT_ZONE,
        {
            "config_entry_id": "x",
            "location": "Cottage",
            "mmsi": 230000001,
            "name": "Viking Grace",
            "category": "passenger",
            "distance_km": 1.84,
            "speed_kn": 17.2,
            "destination": "Stockholm",
            **data,
        },
    )


def test_ship_types_match_the_integration() -> None:
    """Every ship type can be chosen."""
    raw = load_yaml_dict(FOLDER / "vessel_nearby.yaml")
    options = raw["blueprint"]["input"]["categories"]["selector"]["select"]["options"]
    assert {o["value"] for o in options} == {c.value for c in ShipCategory}


async def test_vessel_message(hass: HomeAssistant) -> None:
    """All vessels by default, also without speed, destination and name."""
    events = await start(hass, "vessel_nearby.yaml")
    enter(hass)
    enter(hass, name=None, speed_kn=None, destination=None)
    await hass.async_block_till_done()
    assert [(e.data["title"], e.data["message"]) for e in events] == [
        ("🚢 Viking Grace", "Cottage: 1.84 km, 17.2 kn → Stockholm"),
        ("🚢 MMSI 230000001", "Cottage: 1.84 km"),
    ]


async def test_vessel_filters(hass: HomeAssistant) -> None:
    """Location, name and type limit the notifications."""
    device, entry_id = add_location(hass, "Cottage")
    events = await start(
        hass,
        "vessel_nearby.yaml",
        locations=[device],
        names="silja, VIKING g,",
        categories=["passenger", "high_speed"],
    )
    enter(hass, config_entry_id="other")
    enter(hass, config_entry_id=entry_id, name="Finlandia")
    enter(hass, config_entry_id=entry_id, category="cargo")
    await hass.async_block_till_done()
    assert events == []
    enter(hass, config_entry_id=entry_id)
    await hass.async_block_till_done()
    assert len(events) == 1


@pytest.mark.parametrize(
    ("language", "message"),
    [
        (
            "en",
            "The deck is now 23 cm above the water. Lowest in the forecast: 8 cm (24 h).",
        ),
        (
            "fi",
            "Laiturin kansi on nyt 23 cm vedenpinnan yläpuolella."
            " Ennusteen mukaan alimmillaan 8 cm (24 h).",
        ),
    ],
)
async def test_pier(hass: HomeAssistant, language: str, message: str) -> None:
    """Only a real change notifies, not a restart or a gap in the data."""
    sensor = "binary_sensor.cottage_pier_flood_risk"
    attrs = {"clearance": 23.4, "forecast_min_clearance_24h": 8.0}
    events = await start(hass, "pier_water_level.yaml", flood_sensor=sensor, language=language)
    for state in ("on", "unavailable", "on", "unknown", "on", "off"):
        hass.states.async_set(sensor, state, attrs)
        await hass.async_block_till_done()
    assert events == []
    hass.states.async_set(sensor, "on", attrs)
    await hass.async_block_till_done()
    assert [e.data["message"] for e in events] == [message]


async def test_pier_without_numbers(hass: HomeAssistant) -> None:
    """Missing values do not break the message."""
    sensor = "binary_sensor.cottage_pier_flood_risk"
    events = await start(hass, "pier_water_level.yaml", flood_sensor=sensor)
    hass.states.async_set(sensor, "off")
    await hass.async_block_till_done()
    hass.states.async_set(sensor, "on", {"clearance": None, "forecast_min_clearance_24h": None})
    await hass.async_block_till_done()
    assert [e.data["message"] for e in events] == ["The deck is now ? cm above the water."]


VESSEL = {
    "config_entry_id": "x",
    "location": "Cottage",
    "mmsi": 230000001,
    "name": "Example",
    "alert": "aground",
    "distance_km": 3.2,
}
WARNING = {
    "config_entry_id": "x",
    "location": "Cottage",
    "id": "urn:1",
    "incident": True,
    "type": "Dangerous wreck",
    "text": "MV EXAMPLE AGROUND",
    "text_fi": "ALUS KARILLA",
    "distance_km": 5.0,
}


async def test_incident_messages(hass: HomeAssistant) -> None:
    """Every vessel state has a text; ordinary warnings stay quiet by default."""
    events = await start(hass, "incident_nearby.yaml")
    for alert in VesselAlert:
        hass.bus.async_fire(EVENT_VESSEL_ABNORMAL_STATUS, {**VESSEL, "alert": alert.value})
    hass.bus.async_fire(EVENT_NAVIGATIONAL_WARNING, {**WARNING, "incident": False})
    hass.bus.async_fire(EVENT_NAVIGATIONAL_WARNING, WARNING)
    await hass.async_block_till_done()
    assert [(e.data["title"], e.data["message"]) for e in events] == [
        ("⚠️ Example", "AIS status: aground. Cottage: 3.2 km"),
        ("⚠️ Example", "AIS status: not under command. Cottage: 3.2 km"),
        ("⚠️ Example", "AIS: man overboard signal. Cottage: 3.2 km"),
        ("⚠️ Example", "AIS: distress signal. Cottage: 3.2 km"),
        ("⚠️ Navigational warning", "Cottage: 5.0 km. MV EXAMPLE AGROUND"),
    ]


async def test_incident_filters(hass: HomeAssistant) -> None:
    """Location, vessel state and kind of warning limit the notifications."""
    device, entry_id = add_location(hass, "Cottage")
    events = await start(
        hass,
        "incident_nearby.yaml",
        locations=[device],
        alerts=["aground"],
        warnings="all",
        language="fi",
    )
    hass.bus.async_fire(EVENT_VESSEL_ABNORMAL_STATUS, VESSEL)
    hass.bus.async_fire(
        EVENT_VESSEL_ABNORMAL_STATUS,
        {**VESSEL, "config_entry_id": entry_id, "alert": "not_under_command"},
    )
    await hass.async_block_till_done()
    assert events == []
    hass.bus.async_fire(EVENT_VESSEL_ABNORMAL_STATUS, {**VESSEL, "config_entry_id": entry_id})
    hass.bus.async_fire(
        EVENT_NAVIGATIONAL_WARNING, {**WARNING, "config_entry_id": entry_id, "incident": False}
    )
    await hass.async_block_till_done()
    assert [e.data["message"] for e in events] == [
        "AIS-tila: karilla. Cottage: 3.2 km",
        "Cottage: 5.0 km. ALUS KARILLA",
    ]


@pytest.mark.parametrize(
    ("language", "messages"),
    [
        ("en", [("⚠️ Vessel aground (AIS status)", "Example"), ("⚠️ Incident", "SAR")]),
        ("fi", [("⚠️ Alus karilla (AIS-tila)", "Example"), ("⚠️ Vaaratilanne", "MERIPELASTUS")]),
    ],
)
async def test_area_situation(hass: HomeAssistant, language: str, messages: list) -> None:
    """Only a turn for the worse notifies, not a restart, a gap or a milder state."""
    sensor = "sensor.cottage_area_situation"
    attrs = {
        "vessels": [{"name": "Example", "alert": "aground"}],
        "warnings": [
            {"incident": False, "text": "LIGHT OUT", "text_fi": "VALO"},
            {"incident": True, "text": "SAR", "text_fi": "MERIPELASTUS"},
        ],
    }
    events = await start(hass, "area_situation.yaml", situation_sensor=sensor, language=language)
    for state in ("aground", "unavailable", "aground", "unknown", "normal", "navigational_warning"):
        hass.states.async_set(sensor, state, attrs)
        await hass.async_block_till_done()
    assert events == []
    for state in ("aground", "incident", "normal", "incident"):
        hass.states.async_set(sensor, state, attrs)
        await hass.async_block_till_done()
    assert [(e.data["title"], e.data["message"]) for e in events] == messages


def test_area_situations_match_the_integration() -> None:
    """Every situation but normal can be chosen."""
    raw = load_yaml_dict(FOLDER / "area_situation.yaml")
    options = raw["blueprint"]["input"]["situations"]["selector"]["select"]["options"]
    assert [o["value"] for o in options] == [s.value for s in AreaSituation if s != "normal"]
