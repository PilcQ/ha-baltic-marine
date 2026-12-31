"""Runtime data for Baltic Marine config entries."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry

from .coordinator import AisCoordinator
from .syke_coordinator import SykeCoordinator
from .warnings_coordinator import WarningsCoordinator
from .weather_coordinator import MarineWeatherCoordinator


@dataclass(slots=True)
class BalticMarineData:
    """Coordinators of one location."""

    ais: AisCoordinator
    weather: MarineWeatherCoordinator
    syke: SykeCoordinator
    warnings: WarningsCoordinator


type BalticMarineConfigEntry = ConfigEntry[BalticMarineData]
