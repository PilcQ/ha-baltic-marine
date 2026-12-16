"""Generate the map marker SVGs in custom_components/baltic_marine/frontend/markers.

Glyphs: Material Design Icons (Apache 2.0, Pictogrammers) where MDI has one,
and our own tug / high-speed drawings (MDI has neither).
Run: python scripts/make_markers.py
"""

from pathlib import Path

OUT = Path(__file__).parent.parent / "custom_components/baltic_marine/frontend/markers"

WAVE = (
    '<path fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" '
    'd="M2.5 20.5c1.6 0 1.6-1 3.2-1s1.6 1 3.2 1 1.6-1 3.2-1 1.6 1 3.2 1 1.6-1 3.2-1 1.6 1 3.2 1"/>'
)
GLYPHS = {
    "ferry": '<path d="FERRY"/>',
    "tug": '<path fill-rule="evenodd" d="M11 4h1.2v4H11zM16 5.5h2.6V13H16zM7.5 8h8v5h-8zM9 '
    '9.3v1.9h2.2V9.3zm3.4 0v1.9h2.2V9.3zM3 11.5h3v1.5H3zM2 13h20l-2.6 4.5H4.8z"/>' + WAVE,
    "high_speed": '<path d="M2 14.5 22 12l-2.8 5H4.6zM9.5 12.6 12.8 9h2.6l-1.6 3.1z"/>' + WAVE,
}

# category -> (glyph, ring colour)
CATEGORIES = {
    "passenger": ("ferry", "#1565c0"),
    "cargo": ("ferry", "#2e7d32"),
    "tanker": ("ferry", "#c62828"),
    "high_speed": ("high_speed", "#6a1b9a"),
    "tug": ("tug", "#ef6c00"),
    "fishing": ("fish", "#00838f"),
    "sailing": ("sail-boat", "#0288d1"),
    "pleasure": ("sail-boat", "#0288d1"),
    "pilot": ("ship-wheel", "#f9a825"),
    "search_and_rescue": ("lifebuoy", "#d84315"),
    "authority": ("shield-account", "#283593"),
    "special": ("anchor", "#546e7a"),
    "other": ("ferry", "#757575"),
    "unknown": ("ferry", "#9e9e9e"),
}

# Material Design Icons path data (https://pictogrammers.com/library/mdi/)
MDI = {}


def marker(glyph: str, colour: str) -> str:
    body = GLYPHS.get(glyph) or f'<path d="{MDI[glyph]}"/>'
    if "FERRY" in body:
        body = body.replace("FERRY", MDI["ferry"])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
        f'<circle cx="32" cy="32" r="29" fill="#fff" stroke="{colour}" stroke-width="5"/>'
        f'<g transform="translate(14 14) scale(1.5)" fill="#263238" color="#263238">{body}</g>'
        "</svg>\n"
    )


if __name__ == "__main__":
    import json
    import sys

    MDI.update(json.loads(Path(sys.argv[1]).read_text()))  # {"name": "path", ...}
    OUT.mkdir(parents=True, exist_ok=True)
    for category, (glyph, colour) in CATEGORIES.items():
        (OUT / f"{category}.svg").write_text(marker(glyph, colour))
