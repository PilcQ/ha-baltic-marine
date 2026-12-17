"""Tests for SYKE data."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.baltic_marine.api.syke import AlgaeLevel, parse_algae
from custom_components.baltic_marine.geo import tm35fin_to_wgs84

from .conftest import BASE, algae_records, load, mock_fmi, mock_ilmateenistus, mock_smhi, mock_syke


def test_tm35fin() -> None:
    """TM35FIN converts to WGS84 (Helsinki, central meridian)."""
    lat, lon = tm35fin_to_wgs84(6672000, 385800)
    assert abs(lat - 60.1689) < 0.001
    assert abs(lon - 24.9419) < 0.001
    assert tm35fin_to_wgs84(7000000, 500000)[1] == 27.0


def test_parse_algae() -> None:
    """Only valid observations inside the radius are kept, newest first."""
    obs = parse_algae(algae_records(), 60.15, 24.98, 20)
    assert [o.id for o in obs] == ["2", "1"]
    assert obs[0].level is AlgaeLevel.LITTLE
    assert obs[1].level is AlgaeLevel.ABUNDANT
    assert obs[1].note == "Ei kannata uida"


async def _setup(hass, config_entry, aioclient_mock, **syke) -> None:
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    mock_fmi(aioclient_mock)
    mock_smhi(aioclient_mock)
    mock_ilmateenistus(aioclient_mock)
    mock_syke(aioclient_mock, **syke)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


async def test_syke_sensors(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """Algae and water temperature sensors."""
    await _setup(hass, config_entry, aioclient_mock)
    algae = hass.states.get("sensor.mokki_cyanobacteria")
    assert algae.state == "abundant"
    assert algae.attributes["observation_count"] == 2
    assert algae.attributes["nearest"]["place"] == "Mökkiranta"
    temp = hass.states.get("sensor.mokki_surface_water_temperature")
    assert float(temp.state) == 3.4
    assert temp.attributes["station"] == "Vantaanjoki, Pitkäkoski"
    assert temp.attributes["station_distance_km"] < 10


async def test_syke_no_observations(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """Winter: no algae observations; hydrology down only blanks temperature."""
    await _setup(hass, config_entry, aioclient_mock, algae=[], temp_status=500)
    assert hass.states.get("sensor.mokki_cyanobacteria").state == "no_observations"
    assert hass.states.get("sensor.mokki_surface_water_temperature").state == "unknown"


async def test_syke_down_does_not_block(hass: HomeAssistant, config_entry, aioclient_mock) -> None:
    """SYKE fully down: the rest of the integration still loads."""
    from .conftest import HYDRO, OPEN311

    aioclient_mock.get(OPEN311, status=503)
    aioclient_mock.get(f"{HYDRO}/LampoPintavesi", status=503)
    aioclient_mock.get(f"{HYDRO}/Paikka", status=503)  # lake stations down too
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    mock_fmi(aioclient_mock)
    mock_smhi(aioclient_mock)
    mock_ilmateenistus(aioclient_mock)
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.mokki_cyanobacteria").state == "unavailable"
    assert hass.states.get("sensor.mokki_nearest_vessel").state == "Viking Grace"
