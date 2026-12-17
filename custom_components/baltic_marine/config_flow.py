"""Config flow for Baltic Marine."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    LocationSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
import voluptuous as vol

from .api import DigitrafficAisClient, DigitrafficConnectionError
from .const import (
    CONF_ALERT_RADIUS,
    CONF_ALGAE_RADIUS,
    CONF_FORECAST_HOURS,
    CONF_GUST_WARNING,
    CONF_MAX_AGE,
    CONF_MIN_SPEED,
    CONF_PIER_HEIGHT,
    CONF_PIER_MARGIN,
    CONF_RADIUS,
    CONF_SCAN_INTERVAL,
    CONF_SHIP_CATEGORIES,
    CONF_SHOW_ON_MAP,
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
    DOMAIN,
    MAX_RADIUS_KM,
    MIN_SCAN_INTERVAL_S,
    WATER_BODIES,
    WATER_BODY_AUTO,
)
from .geo import in_polygon
from .marine import Thresholds
from .models import ShipCategory


def _num(min_v: float, max_v: float, step: float, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=min_v, max=max_v, step=step, unit_of_measurement=unit, mode=NumberSelectorMode.BOX
        )
    )


def _pier_field(defaults: dict[str, Any]) -> dict:
    """Optional pier height: cm above theoretical mean water (FMI reference)."""
    return {
        vol.Optional(
            CONF_PIER_HEIGHT,
            description={"suggested_value": defaults.get(CONF_PIER_HEIGHT)},
        ): _num(-100, 500, 1, "cm"),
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
                client = DigitrafficAisClient(async_get_clientsession(self.hass))
                try:
                    await client.async_get_locations(lat, lon, 1.0, timedelta(minutes=5))
                except DigitrafficConnectionError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=user_input[CONF_NAME],
                        data={
                            CONF_NAME: user_input[CONF_NAME],
                            CONF_LATITUDE: lat,
                            CONF_LONGITUDE: lon,
                            CONF_RADIUS: float(user_input[CONF_RADIUS]),
                            CONF_ALERT_RADIUS: float(user_input[CONF_ALERT_RADIUS]),
                            **(
                                {CONF_PIER_HEIGHT: float(user_input[CONF_PIER_HEIGHT])}
                                if user_input.get(CONF_PIER_HEIGHT) is not None
                                else {}
                            ),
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
                **_pier_field(defaults),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the name or the spot. Radii and pier height are options."""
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
            else:
                # Clearing the pier height must override the value saved at setup
                user_input.setdefault(CONF_PIER_HEIGHT, None)
                return self.async_create_entry(data=user_input)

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
                **_pier_field(current),
                vol.Required(
                    CONF_PIER_MARGIN,
                    default=current.get(CONF_PIER_MARGIN, DEFAULT_PIER_MARGIN_CM),
                ): _num(0, 100, 1, "cm"),
                vol.Required(
                    CONF_ALGAE_RADIUS,
                    default=current.get(CONF_ALGAE_RADIUS, DEFAULT_ALGAE_RADIUS_KM),
                ): _num(1, 100, 1, "km"),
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
