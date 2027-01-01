"""AIS data update coordinator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import logging
from typing import TYPE_CHECKING

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DigitrafficAisClient, DigitrafficConnectionError
from .area import WatchArea
from .const import (
    ABNORMAL_STATUS_MEMORY,
    CONF_ALERT_RADIUS,
    CONF_MAX_AGE,
    CONF_MIN_SPEED,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_SHIP_CATEGORIES,
    DEFAULT_ALERT_RADIUS_KM,
    DEFAULT_MAX_AGE_MIN,
    DEFAULT_MIN_SPEED_KN,
    DEFAULT_RADIUS_KM,
    DEFAULT_SCAN_INTERVAL_S,
    DOMAIN,
    EVENT_VESSEL_ABNORMAL_STATUS,
    EVENT_VESSEL_ENTERED_ALERT_ZONE,
    EVENT_VESSEL_LEFT_ALERT_ZONE,
    METADATA_CONCURRENCY,
    METADATA_MISS_TTL,
    METADATA_RETRY,
    METADATA_TTL,
)
from .geo import bearing_deg, closest_point_of_approach, haversine_km
from .models import Vessel, VesselAlert, VesselLocation, VesselMetadata, vessel_alert

if TYPE_CHECKING:
    from .data import BalticMarineConfigEntry

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class AisData:
    """Snapshot of vessels around the location."""

    vessels: list[Vessel] = field(default_factory=list)  # sorted by distance
    alert_zone: list[Vessel] = field(default_factory=list)
    # Vessels reporting trouble, whatever their type (the ship type filter is not used)
    abnormal: list[Vessel] = field(default_factory=list)
    # The same inside the watched area; None when it could not be read
    area_abnormal: list[Vessel] | None = None
    updated: datetime | None = None

    @property
    def nearest(self) -> Vessel | None:
        """Nearest vessel."""
        return self.vessels[0] if self.vessels else None

    def nearest_moving(self, min_speed: float) -> Vessel | None:
        """Nearest vessel moving faster than min_speed knots."""
        return next((v for v in self.vessels if (v.speed_kn or 0) >= min_speed), None)


class AisCoordinator(DataUpdateCoordinator[AisData]):
    """Polls Digitraffic for vessels within the configured radius."""

    config_entry: BalticMarineConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: BalticMarineConfigEntry,
        client: DigitrafficAisClient,
    ) -> None:
        """Initialise."""
        opts = {**entry.data, **entry.options}
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} AIS {entry.title}",
            update_interval=timedelta(
                seconds=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_S)
            ),
        )
        self.client = client
        self.location_name: str = opts.get(CONF_NAME, entry.title)
        self.latitude: float = opts[CONF_LATITUDE]
        self.longitude: float = opts[CONF_LONGITUDE]
        self.radius_km: float = opts.get(CONF_RADIUS, DEFAULT_RADIUS_KM)
        self.alert_radius_km: float = opts.get(CONF_ALERT_RADIUS, DEFAULT_ALERT_RADIUS_KM)
        self.max_age = timedelta(minutes=opts.get(CONF_MAX_AGE, DEFAULT_MAX_AGE_MIN))
        self.min_speed: float = opts.get(CONF_MIN_SPEED, DEFAULT_MIN_SPEED_KN)
        self.categories: set[str] = set(opts.get(CONF_SHIP_CATEGORIES) or [])
        self.area = WatchArea.from_options(opts)
        self._metadata: dict[int, tuple[VesselMetadata | None, datetime]] = {}
        self._metadata_retry: dict[int, datetime] = {}
        self._in_alert_zone: set[int] = set()
        self._first_refresh_done = False
        self._abnormal_seen: dict[tuple[int, VesselAlert], datetime] | None = None

    async def _async_update_data(self) -> AisData:
        try:
            locations = await self.client.async_get_locations(
                self.latitude, self.longitude, self.radius_km, self.max_age
            )
        except DigitrafficConnectionError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self._refresh_metadata([loc.mmsi for loc in locations])

        vessels: list[Vessel] = []
        abnormal: list[Vessel] = []
        for loc in locations:
            vessel = self._vessel(loc)
            # API radius filter is coarse; enforce the exact radius here
            if vessel.distance_km > self.radius_km:
                continue
            if vessel.alert:
                abnormal.append(vessel)
            if not self.categories or vessel.category.value in self.categories:
                vessels.append(vessel)

        vessels.sort(key=lambda v: v.distance_km)
        alert = [v for v in vessels if v.distance_km <= self.alert_radius_km]
        self._fire_zone_events(alert, vessels)
        abnormal.sort(key=lambda v: v.distance_km)
        self._fire_abnormal_events(abnormal)
        return AisData(
            vessels=vessels,
            alert_zone=alert,
            abnormal=abnormal,
            area_abnormal=await self._async_area_abnormal(abnormal),
            updated=datetime.now(UTC),
        )

    def _vessel(self, loc: VesselLocation) -> Vessel:
        """A vessel as seen from the location."""
        vessel = Vessel(
            location=loc,
            metadata=self._metadata.get(loc.mmsi, (None, None))[0],
            distance_km=haversine_km(self.latitude, self.longitude, loc.latitude, loc.longitude),
            bearing_deg=bearing_deg(self.latitude, self.longitude, loc.latitude, loc.longitude),
        )
        cpa = closest_point_of_approach(
            self.latitude, self.longitude, loc.latitude, loc.longitude, loc.sog, loc.cog
        )
        if cpa is not None:
            vessel.cpa_km, vessel.tcpa_min = cpa
            vessel.approaching = vessel.tcpa_min > 0
        return vessel

    async def _async_area_abnormal(self, abnormal: list[Vessel]) -> list[Vessel] | None:
        """Vessels in trouble inside the watched area, or None if they can't be read."""
        area = self.area
        if not area.is_within(WatchArea(self.latitude, self.longitude, self.radius_km)):
            try:
                locations = await self.client.async_get_locations(
                    area.latitude, area.longitude, area.radius_km, self.max_age
                )
            except DigitrafficConnectionError as err:
                _LOGGER.debug("Watched area failed: %s", err)
                return None
            in_trouble = [
                loc for loc in locations if vessel_alert(loc.mmsi, loc.nav_status, loc.sog)
            ]
            await self._refresh_metadata([loc.mmsi for loc in in_trouble])
            abnormal = [self._vessel(loc) for loc in in_trouble]
        inside = [v for v in abnormal if area.contains(v.location.latitude, v.location.longitude)]
        return sorted(inside, key=lambda v: v.distance_km)

    async def _refresh_metadata(self, mmsis: list[int]) -> None:
        """Fetch metadata for vessels whose cache entry is missing or expired."""
        now = datetime.now(UTC)
        self._metadata_retry = {m: t for m, t in self._metadata_retry.items() if t > now}
        stale = [
            m
            for m in mmsis
            if m not in self._metadata_retry
            and (
                m not in self._metadata
                or now - self._metadata[m][1]
                > (METADATA_TTL if self._metadata[m][0] else METADATA_MISS_TTL)
            )
        ]
        if stale:
            fetched = await self.client.async_get_vessels(stale, concurrency=METADATA_CONCURRENCY)
            for mmsi, meta in fetched.items():
                self._metadata[mmsi] = (meta, now)
            if not fetched:
                # The source is down: don't spend every update waiting for it
                self._metadata_retry.update(dict.fromkeys(stale, now + METADATA_RETRY))
        # Forget vessels not seen for a day to bound memory use
        cutoff = now - timedelta(days=1)
        for mmsi in [m for m, (_, ts) in self._metadata.items() if ts < cutoff]:
            self._metadata.pop(mmsi, None)

    def _fire_abnormal_events(self, abnormal: list[Vessel]) -> None:
        """Fire an event when a vessel starts to report trouble."""
        now = datetime.now(UTC)
        first = self._abnormal_seen is None  # no events for what is found at startup
        seen = {
            key: ts
            for key, ts in (self._abnormal_seen or {}).items()
            if now - ts < ABNORMAL_STATUS_MEMORY
        }
        for vessel in abnormal:
            key = (vessel.mmsi, vessel.alert)
            if not first and key not in seen:
                self.hass.bus.async_fire(
                    EVENT_VESSEL_ABNORMAL_STATUS,
                    {
                        "config_entry_id": self.config_entry.entry_id,
                        "location": self.location_name,
                        **vessel.as_dict(),
                    },
                )
            seen[key] = now
        self._abnormal_seen = seen

    def _fire_zone_events(self, alert: list[Vessel], all_vessels: list[Vessel]) -> None:
        """Fire events when vessels enter or leave the alert zone."""
        current = {v.mmsi for v in alert}
        if not self._first_refresh_done:
            # Don't flood automations with "entered" events on startup
            self._first_refresh_done = True
            self._in_alert_zone = current
            return
        by_mmsi = {v.mmsi: v for v in all_vessels}
        base = {
            "config_entry_id": self.config_entry.entry_id,
            "location": self.location_name,
            "alert_radius_km": self.alert_radius_km,
        }
        for mmsi in current - self._in_alert_zone:
            self.hass.bus.async_fire(
                EVENT_VESSEL_ENTERED_ALERT_ZONE, {**base, **by_mmsi[mmsi].as_dict()}
            )
        for mmsi in self._in_alert_zone - current:
            data = {**base, "mmsi": mmsi}
            if mmsi in by_mmsi:
                data.update(by_mmsi[mmsi].as_dict())
            elif (meta := self._metadata.get(mmsi, (None, None))[0]) and meta.name:
                data["name"] = meta.name.strip().title()
            self.hass.bus.async_fire(EVENT_VESSEL_LEFT_ALERT_ZONE, data)
        self._in_alert_zone = current
