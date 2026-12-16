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
- 🌊 **Is it safe to go out on the water?** *(coming in 0.2: FMI waves, wind and sea level)*
- 🏝️ **Will the water reach the pier?** *(coming in 0.2: sea level vs. your pier height)*

Finland (Fintraffic Digitraffic, FMI, SYKE) is supported first. Sweden, Estonia, Germany,
Poland and Denmark are on the roadmap.

## Features (v0.1)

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

You can add several locations (for example the cottage and the home marina). Each one is its
own device.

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

Under **Configure** you can also set the update interval (default 60 s), ignore stale positions
(default 20 min), the minimum speed of a "moving" vessel and a ship type filter
(passenger, cargo, tanker, tug, pleasure craft and so on).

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

## Data sources

| Source | Data | Licence |
| --- | --- | --- |
| [Fintraffic Digitraffic Marine](https://www.digitraffic.fi/en/marine-traffic/) | AIS vessel positions and metadata | CC 4.0 BY |

AIS coverage comes from Fintraffic's Finnish receiver network: the Gulf of Finland, the
Archipelago Sea, Åland, the Gulf of Bothnia and parts of the northern Baltic Proper.

## Roadmap

- [x] 0.1: Digitraffic AIS vessels, alert zone, events
- [ ] 0.2: FMI marine weather (waves, wind, sea level), "boating conditions" state, sea level vs. pier
- [ ] 0.3: SYKE water temperature and algae situation, Marine Hub dashboard card
- [ ] 1.0: Marketplace release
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
