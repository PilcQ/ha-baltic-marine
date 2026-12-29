"""Async client for the Finnish Meteorological Institute (FMI) open data WFS.

Docs: https://en.ilmatieteenlaitos.fi/open-data-manual
Licence: CC BY 4.0 (Finnish Meteorological Institute)

All queries use the "simple feature" format: one BsWfsElement per
(location, time, parameter) with the station position in gml:pos. We use the
position to pick the station nearest to the user, so no station list needs to
be hard-coded.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import logging
import math
import re
from typing import Any
import xml.etree.ElementTree as ET

import aiohttp

from ..geo import haversine_km

_LOGGER = logging.getLogger(__name__)

WFS_URL = "https://opendata.fmi.fi/wfs"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)

Q_MAREOGRAPH_OBS = "fmi::observations::mareograph::simple"
Q_WAVE_OBS = "fmi::observations::wave::simple"
Q_SEALEVEL_FORECAST = "fmi::forecast::sealevel::point::simple"
Q_SEALEVEL_FORECAST_FALLBACK = "fmi::forecast::oaas::sealevel::point::simple"
Q_WAVE_FORECAST = "fmi::forecast::wam::point::simple"
Q_WEATHER_FORECAST = "fmi::forecast::harmonie::surface::point::simple"

# Parameters
P_SEA_LEVEL_MM = "WATLEV"  # mm, relative to theoretical mean water
P_WATER_TEMP_MAREO = "TW_PT1H_AVG"  # °C
P_WAVE_HS = "WaveHs"  # m
P_WAVE_DIR = "ModalWDi"  # deg
P_WAVE_PERIOD = "WTP"  # s
P_WATER_TEMP_BUOY = "TWATER"  # °C
P_SEA_LEVEL_FC_CM = "SeaLevel"  # cm, relative to theoretical mean water
P_SIG_WAVE_HEIGHT = "SigWaveHeight"  # m
P_WIND_SPEED = "WindSpeedMS"
P_WIND_GUST = "WindGust"
P_WIND_DIR = "WindDirection"
P_AIR_TEMP = "Temperature"


class FmiError(Exception):
    """FMI request failed."""


@dataclass(slots=True)
class Series:
    """Time series of one parameter at one location."""

    latitude: float
    longitude: float
    values: dict[str, list[tuple[datetime, float]]] = field(
        default_factory=lambda: defaultdict(list)
    )
    name: str | None = None
    source: str = "FMI"

    def latest(self, param: str) -> tuple[datetime, float] | None:
        """Newest non-NaN value of a parameter."""
        points = self.values.get(param) or []
        return points[-1] if points else None

    def at_or_after(self, param: str, when: datetime) -> tuple[datetime, float] | None:
        """First value at/after a time (for 'current' forecast values)."""
        return next(((t, v) for t, v in self.values.get(param, []) if t >= when), None)

    def between(self, param: str, start: datetime, end: datetime) -> list[tuple[datetime, float]]:
        """Values inside a time window."""
        return [(t, v) for t, v in self.values.get(param, []) if start <= t <= end]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_simple(xml_text: str) -> list[Series]:
    """Parse a WFS simple feature response into one Series per location."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as err:
        raise FmiError(f"Invalid XML from FMI: {err}") from err
    if _local(root.tag) == "ExceptionReport":
        # The text of the report can repeat the requested coordinates: hide them
        text = " ".join(t.strip() for t in root.itertext() if t.strip())
        text = re.sub(r"-?\d+\.\d+", "x", text)
        raise FmiError(f"FMI exception: {text[:200]}")

    by_pos: dict[tuple[float, float], Series] = {}
    for element in root.iter():
        if _local(element.tag) != "BsWfsElement":
            continue
        pos = time = name = value = None
        for child in element.iter():
            tag = _local(child.tag)
            if tag == "pos" and child.text:
                pos = child.text
            elif tag == "Time":
                time = child.text
            elif tag == "ParameterName":
                name = child.text
            elif tag == "ParameterValue":
                value = child.text
        if not (pos and time and name and value):
            continue
        try:
            lat, lon = (float(x) for x in pos.split()[:2])
            number = float(value)
            ts = datetime.fromisoformat(time.replace("Z", "+00:00"))
        except ValueError:
            continue
        if math.isnan(number):
            continue
        key = (round(lat, 5), round(lon, 5))
        series = by_pos.setdefault(key, Series(latitude=lat, longitude=lon))
        series.values[name].append((ts, number))

    for series in by_pos.values():
        for points in series.values.values():
            points.sort(key=lambda p: p[0])
    return list(by_pos.values())


def nearest(
    series: list[Series], latitude: float, longitude: float, required: str | None = None
) -> tuple[Series, float] | None:
    """Return the series nearest to a point (optionally having a parameter)."""
    best: tuple[Series, float] | None = None
    for s in series:
        if required and not s.values.get(required):
            continue
        d = haversine_km(latitude, longitude, s.latitude, s.longitude)
        if best is None or d < best[1]:
            best = (s, d)
    return best


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


class FmiClient:
    """Minimal FMI WFS client for marine data."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Init with a shared aiohttp session."""
        self._session = session

    async def _query(self, query_id: str, **params: Any) -> list[Series]:
        query = {
            "service": "WFS",
            "version": "2.0.0",
            "request": "getFeature",
            "storedquery_id": query_id,
            **{k: v for k, v in params.items() if v is not None},
        }
        try:
            async with self._session.get(WFS_URL, params=query, timeout=REQUEST_TIMEOUT) as resp:
                text = await asyncio.to_thread((await resp.read()).decode, resp.charset or "utf-8")
                if resp.status >= 400:
                    raise FmiError(f"FMI returned HTTP {resp.status} for {query_id}")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FmiError(type(err).__name__) from None
        return await asyncio.to_thread(parse_simple, text)

    async def async_mareograph_observations(self, hours: int = 3) -> list[Series]:
        """Sea level and water temperature from all FMI mareographs."""
        now = datetime.now(UTC)
        return await self._query(
            Q_MAREOGRAPH_OBS,
            starttime=_iso(now - timedelta(hours=hours)),
            endtime=_iso(now),
            parameters=f"{P_SEA_LEVEL_MM},{P_WATER_TEMP_MAREO}",
        )

    async def async_wave_observations(self, hours: int = 3) -> list[Series]:
        """Wave height and water temperature from all FMI wave buoys."""
        now = datetime.now(UTC)
        return await self._query(
            Q_WAVE_OBS,
            starttime=_iso(now - timedelta(hours=hours)),
            endtime=_iso(now),
            parameters=f"{P_WAVE_HS},{P_WAVE_DIR},{P_WAVE_PERIOD},{P_WATER_TEMP_BUOY}",
        )

    async def async_sea_level_forecast(
        self, latitude: float, longitude: float, hours: int = 48
    ) -> list[Series]:
        """Sea level forecast (cm vs. theoretical mean water) at a point."""
        now = datetime.now(UTC)
        args = {
            "latlon": f"{latitude:.4f},{longitude:.4f}",
            "starttime": _iso(now - timedelta(minutes=30)),
            "endtime": _iso(now + timedelta(hours=hours)),
            "timestep": 60,
        }
        try:
            return await self._query(Q_SEALEVEL_FORECAST, parameters=P_SEA_LEVEL_FC_CM, **args)
        except FmiError as err:
            _LOGGER.debug("Sea level forecast failed (%s), trying OAAS model", err)
            return await self._query(Q_SEALEVEL_FORECAST_FALLBACK, **args)

    async def async_wave_forecast(
        self, latitude: float, longitude: float, hours: int = 24
    ) -> list[Series]:
        """WAM significant wave height forecast at a point (sea points only)."""
        now = datetime.now(UTC)
        return await self._query(
            Q_WAVE_FORECAST,
            latlon=f"{latitude:.4f},{longitude:.4f}",
            starttime=_iso(now - timedelta(minutes=30)),
            endtime=_iso(now + timedelta(hours=hours)),
            timestep=60,
            parameters=P_SIG_WAVE_HEIGHT,
        )

    async def async_weather_forecast(
        self, latitude: float, longitude: float, hours: int = 24
    ) -> list[Series]:
        """Harmonie wind and temperature forecast at a point."""
        now = datetime.now(UTC)
        return await self._query(
            Q_WEATHER_FORECAST,
            latlon=f"{latitude:.4f},{longitude:.4f}",
            starttime=_iso(now - timedelta(minutes=30)),
            endtime=_iso(now + timedelta(hours=hours)),
            timestep=60,
            parameters=f"{P_WIND_SPEED},{P_WIND_GUST},{P_WIND_DIR},{P_AIR_TEMP}",
        )
