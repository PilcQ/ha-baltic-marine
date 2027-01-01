"""Async client for the Fintraffic Digitraffic Marine AIS REST API.

API docs: https://meri.digitraffic.fi/swagger/
Licence: CC 4.0 BY (Fintraffic / digitraffic.fi)
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import json
import logging
from typing import Any

import aiohttp

from ..models import (
    VesselLocation,
    VesselMetadata,
    clean_cog,
    clean_heading,
    clean_sog,
    decode_eta,
)

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://meri.digitraffic.fi/api/ais/v1"
USER_AGENT_ID = "HomeAssistant/baltic_marine"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)
# Details of vessels are nice to have: positions never wait longer than this for them
METADATA_TIMEOUT = 10
# From this many vessels on, one request for the whole list beats one request each
BULK_FROM = 10


class DigitrafficError(Exception):
    """Base error."""


class DigitrafficConnectionError(DigitrafficError):
    """Network / server error."""


class DigitrafficAisClient:
    """Minimal client for the AIS endpoints we need."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Init with a shared aiohttp session."""
        self._session = session
        self._headers = {
            # Digitraffic asks every client to identify itself
            "Digitraffic-User": USER_AGENT_ID,
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{BASE_URL}{path}"
        try:
            async with self._session.get(
                url, params=params, headers=self._headers, timeout=REQUEST_TIMEOUT
            ) as resp:
                if resp.status == 404:
                    return None
                if resp.status >= 400:
                    raise DigitrafficConnectionError(
                        f"Digitraffic returned HTTP {resp.status} for {path}"
                    )
                body = await resp.read()
                if not body.strip():
                    return None
                return await asyncio.to_thread(json.loads, body)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise DigitrafficConnectionError(type(err).__name__) from None

    async def async_get_locations(
        self,
        latitude: float,
        longitude: float,
        radius_km: float,
        max_age: timedelta,
    ) -> list[VesselLocation]:
        """Return the latest location of every vessel within radius."""
        since = datetime.now(UTC) - max_age
        params = {
            "latitude": round(latitude, 5),
            "longitude": round(longitude, 5),
            "radius": round(radius_km, 2),
            "from": int(since.timestamp() * 1000),
        }
        data = await self._get("/locations", params)
        if not data:
            return []
        if not isinstance(data, dict):
            raise DigitrafficConnectionError("unexpected answer")
        return [
            loc
            for loc in (parse_location(f) for f in data.get("features") or [])
            if loc is not None
        ]

    async def async_get_vessel(self, mmsi: int) -> VesselMetadata | None:
        """Return metadata of one vessel, or None if unknown."""
        data = await self._get(f"/vessels/{int(mmsi)}")
        if not data:
            return None
        return parse_metadata(data)

    async def async_get_vessels(
        self, mmsis: list[int], concurrency: int = 4
    ) -> dict[int, VesselMetadata | None]:
        """Fetch metadata for several vessels with bounded concurrency and total time.

        Vessels that failed or did not make it in time are missing from the result.
        """
        sem = asyncio.Semaphore(concurrency)
        results: dict[int, VesselMetadata | None] = {}

        async def _one(mmsi: int) -> None:
            async with sem:
                try:
                    results[mmsi] = await self.async_get_vessel(mmsi)
                except Exception as err:  # noqa: BLE001 - one odd record must not stop the rest
                    _LOGGER.debug("Metadata fetch failed for %s: %s", mmsi, type(err).__name__)

        try:
            async with asyncio.timeout(METADATA_TIMEOUT):
                if len(mmsis) >= BULK_FROM:
                    results.update(await self._vessel_list(set(mmsis)))
                await asyncio.gather(*(_one(m) for m in mmsis if m not in results))
        except TimeoutError:
            _LOGGER.debug("Metadata: %s of %s vessels in time", len(results), len(mmsis))
        return results

    async def _vessel_list(self, mmsis: set[int]) -> dict[int, VesselMetadata]:
        """Metadata from the list of all recently seen vessels; empty if it can't be read."""
        try:
            data = await self._get("/vessels")
            found = [parse_metadata(v) for v in data or [] if v.get("mmsi") in mmsis]
        except Exception as err:  # noqa: BLE001 - the vessels are then asked one by one
            _LOGGER.debug("Vessel list failed: %s", type(err).__name__)
            return {}
        return {meta.mmsi: meta for meta in found if meta}


def parse_location(feature: dict[str, Any]) -> VesselLocation | None:
    """Parse a GeoJSON feature from /locations."""
    try:
        props = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"][:2]
        lat, lon = float(lat), float(lon)
        mmsi = int(feature.get("mmsi") or props["mmsi"])
        ts_ms = props.get("timestampExternal")
        timestamp = datetime.fromtimestamp(ts_ms / 1000, UTC) if ts_ms else datetime.now(UTC)
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError):
        return None
    return VesselLocation(
        mmsi=mmsi,
        latitude=lat,
        longitude=lon,
        sog=clean_sog(props.get("sog")),
        cog=clean_cog(props.get("cog")),
        heading=clean_heading(props.get("heading")),
        nav_status=props.get("navStat"),
        timestamp=timestamp,
    )


def parse_metadata(data: dict[str, Any]) -> VesselMetadata | None:
    """Parse a /vessels/{mmsi} response."""
    try:
        mmsi = int(data["mmsi"])
    except (KeyError, TypeError, ValueError):
        return None

    def _str(key: str) -> str | None:
        value = (data.get(key) or "").strip()
        return value or None

    draught = data.get("draught")
    a, b = data.get("referencePointA") or 0, data.get("referencePointB") or 0
    c, d = data.get("referencePointC") or 0, data.get("referencePointD") or 0
    return VesselMetadata(
        mmsi=mmsi,
        name=_str("name"),
        call_sign=_str("callSign"),
        imo=data.get("imo") or None,
        ship_type=data.get("shipType"),
        destination=_str("destination"),
        draught_m=round(draught / 10, 1) if draught else None,
        eta=decode_eta(data.get("eta")),
        length_m=(a + b) or None,
        width_m=(c + d) or None,
    )
