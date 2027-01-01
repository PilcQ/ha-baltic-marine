"""Base for the coordinators that poll seldom."""

from __future__ import annotations

from abc import abstractmethod
from datetime import timedelta

from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import FIRST_RETRY


class SlowPollCoordinator[T](DataUpdateCoordinator[T]):
    """Tries again soon after a failure instead of after the whole interval.

    The wait doubles after each failure until it reaches the normal interval.
    """

    _normal_interval: timedelta | None = None
    _failures = 0

    @abstractmethod
    async def _async_fetch(self) -> T:
        """Fetch the data."""

    async def _async_update_data(self) -> T:
        if self._normal_interval is None:
            self._normal_interval = self.update_interval
        try:
            data = await self._async_fetch()
        except Exception:
            wait = FIRST_RETRY * 2 ** min(self._failures, 10)
            self._failures += 1
            self.update_interval = min(wait, self._normal_interval)
            raise
        self._failures = 0
        self.update_interval = self._normal_interval
        return data
