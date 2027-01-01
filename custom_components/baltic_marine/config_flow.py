"""Config flow for Baltic Marine."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    LocationSelector,
    LocationSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.helpers.update_coordinator import UpdateFailed
import voluptuous as vol

from .api import DigitrafficAisClient, DigitrafficConnectionError
from .api.fmi import FmiClient
from .api.ilmateenistus import IlmateenistusClient
from .api.smhi import SmhiClient
from .api.syke import SykeClient
from .area import WatchArea
from .const import (
    CONF_ALERT_RADIUS,
    CONF_ALGAE_RADIUS,
    CONF_FORECAST_HOURS,
    CONF_GUST_WARNING,
    CONF_MAX_AGE,
    CONF_MIN_SPEED,
    CONF_PIER_ABOVE_WATER,
    CONF_PIER_HEIGHT,
    CONF_PIER_MARGIN,
    CONF_PIER_REFERENCE,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_SHIP_CATEGORIES,
    CONF_SHOW_ON_MAP,
    CONF_WARNING_RADIUS,
    CONF_WATCH_AREA,
    CONF_WATER_BODY,
    CONF_WAVE_WARNING,
    CONF_WAVE_WINDY,
    CONF_WIND_WARNING,
    CONF_WIND_WINDY,
    COVERAGE_AREA,
    DEFAULT_ALERT_RADIUS_KM,
    DEFAULT_ALGAE_RADIUS_KM,
    DEFAULT_FORECAST_HOURS,
    DEFAULT_MAX_AGE_MIN,
    DEFAULT_MIN_SPEED_KN,
    DEFAULT_PIER_MARGIN_CM,
    DEFAULT_RADIUS_KM,
    DEFAULT_SCAN_INTERVAL_S,
    DEFAULT_SHOW_ON_MAP,
    DEFAULT_WARNING_RADIUS_KM,
    DOMAIN,
    MAX_RADIUS_KM,
    MAX_WATCH_AREA_KM,
    MIN_SCAN_INTERVAL_S,
    WATER_BODIES,
    WATER_BODY_AUTO,
)
from .geo import in_polygon
from .marine import Thresholds
from .models import ShipCategory
from .weather_coordinator import WeatherFetcher


def _num(min_v: float, max_v: float, step: float, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=min_v, max=max_v, step=step, unit_of_measurement=unit, mode=NumberSelectorMode.BOX
        )
    )


def _above_water_field(defaults: dict[str, Any]) -> dict:
    """Optional: how high the pier deck is above the water right now."""
    return {
        vol.Optional(
            CONF_PIER_ABOVE_WATER,
            description={"suggested_value": defaults.get(CONF_PIER_ABOVE_WATER)},
        ): _num(-100, 1000, 1, "cm"),
    }


def _pier_height_field(defaults: dict[str, Any]) -> dict:
    """Optional exact height against the reference of the water level (lakes: N2000)."""
    return {
        vol.Optional(
            CONF_PIER_HEIGHT,
            description={"suggested_value": defaults.get(CONF_PIER_HEIGHT)},
        ): _num(-100, 50000, 0.1, "cm"),
    }


async def _async_measure_pier(
    hass: HomeAssistant, lat: float, lon: float, water_body: str, above_water: float
) -> dict[str, Any] | None:
    """Turn "this much above the water now" into a height, or None without a water level."""
    session = async_get_clientsession(hass)
    fetcher = WeatherFetcher(
        FmiClient(session),
        SmhiClient(session),
        IlmateenistusClient(session),
        SykeClient(session),
        lat,
        lon,
        water_body,
    )
    try:
        weather = await fetcher.async_fetch(level_only=True)
    except UpdateFailed:
        return None
    if weather.sea_level_cm is None:
        return None
    return {
        CONF_PIER_HEIGHT: round(weather.sea_level_cm + float(above_water), 1),
        CONF_PIER_REFERENCE: weather.level_reference,
    }


def _km(max_value: float, step: float = 0.1) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=0.1,
            max=max_value,
            step=step,
            unit_of_measurement="km",
            mode=NumberSelectorMode.BOX,
        )
    )


def _radius_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Required(CONF_RADIUS, default=defaults.get(CONF_RADIUS, DEFAULT_RADIUS_KM)): _km(
            MAX_RADIUS_KM
        ),
        vol.Required(
            CONF_ALERT_RADIUS,
            default=defaults.get(CONF_ALERT_RADIUS, DEFAULT_ALERT_RADIUS_KM),
        ): _km(MAX_RADIUS_KM),
    }


class BalticMarineConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Baltic Marine."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the location (e.g. cottage pier) and radii."""
        errors: dict[str, str] = {}
        if user_input is not None:
            lat = float(user_input[CONF_LOCATION][CONF_LATITUDE])
            lon = float(user_input[CONF_LOCATION][CONF_LONGITUDE])
            if not in_polygon(lat, lon, COVERAGE_AREA):
                errors[CONF_LOCATION] = "outside_coverage"
            elif user_input[CONF_ALERT_RADIUS] > user_input[CONF_RADIUS]:
                errors[CONF_ALERT_RADIUS] = "alert_radius_too_large"
            else:
                await self.async_set_unique_id(f"{lat:.4f}_{lon:.4f}")
                self._abort_if_unique_id_configured()
                pier: dict[str, Any] | None = {}
                if (above := user_input.get(CONF_PIER_ABOVE_WATER)) is not None:
                    pier = await _async_measure_pier(self.hass, lat, lon, WATER_BODY_AUTO, above)
                    if pier is None:
                        errors[CONF_PIER_ABOVE_WATER] = "no_water_level"
                client = DigitrafficAisClient(async_get_clientsession(self.hass))
                try:
                    await client.async_get_locations(lat, lon, 1.0, timedelta(minutes=5))
                except DigitrafficConnectionError:
                    errors["base"] = "cannot_connect"
                if not errors:
                    return self.async_create_entry(
                        title=user_input[CONF_NAME],
                        data={
                            CONF_NAME: user_input[CONF_NAME],
                            CONF_LATITUDE: lat,
                            CONF_LONGITUDE: lon,
                            CONF_RADIUS: float(user_input[CONF_RADIUS]),
                            CONF_ALERT_RADIUS: float(user_input[CONF_ALERT_RADIUS]),
                            **(pier or {}),
                        },
                    )

        defaults = user_input or {}
        location_default = (defaults or {}).get(CONF_LOCATION) or {
            CONF_LATITUDE: self.hass.config.latitude,
            CONF_LONGITUDE: self.hass.config.longitude,
        }
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_NAME, default=defaults.get(CONF_NAME, self.hass.config.location_name)
                ): TextSelector(),
                vol.Required(CONF_LOCATION, default=location_default): LocationSelector(),
                **_radius_schema(defaults),
                **_above_water_field(defaults),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the name or the spot, and measure the pier again if needed."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            lat = float(user_input[CONF_LOCATION][CONF_LATITUDE])
            lon = float(user_input[CONF_LOCATION][CONF_LONGITUDE])
            unique_id = f"{lat:.4f}_{lon:.4f}"
            if not in_polygon(lat, lon, COVERAGE_AREA):
                errors[CONF_LOCATION] = "outside_coverage"
            else:
                await self.async_set_unique_id(unique_id)
                if unique_id != entry.unique_id:
                    self._abort_if_unique_id_configured()
                name = user_input[CONF_NAME]
                options = dict(entry.options)
                if (above := user_input.get(CONF_PIER_ABOVE_WATER)) is not None:
                    pier = await _async_measure_pier(
                        self.hass, lat, lon, options.get(CONF_WATER_BODY, WATER_BODY_AUTO), above
                    )
                    if pier is None:
                        errors[CONF_PIER_ABOVE_WATER] = "no_water_level"
                    else:
                        options.update(pier)
                if not errors:
                    self.hass.config_entries.async_update_entry(
                        entry,
                        unique_id=unique_id,
                        title=name,
                        data={
                            **entry.data,
                            CONF_NAME: name,
                            CONF_LATITUDE: lat,
                            CONF_LONGITUDE: lon,
                        },
                        options=options,
                    )
                    # A loaded entry reloads itself through its update listener.
                    if not entry.update_listeners:
                        self.hass.config_entries.async_schedule_reload(entry.entry_id)
                    return self.async_abort(reason="reconfigure_successful")

        defaults = user_input or {
            CONF_NAME: entry.title,
            CONF_LOCATION: {
                CONF_LATITUDE: entry.data[CONF_LATITUDE],
                CONF_LONGITUDE: entry.data[CONF_LONGITUDE],
            },
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=defaults[CONF_NAME]): TextSelector(),
                    vol.Required(
                        CONF_LOCATION, default=defaults[CONF_LOCATION]
                    ): LocationSelector(),
                    **_above_water_field(defaults),
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> BalticMarineOptionsFlow:
        """Return the options flow."""
        return BalticMarineOptionsFlow()


class BalticMarineOptionsFlow(OptionsFlow):
    """Tune radius, polling and filters."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage options."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}
        t = Thresholds()
        if user_input is not None:
            if user_input[CONF_ALERT_RADIUS] > user_input[CONF_RADIUS]:
                errors[CONF_ALERT_RADIUS] = "alert_radius_too_large"
            elif user_input[CONF_WIND_WINDY] > user_input[CONF_WIND_WARNING] or (
                user_input[CONF_WAVE_WINDY] > user_input[CONF_WAVE_WARNING]
            ):
                errors["base"] = "thresholds_order"
            elif error := self._watch_area_error(user_input):
                errors[CONF_WATCH_AREA] = error
            else:
                data = dict(user_input)
                self._drop_unchanged_area(data, current)
                above = data.pop(CONF_PIER_ABOVE_WATER, None)
                if (error := await self._async_pier_options(data, current, above)) is None:
                    return self.async_create_entry(data=data)
                errors[CONF_PIER_ABOVE_WATER] = error
            current = {**current, **user_input}
            if CONF_PIER_HEIGHT not in user_input:
                current.pop(CONF_PIER_HEIGHT, None)

        schema = vol.Schema(
            {
                **_radius_schema(current),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_S),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL_S,
                        max=3600,
                        step=1,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_MAX_AGE, default=current.get(CONF_MAX_AGE, DEFAULT_MAX_AGE_MIN)
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=3,
                        max=360,
                        step=1,
                        unit_of_measurement="min",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_MIN_SPEED,
                    default=current.get(CONF_MIN_SPEED, DEFAULT_MIN_SPEED_KN),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=50,
                        step=0.1,
                        unit_of_measurement="kn",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_SHOW_ON_MAP,
                    default=current.get(CONF_SHOW_ON_MAP, DEFAULT_SHOW_ON_MAP),
                ): BooleanSelector(),
                vol.Optional(
                    CONF_SHIP_CATEGORIES,
                    default=current.get(CONF_SHIP_CATEGORIES, []),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[c.value for c in ShipCategory],
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_SHIP_CATEGORIES,
                    )
                ),
                vol.Required(
                    CONF_WATER_BODY,
                    default=current.get(CONF_WATER_BODY, WATER_BODY_AUTO),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=WATER_BODIES,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_WATER_BODY,
                    )
                ),
                **_above_water_field(current),
                **_pier_height_field(current),
                vol.Required(
                    CONF_PIER_MARGIN,
                    default=current.get(CONF_PIER_MARGIN, DEFAULT_PIER_MARGIN_CM),
                ): _num(0, 100, 1, "cm"),
                vol.Required(
                    CONF_ALGAE_RADIUS,
                    default=current.get(CONF_ALGAE_RADIUS, DEFAULT_ALGAE_RADIUS_KM),
                ): _num(1, 100, 1, "km"),
                vol.Required(
                    CONF_WARNING_RADIUS,
                    default=current.get(CONF_WARNING_RADIUS, DEFAULT_WARNING_RADIUS_KM),
                ): _num(1, 300, 1, "km"),
                vol.Optional(
                    CONF_WATCH_AREA,
                    description={"suggested_value": WatchArea.from_options(current).as_selector()},
                ): LocationSelector(LocationSelectorConfig(radius=True)),
                vol.Required(
                    CONF_FORECAST_HOURS,
                    default=current.get(CONF_FORECAST_HOURS, DEFAULT_FORECAST_HOURS),
                ): _num(1, 24, 1, "h"),
                vol.Required(
                    CONF_WIND_WINDY, default=current.get(CONF_WIND_WINDY, t.wind_windy)
                ): _num(1, 30, 0.5, "m/s"),
                vol.Required(
                    CONF_WIND_WARNING, default=current.get(CONF_WIND_WARNING, t.wind_warning)
                ): _num(1, 40, 0.5, "m/s"),
                vol.Required(
                    CONF_GUST_WARNING, default=current.get(CONF_GUST_WARNING, t.gust_warning)
                ): _num(1, 50, 0.5, "m/s"),
                vol.Required(
                    CONF_WAVE_WINDY, default=current.get(CONF_WAVE_WINDY, t.wave_windy)
                ): _num(0.1, 5, 0.1, "m"),
                vol.Required(
                    CONF_WAVE_WARNING, default=current.get(CONF_WAVE_WARNING, t.wave_warning)
                ): _num(0.1, 8, 0.1, "m"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)

    @staticmethod
    def _watch_area_error(user_input: dict[str, Any]) -> str | None:
        """Check the circle. Returns an error key."""
        if not (picked := user_input.get(CONF_WATCH_AREA)):
            return None
        area = WatchArea.from_selector(picked)
        if not in_polygon(area.latitude, area.longitude, COVERAGE_AREA):
            return "area_outside_coverage"
        if not 0 < area.radius_km <= MAX_WATCH_AREA_KM:
            return "area_size"
        return None

    @staticmethod
    def _drop_unchanged_area(data: dict[str, Any], current: dict[str, Any]) -> None:
        """Save only an area of its own: the default follows the location and the radius."""
        if not (picked := data.get(CONF_WATCH_AREA)):
            return
        area = WatchArea.from_selector(picked)
        shown = None if current.get(CONF_WATCH_AREA) else WatchArea.around_location(current)
        if area.same_as(WatchArea.around_location({**current, **data})) or (
            shown and area.same_as(shown)
        ):
            data.pop(CONF_WATCH_AREA)

    async def _async_pier_options(
        self, data: dict[str, Any], current: dict[str, Any], above: float | None
    ) -> str | None:
        """Add the pier height and its reference to the options. Returns an error key."""
        old_body = current.get(CONF_WATER_BODY, WATER_BODY_AUTO)
        new_body = data.get(CONF_WATER_BODY, old_body)
        if above is not None:
            pier = await _async_measure_pier(
                self.hass, current[CONF_LATITUDE], current[CONF_LONGITUDE], new_body, above
            )
            if pier is None:
                return "no_water_level"
            data.update(pier)
            return None

        # Clearing the pier height must override the value saved at setup
        height = data.setdefault(CONF_PIER_HEIGHT, None)
        data[CONF_PIER_REFERENCE] = None
        if height is None or height != current.get(CONF_PIER_HEIGHT):
            return None  # removed, or an exact height typed in by hand

        reference = data[CONF_PIER_REFERENCE] = current.get(CONF_PIER_REFERENCE)
        if new_body != old_body and (reference is None or new_body != self._water_body_in_use()):
            return "measure_again"  # seas and lakes have different zero points
        return None

    def _water_body_in_use(self) -> str | None:
        """Return what "auto" has picked, if the location is loaded."""
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return None
        weather = self.config_entry.runtime_data.weather.data
        return weather.water_body if weather else None
