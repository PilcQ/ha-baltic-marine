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

# Defaults
DEFAULT_RADIUS_KM: Final = 10.0
DEFAULT_ALERT_RADIUS_KM: Final = 2.0
DEFAULT_SCAN_INTERVAL_S: Final = 60
DEFAULT_MAX_AGE_MIN: Final = 20
DEFAULT_MIN_SPEED_KN: Final = 0.5

MIN_SCAN_INTERVAL_S: Final = 30
MAX_RADIUS_KM: Final = 100.0

METADATA_TTL: Final = timedelta(hours=6)
METADATA_MISS_TTL: Final = timedelta(hours=1)
METADATA_CONCURRENCY: Final = 4

# Events fired on the HA event bus
EVENT_VESSEL_ENTERED_ALERT_ZONE: Final = f"{DOMAIN}_vessel_entered_alert_zone"
EVENT_VESSEL_LEFT_ALERT_ZONE: Final = f"{DOMAIN}_vessel_left_alert_zone"

# Max vessels listed in the "vessels in range" sensor attributes (recorder friendliness)
MAX_VESSELS_IN_ATTRIBUTES: Final = 25

ATTRIBUTION: Final = "Vessel data: Fintraffic / digitraffic.fi, licence CC 4.0 BY"
