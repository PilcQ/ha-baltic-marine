"""Async client for Estonian coastal observations (Keskkonnaagentuur / Ilmateenistus).

Feed: https://www.ilmateenistus.ee/ilma_andmed/xml/observations.php
(one XML document with the latest hourly observation of every station)

Only sea stations are used; the feed also has inland river and lake stations
that report water temperature, which must never win the "nearest station"
pick for a coastal home. Values are normalised to the parameters used
elsewhere in this integration:

* sea level: ``waterlevel_eh2000`` (cm vs. EH2000) -> ``WATLEV_EH2000`` in mm.
  EH2000 is a height system, not the theoretical mean water used by FMI and
  SMHI, so it is kept as a separate parameter and the datum is shown.
* water temperature: ``watertemperature`` -> ``TW_PT1H_AVG`` (°C)
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import logging
import math
import xml.etree.ElementTree as ET

import aiohttp

from .fmi import P_WATER_TEMP_MAREO, Series

_LOGGER = logging.getLogger(__name__)

URL = "https://www.ilmateenistus.ee/ilma_andmed/xml/observations.php"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
SOURCE = "Ilmateenistus"
CACHE_TTL = timedelta(minutes=30)
MAX_AGE = timedelta(hours=3)

P_SEA_LEVEL_EH2000_MM = "WATLEV_EH2000"
DATUM_EH2000 = "EH2000"

# Coastal sea level / sea temperature stations (name prefixes, lower case)
SEA_STATIONS = (
    "dirhami",
    "haapsalu",
    "heltermaa",
    "kunda",
    "kõrgessaare",
    "loksa",
    "mõntu",
    "narva-jõesuu",
    "paldiski",
    "pirita",
    "pärnu",
    "ristna",
    "roomassaare",
    "ruhnu",
    "sillamäe",
    "tallinn",
    "virtsu",
)


class IlmateenistusError(Exception):
    """Ilmateenistus request failed."""


def is_sea_station(name: str | None) -> bool:
    """True for a coastal sea station."""
    return bool(name) and name.strip().lower().startswith(SEA_STATIONS)


def _number(el: ET.Element, tag: str) -> float | None:
    text = (el.findtext(tag) or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return None if math.isnan(value) else value


def parse_observations(text: str, now: datetime | None = None) -> list[Series]:
    """Parse observations.php XML into Series (sea stations only)."""
    now = now or datetime.now(UTC)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as err:
        raise IlmateenistusError(f"invalid XML: {err}") from err
    try:
        ts = datetime.fromtimestamp(int(root.get("timestamp", "")), UTC)
    except ValueError:
        ts = now
    if now - ts > MAX_AGE:
        return []
    out: list[Series] = []
    for station in root.iter("station"):
        name = (station.findtext("name") or "").strip()
        if not is_sea_station(name):
            continue
        lat = _number(station, "latitude")
        lon = _number(station, "longitude")
        if lat is None or lon is None:
            continue
        series = Series(latitude=lat, longitude=lon, name=name, source=SOURCE)
        if (level := _number(station, "waterlevel_eh2000")) is not None:
            series.values[P_SEA_LEVEL_EH2000_MM] = [(ts, round(level * 10, 1))]
        if (temp := _number(station, "watertemperature")) is not None:
            series.values[P_WATER_TEMP_MAREO] = [(ts, temp)]
        if series.values:
            out.append(series)
    return out


class IlmateenistusClient:
    """Estonian coastal observations, cached for ``CACHE_TTL``."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Init with a shared aiohttp session."""
        self._session = session
        self._cache: tuple[datetime, list[Series]] | None = None

    async def async_observations(self) -> list[Series]:
        """Sea level and water temperature from Estonian sea stations."""
        now = datetime.now(UTC)
        if self._cache and now - self._cache[0] < CACHE_TTL:
            return self._cache[1]
        try:
            async with self._session.get(URL, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status >= 400:
                    raise IlmateenistusError(f"Ilmateenistus returned HTTP {resp.status}")
                text = await asyncio.to_thread((await resp.read()).decode, resp.charset or "utf-8")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise IlmateenistusError(type(err).__name__) from None
        series = await asyncio.to_thread(parse_observations, text, now)
        self._cache = (now, series)
        return series
