"""Async client for Finnish Environment Institute (SYKE) open data.

- Cyanobacteria (blue-green algae) observations: SYKE citizen/expert
  observation API (Open311), service "Sinilevätilanne". Includes the weekly
  national algae monitoring points and observations reported on vesi.fi and
  Järviwiki.
- Surface water temperature: SYKE hydrology OData API (LampoPintavesi).
- Lake water level: SYKE hydrology OData API (Vedenkorkeus, cm), converted to
  N2000 with the station's level correction (VedenkTasoTieto) when available.

Docs: https://www.syke.fi/en-US/Open_information/Open_web_services/Environmental_data_API
Licence: CC BY 4.0 (Finnish Environment Institute SYKE)
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
import json
import logging
from typing import Any

import aiohttp

from ..geo import haversine_km, tm35fin_to_wgs84

_LOGGER = logging.getLogger(__name__)

OPEN311_URL = "https://rajapinnat.ymparisto.fi/api/kansalaishavainnot/1.0/requests.json"
ALGAE_SERVICE_CODE = "algaebloom_service_code_201808151546171"
ALGAE_LEVEL_ATTRIBUTE = "algaebloom_singlevaluelist_201808151546174"
HYDROLOGY_URL = "https://rajapinnat.ymparisto.fi/api/Hydrologiarajapinta/1.2/odata"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=45)
STATION_BATCH = 25
MAX_PAGES = 20
WATER_LEVEL_QUANTITY = 1  # Suure_Id of water level stations
LAKE_STATIONS_TTL = timedelta(hours=24)
LAKE_LEVEL_TTL = timedelta(minutes=55)
LAKE_CANDIDATES = 3


class SykeError(Exception):
    """SYKE request failed."""


class AlgaeLevel(StrEnum):
    """Cyanobacteria amount, SYKE's four-step scale."""

    NONE = "none"
    LITTLE = "little"
    ABUNDANT = "abundant"
    VERY_ABUNDANT = "very_abundant"


# API value -> level. SYKE classes: 0 no algae, 1 some, 2 abundant, 3 very abundant;
# the Open311 attribute stores them as "1".."4".
ALGAE_CODES: dict[str, AlgaeLevel] = {
    "1": AlgaeLevel.NONE,
    "2": AlgaeLevel.LITTLE,
    "3": AlgaeLevel.ABUNDANT,
    "4": AlgaeLevel.VERY_ABUNDANT,
}
ALGAE_ORDER = list(AlgaeLevel)


@dataclass(slots=True)
class AlgaeObservation:
    """One cyanobacteria observation."""

    id: str
    latitude: float
    longitude: float
    level: AlgaeLevel
    time: datetime
    place: str | None
    note: str | None
    distance_km: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        """Attributes."""
        return {
            "level": self.level.value,
            "time": self.time.isoformat(),
            "place": self.place,
            "note": self.note,
            "distance_km": round(self.distance_km, 1),
            "latitude": round(self.latitude, 4),
            "longitude": round(self.longitude, 4),
        }


@dataclass(slots=True)
class WaterTemperature:
    """Surface water temperature at a SYKE station."""

    value: float
    time: datetime
    station: str
    latitude: float
    longitude: float
    distance_km: float


@dataclass(slots=True)
class LakeLevel:
    """Water level of a lake at a SYKE station."""

    value_cm: float  # in ``datum``
    datum: str  # "N2000" or "station" (the station's own height system)
    time: datetime
    station: str
    lake: str
    latitude: float
    longitude: float
    distance_km: float
    history: list[tuple[datetime, float]]  # daily values, oldest first

    def change_cm(self, days: int) -> float | None:
        """Change over ``days`` days (latest minus the value ``days`` earlier)."""
        target = self.time - timedelta(days=days)
        earlier = [v for t, v in self.history if t <= target + timedelta(hours=12)]
        return round(self.value_cm - earlier[-1], 1) if earlier else None


@dataclass(slots=True)
class _LakeStation:
    pid: int
    name: str
    lake: str
    latitude: float
    longitude: float


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)


def parse_algae(
    records: list[dict[str, Any]], latitude: float, longitude: float, radius_km: float
) -> list[AlgaeObservation]:
    """Parse Open311 records; keep those inside the radius, newest first."""
    out: list[AlgaeObservation] = []
    for rec in records:
        if rec.get("status") not in (None, "valid", "open"):
            continue
        attrs = rec.get("attributes") or {}
        level = ALGAE_CODES.get(str(attrs.get(ALGAE_LEVEL_ATTRIBUTE, "")).strip())
        ts = _parse_time(rec.get("requested_datetime"))
        try:
            lat, lon = float(rec["lat"]), float(rec["long"])
        except (KeyError, TypeError, ValueError):
            continue
        if level is None or ts is None:
            continue
        dist = haversine_km(latitude, longitude, lat, lon)
        if dist > radius_km:
            continue
        out.append(
            AlgaeObservation(
                id=str(rec.get("service_request_id")),
                latitude=lat,
                longitude=lon,
                level=level,
                time=ts,
                place=(rec.get("address") or None),
                note=(attrs.get("additionalinfo") or None),
                distance_km=dist,
            )
        )
    out.sort(key=lambda o: o.time, reverse=True)
    return out


class SykeClient:
    """SYKE API client."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Init with a shared aiohttp session."""
        self._session = session
        # Paikka_Id -> (name, lat, lon); stations never move
        self._stations: dict[int, tuple[str, float, float] | None] = {}
        self._lake_stations: tuple[datetime, list[_LakeStation]] | None = None
        self._level_corrections: dict[int, float | None] = {}
        self._lake_cache: dict[tuple[float, float, float], tuple[datetime, LakeLevel | None]] = {}

    async def _get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        try:
            async with self._session.get(url, params=params, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status >= 400:
                    raise SykeError(f"SYKE returned HTTP {resp.status}")
                return await asyncio.to_thread(json.loads, await resp.read())
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise SykeError(type(err).__name__) from None

    async def async_algae_observations(
        self, latitude: float, longitude: float, radius_km: float, days: int = 7
    ) -> list[AlgaeObservation]:
        """Cyanobacteria observations near a point in the last ``days`` days."""
        now = datetime.now(UTC)
        data = await self._get_json(
            OPEN311_URL,
            {
                "service_code": ALGAE_SERVICE_CODE,
                "extension": "true",
                "start_date": _iso(now - timedelta(days=days)),
                "end_date": _iso(now),
                "lat": f"{latitude:.5f}",
                "long": f"{longitude:.5f}",
                "radius": int(radius_km * 1000),
            },
        )
        if not isinstance(data, list):
            return []
        return parse_algae(data, latitude, longitude, radius_km)

    async def _odata_all(self, url: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Fetch all pages of an OData v3 query."""
        rows: list[dict[str, Any]] = []
        next_url: str | None = url
        next_params: dict[str, Any] | None = params
        for _ in range(MAX_PAGES):
            if not next_url:
                break
            data = await self._get_json(next_url, next_params)
            rows.extend(data.get("value", []))
            next_url = data.get("odata.nextLink") or data.get("@odata.nextLink")
            next_params = None
        return rows

    async def _ensure_stations(self, ids: list[int]) -> None:
        missing = [i for i in ids if i not in self._stations]
        for start in range(0, len(missing), STATION_BATCH):
            batch = missing[start : start + STATION_BATCH]
            rows = await self._odata_all(
                f"{HYDROLOGY_URL}/Paikka",
                {
                    "$filter": " or ".join(f"Paikka_Id eq {i}" for i in batch),
                    "$select": "Paikka_Id,Nimi,KoordErTmPohj,KoordErTmIta",
                },
            )
            found = set()
            for row in rows:
                pid = row.get("Paikka_Id")
                n, e = row.get("KoordErTmPohj"), row.get("KoordErTmIta")
                found.add(pid)
                if pid is None or not n or not e:
                    self._stations[pid] = None
                    continue
                lat, lon = tm35fin_to_wgs84(float(n), float(e))
                self._stations[pid] = (row.get("Nimi") or str(pid), lat, lon)
            for pid in set(batch) - found:
                self._stations[pid] = None

    async def async_water_temperature(
        self, latitude: float, longitude: float, max_km: float, days: int = 3
    ) -> WaterTemperature | None:
        """Latest surface water temperature from the nearest SYKE station."""
        since = (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
        rows = await self._odata_all(
            f"{HYDROLOGY_URL}/LampoPintavesi",
            {"$filter": f"Aika ge datetime'{since}'", "$select": "Paikka_Id,Aika,Arvo"},
        )
        latest: dict[int, tuple[datetime, float]] = {}
        for row in rows:
            pid, ts, value = row.get("Paikka_Id"), _parse_time(row.get("Aika")), row.get("Arvo")
            if pid is None or ts is None or value is None:
                continue
            if pid not in latest or ts > latest[pid][0]:
                latest[pid] = (ts, float(value))
        if not latest:
            return None
        await self._ensure_stations(list(latest))
        best: WaterTemperature | None = None
        for pid, (ts, value) in latest.items():
            station = self._stations.get(pid)
            if station is None:
                continue
            name, lat, lon = station
            dist = haversine_km(latitude, longitude, lat, lon)
            if dist <= max_km and (best is None or dist < best.distance_km):
                best = WaterTemperature(value, ts, name, lat, lon, dist)
        return best

    async def _lake_station_list(self) -> list[_LakeStation]:
        """All lake water level stations (cached for a day)."""
        now = datetime.now(UTC)
        if self._lake_stations and now - self._lake_stations[0] < LAKE_STATIONS_TTL:
            return self._lake_stations[1]
        rows = await self._odata_all(
            f"{HYDROLOGY_URL}/Paikka",
            {
                "$filter": f"Suure_Id eq {WATER_LEVEL_QUANTITY}",
                "$select": "Paikka_Id,Nimi,JarviNimi,KoordErTmPohj,KoordErTmIta",
            },
        )
        stations: list[_LakeStation] = []
        for row in rows:
            pid, lake = row.get("Paikka_Id"), (row.get("JarviNimi") or "").strip()
            n, e = row.get("KoordErTmPohj"), row.get("KoordErTmIta")
            if pid is None or not lake or not n or not e:
                continue  # rivers and stations without coordinates
            lat, lon = tm35fin_to_wgs84(float(n), float(e))
            stations.append(_LakeStation(pid, row.get("Nimi") or lake, lake, lat, lon))
        self._lake_stations = (now, stations)
        return stations

    async def _level_correction(self, pid: int) -> float | None:
        """Correction (cm) from the station's height system to N2000, if known."""
        if pid not in self._level_corrections:
            rows = await self._odata_all(
                f"{HYDROLOGY_URL}/VedenkTasoTieto",
                {"$filter": f"Paikka_Id eq {pid}", "$select": "TasoKoordinaatisto,Tasokorjaus"},
            )
            corr = next(
                (
                    r.get("Tasokorjaus")
                    for r in rows
                    if str(r.get("TasoKoordinaatisto", "")).strip().upper() == "N2000"
                ),
                None,
            )
            self._level_corrections[pid] = float(corr) if corr is not None else None
        return self._level_corrections[pid]

    async def async_lake_level(
        self, latitude: float, longitude: float, max_km: float, days: int = 8
    ) -> LakeLevel | None:
        """Latest water level of the nearest lake station within ``max_km``."""
        key = (round(latitude, 4), round(longitude, 4), max_km)
        now = datetime.now(UTC)
        if (cached := self._lake_cache.get(key)) and now - cached[0] < LAKE_LEVEL_TTL:
            return cached[1]
        nearby = sorted(
            (
                (haversine_km(latitude, longitude, s.latitude, s.longitude), s)
                for s in await self._lake_station_list()
            ),
            key=lambda p: p[0],
        )
        nearby = [p for p in nearby if p[0] <= max_km][:LAKE_CANDIDATES]
        result: LakeLevel | None = None
        if nearby:
            since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
            ids = " or ".join(f"Paikka_Id eq {s.pid}" for _, s in nearby)
            rows = await self._odata_all(
                f"{HYDROLOGY_URL}/Vedenkorkeus",
                {
                    "$filter": f"({ids}) and Aika ge datetime'{since}'",
                    "$select": "Paikka_Id,Aika,Arvo",
                },
            )
            series: dict[int, list[tuple[datetime, float]]] = {}
            for row in rows:
                pid, ts, value = row.get("Paikka_Id"), _parse_time(row.get("Aika")), row.get("Arvo")
                if pid is not None and ts is not None and value is not None:
                    series.setdefault(pid, []).append((ts, float(value)))
            for dist, station in nearby:
                points = sorted(series.get(station.pid, []))
                if not points:
                    continue
                corr = await self._level_correction(station.pid)
                shift = corr or 0.0
                points = [(t, round(v + shift, 1)) for t, v in points]
                ts, value = points[-1]
                result = LakeLevel(
                    value_cm=value,
                    datum="N2000" if corr is not None else "station",
                    time=ts,
                    station=station.name,
                    lake=station.lake,
                    latitude=station.latitude,
                    longitude=station.longitude,
                    distance_km=dist,
                    history=points,
                )
                break
        self._lake_cache[key] = (now, result)
        return result
