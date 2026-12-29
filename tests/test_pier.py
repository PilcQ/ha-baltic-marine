"""Tests for setting the pier height by measuring from the water."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import (
    CONF_ALERT_RADIUS,
    CONF_PIER_ABOVE_WATER,
    CONF_PIER_HEIGHT,
    CONF_PIER_REFERENCE,
    CONF_RADIUS,
    CONF_WATER_BODY,
    DOMAIN,
)
from custom_components.baltic_marine.weather_coordinator import pier_issue_id

from .conftest import HOME, mock_fmi, mock_other_sources, wfs_simple

# In the mocks the sea is at 23.0 cm at HOME and Oulujärvi at 12235 cm N2000
SEA = {"latitude": HOME[CONF_LATITUDE], "longitude": HOME[CONF_LONGITUDE]}
LAKE = {"latitude": 64.29, "longitude": 27.60}
INLAND = {"latitude": 61.52, "longitude": 28.17}
MEAN_WATER = "theoretical_mean_water"
OULUJARVI = "N2000: Oulujärvi"


def _entry(spot: dict, options: dict | None = None) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Ranta",
        unique_id=f"{spot['latitude']:.4f}_{spot['longitude']:.4f}",
        data={CONF_NAME: "Ranta", **spot, CONF_RADIUS: 10.0, CONF_ALERT_RADIUS: 2.0},
        options=options or {},
    )


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _add(hass: HomeAssistant, spot: dict, **extra):
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return await _submit(hass, flow, spot, **extra)


async def _submit(hass: HomeAssistant, flow, spot: dict, **extra):
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            CONF_NAME: "Ranta",
            CONF_LOCATION: spot,
            CONF_RADIUS: 10.0,
            CONF_ALERT_RADIUS: 2.0,
            **extra,
        },
    )
    await hass.async_block_till_done()
    return result


async def _configure(hass: HomeAssistant, entry: MockConfigEntry, **user_input):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    return await _submit_options(hass, flow, **user_input)


async def _submit_options(hass: HomeAssistant, flow, **user_input):
    result = await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_RADIUS: 10.0, CONF_ALERT_RADIUS: 2.0, **user_input}
    )
    await hass.async_block_till_done()
    return result


def _clearance(hass: HomeAssistant) -> str:
    return hass.states.get("sensor.ranta_pier_clearance").state


def _flood(hass: HomeAssistant) -> str:
    return hass.states.get("binary_sensor.ranta_pier_flood_risk").state


def _issue(hass: HomeAssistant, entry: MockConfigEntry):
    return ir.async_get(hass).async_get_issue(DOMAIN, pier_issue_id(entry.entry_id))


@pytest.mark.parametrize(
    ("spot", "height", "reference"),
    [(SEA, 88.0, MEAN_WATER), (LAKE, 12300.0, OULUJARVI)],
)
async def test_setup_adds_the_water_level(
    hass: HomeAssistant, mock_api, spot, height, reference
) -> None:
    """65 cm above the water gives 65 cm of clearance, by the sea and by a lake."""
    result = await _add(hass, spot, **{CONF_PIER_ABOVE_WATER: 65})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    data = result["result"].data
    assert data[CONF_PIER_HEIGHT] == height
    assert data[CONF_PIER_REFERENCE] == reference
    assert CONF_PIER_ABOVE_WATER not in data
    assert float(_clearance(hass)) == 65.0
    assert _issue(hass, result["result"]) is None


async def test_setup_without_water_level_does_not_guess(hass: HomeAssistant, aioclient_mock):
    """No station: the user is told, and can go on without a pier."""
    mock_other_sources(aioclient_mock)
    hamina = wfs_simple([(60.56, 27.18, 0, "WATLEV", 221.0)])
    mock_fmi(aioclient_mock, **{"fmi::observations::mareograph::simple": hamina})
    result = await _add(hass, INLAND, **{CONF_PIER_ABOVE_WATER: 90})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_PIER_ABOVE_WATER: "no_water_level"}
    result = await _submit(hass, result, INLAND)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_PIER_HEIGHT not in result["data"]


async def test_options_measure_again(hass: HomeAssistant, mock_api) -> None:
    """A measurement under Configure replaces the old height."""
    entry = await _set_up(hass, _entry(SEA, {CONF_PIER_HEIGHT: 100.0}))
    result = await _configure(hass, entry, **{CONF_PIER_HEIGHT: 100.0, CONF_PIER_ABOVE_WATER: 40})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_PIER_HEIGHT] == 63.0
    assert entry.options[CONF_PIER_REFERENCE] == MEAN_WATER
    assert CONF_PIER_ABOVE_WATER not in entry.options
    assert float(_clearance(hass)) == 40.0


async def test_options_keep_type_in_and_clear(hass: HomeAssistant, mock_api) -> None:
    """The height is kept with its reference, can be typed in, and can be removed."""
    entry = await _set_up(
        hass, _entry(LAKE, {CONF_PIER_HEIGHT: 12300.0, CONF_PIER_REFERENCE: OULUJARVI})
    )
    await _configure(hass, entry, **{CONF_PIER_HEIGHT: 12300.0})
    assert entry.options[CONF_PIER_REFERENCE] == OULUJARVI

    await _configure(hass, entry, **{CONF_PIER_HEIGHT: 12310.0})
    assert entry.options[CONF_PIER_HEIGHT] == 12310.0
    assert entry.options[CONF_PIER_REFERENCE] is None
    assert float(_clearance(hass)) == 75.0

    await _configure(hass, entry)
    assert entry.options[CONF_PIER_HEIGHT] is None
    assert entry.options[CONF_PIER_REFERENCE] is None


async def test_changing_water_body_asks_to_measure(hass: HomeAssistant, mock_api) -> None:
    """A height against the sea is not carried over to a lake."""
    entry = await _set_up(hass, _entry(LAKE, {CONF_PIER_HEIGHT: 90.0, CONF_WATER_BODY: "sea"}))
    result = await _configure(hass, entry, **{CONF_PIER_HEIGHT: 90.0, CONF_WATER_BODY: "lake"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_PIER_ABOVE_WATER: "measure_again"}

    result = await _submit_options(
        hass,
        result,
        **{CONF_PIER_HEIGHT: 90.0, CONF_WATER_BODY: "lake", CONF_PIER_ABOVE_WATER: 90},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_PIER_HEIGHT] == 12325.0
    assert entry.options[CONF_PIER_REFERENCE] == OULUJARVI
    assert float(_clearance(hass)) == 90.0
    assert _flood(hass) == "off"


@pytest.mark.parametrize(
    "options",
    [
        {CONF_PIER_HEIGHT: 90.0},  # saved by an older version against the sea
        {CONF_PIER_HEIGHT: 12300.0, CONF_PIER_REFERENCE: MEAN_WATER},
        {CONF_PIER_HEIGHT: 12300.0, CONF_PIER_REFERENCE: "N2000: Saimaa"},
    ],
)
async def test_mismatch_gives_no_false_alarm(hass: HomeAssistant, mock_api, options) -> None:
    """A height with another zero point is not compared; a repair asks to measure."""
    entry = await _set_up(hass, _entry(LAKE, options))
    assert _clearance(hass) == "unknown"
    assert _flood(hass) == "unknown"
    assert "pier_height" not in hass.states.get("sensor.ranta_water_level").attributes
    issue = _issue(hass, entry)
    assert issue.translation_key == "pier_needs_measuring"
    assert issue.translation_placeholders == {"name": "Ranta"}

    await _configure(hass, entry, **{CONF_PIER_ABOVE_WATER: 50})
    assert float(_clearance(hass)) == 50.0
    assert _issue(hass, entry) is None


async def test_issue_goes_with_the_pier_and_the_entry(hass: HomeAssistant, mock_api) -> None:
    """Clearing the height or deleting the location removes the repair."""
    entry = await _set_up(hass, _entry(LAKE, {CONF_PIER_HEIGHT: 90.0}))
    assert _issue(hass, entry)
    await _configure(hass, entry)
    assert _issue(hass, entry) is None

    hass.config_entries.async_update_entry(entry, options={CONF_PIER_HEIGHT: 90.0})
    await hass.async_block_till_done()
    assert _issue(hass, entry)
    await hass.config_entries.async_remove(entry.entry_id)
    assert _issue(hass, entry) is None


async def test_reconfigure_moves_the_pier(hass: HomeAssistant, mock_api) -> None:
    """Moving from the sea to a lake can measure the new pier at the same time."""
    entry = await _set_up(hass, _entry(SEA, {CONF_PIER_HEIGHT: 100.0}))
    flow = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_NAME: "Ranta", CONF_LOCATION: LAKE, CONF_PIER_ABOVE_WATER: 30}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.options[CONF_PIER_HEIGHT] == 12265.0
    assert float(_clearance(hass)) == 30.0


async def test_reconfigure_without_measuring_is_noticed(hass: HomeAssistant, mock_api) -> None:
    """Without a new measurement the old height is not used against the lake."""
    entry = await _set_up(
        hass, _entry(SEA, {CONF_PIER_HEIGHT: 100.0, CONF_PIER_REFERENCE: MEAN_WATER})
    )
    assert float(_clearance(hass)) == 77.0
    flow = await entry.start_reconfigure_flow(hass)
    await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_NAME: "Ranta", CONF_LOCATION: LAKE}
    )
    await hass.async_block_till_done()
    assert _clearance(hass) == "unknown"
    assert _issue(hass, entry)


async def test_diagnostics_hide_the_lake(hass: HomeAssistant, mock_api) -> None:
    """Neither names nor levels in the diagnostics tell which lake it is."""
    from custom_components.baltic_marine.diagnostics import async_get_config_entry_diagnostics

    entry = await _set_up(
        hass, _entry(LAKE, {CONF_PIER_HEIGHT: 12300.0, CONF_PIER_REFERENCE: OULUJARVI})
    )
    assert entry.runtime_data.weather.data.lake is not None
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert "Oulujärvi" not in str(diag)
    assert "12300" not in str(diag)
    assert diag["weather"]["sea_level_cm"] == "**REDACTED**"


def test_translations_have_the_same_keys() -> None:
    """Every text exists in English and Finnish."""
    import json
    from pathlib import Path

    def keys(value, prefix=""):
        if not isinstance(value, dict):
            return {prefix}
        return {k for name, item in value.items() for k in keys(item, f"{prefix}.{name}")}

    folder = Path(__file__).parent.parent / "custom_components" / DOMAIN / "translations"
    english, finnish = (
        keys(json.loads((folder / f"{lang}.json").read_text(encoding="utf-8")))
        for lang in ("en", "fi")
    )
    assert english == finnish
