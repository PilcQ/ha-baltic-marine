"""A source that hangs or answers nonsense must not hold up the others."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import time
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.baltic_marine.api.digitraffic import DigitrafficAisClient, parse_location
from custom_components.baltic_marine.api.smhi import SmhiClient
from custom_components.baltic_marine.const import FIRST_RETRY

from .conftest import (
    BASE,
    HYDRO,
    OPEN311,
    WFS,
    load,
    mock_fmi,
    mock_ilmateenistus,
    mock_other_sources,
    mock_smhi,
    mock_syke,
    mock_traficom,
)

PKG = "custom_components.baltic_marine"
SMHI = "https://opendata-download-ocobs.smhi.se/api/version/1.0/parameter"
SMHI_FILE = "station-set/all/period/latest-day/data.json"


async def _hang(method, url, data) -> AiohttpClientMockResponse:
    """Never answer."""
    await asyncio.Event().wait()
    raise AssertionError


@pytest.fixture(autouse=True)
def short_limits():
    """The real limits, scaled down."""
    with (
        patch(f"{PKG}.SETUP_WAIT", 1),
        patch(f"{PKG}.api.digitraffic.METADATA_TIMEOUT", 0.2),
        patch(f"{PKG}.weather_coordinator.EXTRA_SOURCE_TIMEOUT", 0.2),
        patch(f"{PKG}.weather_coordinator.WEATHER_SOURCE_TIMEOUT", 0.4),
        patch(f"{PKG}.syke_coordinator.SYKE_TIMEOUT", 3),
    ):
        yield


async def _setup(hass: HomeAssistant, entry) -> float:
    entry.add_to_hass(hass)
    start = time.monotonic()
    assert await hass.config_entries.async_setup(entry.entry_id)
    took = time.monotonic() - start
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return took


def _state(hass: HomeAssistant, name: str) -> str:
    return hass.states.get(f"sensor.mokki_{name}").state


async def test_hanging_extra_sources(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """SMHI, the Estonian service and SYKE hang: vessels and FMI data still come."""
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    for parameter in (1, 5, 12):
        aioclient_mock.get(f"{SMHI}/{parameter}/{SMHI_FILE}", side_effect=_hang)
    aioclient_mock.get(
        "https://www.ilmateenistus.ee/ilma_andmed/xml/observations.php", side_effect=_hang
    )
    aioclient_mock.get(OPEN311, side_effect=_hang)
    for table in ("LampoPintavesi", "Paikka"):
        aioclient_mock.get(f"{HYDRO}/{table}", side_effect=_hang)
    mock_traficom(aioclient_mock)
    mock_fmi(aioclient_mock)

    assert await _setup(hass, config_entry) < 2.5
    assert _state(hass, "nearest_vessel") == "Viking Grace"
    assert float(_state(hass, "water_level")) == 23.0
    assert _state(hass, "cyanobacteria") == "unavailable"
    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_hanging_vessel_details(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """Positions come without the names, and the details are left alone for a while."""
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    for mmsi in (230629000, 276001000, 265000000):
        aioclient_mock.get(f"{BASE}/vessels/{mmsi}", side_effect=_hang)
    mock_syke(aioclient_mock)
    mock_smhi(aioclient_mock)
    mock_ilmateenistus(aioclient_mock)
    mock_traficom(aioclient_mock)
    mock_fmi(aioclient_mock)
    await _setup(hass, config_entry)
    assert _state(hass, "vessels_in_range") == "2"
    assert _state(hass, "nearest_vessel") == "MMSI 230629000"

    def asked() -> int:
        return sum("/vessels/" in str(call[1]) for call in aioclient_mock.mock_calls)

    before = asked()
    ais = config_entry.runtime_data.ais
    await ais.async_refresh()
    assert asked() == before
    ais._metadata_retry.clear()  # the pause is over
    await ais.async_refresh()
    assert asked() > before


@pytest.mark.parametrize("down", ["ais", "fmi"])
async def test_one_main_source_down(
    hass: HomeAssistant, config_entry, aioclient_mock, down: str
) -> None:
    """The other main source works, and the failed one comes back by itself."""
    if down == "ais":
        aioclient_mock.get(f"{BASE}/locations", status=503)
        mock_syke(aioclient_mock)
        mock_smhi(aioclient_mock)
        mock_ilmateenistus(aioclient_mock)
        mock_traficom(aioclient_mock)
        mock_fmi(aioclient_mock)
    else:
        mock_other_sources(aioclient_mock)
        aioclient_mock.get(WFS, status=503)
    await _setup(hass, config_entry)
    dead, alive = ("nearest_vessel", "water_level") if down == "ais" else ("water_level",) * 2
    if down == "fmi":
        alive = "nearest_vessel"
    assert _state(hass, dead) == "unavailable"
    assert _state(hass, alive) not in ("unavailable", "unknown")

    aioclient_mock.clear_requests()
    mock_other_sources(aioclient_mock)
    mock_fmi(aioclient_mock)
    async_fire_time_changed(hass, dt_util.utcnow() + FIRST_RETRY + timedelta(seconds=5))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass, dead) not in ("unavailable", "unknown")


async def test_hanging_main_source(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """Setup goes on without an answer from the vessel service."""
    aioclient_mock.get(f"{BASE}/locations", side_effect=_hang)
    mock_syke(aioclient_mock)
    mock_smhi(aioclient_mock)
    mock_ilmateenistus(aioclient_mock)
    mock_traficom(aioclient_mock)
    mock_fmi(aioclient_mock)
    assert await _setup(hass, config_entry) < 2.5
    assert _state(hass, "nearest_vessel") == "unavailable"
    assert hass.states.get("binary_sensor.mokki_vessel_in_alert_zone").state == "unavailable"
    assert float(_state(hass, "water_level")) == 23.0
    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_nonsense_from_extra_source(
    hass: HomeAssistant, config_entry, aioclient_mock
) -> None:
    """An answer of the wrong form from one source does not take the FMI data down."""
    mock_other_sources(aioclient_mock)
    mock_fmi(aioclient_mock)
    await _setup(hass, config_entry)
    weather = config_entry.runtime_data.weather
    with patch.object(weather.fetcher.smhi, "async_observations", side_effect=AttributeError("x")):
        await weather.async_refresh()
    assert weather.last_update_success
    assert weather.data.errors == ["smhi"]
    assert weather.data.sea_level_cm == 23.0


async def test_wait_grows_after_failures(hass: HomeAssistant, config_entry, mock_api) -> None:
    """A source that is down is asked less and less often, and normally again afterwards."""
    await _setup(hass, config_entry)
    syke = config_entry.runtime_data.syke
    normal = syke.update_interval
    minutes = []
    with patch.object(syke, "_async_fetch", side_effect=TimeoutError):
        for _ in range(8):
            await syke.async_refresh()
            minutes.append(syke.update_interval.total_seconds() / 60)
    assert minutes == [1, 2, 4, 8, 16, 32, 60, 60]
    await syke.async_refresh()
    assert syke.update_interval == normal


async def test_smhi_keeps_what_works(hass: HomeAssistant, aioclient_mock) -> None:
    """A parameter that failed is asked again next time, the others come from the cache."""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    mock_smhi(aioclient_mock)
    client = SmhiClient(async_get_clientsession(hass))
    real = client._get

    async def _one_bad(parameter: int):
        if parameter == 12:
            return None  # not the expected form
        return await real(parameter)

    with patch.object(client, "_get", side_effect=_one_bad):
        assert await client.async_observations()
    assert set(client._cache) == {1, 5}
    calls = len(aioclient_mock.mock_calls)
    await client.async_observations()
    assert len(aioclient_mock.mock_calls) == calls + 1
    assert set(client._cache) == {1, 5, 12}


async def test_many_vessels_in_one_request(hass: HomeAssistant, aioclient_mock) -> None:
    """Details of many vessels come from the list; only those not on it are asked alone."""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    wanted = list(range(230000000, 230000012))
    listed = [{"mmsi": m, "name": f"SHIP {m}"} for m in wanted[:-1]]
    listed += [{"mmsi": 1, "name": "OTHER"}]
    aioclient_mock.get(f"{BASE}/vessels", json=listed)
    aioclient_mock.get(f"{BASE}/vessels/{wanted[-1]}", status=404)
    client = DigitrafficAisClient(async_get_clientsession(hass))
    found = await client.async_get_vessels(wanted)
    assert set(found) == set(wanted)
    assert found[wanted[0]].name == f"SHIP {wanted[0]}"
    assert found[wanted[-1]] is None
    assert len(aioclient_mock.mock_calls) == 2


def test_odd_position_is_skipped() -> None:
    """One broken record does not lose the other vessels."""
    good = load("locations.json")["features"][0]
    assert parse_location(good)
    for change in (
        {"geometry": {"coordinates": [None, 60.1]}},
        {"properties": None, "mmsi": 1},
        {"properties": {**good["properties"], "timestampExternal": 10**20}},
    ):
        assert parse_location({**good, **change}) is None
