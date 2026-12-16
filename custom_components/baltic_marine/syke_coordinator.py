"""SYKE coordinator: cyanobacteria situation and surface water temperature."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import timedelta
import logging
from typing import TYPE_CHECKING

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api.syke import (
    ALGAE_ORDER,
    AlgaeLevel,
    AlgaeObservation,
    SykeClient,
    SykeError,
    WaterTemperature,
)
from .const import (
    CONF_ALGAE_RADIUS,
    DEFAULT_ALGAE_DAYS,
    DEFAULT_ALGAE_RADIUS_KM,
    DOMAIN,
    MAX_SYKE_TEMPERATURE_KM,
)

if TYPE_CHECKING:
    from .data import BalticMarineConfigEntry

_LOGGER = logging.getLogger(__name__)

NO_OBSERVATIONS = "no_observations"


@dataclass(slots=True)
class SykeData:
    """Snapshot of SYKE data."""

    algae: list[AlgaeObservation] = field(default_factory=list)
    water_temperature: WaterTemperature | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def algae_max(self) -> AlgaeLevel | None:
        """Highest cyanobacteria level observed in the window."""
        if not self.algae:
            return None
        return max((o.level for o in self.algae), key=ALGAE_ORDER.index)

    @property
    def algae_nearest(self) -> AlgaeObservation | None:
        """Nearest observation."""
        return min(self.algae, key=lambda o: o.distance_km, default=None)


class SykeCoordinator(DataUpdateCoordinator[SykeData]):
    """Polls SYKE hourly."""

    config_entry: BalticMarineConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: BalticMarineConfigEntry, client: SykeClient
    ) -> None:
        """Initialise."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} SYKE {entry.title}",
            update_interval=timedelta(hours=1),
        )
        opts = {**entry.data, **entry.options}
        self.client = client
        self.latitude: float = opts[CONF_LATITUDE]
        self.longitude: float = opts[CONF_LONGITUDE]
        self.algae_radius_km: float = opts.get(CONF_ALGAE_RADIUS, DEFAULT_ALGAE_RADIUS_KM)
        self.algae_days: int = DEFAULT_ALGAE_DAYS

    async def _async_update_data(self) -> SykeData:
        algae, temp = await asyncio.gather(
            self.client.async_algae_observations(
                self.latitude, self.longitude, self.algae_radius_km, self.algae_days
            ),
            self.client.async_water_temperature(
                self.latitude, self.longitude, MAX_SYKE_TEMPERATURE_KM
            ),
            return_exceptions=True,
        )
        data = SykeData()
        for key, result in (("algae", algae), ("water_temperature", temp)):
            if isinstance(result, SykeError):
                _LOGGER.debug("SYKE %s failed: %s", key, result)
                data.errors.append(key)
            elif isinstance(result, BaseException):
                raise result
        if len(data.errors) == 2:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": "SYKE: all requests failed"},
            )
        if "algae" not in data.errors:
            data.algae = algae
        if "water_temperature" not in data.errors:
            data.water_temperature = temp
        return data
