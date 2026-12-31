"""Fixtures for Baltic Marine tests."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import functools
import importlib
import json
from pathlib import Path

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.baltic_marine.const import CONF_ALERT_RADIUS, CONF_RADIUS, DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://meri.digitraffic.fi/api/ais/v1"
WFS = "https://opendata.fmi.fi/wfs"
OPEN311 = "https://rajapinnat.ymparisto.fi/api/kansalaishavainnot/1.0/requests.json"
HYDRO = "https://rajapinnat.ymparisto.fi/api/Hydrologiarajapinta/1.2/odata"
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


def mock_other_sources(aioclient_mock) -> None:
    """Register every source but FMI."""
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    mock_syke(aioclient_mock)
    mock_smhi(aioclient_mock)
    mock_ilmateenistus(aioclient_mock)
    mock_traficom(aioclient_mock)


@pytest.fixture
def mock_api(aioclient_mock):
    """Mock the endpoints of all sources."""
    mock_other_sources(aioclient_mock)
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


def _ago(hours: float) -> str:
    return (datetime.now(UTC) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def algae_records() -> list[dict]:
    """Open311 algae observations: two near home, one far away, one invalid."""
    base = {"service_code": "algaebloom_service_code_201808151546171", "status": "valid"}
    return [
        {
            **base,
            "service_request_id": 1,
            "lat": 60.166,
            "long": 24.898,
            "requested_datetime": _ago(30),
            "address": "Hietaniemi",
            "attributes": {
                "algaebloom_singlevaluelist_201808151546174": "3",
                "additionalinfo": "Ei kannata uida",
            },
        },
        {
            **base,
            "service_request_id": 2,
            "lat": 60.152,
            "long": 24.99,
            "requested_datetime": _ago(5),
            "address": "Mökkiranta",
            "attributes": {"algaebloom_singlevaluelist_201808151546174": "2"},
        },
        {
            **base,
            "service_request_id": 3,
            "lat": 61.5,
            "long": 23.8,
            "requested_datetime": _ago(5),
            "attributes": {"algaebloom_singlevaluelist_201808151546174": "4"},
        },
        {
            **base,
            "service_request_id": 4,
            "lat": 60.15,
            "long": 24.98,
            "status": "invalid",
            "requested_datetime": _ago(5),
            "attributes": {"algaebloom_singlevaluelist_201808151546174": "4"},
        },
    ]


def mock_syke(aioclient_mock, algae=None, temp_status: int | None = None) -> None:
    """Register SYKE responses."""
    aioclient_mock.get(OPEN311, json=algae if algae is not None else algae_records())
    if temp_status:
        aioclient_mock.get(f"{HYDRO}/LampoPintavesi", status=temp_status)
    else:
        aioclient_mock.get(
            f"{HYDRO}/LampoPintavesi",
            json={
                "value": [
                    {"Paikka_Id": 11, "Aika": _ago(30)[:-1], "Arvo": 3.1},
                    {"Paikka_Id": 11, "Aika": _ago(6)[:-1], "Arvo": 3.4},
                    {"Paikka_Id": 22, "Aika": _ago(6)[:-1], "Arvo": 9.9},
                ]
            },
        )
    aioclient_mock.get(
        f"{HYDRO}/Paikka",
        json={
            "value": [
                {
                    "Paikka_Id": 11,
                    "Nimi": "Vantaanjoki, Pitkäkoski",
                    "KoordErTmPohj": 6676000,
                    "KoordErTmIta": 388000,
                },
                {
                    "Paikka_Id": 22,
                    "Nimi": "Oulujärvi",
                    "JarviNimi": "Oulujärvi",
                    "KoordErTmPohj": 7130000,
                    "KoordErTmIta": 530000,
                },
            ]
        },
    )
    # Lake water level (cm in the station's system) and its N2000 correction
    aioclient_mock.get(
        f"{HYDRO}/Vedenkorkeus",
        json={
            "value": [
                {"Paikka_Id": 22, "Aika": _ago(24 * 8)[:-1], "Arvo": 12210},
                {"Paikka_Id": 22, "Aika": _ago(24 * 2)[:-1], "Arvo": 12218},
                {"Paikka_Id": 22, "Aika": _ago(24)[:-1], "Arvo": 12220},
            ]
        },
    )
    aioclient_mock.get(
        f"{HYDRO}/VedenkTasoTieto",
        json={"value": [{"TasoKoordinaatisto": "N2000", "Tasokorjaus": 15}]},
    )


SMHI = "https://opendata-download-ocobs.smhi.se/api/version/1.0/parameter"


def smhi_station_set(value: float, ago_h: float = 1) -> dict:
    """SMHI station-set response with one station (Umeå area)."""
    ms = int((datetime.now(UTC) - timedelta(hours=ago_h)).timestamp() * 1000)
    return {
        "station": [
            {
                "key": "2224",
                "name": "Holmsund",
                "latitude": 63.6833,
                "longitude": 20.35,
                "value": [{"date": ms - 3600000, "value": value - 1}, {"date": ms, "value": value}],
            }
        ]
    }


def mock_smhi(aioclient_mock, status: int | None = None) -> None:
    """Register SMHI ocobs responses (parameters 12, 5, 1)."""
    for parameter, value in ((12, -14.0), (5, 2.5), (1, 0.4)):
        url = f"{SMHI}/{parameter}/station-set/all/period/latest-day/data.json"
        if status:
            aioclient_mock.get(url, status=status)
        else:
            aioclient_mock.get(url, json=smhi_station_set(value))


ILMATEENISTUS = "https://www.ilmateenistus.ee/ilma_andmed/xml/observations.php"


def ilmateenistus_xml(ago_h: float = 0.5) -> str:
    """Ilmateenistus observations.php with a sea, an inland and a weather station."""
    ts = int((datetime.now(UTC) - timedelta(hours=ago_h)).timestamp())
    empty = "".join(
        f"<{t}></{t}>" for t in ("phenomenon", "visibility", "precipitations", "uvindex")
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<observations timestamp="{ts}">
<station><name>Pirita</name><wmocode>86094</wmocode><longitude>24.8207555</longitude>
<latitude>59.4688416</latitude>{empty}<airtemperature>2.3</airtemperature>
<waterlevel></waterlevel><waterlevel_eh2000>17</waterlevel_eh2000>
<watertemperature>3.9</watertemperature></station>
<station><name>Tartu</name><wmocode></wmocode><longitude>26.7262</longitude>
<latitude>58.38</latitude>{empty}<waterlevel_eh2000>3100</waterlevel_eh2000>
<watertemperature>1.1</watertemperature></station>
<station><name>Tallinn-Harku</name><wmocode>26038</wmocode><longitude>24.6025</longitude>
<latitude>59.3980</latitude>{empty}<airtemperature>1.0</airtemperature>
<waterlevel_eh2000></waterlevel_eh2000><watertemperature></watertemperature></station>
</observations>"""


def mock_ilmateenistus(aioclient_mock, status: int | None = None) -> None:
    """Register the Ilmateenistus observations feed."""
    if status:
        aioclient_mock.get(ILMATEENISTUS, status=status)
    else:
        aioclient_mock.get(ILMATEENISTUS, text=ilmateenistus_xml())


TRAFICOM = "https://julkinen.traficom.fi/inspirepalvelu/avoin/wfs"


def mock_traficom(aioclient_mock, status: int = 200, **layers) -> None:
    """Register the three warning layers; p, l and a replace the saved answers."""
    for layer in "pla":
        aioclient_mock.get(
            TRAFICOM,
            params={"typeNames": f"avoin:navigational_warnings_{layer}"},
            status=status,
            json=layers.get(layer) or load(f"traficom_{layer}.json"),
        )


# Slow parsing that must run in an executor thread, never in Home Assistant's event loop.
# Add every new parser here as "module used from.function".
PARSERS = [
    "custom_components.baltic_marine.api.fmi.parse_simple",
    "custom_components.baltic_marine.api.ilmateenistus.parse_observations",
    "custom_components.baltic_marine.api.smhi.parse_station_set",
    "custom_components.baltic_marine.api.traficom.parse_warnings",
    "custom_components.baltic_marine.warnings_coordinator.nearby_warnings",
    "custom_components.baltic_marine.markers.marker_with_arrow",
]


def _only_outside_event_loop(func, name):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return func(*args, **kwargs)
        raise AssertionError(f"{name} ran in the event loop; use an executor job")

    return wrapper


@pytest.fixture(autouse=True)
def no_parsing_in_event_loop(monkeypatch):
    """Fail every test in which a parser blocks the event loop."""
    for name in PARSERS:
        module, _, attribute = name.rpartition(".")
        owner = importlib.import_module(module)
        guarded = _only_outside_event_loop(getattr(owner, attribute), name)
        monkeypatch.setattr(owner, attribute, guarded)


@pytest.fixture(autouse=True)
def no_response_decoding_in_event_loop(monkeypatch):
    """Fail every test that decodes a response with response.text() or response.json().

    Both run in the event loop: read the bytes and decode them in an executor job.
    """

    async def fail(*args, **kwargs):
        raise AssertionError("response decoded in the event loop; use response.read()")

    monkeypatch.setattr(AiohttpClientMockResponse, "text", fail)
    monkeypatch.setattr(AiohttpClientMockResponse, "json", fail)
