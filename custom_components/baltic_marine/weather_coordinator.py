"""Marine weather coordinator (FMI): sea level, waves, wind, boating condition."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api.fmi import (
    P_AIR_TEMP,
    P_SEA_LEVEL_FC_CM,
    P_SEA_LEVEL_MM,
    P_SIG_WAVE_HEIGHT,
    P_WATER_TEMP_BUOY,
    P_WATER_TEMP_MAREO,
    P_WAVE_DIR,
    P_WAVE_HS,
    P_WAVE_PERIOD,
    P_WIND_DIR,
    P_WIND_GUST,
    P_WIND_SPEED,
    FmiClient,
    FmiError,
    Series,
    nearest,
)
from .api.ilmateenistus import (
    DATUM_EH2000,
    P_SEA_LEVEL_EH2000_MM,
    IlmateenistusClient,
    IlmateenistusError,
)
from .api.smhi import SmhiClient, SmhiError
from .api.syke import LakeLevel, SykeClient, SykeError
from .const import (
    AUTO_LAKE_STATION_KM,
    COASTAL_FORECAST_KM,
    COASTAL_GAUGE_KM,
    CONF_FORECAST_HOURS,
    CONF_GUST_WARNING,
    CONF_PIER_HEIGHT,
    CONF_PIER_MARGIN,
    CONF_WATER_BODY,
    CONF_WAVE_WARNING,
    CONF_WAVE_WINDY,
    CONF_WIND_WARNING,
    CONF_WIND_WINDY,
    DEFAULT_FORECAST_HOURS,
    DEFAULT_PIER_MARGIN_CM,
    DOMAIN,
    MAX_BUOY_DISTANCE_KM,
    MAX_LAKE_STATION_KM,
    MAX_MAREOGRAPH_DISTANCE_KM,
    WATER_BODY_AUTO,
    WATER_BODY_LAKE,
    WATER_BODY_SEA,
    WEATHER_SCAN_INTERVAL,
)
from .marine import (
    BoatingCondition,
    ConditionResult,
    PierStatus,
    Thresholds,
    boating_condition,
    pier_status,
    worst,
)

if TYPE_CHECKING:
    from .coordinator import BalticMarineConfigEntry

_LOGGER = logging.getLogger(__name__)

DATUM_MEAN_WATER = "theoretical_mean_water"
EXTRA_SOURCES = ("smhi", "ilmateenistus", "lake")


@dataclass(slots=True)
class Station:
    """Where an observation came from."""

    latitude: float
    longitude: float
    distance_km: float
    name: str | None = None
    source: str = "FMI"

    def as_dict(self) -> dict[str, Any]:
        """Attributes."""
        return {
            "source": self.source,
            "station": self.name,
            "station_latitude": round(self.latitude, 4),
            "station_longitude": round(self.longitude, 4),
            "station_distance_km": round(self.distance_km, 1),
        }


@dataclass(slots=True)
class MarineWeather:
    """Snapshot of marine weather at the location."""

    # Sea level (cm vs. theoretical mean water, or EH2000 at Estonian stations)
    sea_level_cm: float | None = None
    sea_level_datum: str = DATUM_MEAN_WATER
    water_body: str = WATER_BODY_SEA
    lake: LakeLevel | None = None
    sea_level_time: datetime | None = None
    sea_level_station: Station | None = None
    sea_level_forecast: list[tuple[datetime, float]] = field(default_factory=list)
    # Water temperature
    water_temp: float | None = None
    water_temp_station: Station | None = None
    # Waves
    wave_height: float | None = None  # observed, nearest buoy
    wave_period: float | None = None
    wave_direction: float | None = None
    wave_station: Station | None = None
    wave_forecast: list[tuple[datetime, float]] = field(default_factory=list)
    # Wind (forecast at the location, "now" = current hour)
    wind_speed: float | None = None
    wind_gust: float | None = None
    wind_direction: float | None = None
    air_temp: float | None = None
    wind_forecast: list[dict[str, Any]] = field(default_factory=list)
    # Derived
    condition: ConditionResult = field(
        default_factory=lambda: ConditionResult(BoatingCondition.UNKNOWN)
    )
    condition_ahead: ConditionResult = field(
        default_factory=lambda: ConditionResult(BoatingCondition.UNKNOWN)
    )
    pier: PierStatus = field(default_factory=lambda: PierStatus(None, None, False))
    errors: list[str] = field(default_factory=list)

    def forecast_max(
        self, points: list[tuple[datetime, float]], start: datetime, hours: float
    ) -> tuple[datetime, float] | None:
        """Maximum of a forecast series in a window."""
        end = start + timedelta(hours=hours)
        window = [(t, v) for t, v in points if start <= t <= end]
        return max(window, key=lambda p: p[1], default=None)

    @property
    def wave_now(self) -> float | None:
        """Best wave height estimate for the location now."""
        if self.wave_forecast:
            now = datetime.now(UTC) - timedelta(minutes=30)
            current = next((v for t, v in self.wave_forecast if t >= now), None)
            if current is not None:
                return current
        if self.wave_station and self.wave_station.distance_km <= MAX_BUOY_DISTANCE_KM:
            return self.wave_height
        return None


class MarineWeatherCoordinator(DataUpdateCoordinator[MarineWeather]):
    """Polls FMI every 15 minutes."""

    config_entry: BalticMarineConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: BalticMarineConfigEntry,
        client: FmiClient,
        smhi: SmhiClient | None = None,
        ilmateenistus: IlmateenistusClient | None = None,
        syke: SykeClient | None = None,
    ) -> None:
        """Initialise."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} weather {entry.title}",
            update_interval=WEATHER_SCAN_INTERVAL,
        )
        opts = {**entry.data, **entry.options}
        self.client = client
        self.smhi = smhi
        self.ilmateenistus = ilmateenistus
        self.syke = syke
        self.water_body: str = opts.get(CONF_WATER_BODY, WATER_BODY_AUTO)
        # Once seen to be on the coast, a spot stays there even if its gauge drops out
        self._coastal = False
        self.latitude: float = opts[CONF_LATITUDE]
        self.longitude: float = opts[CONF_LONGITUDE]
        pier = opts.get(CONF_PIER_HEIGHT)
        self.pier_height_cm: float | None = float(pier) if pier not in (None, "") else None
        self.pier_margin_cm: float = opts.get(CONF_PIER_MARGIN, DEFAULT_PIER_MARGIN_CM)
        self.forecast_hours: int = int(opts.get(CONF_FORECAST_HOURS, DEFAULT_FORECAST_HOURS))
        defaults = Thresholds()
        self.thresholds = Thresholds(
            wind_windy=opts.get(CONF_WIND_WINDY, defaults.wind_windy),
            wind_warning=opts.get(CONF_WIND_WARNING, defaults.wind_warning),
            gust_warning=opts.get(CONF_GUST_WARNING, defaults.gust_warning),
            wave_windy=opts.get(CONF_WAVE_WINDY, defaults.wave_windy),
            wave_warning=opts.get(CONF_WAVE_WARNING, defaults.wave_warning),
        )

    async def _async_update_data(self) -> MarineWeather:
        lat, lon = self.latitude, self.longitude
        calls = {
            "mareograph": self.client.async_mareograph_observations(),
            "waves": self.client.async_wave_observations(),
            "sea_level_forecast": self.client.async_sea_level_forecast(lat, lon),
            "wave_forecast": self.client.async_wave_forecast(lat, lon),
            "weather_forecast": self.client.async_weather_forecast(lat, lon),
        }
        if self.smhi is not None:
            calls["smhi"] = self.smhi.async_observations()
        if self.ilmateenistus is not None:
            calls["ilmateenistus"] = self.ilmateenistus.async_observations()
        if self.syke is not None and self.water_body != WATER_BODY_SEA:
            max_km = (
                MAX_LAKE_STATION_KM if self.water_body == WATER_BODY_LAKE else AUTO_LAKE_STATION_KM
            )
            calls["lake"] = self.syke.async_lake_level(lat, lon, max_km)
        results = await asyncio.gather(*calls.values(), return_exceptions=True)
        data: dict[str, Any] = {}
        errors: list[str] = []
        for key, result in zip(calls, results, strict=True):
            if isinstance(result, (FmiError, SmhiError, IlmateenistusError, SykeError)):
                _LOGGER.debug("%s failed: %s", key, result)
                errors.append(key)
            elif isinstance(result, BaseException):
                raise result
            else:
                data[key] = result
        if not any(k not in EXTRA_SOURCES for k in data):
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": "FMI: all requests failed"},
            )
        weather = MarineWeather(errors=errors)
        # Swedish and Estonian stations are normalised to FMI parameters, so
        # the nearest station is chosen across all countries.
        smhi = data.get("smhi", [])
        estonia = data.get("ilmateenistus", [])
        self._apply_mareograph(weather, data.get("mareograph", []) + smhi + estonia)
        self._apply_waves(weather, data.get("waves", []) + smhi)
        self._apply_forecasts(weather, data)
        self._apply_lake(weather, data.get("lake"))
        if weather.water_body == WATER_BODY_LAKE or self._is_inland(data):
            self._drop_sea_data(weather)
        self._derive(weather)
        return weather

    def _apply_mareograph(self, w: MarineWeather, series: list[Series]) -> None:
        found = nearest(series, self.latitude, self.longitude, P_SEA_LEVEL_MM)
        if found and found[1] <= MAX_MAREOGRAPH_DISTANCE_KM:
            s, dist = found
            ts, mm = s.latest(P_SEA_LEVEL_MM)
            w.sea_level_cm = round(mm / 10, 1)
            w.sea_level_time = ts
            w.sea_level_station = Station(s.latitude, s.longitude, dist, s.name, s.source)
        # Estonian stations report vs. EH2000; use one only if it is clearly
        # closer than any mean-water station, and say so.
        ee = nearest(series, self.latitude, self.longitude, P_SEA_LEVEL_EH2000_MM)
        if (
            ee
            and ee[1] <= MAX_MAREOGRAPH_DISTANCE_KM
            and (w.sea_level_station is None or ee[1] < w.sea_level_station.distance_km / 2)
        ):
            s, dist = ee
            ts, mm = s.latest(P_SEA_LEVEL_EH2000_MM)
            w.sea_level_cm = round(mm / 10, 1)
            w.sea_level_time = ts
            w.sea_level_datum = DATUM_EH2000
            w.sea_level_station = Station(s.latitude, s.longitude, dist, s.name, s.source)
        temp = nearest(series, self.latitude, self.longitude, P_WATER_TEMP_MAREO)
        if temp:
            s, dist = temp
            w.water_temp = s.latest(P_WATER_TEMP_MAREO)[1]
            w.water_temp_station = Station(s.latitude, s.longitude, dist, s.name, s.source)

    def _apply_lake(self, w: MarineWeather, lake: LakeLevel | None) -> None:
        """Use the lake station instead of sea gauges when the location is by a lake."""
        if lake is None:
            return
        sea = w.sea_level_station.distance_km if w.sea_level_station else None
        if self.water_body != WATER_BODY_LAKE and sea is not None and sea < lake.distance_km * 2:
            return  # a sea gauge is about as close: this is a coastal location
        w.water_body = WATER_BODY_LAKE
        w.lake = lake
        w.sea_level_cm = lake.value_cm
        w.sea_level_time = lake.time
        w.sea_level_datum = lake.datum
        w.sea_level_station = Station(
            lake.latitude, lake.longitude, lake.distance_km, lake.station, "SYKE"
        )
        # FMI's sea level forecast does not apply to lakes
        w.sea_level_forecast = []

    def _is_inland(self, data: dict[str, list[Series]]) -> bool:
        """Return true if sea observations say nothing about this location."""
        if self.water_body != WATER_BODY_AUTO:
            return self.water_body == WATER_BODY_LAKE
        if self._coastal:
            return False
        if "mareograph" not in data:
            return False  # can't tell now; the distance limits still apply
        gauges = data["mareograph"] + data.get("smhi", []) + data.get("ilmateenistus", [])
        self._coastal = any(
            found is not None and found[1] <= limit
            for found, limit in (
                (self._nearest(gauges, P_SEA_LEVEL_MM), COASTAL_GAUGE_KM),
                (self._nearest(gauges, P_SEA_LEVEL_EH2000_MM), COASTAL_GAUGE_KM),
                (
                    self._nearest(data.get("sea_level_forecast", []), P_SEA_LEVEL_FC_CM),
                    COASTAL_FORECAST_KM,
                ),
            )
        )
        return not self._coastal

    def _nearest(self, series: list[Series], parameter: str) -> tuple[Series, float] | None:
        return nearest(series, self.latitude, self.longitude, parameter)

    @staticmethod
    def _drop_sea_data(w: MarineWeather) -> None:
        """Leave values unknown rather than show those of a distant sea."""
        w.water_body = WATER_BODY_LAKE
        if w.lake is None:
            w.sea_level_cm = None
            w.sea_level_time = None
            w.sea_level_station = None
            w.sea_level_forecast = []
        w.water_temp = None
        w.water_temp_station = None
        w.wave_height = None
        w.wave_period = None
        w.wave_direction = None
        w.wave_station = None
        w.wave_forecast = []

    def _apply_waves(self, w: MarineWeather, series: list[Series]) -> None:
        found = nearest(series, self.latitude, self.longitude, P_WAVE_HS)
        if found:
            s, dist = found
            w.wave_height = s.latest(P_WAVE_HS)[1]
            if p := s.latest(P_WAVE_PERIOD):
                w.wave_period = p[1]
            if d := s.latest(P_WAVE_DIR):
                w.wave_direction = d[1]
            w.wave_station = Station(s.latitude, s.longitude, dist, s.name, s.source)
        # A closer buoy may beat the mareograph for water temperature
        temp = nearest(series, self.latitude, self.longitude, P_WATER_TEMP_BUOY)
        if temp and (w.water_temp_station is None or temp[1] < w.water_temp_station.distance_km):
            s, dist = temp
            w.water_temp = s.latest(P_WATER_TEMP_BUOY)[1]
            w.water_temp_station = Station(s.latitude, s.longitude, dist, s.name, s.source)

    def _apply_forecasts(self, w: MarineWeather, data: dict[str, list[Series]]) -> None:
        now = datetime.now(UTC) - timedelta(minutes=30)
        if found := nearest(
            data.get("sea_level_forecast", []), self.latitude, self.longitude, P_SEA_LEVEL_FC_CM
        ):
            w.sea_level_forecast = list(found[0].values[P_SEA_LEVEL_FC_CM])
        if found := nearest(
            data.get("wave_forecast", []), self.latitude, self.longitude, P_SIG_WAVE_HEIGHT
        ):
            w.wave_forecast = list(found[0].values[P_SIG_WAVE_HEIGHT])
        if found := nearest(
            data.get("weather_forecast", []), self.latitude, self.longitude, P_WIND_SPEED
        ):
            s = found[0]
            times = [t for t, _ in s.values[P_WIND_SPEED] if t >= now]

            def at(param: str, t: datetime) -> float | None:
                return next((v for tt, v in s.values.get(param, []) if tt == t), None)

            w.wind_forecast = [
                {
                    "datetime": t.isoformat(),
                    "wind_speed": at(P_WIND_SPEED, t),
                    "wind_gust": at(P_WIND_GUST, t),
                    "wind_bearing": at(P_WIND_DIR, t),
                    "temperature": at(P_AIR_TEMP, t),
                }
                for t in times
            ]
            if times:
                w.wind_speed = at(P_WIND_SPEED, times[0])
                w.wind_gust = at(P_WIND_GUST, times[0])
                w.wind_direction = at(P_WIND_DIR, times[0])
                w.air_temp = at(P_AIR_TEMP, times[0])
        # Fall back to the forecast for sea level "now" if no mareograph is close
        if w.sea_level_cm is None and w.sea_level_forecast:
            current = next(((t, v) for t, v in w.sea_level_forecast if t >= now), None)
            if current:
                w.sea_level_time, w.sea_level_cm = current

    def _derive(self, w: MarineWeather) -> None:
        w.condition = boating_condition(w.wind_speed, w.wind_gust, w.wave_now, self.thresholds)
        # Worst condition over the look-ahead window
        start = datetime.now(UTC) - timedelta(minutes=30)
        end = start + timedelta(hours=self.forecast_hours)
        ahead = ConditionResult(w.condition.condition, list(w.condition.reasons))
        for row in w.wind_forecast:
            t = datetime.fromisoformat(row["datetime"])
            if not start <= t <= end:
                continue
            wave = next((v for tt, v in w.wave_forecast if tt == t), None)
            hour = boating_condition(row["wind_speed"], row["wind_gust"], wave, self.thresholds)
            ahead.condition = worst(ahead.condition, hour.condition)
            ahead.reasons.extend(r for r in hour.reasons if r not in ahead.reasons)
        w.condition_ahead = ahead
        fc_max = w.forecast_max(w.sea_level_forecast, start, 24)
        w.pier = pier_status(
            self.pier_height_cm,
            w.sea_level_cm,
            # FMI forecasts are vs. mean water; don't mix them with EH2000
            fc_max[1] if fc_max and w.sea_level_datum == DATUM_MEAN_WATER else None,
            self.pier_margin_cm,
        )
