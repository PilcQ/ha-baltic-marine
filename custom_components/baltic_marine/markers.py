"""Map markers: the category marker with an arrow for the direction of travel.

Static markers (no arrow) are served from ``frontend/markers``. Moving vessels
get ``/baltic_marine/marker/<category>/<direction>.svg``, made here from the
static marker. Directions are rounded to 10° so browsers can cache them.

The nearest / nearest moving / next passing vessel sensors use a highlighted
marker (gold ring): ``/baltic_marine/marker/<category>/<direction or still>.svg?highlight=1``.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache
from http import HTTPStatus
from pathlib import Path
import re

from aiohttp import web
from homeassistant.components.http import HomeAssistantView

from .const import MARKER_URL
from .models import ShipCategory, Vessel

MARKER_DIR = Path(__file__).parent / "frontend" / "markers"
DIRECTION_URL = "/baltic_marine/marker"
DIRECTION_STEP = 10
_CATEGORIES = {c.value for c in ShipCategory}


HIGHLIGHT = "#ffc400"
STILL = "still"


def vessel_direction(vessel: Vessel, min_speed: float) -> float | None:
    """Direction of travel (course over ground, else heading) when moving."""
    if (vessel.speed_kn or 0) < min_speed:
        return None
    loc = vessel.location
    return loc.cog if loc.cog is not None else loc.heading


def marker_url(category: ShipCategory, direction: float | None, *, highlight: bool = False) -> str:
    """URL of the marker for a category, with an arrow if a direction is given."""
    if direction is None and not highlight:
        return f"{MARKER_URL}/{category.value}.svg"
    if direction is None:
        part = STILL
    else:
        part = str(round(direction / DIRECTION_STEP) * DIRECTION_STEP % 360)
    url = f"{DIRECTION_URL}/{category.value}/{part}.svg"
    return f"{url}?highlight=1" if highlight else url


@lru_cache(maxsize=len(_CATEGORIES))
def _base(category: str) -> tuple[str, str]:
    svg = (MARKER_DIR / f"{category}.svg").read_text()
    colour = re.search(r'stroke="(#[0-9a-fA-F]{6})"', svg)
    return svg, colour.group(1) if colour else "#546e7a"


@lru_cache(maxsize=1024)
def marker_with_arrow(category: str, direction: int | None, highlight: bool = False) -> str:
    """The category marker, optionally with a direction arrow and a gold ring."""
    svg, colour = _base(category)
    extra = ""
    if highlight:
        # Gold outer ring around a thinner category ring
        svg = svg.replace(
            f'r="29" fill="#fff" stroke="{colour}" stroke-width="5"',
            f'r="25" fill="#fff" stroke="{colour}" stroke-width="3.5"',
        )
        extra += (
            f'<circle cx="32" cy="32" r="29.5" fill="none" stroke="{HIGHLIGHT}" stroke-width="4"/>'
        )
        colour = HIGHLIGHT
    if direction is not None:
        extra += (
            f'<g transform="rotate({direction} 32 32)">'
            f'<path d="M32 0.5 41.5 15H22.5z" fill="{colour}" stroke="#fff" '
            'stroke-width="1.6" stroke-linejoin="round"/></g>'
        )
    return svg.replace("</svg>", f"{extra}</svg>")


class DirectionMarkerView(HomeAssistantView):
    """Serve direction markers (no auth: map images carry no private data)."""

    url = DIRECTION_URL + "/{category}/{direction}.svg"
    name = "baltic_marine:marker"
    requires_auth = False

    async def get(self, request: web.Request, category: str, direction: str) -> web.Response:
        """Return the SVG."""
        value: int | None = None
        if category not in _CATEGORIES:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        if direction != STILL:
            if not direction.isdigit() or int(direction) >= 360 or int(direction) % DIRECTION_STEP:
                return web.Response(status=HTTPStatus.NOT_FOUND)
            value = int(direction)
        highlight = request.query.get("highlight") == "1"
        # The first request of a category reads its file from disk.
        svg = await asyncio.to_thread(marker_with_arrow, category, value, highlight)
        return web.Response(
            text=svg,
            content_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=604800"},
        )
