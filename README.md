# Baltic Marine for Home Assistant

[![Validate](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/validate.yml/badge.svg)](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/validate.yml)
[![Tests](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/tests.yml/badge.svg)](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/tests.yml)
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace)
[![GitHub release](https://img.shields.io/github/v/release/PilcQ/ha-baltic-marine)](https://github.com/PilcQ/ha-baltic-marine/releases)
[![License](https://img.shields.io/github/license/PilcQ/ha-baltic-marine)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.10%2B-41BDF5?logo=home-assistant)](https://www.home-assistant.io/)
[![Installations](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=installations&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.baltic_marine.total)](https://analytics.home-assistant.io/)
[![Last commit](https://img.shields.io/github/last-commit/PilcQ/ha-baltic-marine)](https://github.com/PilcQ/ha-baltic-marine/commits/main)
[![Issues](https://img.shields.io/github/issues/PilcQ/ha-baltic-marine)](https://github.com/PilcQ/ha-baltic-marine/issues)
[![Stars](https://img.shields.io/github/stars/PilcQ/ha-baltic-marine?style=flat)](https://github.com/PilcQ/ha-baltic-marine/stargazers)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-pilcq-FFDD00?logo=buy-me-a-coffee&logoColor=black)](https://www.buymeacoffee.com/pilcq)

**A marine situational picture for your cottage, pier or boat.** Baltic Marine combines live
AIS vessel traffic with local sea conditions so your dashboard can answer three questions at a
glance:

- 🚢 **Which ship is passing right now?** Name, type, speed, destination and when it passes.
- 🌊 **Is it safe to go out on the water?** A clear *Good / Windy / Warning* state from wind, gusts and waves, now and for the next hours.
- 🏝️ **Will the water reach the pier?** Sea level now and forecast, compared with your own pier height.
- 🦠 **Can I swim?** Cyanobacteria (blue-green algae) observations near you and the water temperature.

<p align="center"><img src="docs/card.png" alt="Baltic Marine card" width="440"><br><sub>Card preview with sample data</sub></p>

Finland (Fintraffic Digitraffic, FMI, SYKE) is supported first. Sweden, Estonia, Germany,
Poland and Denmark are on the roadmap.

## Features

### Vessel traffic (AIS)

| Entity | Description |
| --- | --- |
| `sensor.<name>_vessels_in_range` | Number of vessels within the search radius. Attribute `vessels` lists them (name, type, speed, course, destination, ETA, distance, bearing, CPA). |
| `sensor.<name>_moving_vessels` | Vessels moving faster than the minimum speed. |
| `sensor.<name>_nearest_vessel` | Name of the nearest vessel, with full details as attributes. |
| `sensor.<name>_nearest_vessel_distance` | Distance to the nearest vessel (km). |
| `sensor.<name>_nearest_moving_vessel` | Nearest vessel that is under way. |
| `sensor.<name>_next_passing_vessel` | The approaching vessel whose predicted closest point of approach is within the alert radius. |
| `sensor.<name>_next_pass_time` | When that vessel passes closest (timestamp). |
| `binary_sensor.<name>_vessel_in_alert_zone` | On while any vessel is within the alert radius. |

**Events** for automations:

- `baltic_marine_vessel_entered_alert_zone`
- `baltic_marine_vessel_left_alert_zone`

Event data contains `name`, `mmsi`, `category`, `speed_kn`, `destination`, `distance_km`,
`bearing`, `location` and more.

### Marine weather and pier (FMI)

| Entity | Description |
| --- | --- |
| `sensor.<name>_boating_condition` | **Good / Windy / Warning** right now. Attributes: `reasons` (e.g. `wind_fresh`, `waves_high`), the inputs used and the thresholds. |
| `sensor.<name>_boating_condition_ahead` | Worst condition in the look-ahead window (default 6 h). |
| `sensor.<name>_sea_level` | Sea level (cm vs. theoretical mean water) from the nearest FMI mareograph, with a 48 h forecast in the `forecast` attribute. |
| `sensor.<name>_sea_level_forecast_max` | Highest forecast sea level in the next 24 h. |
| `sensor.<name>_pier_clearance` | How many cm the pier deck is above the water *(when pier height is set)*. |
| `binary_sensor.<name>_pier_flood_risk` | On when the water is, or is forecast to be, within the margin (default 10 cm) of the pier deck *(when pier height is set)*. |
| `sensor.<name>_water_temperature` | Water temperature from the nearest mareograph or wave buoy. |
| `sensor.<name>_wave_height` | Significant wave height at the nearest FMI wave buoy (with period and direction). |
| `sensor.<name>_wave_height_forecast` | WAM wave forecast at your location (sea points only). |
| `sensor.<name>_wind_speed`, `_wind_gust`, `_wind_direction` | FMI Harmonie forecast for the current hour; hourly forecast in attributes. |

### Water quality (SYKE)

| Entity | Description |
| --- | --- |
| `sensor.<name>_cyanobacteria` | Highest cyanobacteria level reported within the algae radius (default 20 km) in the last 7 days: *none / little / abundant / very abundant*, or *no recent observations*. Attributes list the nearest and latest observations with place and note. |
| `sensor.<name>_surface_water_temperature` | Surface water temperature from the nearest SYKE hydrology station (lakes, rivers, coast) within 30 km. |

Cyanobacteria are monitored from June to September, so out of season the sensor shows
*no recent observations*.

The nearest FMI station is picked automatically from its coordinates, so nothing has to be
configured per station.

**Boating condition defaults** (adjustable under *Configure*):

| | Windy from | Warning from |
| --- | --- | --- |
| Wind (10 min mean) | 6 m/s | 10 m/s |
| Gusts | | 14 m/s |
| Significant wave height | 0.5 m | 1.0 m |

These suit small boats in coastal and archipelago waters. Always check the official
[FMI marine forecast and warnings](https://en.ilmatieteenlaitos.fi/marine-weather-online) before heading out.

You can add several locations (for example the cottage and the home marina). Each one is its
own device.

## Marine Hub card

The integration ships its own dashboard card and loads it automatically, so there is nothing
extra to install. Add it from the card picker (**Baltic Marine**) or in YAML:

```yaml
type: custom:baltic-marine-card
device_id: 0123456789abcdef   # optional, defaults to the first Baltic Marine location
vessels: 5                    # nearby vessels to list
show_weather: true
show_sea_level: true
show_algae: true
show_vessels: true
```

The card shows the boating condition (now and ahead), wind, waves and water temperature,
the sea level forecast with your pier line, the cyanobacteria situation, the next passing ship
and the nearest vessels. It is translated into English and Finnish and follows your theme.
Tap any section to open the entity's details.

## Installation

### Marketplace (recommended)

1. Open **Settings → Marketplace** in Home Assistant.
2. Add `https://github.com/PilcQ/ha-baltic-marine` as a custom repository (category: Integration).
3. Install **Baltic Marine** and restart Home Assistant.

### Manual

Copy `custom_components/baltic_marine` into your `config/custom_components/` folder and restart.

## Configuration

**Settings → Devices & services → Add integration → Baltic Marine**

| Option | Default | Description |
| --- | --- | --- |
| Name | HA location name | Shown as the device name, e.g. "Cottage". |
| Location | HA home | Pick the spot on the map, e.g. your pier. |
| Search radius | 10 km | Vessels inside this radius are tracked (max 100 km). |
| Alert radius | 2 km | Triggers the binary sensor and events. |
| Pier height | *(empty)* | Pier deck height in **cm above theoretical mean water** (the reference FMI uses for sea level). Leave empty to skip pier sensors. |

Under **Configure** you can also set the update interval (default 60 s), ignore stale positions
(default 20 min), the minimum speed of a "moving" vessel and a ship type filter
(passenger, cargo, tanker, tug, pleasure craft and so on), the pier height and flood margin,
the boating condition look-ahead and all boating condition thresholds.

> **How do I find my pier height?** Measure the deck height above the water on a day when
> `sensor.<name>_sea_level` is known, then add the two: *pier height = measured height + sea level*.
> Example: deck is 65 cm above the water while sea level is +15 cm → pier height 80 cm.

## Automation examples

Notify when a specific ferry comes close to the pier:

```yaml
automation:
  - alias: "Viking Grace near the pier"
    triggers:
      - trigger: event
        event_type: baltic_marine_vessel_entered_alert_zone
        event_data:
          name: "Viking Grace"
    actions:
      - action: notify.mobile_app_phone
        data:
          title: "🚢 {{ trigger.event.data.name }}"
          message: >
            {{ trigger.event.data.distance_km }} km from {{ trigger.event.data.location }},
            {{ trigger.event.data.speed_kn }} kn → {{ trigger.event.data.destination }}
```

Any cargo ship or tanker inside the alert zone:

```yaml
triggers:
  - trigger: event
    event_type: baltic_marine_vessel_entered_alert_zone
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.category in ['cargo', 'tanker'] }}"
```

Warn when the water is about to reach the pier:

```yaml
automation:
  - alias: "Sea level near the pier"
    triggers:
      - trigger: state
        entity_id: binary_sensor.cottage_pier_flood_risk
        to: "on"
    actions:
      - action: notify.mobile_app_phone
        data:
          title: "🌊 Sea level rising"
          message: >
            Forecast max {{ states('sensor.cottage_sea_level_forecast_max') }} cm,
            pier clearance now {{ states('sensor.cottage_pier_clearance') }} cm.
```

## Data sources

| Source | Data | Licence |
| --- | --- | --- |
| [Fintraffic Digitraffic Marine](https://www.digitraffic.fi/en/marine-traffic/) | AIS vessel positions and metadata | CC 4.0 BY |
| [Finnish Environment Institute SYKE](https://www.syke.fi/en-US/Open_information/Open_web_services/Environmental_data_API) | Cyanobacteria observations (vesi.fi / Järviwiki), surface water temperature | CC BY 4.0 |
| [Finnish Meteorological Institute open data](https://en.ilmatieteenlaitos.fi/open-data) | Sea level (mareographs and forecast), wave buoys, WAM wave forecast, Harmonie wind forecast, water temperature | CC BY 4.0 |

AIS coverage comes from Fintraffic's Finnish receiver network: the Gulf of Finland, the
Archipelago Sea, Åland, the Gulf of Bothnia and parts of the northern Baltic Proper.

## Roadmap

- [x] 0.1: Digitraffic AIS vessels, alert zone, events
- [x] 0.2: FMI marine weather (waves, wind, sea level), "boating conditions" state, sea level vs. pier
- [x] 0.3: SYKE water temperature and cyanobacteria situation, Marine Hub dashboard card
- [x] 1.0: First public release
- [ ] Next: Sweden (SMHI, Sjöfartsverket), Estonia, Germany (BSH), Denmark, Poland

## Development

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
```

## Support

- 🐛 Found a bug or have an idea? [Open an issue](https://github.com/PilcQ/ha-baltic-marine/issues).
- 💬 Questions and discussion: [GitHub Discussions](https://github.com/PilcQ/ha-baltic-marine/discussions).
- ⭐ If this integration is useful to you, please star the repository.

If you like this project, you can support its development:

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-pilcq-FFDD00?logo=buy-me-a-coffee&logoColor=black&style=for-the-badge)](https://www.buymeacoffee.com/pilcq)

<a href="https://www.buymeacoffee.com/pilcq" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="50"></a>
