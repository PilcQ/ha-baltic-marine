"""Constants for the Baltic Marine integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "baltic_marine"
NAME: Final = "Baltic Marine"
MANUFACTURER: Final = "Baltic Marine"

# Config entry keys
CONF_RADIUS: Final = "radius"
CONF_ALERT_RADIUS: Final = "alert_radius"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_MAX_AGE: Final = "max_age"
CONF_SHIP_CATEGORIES: Final = "ship_categories"
CONF_MIN_SPEED: Final = "min_speed"
CONF_SHOW_ON_MAP: Final = "show_on_map"
CONF_WATER_BODY: Final = "water_body"
CONF_PIER_HEIGHT: Final = "pier_height"
# What the height was measured against; None for heights typed in by hand
CONF_PIER_REFERENCE: Final = "pier_reference"
# Form field only: the deck above the water right now
CONF_PIER_ABOVE_WATER: Final = "pier_above_water"
CONF_ALGAE_RADIUS: Final = "algae_radius"
CONF_PIER_MARGIN: Final = "pier_margin"
CONF_FORECAST_HOURS: Final = "forecast_hours"
CONF_WIND_WINDY: Final = "wind_windy"
CONF_WIND_WARNING: Final = "wind_warning"
CONF_GUST_WARNING: Final = "gust_warning"
CONF_WAVE_WINDY: Final = "wave_windy"
CONF_WAVE_WARNING: Final = "wave_warning"
CONF_WARNING_RADIUS: Final = "warning_radius"
CONF_WATCH_AREA: Final = "watch_area"

# Defaults
DEFAULT_RADIUS_KM: Final = 10.0
DEFAULT_ALERT_RADIUS_KM: Final = 2.0
DEFAULT_SCAN_INTERVAL_S: Final = 60
DEFAULT_MAX_AGE_MIN: Final = 20
DEFAULT_MIN_SPEED_KN: Final = 0.5
DEFAULT_SHOW_ON_MAP: Final = True
WATER_BODY_AUTO: Final = "auto"
WATER_BODY_SEA: Final = "sea"
WATER_BODY_LAKE: Final = "lake"
WATER_BODIES: Final = [WATER_BODY_AUTO, WATER_BODY_SEA, WATER_BODY_LAKE]
# Auto: a lake station this close wins over sea gauges (unless a sea gauge is about as
# close). With the water body set to "lake", stations up to MAX_LAKE_STATION_KM are used.
AUTO_LAKE_STATION_KM: Final = 15.0
MAX_LAKE_STATION_KM: Final = 60.0
MARKER_URL: Final = "/baltic_marine/markers"

DEFAULT_PIER_MARGIN_CM: Final = 10.0
DEFAULT_FORECAST_HOURS: Final = 6
DEFAULT_ALGAE_RADIUS_KM: Final = 20.0
DEFAULT_ALGAE_DAYS: Final = 7
MAX_SYKE_TEMPERATURE_KM: Final = 30.0

MIN_SCAN_INTERVAL_S: Final = 30
DEFAULT_WARNING_RADIUS_KM: Final = 50.0
WARNINGS_SCAN_INTERVAL: Final = 15  # minutes
WEATHER_SCAN_INTERVAL: Final = timedelta(minutes=15)
# Use a wave buoy observation for the boating condition only if it is this close
MAX_BUOY_DISTANCE_KM: Final = 60.0
# Use a mareograph observation only if it is this close
MAX_MAREOGRAPH_DISTANCE_KM: Final = 120.0
# Water body "auto": with no sea gauge this close and no sea level forecast for
# the spot, the location is inland and gets no sea data at all
COASTAL_GAUGE_KM: Final = 80.0
COASTAL_FORECAST_KM: Final = 30.0
# A pier this far above or below the water was given against another reference
MAX_PLAUSIBLE_CLEARANCE_CM: Final = 1000.0
MAX_RADIUS_KM: Final = 100.0
MAX_WATCH_AREA_KM: Final = 300.0

METADATA_TTL: Final = timedelta(hours=6)
METADATA_MISS_TTL: Final = timedelta(hours=1)
METADATA_CONCURRENCY: Final = 4
# When no vessel details could be read, leave them alone this long
METADATA_RETRY: Final = timedelta(minutes=5)

# Seconds. Every source has a limit of its own, so that a slow one can't hold up the others.
SETUP_WAIT: Final = 15  # setup goes on without the sources that have not answered by then
WEATHER_SOURCE_TIMEOUT: Final = 30
EXTRA_SOURCE_TIMEOUT: Final = 20
SYKE_TIMEOUT: Final = 60
# A source that is polled seldom is tried again this soon after a failure
FIRST_RETRY: Final = timedelta(minutes=1)
# The last good answer of a Swedish, Estonian or lake source is used this long if it fails
EXTRA_SOURCE_KEEP: Final = timedelta(hours=3)

# Events fired on the HA event bus
EVENT_VESSEL_ENTERED_ALERT_ZONE: Final = f"{DOMAIN}_vessel_entered_alert_zone"
EVENT_VESSEL_LEFT_ALERT_ZONE: Final = f"{DOMAIN}_vessel_left_alert_zone"
EVENT_VESSEL_ABNORMAL_STATUS: Final = f"{DOMAIN}_vessel_abnormal_status"
EVENT_NAVIGATIONAL_WARNING: Final = f"{DOMAIN}_navigational_warning"

# The same vessel and status fire a new event only after this long without the status,
# so a gap in the reception does not notify again
ABNORMAL_STATUS_MEMORY: Final = timedelta(hours=6)

# Max vessels listed in the "vessels in range" sensor attributes (recorder friendliness)
MAX_VESSELS_IN_ATTRIBUTES: Final = 25
MAX_WARNINGS_IN_ATTRIBUTES: Final = 25

ATTRIBUTION: Final = "Vessel data: Fintraffic / digitraffic.fi, licence CC 4.0 BY"
ATTRIBUTION_FMI: Final = (
    "Weather and sea data: Finnish Meteorological Institute (CC BY 4.0), "
    "SMHI (CC BY 4.0), Estonian Environment Agency"
)
ATTRIBUTION_TRAFICOM: Final = (
    "Navigational warnings: Finnish Transport and Communications Agency Traficom, CC BY 4.0"
)
ATTRIBUTION_SYKE: Final = "Water data: Finnish Environment Institute SYKE, CC BY 4.0"

# Area where Fintraffic's AIS network (Digitraffic) sees vessels, plus Finnish
# inland waters: Finland, Gulf of Finland (incl. the Estonian north coast),
# Archipelago Sea, Åland, Åland Sea and the Gulf of Bothnia (incl. the Swedish
# east coast). Polygon of (lon, lat) points.
COVERAGE_AREA: Final = (
    (19.0, 59.2),
    (28.5, 59.2),
    (31.6, 60.0),
    (31.6, 62.5),
    (30.5, 64.5),
    (29.5, 66.5),
    (29.5, 70.1),
    (26.0, 70.1),
    (20.5, 69.1),
    (23.5, 67.0),
    (23.5, 66.0),
    (21.0, 65.5),
    (20.0, 64.0),
    (18.5, 63.0),
    (16.9, 61.0),
    (17.0, 60.5),
    (18.0, 60.0),
    (18.7, 59.6),
)
