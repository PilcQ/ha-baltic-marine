"""Config flow for Baltic Marine."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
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
    MAX_RADIUS_KM,
    MIN_SCAN_INTERVAL_S,
)
from .models import ShipCategory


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
            if user_input[CONF_ALERT_RADIUS] > user_input[CONF_RADIUS]:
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
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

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
        if user_input is not None:
            if user_input[CONF_ALERT_RADIUS] > user_input[CONF_RADIUS]:
                errors[CONF_ALERT_RADIUS] = "alert_radius_too_large"
            else:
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
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
