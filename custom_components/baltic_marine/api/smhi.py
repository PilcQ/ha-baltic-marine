"""Async client for SMHI (Sweden) oceanographic observations.

API: https://opendata-download-ocobs.smhi.se/api (docs: https://opendata.smhi.se/apidocs/ocobs/)
Licence: CC BY 4.0 (SMHI)

One request per parameter returns the last day of every station
(``station-set/all/period/latest-day``). Values are normalised to the FMI
conventions used elsewhere in this integration, so the weather coordinator
can pick the nearest station across both countries:

* sea level: parameter 12, cm relative to mean water (MVY) -> ``WATLEV`` in mm
* water temperature: parameter 5 -> ``TW_PT1H_AVG`` (°C)
* significant wave height: parameter 1 -> ``WaveHs`` (m)
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import json
import logging
import math
from typing import Any

import aiohttp

from .fmi import P_SEA_LEVEL_MM, P_WATER_TEMP_MAREO, P_WAVE_HS, Series

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://opendata-download-ocobs.smhi.se/api/version/1.0"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=20)
SOURCE = "SMHI"
# SMHI updates hourly; don't fetch more often than this
CACHE_TTL = timedelta(minutes=50)
MAX_AGE = timedelta(hours=6)

P_SEA_LEVEL_MW = 12  # Havsvattenstånd, RW timvärde (cm vs. mean water)
P_WATER_TEMP = 5  # Havstemperatur (°C)
P_WAVE_HEIGHT = 1  # Våghöjd, signifikant 30 min (m)

# SMHI parameter -> (normalised parameter, multiplier)
PARAMETERS: dict[int, tuple[str, float]] = {
    P_SEA_LEVEL_MW: (P_SEA_LEVEL_MM, 10.0),
    P_WATER_TEMP: (P_WATER_TEMP_MAREO, 1.0),
    P_WAVE_HEIGHT: (P_WAVE_HS, 1.0),
}


class SmhiError(Exception):
    """SMHI request failed."""


def parse_station_set(
    data: dict[str, Any], param: str, factor: float, now: datetime | None = None
) -> list[Series]:
    """Parse a station-set/all latest-day response into Series."""
    now = now or datetime.now(UTC)
    out: list[Series] = []
    for station in data.get("station") or []:
        try:
            lat = float(station["latitude"])
            lon = float(station["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        points: list[tuple[datetime, float]] = []
        for sample in station.get("value") or []:
            try:
                value = float(sample["value"])
                ts = datetime.fromtimestamp(int(sample["date"]) / 1000, UTC)
            except (KeyError, TypeError, ValueError):
                continue
            if math.isnan(value) or now - ts > MAX_AGE:
                continue
            points.append((ts, round(value * factor, 2)))
        if not points:
            continue
        points.sort(key=lambda p: p[0])
        series = Series(
            latitude=lat,
            longitude=lon,
            name=(station.get("name") or str(station.get("key") or "")).strip() or None,
            source=SOURCE,
        )
        series.values[param] = points
        out.append(series)
    return out


class SmhiClient:
    """SMHI ocean observations, each parameter cached for ``CACHE_TTL``."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Init with a shared aiohttp session."""
        self._session = session
        self._cache: dict[int, tuple[datetime, list[Series]]] = {}

    async def _get(self, parameter: int) -> dict[str, Any]:
        url = f"{BASE_URL}/parameter/{parameter}/station-set/all/period/latest-day/data.json"
        try:
            async with self._session.get(url, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status >= 400:
                    raise SmhiError(f"SMHI returned HTTP {resp.status} for parameter {parameter}")
                return await asyncio.to_thread(json.loads, await resp.read())
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise SmhiError(type(err).__name__) from None

    async def async_observations(self) -> list[Series]:
        """Sea level, water temperature and waves from all Swedish stations."""
        now = datetime.now(UTC)
        results = await asyncio.gather(*(self._parameter(p, now) for p in PARAMETERS))
        if all(series is None for series in results):
            raise SmhiError("all SMHI requests failed")
        return [s for series in results for s in series or []]

    async def _parameter(self, parameter: int, now: datetime) -> list[Series] | None:
        """One parameter from the cache or the API; None if it can't be read."""
        cached = self._cache.get(parameter)
        if cached and now - cached[0] < CACHE_TTL:
            return cached[1]
        try:
            data = await self._get(parameter)
            series = await asyncio.to_thread(parse_station_set, data, *PARAMETERS[parameter], now)
        except (AttributeError, SmhiError, TypeError) as err:
            _LOGGER.debug("SMHI parameter %s failed: %s", parameter, err)
            return cached[1] if cached and now - cached[0] < MAX_AGE else None
        self._cache[parameter] = (now, series)
        return series
