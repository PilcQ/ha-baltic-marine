"""Client for Traficom's navigational warnings in force (open WFS, GeoJSON).

Data: Finnish Transport and Communications Agency Traficom, licence CC BY 4.0.
The warnings come as three layers (points, lines, areas); one warning can have
features in several of them. The home location is never sent to the service.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass, field
import json
import re
from typing import Any

import aiohttp

URL = "https://julkinen.traficom.fi/inspirepalvelu/avoin/wfs"
LAYERS = ("navigational_warnings_p", "navigational_warnings_l", "navigational_warnings_a")
MAX_FEATURES = 1000
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)

# Warning types and details that tell about an accident or its consequences. Matched
# as whole words from the start of a word: "wreck" also finds "wreckage".
_INCIDENT = re.compile(
    r"\b(search and rescue|sar operation|distress|anti-?pollution|pollution|oil spill|wreck"
    r"|aground|grounded|grounding|sunken|sunk|capsized|collision|adrift|drifting|man overboard)",
    re.IGNORECASE,
)

# Said in the text itself, whatever the type. Not "wreck": that can be a landmark.
_INCIDENT_TEXT = re.compile(
    r"(?<!running )(?<!run )\baground\b|\b(search and rescue|man overboard|capsized|adrift)\b",
    re.IGNORECASE,
)

type Point = tuple[float, float]  # (lat, lon)


class TraficomError(Exception):
    """The warnings could not be read."""


@dataclass(slots=True)
class Shape:
    """A point, a line, or an area (outer ring)."""

    kind: str  # point | line | area
    points: list[Point]


@dataclass(slots=True)
class NavigationalWarning:
    """One warning in force."""

    warning_id: str
    number: str | None
    type_en: str | None
    type_fi: str | None
    area_en: str | None
    area_fi: str | None
    text_en: str | None
    text_fi: str | None
    published: str | None
    incident: bool
    shapes: list[Shape] = field(default_factory=list)


class TraficomClient:
    """Reads all warnings in force."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Init with a shared aiohttp session."""
        self._session = session

    async def async_get_warnings(self) -> list[NavigationalWarning]:
        """Return every warning. Fails if a layer is missing: half a list looks like good news."""
        bodies = await asyncio.gather(*(self._get(layer) for layer in LAYERS))
        try:
            return await asyncio.to_thread(parse_warnings, bodies)
        except (AttributeError, KeyError, TypeError, ValueError) as err:
            raise TraficomError(type(err).__name__) from None

    async def _get(self, layer: str) -> bytes:
        params = {
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typeNames": f"avoin:{layer}",
            "outputFormat": "application/json",
            "srsName": "EPSG:4326",
            "count": str(MAX_FEATURES),
        }
        try:
            async with self._session.get(URL, params=params, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status >= 400:
                    raise TraficomError(f"HTTP {resp.status}")
                return await resp.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise TraficomError(type(err).__name__) from None


def parse_warnings(bodies: list[bytes]) -> list[NavigationalWarning]:
    """Parse the layers and join the features that belong to the same warning."""
    warnings: dict[str, NavigationalWarning] = {}
    for body in bodies:
        # An error report of the service is XML and fails here
        for feature in json.loads(body)["features"]:
            props = feature.get("properties") or {}
            warning_id = _text(props, "MESSAGESERIESIDENTIFIERINTEROPERABILITYIDENTIFIER") or str(
                feature["id"]
            )
            if (warning := warnings.get(warning_id)) is None:
                warning = warnings[warning_id] = _warning(warning_id, props)
            warning.shapes.extend(_shapes(feature.get("geometry")))
    return list(warnings.values())


def _text(props: dict[str, Any], key: str) -> str | None:
    value = props.get(key)
    return value.strip() or None if isinstance(value, str) else None


def _warning(warning_id: str, props: dict[str, Any]) -> NavigationalWarning:
    number = props.get("MESSAGESERIESIDENTIFIERWARNINGNUMBER")
    year = props.get("MESSAGESERIESIDENTIFIERYEAR")
    type_en = _text(props, "NAVWARNTYPEGENERAL_EN")
    details = _text(props, "WARNINGINFORMATIONNAVWARNTYPEDETAILS_EN")
    text_en = _text(props, "WARNINGINFORMATION_EN")
    return NavigationalWarning(
        warning_id=warning_id,
        number=f"{number}/{year}" if number is not None and year is not None else None,
        type_en=type_en,
        type_fi=_text(props, "NAVWARNTYPEGENERAL_FI"),
        area_en=_text(props, "LOCALITYLOCATIONNAME_EN")
        or _text(props, "GENERALAREALOCATIONNAME_EN"),
        area_fi=_text(props, "LOCALITYLOCATIONNAME_FI")
        or _text(props, "GENERALAREALOCATIONNAME_FI"),
        text_en=text_en,
        text_fi=_text(props, "WARNINGINFORMATION_FI"),
        published=_text(props, "PUBLICATIONTIME"),
        incident=bool(
            _INCIDENT.search(f"{type_en or ''}\n{details or ''}")
            or _INCIDENT_TEXT.search(" ".join((text_en or "").split()))
        ),
    )


def _shapes(geometry: dict[str, Any] | None) -> Iterator[Shape]:
    """Flatten a GeoJSON geometry. GeoJSON has the longitude first."""
    if not geometry:
        return
    kind, coords = geometry.get("type"), geometry.get("coordinates")
    if kind == "GeometryCollection":
        for part in geometry.get("geometries") or []:
            yield from _shapes(part)
    elif kind == "Point":
        yield Shape("point", _points([coords]))
    elif kind == "MultiPoint":
        for point in coords:
            yield Shape("point", _points([point]))
    elif kind == "LineString":
        yield Shape("line", _points(coords))
    elif kind == "MultiLineString":
        for line in coords:
            yield Shape("line", _points(line))
    elif kind == "Polygon":
        yield Shape("area", _points(coords[0]))
    elif kind == "MultiPolygon":
        for polygon in coords:
            yield Shape("area", _points(polygon[0]))


def _points(coords: list[Any]) -> list[Point]:
    return [(float(c[1]), float(c[0])) for c in coords]
