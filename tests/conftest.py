"""Fixtures for Baltic Marine tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
from pathlib import Path

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import CONF_ALERT_RADIUS, CONF_RADIUS, DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://meri.digitraffic.fi/api/ais/v1"
WFS = "https://opendata.fmi.fi/wfs"
HOME = {CONF_LATITUDE: 60.15, CONF_LONGITUDE: 24.98}


def load(name: str) -> dict:
    """Load a JSON fixture."""
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in all tests."""
    return


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A config entry for a cottage pier."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Mökki",
        unique_id="60.1500_24.9800",
        data={CONF_NAME: "Mökki", **HOME, CONF_RADIUS: 10.0, CONF_ALERT_RADIUS: 2.0},
    )


@pytest.fixture
def mock_api(aioclient_mock):
    """Mock Digitraffic endpoints."""
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    mock_fmi(aioclient_mock)
    return aioclient_mock


def wfs_simple(rows: list[tuple[float, float, int, str, float]]) -> str:
    """Build an FMI simple-feature response.

    rows: (lat, lon, hour_offset_from_now, parameter, value)
    """
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    members = []
    for i, (lat, lon, hours, name, value) in enumerate(rows):
        ts = (now + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        members.append(
            f"""<wfs:member><BsWfs:BsWfsElement gml:id="BsWfsElement.1.{i}">
<BsWfs:Location><gml:Point gml:id="P{i}" srsDimension="2"
 srsName="http://www.opengis.net/def/crs/EPSG/0/4258"><gml:pos>{lat} {lon} </gml:pos>
</gml:Point></BsWfs:Location><BsWfs:Time>{ts}</BsWfs:Time>
<BsWfs:ParameterName>{name}</BsWfs:ParameterName>
<BsWfs:ParameterValue>{value}</BsWfs:ParameterValue></BsWfs:BsWfsElement></wfs:member>"""
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" '
        'xmlns:gml="http://www.opengis.net/gml/3.2" '
        'xmlns:BsWfs="http://xml.fmi.fi/schema/wfs/2.0">'
        + "".join(members)
        + "</wfs:FeatureCollection>"
    )


# Helsinki mareograph ~0.8 km from home, Kemi far away
MAREOGRAPH = wfs_simple(
    [
        (60.15360, 24.95622, -1, "WATLEV", 150.0),
        (60.15360, 24.95622, 0, "WATLEV", 230.0),
        (60.15360, 24.95622, 0, "TW_PT1H_AVG", 4.2),
        (65.67, 24.52, 0, "WATLEV", -300.0),
        (65.67, 24.52, 0, "TW_PT1H_AVG", 1.0),
    ]
)
WAVES = wfs_simple(
    [
        (60.12, 25.00, 0, "WaveHs", 0.3),
        (60.12, 25.00, 0, "WTP", 4.0),
        (60.12, 25.00, 0, "ModalWDi", 200.0),
        (60.12, 25.00, 0, "TWATER", "NaN"),
        (59.25, 21.0, 0, "WaveHs", 2.5),
    ]
)
SEA_LEVEL_FC = wfs_simple([(60.15, 24.98, h, "SeaLevel", 20.0 + 5 * h) for h in range(0, 30)])
WAVE_FC = wfs_simple(
    [(60.15, 24.98, h, "SigWaveHeight", 0.4 if h < 3 else 1.2) for h in range(0, 24)]
)
WEATHER_FC = wfs_simple(
    [
        (60.15, 24.98, h, p, v)
        for h in range(0, 24)
        for p, v in (
            ("WindSpeedMS", 4.0 if h < 3 else 8.0),
            ("WindGust", 7.0 if h < 3 else 12.0),
            ("WindDirection", 225.0),
            ("Temperature", -2.0),
        )
    ]
)


def mock_fmi(aioclient_mock, **overrides) -> None:
    """Register FMI WFS responses by stored query."""
    responses = {
        "fmi::observations::mareograph::simple": MAREOGRAPH,
        "fmi::observations::wave::simple": WAVES,
        "fmi::forecast::sealevel::point::simple": SEA_LEVEL_FC,
        "fmi::forecast::wam::point::simple": WAVE_FC,
        "fmi::forecast::harmonie::surface::point::simple": WEATHER_FC,
        **overrides,
    }
    for query, body in responses.items():
        if isinstance(body, int):
            aioclient_mock.get(WFS, params={"storedquery_id": query}, status=body)
        else:
            aioclient_mock.get(WFS, params={"storedquery_id": query}, text=body)
