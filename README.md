<p align="center"><img src="custom_components/baltic_marine/brand/icon@2x.png" alt="Baltic Marine icon" width="128"></p>

<h1 align="center">Baltic Marine for Home Assistant</h1>
<p align="center"><i>Finland · Suomi · Åland · Gulf of Finland · Gulf of Bothnia</i></p>

<p align="center">
  <b>A marine situational picture for your cottage, pier or boat.</b><br>
  Live AIS ship traffic, marine weather, water level and water quality in one integration and one dashboard card.<br>
  Works in Finland (coast, archipelago and lakes), Åland, the Gulf of Finland including the Estonian north coast,
  and the Gulf of Bothnia including the Swedish coast: the area covered by Fintraffic's AIS receivers.
</p>

<div align="center">

[![Validate](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/validate.yml/badge.svg)](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/validate.yml)
[![Tests](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/tests.yml/badge.svg)](https://github.com/PilcQ/ha-baltic-marine/actions/workflows/tests.yml)
[![Marketplace](https://img.shields.io/badge/Marketplace-Default-41BDF5.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=PilcQ&repository=ha-baltic-marine&category=integration)
[![GitHub release](https://img.shields.io/github/v/release/PilcQ/ha-baltic-marine)](https://github.com/PilcQ/ha-baltic-marine/releases)
[![License](https://img.shields.io/github/license/PilcQ/ha-baltic-marine)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.10%2B-41BDF5?logo=home-assistant)](https://www.home-assistant.io/)
[![Installations](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=installations&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.baltic_marine.total)](https://analytics.home-assistant.io/)
[![Last commit](https://img.shields.io/github/last-commit/PilcQ/ha-baltic-marine)](https://github.com/PilcQ/ha-baltic-marine/commits/main)
[![Issues](https://img.shields.io/github/issues/PilcQ/ha-baltic-marine)](https://github.com/PilcQ/ha-baltic-marine/issues)
[![Stars](https://img.shields.io/github/stars/PilcQ/ha-baltic-marine?style=flat)](https://github.com/PilcQ/ha-baltic-marine/stargazers)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-pilcq-FFDD00?logo=buy-me-a-coffee&logoColor=black)](https://www.buymeacoffee.com/pilcq)

</div>

<p align="center"><img src="docs/card.png" alt="Baltic Marine dashboard card" width="420"><br><sub>Marine Hub card (sample data)</sub></p>

> 🌐 **Suomeksi, kuvien kanssa:** [mitä integraatio tekee ja miten saat sen käyttöön](https://www.kulppalabs.fi/home-assistant/baltic-marine/) · *Introduction in Finnish at Kulppa Labs*

## ✨ What it answers

| | Question | How |
| --- | --- | --- |
| 🚢 | **Which ship is passing right now?** | Name, type, speed, destination and minutes until it passes your pier |
| ⛵ | **Is it safe to go out on the water?** | *Good / Windy / Warning* from wind, gusts and waves, now and for the next hours |
| 🏝️ | **Will the water reach the pier?** | Water level now and forecast compared with your own pier height |
| ⚠️ | **Has something happened at sea?** | Vessels that report being aground or not under command, distress transmitters, and the navigational warnings in force |
| 🦠 | **Can I swim?** | Cyanobacteria (blue-green algae) reports nearby and the water temperature |

## 📍 Coverage

Baltic Marine covers **Finland (Suomi)** and the area of Fintraffic's AIS network (Digitraffic):

- 🇫🇮 the whole Finnish coast, archipelago and inland lakes
- 🇦🇽 Åland and the Åland Sea
- 🌊 the Gulf of Finland, including the Estonian north coast (sea level and water temperature from Estonian Environment Agency stations)
- 🌊 the Gulf of Bothnia, including the Swedish east coast (sea level, water temperature and waves from SMHI stations)

Setup checks that your location is inside this area. Other Baltic countries are on the
[roadmap](#-roadmap).

> **Suomeksi:** Baltic Marine tuo Home Assistantiin laivaliikenteen (AIS), merisään, meriveden
> korkeuden laituriin verrattuna, sinilevätilanteen ja veden lämpötilan Suomen rannikolta,
> järviltä, Ahvenanmaalta, Suomenlahdelta ja Pohjanlahdelta. Integraatio ja kortti toimivat
> suomeksi.

## 📑 Contents

- [Coverage](#-coverage)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Entities](#-entities)
- [Accidents and disruptions](#️-accidents-and-disruptions)
- [Marine Hub card](#-marine-hub-card)
- [Vessels on the map](#-vessels-on-the-map)
- [Vessel map card](#️-vessel-map-card)
- [Automation examples](#-automation-examples)
- [Data sources](#-data-sources)
- [Roadmap](#-roadmap)
- [Support](#-support)

## 📦 Installation

### Marketplace (recommended)

[![Open in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=PilcQ&repository=ha-baltic-marine&category=integration)

1. Open **Settings → Marketplace** in Home Assistant and search for **Baltic Marine**, or open the integration directly with the button above.
2. Install **Baltic Marine** and restart Home Assistant.

**If the search does not find it**, add it as a custom repository: **Settings → Marketplace → ⋮ → Custom repositories**, address `https://github.com/PilcQ/ha-baltic-marine`, type **Integration**. Then install it the same way.

### Manual

Copy `custom_components/baltic_marine` into your `config/custom_components/` folder and restart
Home Assistant.

## 🔧 Configuration

**Settings → Devices & services → Add integration → Baltic Marine**

| Option | Default | Description |
| --- | --- | --- |
| Name | HA location name | Device name, e.g. "Cottage". |
| Location | HA home | Pick the spot on the map, e.g. your pier. |
| Search radius | 10 km | Vessels inside this radius are tracked (max 100 km). |
| Alert radius | 2 km | Triggers the alert binary sensor and events. |
| Pier deck above the water now | *(empty)* | Measure from the water to the top of the deck, in cm. The current water level is added for you. Leave empty to skip the pier sensors. |

More options under **Configure**:

| Option | Default |
| --- | --- |
| Update interval (AIS) | 60 s |
| Ignore positions older than | 20 min |
| Minimum speed of a moving vessel | 0.5 kn |
| Show vessels on the map | on |
| Water body | automatic (lake station when the location is by a lake, otherwise the sea) |
| Ship types | all (filter e.g. passenger, cargo, tanker, tug, pleasure craft) |
| Pier flood warning margin | 10 cm |
| Cyanobacteria search radius | 20 km |
| Navigational warning radius | 50 km |
| Watched area | the search radius around your location (move and resize the circle on the map) |
| Boating condition look-ahead | 6 h |
| Boating condition thresholds | see below |

**Boating condition thresholds**

| | Windy from | Warning from |
| --- | --- | --- |
| Wind (10 min mean) | 6 m/s | 10 m/s |
| Gusts | – | 14 m/s |
| Significant wave height | 0.5 m | 1.0 m |

The defaults suit small boats in coastal and archipelago waters.

> [!TIP]
> **How do I set my pier height?** Measure how many cm the deck is above the water and type it in as
> **Pier deck above the water now**, at setup or later under **Configure**. The integration adds the
> current water level and remembers the result, by the sea and by lakes alike. Lake levels are daily
> values, so there the result can be a few cm off. Measure in calm weather.
>
> If you know the exact height, type it into **Pier height, exact** under **Configure**: cm above
> theoretical mean water by the sea (EH2000 where an Estonian station is used), cm N2000 by a lake.

You can add several locations, for example the cottage and the home marina. Each one is its own
device.

To rename or move a location, open its menu (⋮) and pick **Reconfigure**. The entity IDs stay the
same, so automations and dashboards keep working. If the pier changes too, measure it again in the
same form.

## 📊 Entities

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
| `sensor.<name>_boating_condition` | **Good / Windy / Warning** right now (by a lake from the wind only). Attributes: `reasons` (e.g. `wind_fresh`, `waves_high`), the inputs used and the thresholds. |
| `sensor.<name>_boating_condition_ahead` | Worst condition in the look-ahead window (default 6 h). |
| `sensor.<name>_water_level` | **Sea:** water level (cm vs. theoretical mean water, or EH2000 at Estonian stations: see the `reference` attribute) from the nearest mareograph, with a 48 h forecast in the `forecast` attribute. **Lake:** the lake's level from the nearest SYKE station in cm N2000 (shown in metres on the card), with `lake`, `change_24h_cm`, `change_7d_cm` and a daily `history`. The `water_body` attribute tells which one is used. |
| `sensor.<name>_water_level_forecast_max` | Highest forecast water level in the next 24 h. |
| `sensor.<name>_pier_clearance` | How many cm the pier deck is above the water *(when pier height is set)*. |
| `binary_sensor.<name>_pier_flood_risk` | On when the water is, or is forecast to be, within the margin (default 10 cm) of the pier deck *(when pier height is set)*. |
| `sensor.<name>_water_temperature` | Water temperature from the nearest mareograph or wave buoy. |
| `sensor.<name>_wave_height` | Significant wave height at the nearest FMI wave buoy (with period and direction). |
| `sensor.<name>_wave_height_forecast` | WAM wave forecast at your location (sea points only). |
| `sensor.<name>_wind_speed`, `_wind_gust`, `_wind_direction` | FMI Harmonie forecast for the current hour; hourly forecast in attributes. |

> [!NOTE]
> Installations made before 1.3.3 keep the entity IDs `sensor.<name>_sea_level` and `sensor.<name>_sea_level_forecast_max`; only the displayed name changed.

The nearest station is picked automatically from its coordinates, across FMI (Finland),
SMHI (Sweden) and the Estonian Environment Agency, so nothing has to be configured per station.
**Lakes:** when the location is by a lake (a SYKE lake station within 15 km, clearly closer than any
sea gauge), the water level comes from SYKE's lake station instead, converted to N2000. Lake levels
are daily values, so they update once a day. Set **Configure → Water body** to *Lake* or *Sea* if
the automatic choice is wrong; with *Lake*, stations up to 60 km away are used, so check on the `lake`
attribute that it is the right lake. The sea and lakes have different zero points, so you are asked to
measure the pier again when this changes.
Waves and water temperature of the sea are not shown by a lake, and the boating condition is based on
the wind only. If no station describes the spot, the values are unknown.

Estonian stations report sea level vs. EH2000, so they are used only when clearly closer than any
mean-water station, and the 24 h pier forecast is then left out to avoid mixing the two references. The `source` and `station`
attributes tell which one is used.

### Water quality (SYKE)

| Entity | Description |
| --- | --- |
| `sensor.<name>_cyanobacteria` | Highest cyanobacteria level reported within the algae radius (default 20 km) in the last 7 days: *none / little / abundant / very abundant*, or *no recent observations*. Attributes list the nearest and latest observations with place and note. |
| `sensor.<name>_surface_water_temperature` | Surface water temperature from the nearest SYKE hydrology station (lakes, rivers, coast) within 30 km. |

Cyanobacteria are monitored from June to September, so out of season the sensor shows
*no recent observations*.

## ⚠️ Accidents and disruptions

| Entity | Description |
| --- | --- |
| `binary_sensor.<name>_vessel_in_abnormal_state` | On when a vessel within the search radius reports trouble over AIS. The `vessels` attribute lists them, and `alert` tells what they report. |
| `sensor.<name>_navigational_warnings` | Number of Finnish navigational warnings in force within the warning radius (default 50 km). The `warnings` attribute has their texts in English and Finnish, distance and position, and `incidents` counts those about an accident. |

| `sensor.<name>_area_situation` | The most serious thing going on inside the **watched area**, see below. |

| `alert` | Comes from |
| --- | --- |
| `aground` | AIS status *aground*, when the vessel is not moving |
| `not_under_command` | AIS status *not under command*: the vessel can't manoeuvre, for example because of an engine fault |
| `man_overboard`, `distress_beacon` | An active AIS emergency transmitter (man overboard device, AIS-SART or EPIRB). Transmitters under test are ignored. |

<p align="center"><img src="docs/incidents.png" alt="Vessel map card: a vessel aground with a red ring, and the list of navigational warnings" width="462"><br><sub>Example data: these vessels and the rescue operation are made up. Map data © OpenStreetMap contributors, sea marks © OpenSeaMap</sub></p>

- An AIS status is **the vessel's own report, not proof of an accident**. Crews sometimes set it by
  mistake or forget it on.
- *Restricted manoeuvrability* does not count as trouble, because cable ferries, dredgers and buoy
  tenders use it every day.
- A warning counts as an incident (`incident: true`) when it is about for example search and rescue, a
  grounding, a wreck, an oil spill or a drifting object. This is worked out from the warning's type and
  its English text, so read the warning itself.
- Vessels in trouble are shown whatever ship types you have chosen in the options.
- The warnings are read every 15 minutes, and they cover Finnish waters only.

### Area situation

Pick the area on the map under **Configure → Watched area**: move the circle and change its size (at
most 300 km). It does not have to be around your location, so you can watch for example a fairway or the
waters you are going to sail. The state is the most serious of these:

| State | Meaning |
| --- | --- |
| `distress` | An active emergency transmitter |
| `aground` | A vessel reports being aground |
| `not_under_command` | A vessel reports that it can't manoeuvre |
| `incident` | A navigational warning about an accident |
| `navigational_warning` | Another navigational warning |
| `normal` | Nothing reported |

The `situations` attribute lists everything found, and `vessels` and `warnings` have the details. If one
of the sources can't be read and the other has nothing to tell, the state is *unknown* and not `normal`.
The map card draws an area of your own as a dotted circle.

**Events** for automations: `baltic_marine_vessel_abnormal_status` and
`baltic_marine_navigational_warning`. Trouble and warnings that are already there when Home Assistant
starts do not fire events.

> [!WARNING]
> Not for emergency monitoring. AIS reception has gaps and small boats often have no transmitter. In an
> emergency at sea in Finland, call the maritime rescue number **0294 1000** or use VHF channel 16.

## 🧩 Marine Hub card

The integration ships its own dashboard card and loads it automatically: there is nothing extra
to install. Add **Baltic Marine** from the card picker, or in YAML:

```yaml
type: custom:baltic-marine-card
device_id: 0123456789abcdef   # optional, defaults to the first Baltic Marine location
vessels: 5                    # nearby vessels to list
show_weather: true
show_sea_level: true
show_algae: true
show_vessels: true
show_warnings: true           # vessels in trouble and navigational warnings
```

The card shows the boating condition (now and ahead), wind, waves and water temperature, the
water level forecast with your pier line, the cyanobacteria situation, the next passing ship and
the nearest vessels. It is translated into English and Finnish, follows your theme, and opens
the entity details when you tap a section.

## 🛳 Vessels on the map

Every vessel inside the search radius is also a `geo_location` entity, so it shows on the
Home Assistant **Map** with a marker for its type. The entities come and go with the vessels
and are not added to the entity registry.

```yaml
type: map
geo_location_sources:
  - baltic_marine
entities:
  - zone.home
  - sensor.<name>_nearest_vessel
  - sensor.<name>_nearest_moving_vessel
hours_to_show: 0
```

The nearest vessel, nearest moving vessel and next passing vessel sensors show on the map with
the same ship marker in a **gold ring**, so they stand out from the other vessels.

<p align="center"><img src="docs/map.jpg" alt="Vessels on the Home Assistant map off Hanko" width="640"><br><sub>Vessels off Hanko on the Home Assistant map. Map data © OpenStreetMap contributors</sub></p>

<p align="center"><img src="docs/markers.png" alt="Map markers by ship type" width="560"></p>

Moving vessels get an arrow on the marker that points in the direction of travel. Each marker has the vessel's name, distance (km), speed, course, destination and ETA as
attributes. Turn the feature off in **Configure → Show vessels on the map**.

> [!TIP]
> In a busy harbour this adds many short-lived entities to the history. To keep the database
> small, exclude them from the recorder:
>
> ```yaml
> recorder:
>   exclude:
>     entity_globs:
>       - geo_location.*
> ```

## 🗺️ Vessel map card

A second card, **Baltic Marine vessel map**, draws a sea chart of your location with every
vessel in range on it. It comes with the integration, so there is nothing more to install:
pick it from **Add card**, or paste this:

```yaml
type: custom:baltic-marine-map-card
```

<p align="center"><img src="docs/map-card.png" alt="Vessel map card off Helsinki with the vessel list open below the map" width="460"><br><sub>Example data: these vessels are made up. Map data © OpenStreetMap contributors, sea marks © OpenSeaMap</sub></p>

- The map opens centred on your location (pier) and zoomed so that the whole search radius fits.
  The dashed circle is the search radius, the orange one the alert radius.
- Each vessel has the same ship marker as on the Home Assistant map, with an arrow for the
  direction of travel and its name beside it. The nearest vessel has the **gold ring**.
- Moving vessels leave a **wake** that shows where they have come from since the dashboard was opened.
- Below the map, **Vessels** and **Navigational warnings** open as lists of what is on the map. Vessels in
  trouble and incidents come first, then the nearest. Tap a row to see the details and find it on the map.
- Tap a vessel on the map to see its speed, course, destination, ETA, distance and length in the list.
  **Details** opens the vessel's map entity.
- The label in the corner tells the number of vessels. It turns red when a vessel is in trouble or a warning
  is about an accident: tap it to see which one.
- A vessel in trouble has a **red ring** and a red name. **Navigational warnings** are drawn as triangles,
  lines and areas, incidents in red. Tap one to read it.
- The **full-screen button** opens the map over the whole screen. Details then show on top of the map.
- **Sea marks** from OpenSeaMap (buoys, lights, fairways) are drawn on top of the map.
- On a phone one finger moves the map and two fingers zoom it. With `touch_pan: two_fingers` two
  fingers move the map and one finger scrolls the dashboard.
- Drag to move, use **+ / −** (or double-tap, pinch, or Ctrl + mouse wheel) to zoom, and the
  target button to go back to your location. Plain scrolling still scrolls the dashboard.
- Light or dark map follows your theme.
- Names are shown where they fit, so a busy harbour stays readable. Tap a marker to see the rest.

| Option | Default | |
| --- | --- | --- |
| `device_id` | first location | Which Baltic Marine location to show |
| `height` | `400` | Height of the map in pixels |
| `zoom` | fits the radius | Fixed zoom level, 3–17 |
| `theme` | `auto` | `auto`, `light` or `dark` map |
| `touch_pan` | `one_finger` | `one_finger` or `two_fingers`: how the map is moved on a phone |
| `seamarks` | `true` | OpenSeaMap sea marks on top |
| `tile_url` | OpenStreetMap | Your own raster tile server, e.g. `https://example.com/{z}/{x}/{y}.png` |
| `labels` | `true` | Vessel names beside the markers |
| `trails` | `true` | Wakes of moving vessels |
| `show_radius` | `true` | Search and alert radius circles |
| `warnings` | `true` | Navigational warnings in force |
| `show_list` | `true` | Lists below the map. When off, details show on top of the map |
| `vessels_open` | `false` | Vessel list open from the start |
| `warnings_open` | `false` | Warning list open from the start |

The card shows all vessels when **Show vessels on the map** is on (the default). With it off, it
shows the 25 nearest from the *Vessels in range* sensor. The background map is loaded from
OpenStreetMap and the sea marks from OpenSeaMap, so the browser showing the dashboard needs
internet access.

## 🤖 Automation examples

Each example is also a **blueprint**: press the import button, choose **Create automation**, pick your phone and save. No YAML needed.

| Blueprint | What it does | Import |
|---|---|---|
| [Vessel nearby](blueprints/automation/baltic_marine/vessel_nearby.yaml) | Notifies when a vessel enters the alert zone. Limit it by location, vessel name or ship type. | [![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-baltic-marine%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fbaltic_marine%2Fvessel_nearby.yaml) |
| [Water close to the pier](blueprints/automation/baltic_marine/pier_water_level.yaml) | Notifies when the water is, or is forecast to come within 24 h, close to the pier deck. | [![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-baltic-marine%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fbaltic_marine%2Fpier_water_level.yaml) |
| [Trouble at sea](blueprints/automation/baltic_marine/incident_nearby.yaml) | Notifies when a vessel nearby reports being aground or not under command, when a distress transmitter is active, or when a new navigational warning is about an accident. | [![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-baltic-marine%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fbaltic_marine%2Fincident_nearby.yaml) |
| [Watched area](blueprints/automation/baltic_marine/area_situation.yaml) | Notifies when the situation of the watched area gets worse: a distress signal, a vessel aground or not under command, or a warning. | [![Import the blueprint into Home Assistant](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FPilcQ%2Fha-baltic-marine%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fbaltic_marine%2Farea_situation.yaml) |

Nothing is sent for changes that happen while Home Assistant is off. If you prefer to write your own, start from these:

### Ferry close to the pier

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

### Cargo ship or tanker passing

```yaml
automation:
  - alias: "Cargo ship or tanker near the pier"
    triggers:
      - trigger: event
        event_type: baltic_marine_vessel_entered_alert_zone
    conditions:
      - condition: template
        value_template: "{{ trigger.event.data.category in ['cargo', 'tanker'] }}"
    actions:
      - action: notify.mobile_app_phone
        data:
          message: "{{ trigger.event.data.name }} ({{ trigger.event.data.category }}) is passing"
```

### Water about to reach the pier

```yaml
automation:
  - alias: "Water level near the pier"
    triggers:
      - trigger: state
        entity_id: binary_sensor.cottage_pier_flood_risk
        to: "on"
    actions:
      - action: notify.mobile_app_phone
        data:
          title: "🌊 Water level rising"
          message: >
            Forecast max {{ states('sensor.cottage_water_level_forecast_max') }} cm,
            pier clearance now {{ states('sensor.cottage_pier_clearance') }} cm.
```

### Vessel aground or adrift nearby

```yaml
automation:
  - alias: "Vessel in trouble"
    triggers:
      - trigger: event
        event_type: baltic_marine_vessel_abnormal_status
    actions:
      - action: notify.mobile_app_phone
        data:
          title: "⚠️ {{ trigger.event.data.name }}"
          message: >
            AIS status {{ trigger.event.data.alert | replace('_', ' ') }},
            {{ trigger.event.data.distance_km }} km from {{ trigger.event.data.location }}
```

## 🔗 Data sources

| Source | Data | Licence |
| --- | --- | --- |
| [Fintraffic Digitraffic Marine](https://www.digitraffic.fi/en/marine-traffic/) | AIS vessel positions and metadata | CC 4.0 BY |
| [Finnish Environment Institute SYKE](https://www.syke.fi/en-US/Open_information/Open_web_services/Environmental_data_API) | Cyanobacteria observations (vesi.fi / Järviwiki), surface water temperature, lake water levels | CC BY 4.0 |
| [Traficom](https://www.traficom.fi/fi/uutiset/merivaroitukset-saatavilla-traficomin-paikkatietopalvelusta-1312026-alkaen) | Finnish navigational warnings in force | CC BY 4.0 |
| [SMHI open data](https://opendata.smhi.se/apidocs/ocobs/) | Swedish coastal stations: sea level (vs. mean water), water temperature, wave height | CC BY 4.0 |
| [Estonian Environment Agency (Ilmateenistus)](https://www.ilmateenistus.ee/ilma_andmed/xml/observations.php) | Estonian coastal stations: sea level (vs. EH2000), water temperature | Open data, attribution: Keskkonnaagentuur |
| [Finnish Meteorological Institute open data](https://en.ilmatieteenlaitos.fi/open-data) | Sea level (mareographs and forecast), wave buoys, WAM wave forecast, Harmonie wind forecast, water temperature | CC BY 4.0 |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | Background map of the vessel map card | ODbL |
| [OpenSeaMap](https://www.openseamap.org) | Sea marks on the vessel map card | CC BY-SA 2.0 |

AIS coverage comes from Fintraffic's Finnish receiver network: the Gulf of Finland, the
Archipelago Sea, Åland, the Gulf of Bothnia and parts of the northern Baltic Proper.

> [!IMPORTANT]
> This integration is not affiliated with Fintraffic, Traficom, FMI, SYKE, SMHI or the Estonian Environment Agency, and it is **not a navigation
> aid**. Always check the official [FMI marine forecast and warnings](https://en.ilmatieteenlaitos.fi/marine-weather-online)
> before heading out.

## 🩺 Troubleshooting

| Problem | What to do |
| --- | --- |
| "Could not reach Digitraffic" | Try again in a few minutes. Vessel data comes from Fintraffic's Digitraffic service. |
| "This location is outside the supported area" | See [Coverage](#-coverage). |
| No vessels | Widen the search radius under **Configure**, and check the ship type filter and *Ignore positions older than*. |
| "Measure the pier again" under Repairs | The saved height can't be compared with the water level in use. Measure how many cm the deck is above the water and fill it in under **Configure**. |
| Some entities are unavailable | One data source is not answering. The others keep working, and the missing one is tried again by itself. |
| The card does not show up | Reload the page without the cache (Ctrl+F5), or restart the mobile app. |

When you report a problem, you can attach the diagnostics: the menu (⋮) of the location →
**Download diagnostics**. The coordinates, and other details that
could be used to work out your location, are removed from the file.

## 🗑️ Removal

1. Remove the Marine Hub cards from your dashboards.
2. **Settings → Devices & services → Baltic Marine**: delete each location from its menu (⋮).
3. Remove the integration in the Marketplace. If you installed it by hand, delete the folder
   `config/custom_components/baltic_marine`.
4. Restart Home Assistant.

## 🧭 Roadmap

- [x] 0.1: Digitraffic AIS vessels, alert zone, events
- [x] 0.2: FMI marine weather (waves, wind, sea level), "boating conditions" state, sea level vs. pier
- [x] 0.3: SYKE water temperature and cyanobacteria situation, Marine Hub dashboard card
- [x] 1.0: First public release
- [x] 1.1: Coverage check for the Digitraffic area, Swedish Gulf of Bothnia stations (SMHI)
- [x] 1.2: Estonian north coast stations (sea level, water temperature)
- [x] 1.3: Vessels on the Home Assistant map
- [x] 1.4: Lake water levels (SYKE) for lake locations
- [x] 1.7: Vessel map card with sea marks and wakes
- [x] 1.8: Vessels in trouble and navigational warnings
- [x] 1.9: Watched area picked on the map
- [ ] Next: the rest of the Baltic (Sweden south, Estonia west coast, Latvia, Germany, Denmark, Poland)

<details>
<summary><b>🛠️ Development</b></summary>

```bash
python -m venv venv && . venv/bin/activate
pip install -r requirements_test.txt
pytest
ruff check . && ruff format --check .
```

**Releasing:** bump `version` in `custom_components/baltic_marine/manifest.json` and add a
matching `## <version>` section to [CHANGELOG.md](CHANGELOG.md). When the change reaches `main`
and the tests pass, the *Auto release* workflow tags `v<version>`, publishes the release with
those notes and attaches `baltic_marine.zip`.

</details>

## 💬 Support

More integrations and phone apps for Finland: [Kulppa Labs](https://www.kulppalabs.fi/home-assistant/).

- 🐛 Found a bug or have an idea? [Open an issue](https://github.com/PilcQ/ha-baltic-marine/issues).
- 💬 Questions and discussion: [GitHub Discussions](https://github.com/PilcQ/ha-baltic-marine/discussions).
- ⭐ If this integration is useful to you, please star the repository.

If you like this project, you can support its development:

<a href="https://www.buymeacoffee.com/pilcq" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="50"></a>
