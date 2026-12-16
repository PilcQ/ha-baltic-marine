"""Map markers: the category marker with an arrow for the direction of travel.

Static markers (no arrow) are served from ``frontend/markers``. Moving vessels
get ``/baltic_marine/marker/<category>/<direction>.svg``, made here from the
static marker. Directions are rounded to 10° so browsers can cache them.
"""

from __future__ import annotations

from functools import lru_cache
from http import HTTPStatus
from pathlib import Path
import re

from aiohttp import web
from homeassistant.components.http import HomeAssistantView

from .const import MARKER_URL
from .models import ShipCategory

MARKER_DIR = Path(__file__).parent / "frontend" / "markers"
DIRECTION_URL = "/baltic_marine/marker"
DIRECTION_STEP = 10
_CATEGORIES = {c.value for c in ShipCategory}


def marker_url(category: ShipCategory, direction: float | None) -> str:
    """URL of the marker for a category, with an arrow if a direction is given."""
    if direction is None:
        return f"{MARKER_URL}/{category.value}.svg"
    bucket = round(direction / DIRECTION_STEP) * DIRECTION_STEP % 360
    return f"{DIRECTION_URL}/{category.value}/{bucket}.svg"


@lru_cache(maxsize=len(_CATEGORIES))
def _base(category: str) -> tuple[str, str]:
    svg = (MARKER_DIR / f"{category}.svg").read_text()
    colour = re.search(r'stroke="(#[0-9a-fA-F]{6})"', svg)
    return svg, colour.group(1) if colour else "#546e7a"


@lru_cache(maxsize=512)
def marker_with_arrow(category: str, direction: int) -> str:
    """The category marker with an arrow on the ring pointing to ``direction``."""
    svg, colour = _base(category)
    arrow = (
        f'<g transform="rotate({direction} 32 32)">'
        f'<path d="M32 0.5 41.5 15H22.5z" fill="{colour}" stroke="#fff" '
        'stroke-width="1.6" stroke-linejoin="round"/></g>'
    )
    return svg.replace("</svg>", f"{arrow}</svg>")


class DirectionMarkerView(HomeAssistantView):
    """Serve direction markers (no auth: map images carry no private data)."""

    url = DIRECTION_URL + "/{category}/{direction}.svg"
    name = "baltic_marine:marker"
    requires_auth = False

    async def get(self, request: web.Request, category: str, direction: str) -> web.Response:
        """Return the SVG."""
        if category not in _CATEGORIES or not direction.isdigit():
            return web.Response(status=HTTPStatus.NOT_FOUND)
        value = int(direction)
        if value >= 360 or value % DIRECTION_STEP:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        return web.Response(
            text=marker_with_arrow(category, value),
            content_type="image/svg+xml",
            headers={"Cache-Control": "public, max-age=604800"},
        )
