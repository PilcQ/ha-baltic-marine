"""Marine Hub logic: boating conditions and pier water level.

Pure functions without Home Assistant dependencies so they are easy to test
and reuse for other countries' data sources.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class BoatingCondition(StrEnum):
    """Overall boating condition."""

    GOOD = "good"
    WINDY = "windy"
    WARNING = "warning"
    UNKNOWN = "unknown"


_SEVERITY = {
    BoatingCondition.UNKNOWN: -1,
    BoatingCondition.GOOD: 0,
    BoatingCondition.WINDY: 1,
    BoatingCondition.WARNING: 2,
}


def worst(a: BoatingCondition, b: BoatingCondition) -> BoatingCondition:
    """Return the more severe of two conditions."""
    return a if _SEVERITY[a] >= _SEVERITY[b] else b


@dataclass(frozen=True, slots=True)
class Thresholds:
    """Limits for the boating condition (small boats, sheltered waters)."""

    wind_windy: float = 6.0  # m/s
    wind_warning: float = 10.0  # m/s
    gust_warning: float = 14.0  # m/s
    wave_windy: float = 0.5  # m
    wave_warning: float = 1.0  # m


@dataclass(slots=True)
class ConditionResult:
    """Condition with the reasons that caused it."""

    condition: BoatingCondition
    reasons: list[str] = field(default_factory=list)


def boating_condition(
    wind: float | None,
    gust: float | None,
    wave: float | None,
    limits: Thresholds,
) -> ConditionResult:
    """Classify boating conditions from wind (m/s), gust (m/s) and wave height (m)."""
    if wind is None and gust is None and wave is None:
        return ConditionResult(BoatingCondition.UNKNOWN)

    result = ConditionResult(BoatingCondition.GOOD)

    def bump(level: BoatingCondition, reason: str) -> None:
        result.condition = worst(result.condition, level)
        result.reasons.append(reason)

    if wind is not None:
        if wind >= limits.wind_warning:
            bump(BoatingCondition.WARNING, "wind_strong")
        elif wind >= limits.wind_windy:
            bump(BoatingCondition.WINDY, "wind_fresh")
    if gust is not None and gust >= limits.gust_warning:
        bump(BoatingCondition.WARNING, "gusts_strong")
    if wave is not None:
        if wave >= limits.wave_warning:
            bump(BoatingCondition.WARNING, "waves_high")
        elif wave >= limits.wave_windy:
            bump(BoatingCondition.WINDY, "waves_moderate")
    return result


@dataclass(slots=True)
class PierStatus:
    """Sea level relative to the pier deck."""

    clearance_cm: float | None  # pier deck height above the current water level
    forecast_min_clearance_cm: float | None
    flood_risk: bool | None


def pier_status(
    pier_height_cm: float | None,
    sea_level_cm: float | None,
    forecast_max_cm: float | None,
    margin_cm: float = 10.0,
) -> PierStatus:
    """Compare sea level (cm vs. theoretical mean water) with the pier height.

    ``flood_risk`` is true when the current or forecast water level comes within
    ``margin_cm`` of the pier deck. It is ``None`` when the water level is not known.
    """
    if pier_height_cm is None:
        return PierStatus(None, None, False)
    clearance = pier_height_cm - sea_level_cm if sea_level_cm is not None else None
    fc_clearance = pier_height_cm - forecast_max_cm if forecast_max_cm is not None else None
    known = [c for c in (clearance, fc_clearance) if c is not None]
    risk = any(c <= margin_cm for c in known) if known else None
    return PierStatus(clearance, fc_clearance, risk)
