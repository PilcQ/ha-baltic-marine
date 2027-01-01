# Changelog

Release notes are taken from this file: the section whose heading matches the version in `manifest.json`.

## 1.10.2

### ⏱️ A slow or broken source no longer holds up the rest
- Vessel positions no longer wait for vessel details: names and other details get at most 10 seconds per update. When there are many vessels, the details come in one request instead of one request per vessel, which is much faster in busy waters.
- Every weather and water source has a time limit of its own, so a slow Swedish, Estonian or SYKE service can't delay the FMI data. An answer in an unexpected form affects only that source.
- If the vessel data is down, the weather and the water level still work, and the other way round. Before, one of them being down at startup stopped the whole integration.
- Home Assistant's startup waits at most 15 seconds for the sources. The rest come in the background.
- After a failure, the weather, SYKE and navigational warnings are tried again in a minute, and then less and less often, instead of after 15 to 60 minutes.
- If the Swedish, Estonian or lake data fails for a moment, the last good values are used for up to 3 hours. The observation time still tells how old they are.
- Vessel map card: map tiles that failed to load are tried again after a minute.

## 1.10.1

- Baltic Marine can be found by searching the Home Assistant Marketplace. The installation steps lead with that, and adding a custom repository is the fallback.
- The integration itself works as before.

## 1.10.0

### 🗺️ Vessel map card
- New look, the same as in the other PilcQ map cards: space around the map, the name of the location above it, and rounded corners.
- New lists below the map: **Vessels** and **Navigational warnings**. Open one to see what is on the map. Vessels in trouble and incidents come first, then the nearest. Tap a row to see the details and find it on the map.
- The label in the corner tells the number of vessels. It turns red when a vessel is in trouble or a warning is about an accident.
- Details of a tapped vessel now show in the list. In full screen, or with `show_list: false`, they still show on top of the map.
- Numbers, dates and times follow the format chosen in your Home Assistant profile.
- In the sections view the card is now as high as its content. If you have set the number of rows yourself, the card keeps it and long lists scroll inside the card.
- New options: `show_list`, `vessels_open` and `warnings_open`.

## 1.9.0

### 🗺️ Watch an area you pick on the map
- New sensor **Area situation**: the most serious thing going on inside the watched area. The states are distress signal, vessel aground, vessel not under command, incident warning, navigational warning and nothing reported.
- Pick the area under **Configure → Watched area** by moving and resizing the circle on the map. It can be somewhere else than your location. By default it is the search radius around your location.
- The vessel map card draws your own area as a dotted circle, with the vessels in trouble and the warnings inside it.
- New blueprint **Watched area**: a notification when the situation gets worse.

## 1.8.0

### ⚠️ Accidents and disruptions at sea
- New binary sensor **Vessel in abnormal state**: on when a vessel within the search radius reports over AIS that it is aground or not under command, or when an emergency transmitter (man overboard, AIS-SART, EPIRB) is active. This is the vessel's own report, not proof of an accident.
- New sensor **Navigational warnings**: the Finnish warnings in force near your location (Traficom), with texts in English and Finnish. Warnings about accidents are marked as incidents. The radius is 50 km by default and can be changed under **Configure**.
- New events `baltic_marine_vessel_abnormal_status` and `baltic_marine_navigational_warning`, and a blueprint **Trouble at sea** that sends them to your phone.

### 🗺️ Cards
- Vessel map card: a red ring around a vessel in trouble, and the navigational warnings as triangles, lines and areas. Tap one to read it.
- Vessel map card: new full-screen button.
- Marine Hub card: vessels in trouble at the top, and the most important navigational warnings. Hide them with `show_warnings: false`.

## 1.7.7

### 🗺️ Vessel map card
- New option: move the map with two fingers on a phone, so that one finger scrolls the dashboard. One finger still moves the map by default. Two fingers now also drag the map, not only zoom it.

### 🐛 Fixed
- Responses of the data sources are read and decoded outside Home Assistant's event loop.
- Error messages in the log no longer contain request addresses, which could include coordinates.

## 1.7.6

### 🔒 Privacy
- The diagnostics file no longer has details that could be used to work out your location: the distance, bearing and closest approach of the vessels, the name you gave the location, the name of the water temperature station, the pier height, and the water level on lakes.
- If you have shared a diagnostics file in public, for example in an issue, consider removing it.

## 1.7.5

### 🐛 Fixed
- The dashboard card could show "Custom element doesn't exist" when Home Assistant was opened. The card now waits until Home Assistant is ready.

## 1.7.4

### 🌐 README
- README: a link to an illustrated introduction in Finnish at [Kulppa Labs](https://www.kulppalabs.fi/home-assistant/baltic-marine/).
- The integration itself works as before.

## 1.7.3

### 🗺️ Vessel map card: map tiles load again
- OpenStreetMap blocked the map tiles ("403 Access blocked") because Home Assistant does not tell other sites which page is asking. The card now sends only your Home Assistant address (no page path) with the tile requests, as OpenStreetMap's tile usage policy requires.
- After updating, reload the dashboard (Ctrl + Shift + R) so the browser drops the old card and the blocked tiles.

## 1.7.2

### 🗺️ Vessel map card fits its space
- In the sections view the map now fills the whole card, with no empty space below it. Make the card taller or shorter by dragging its size in the dashboard editor.

## 1.7.1

### 🗺️ Vessel map card fixes
- The background map now comes from OpenStreetMap. The map service used in 1.7.0 started to require an API key and showed a watermark over the map.
- The dark map is made from the same map, so it follows your theme without a key.
- New option `tile_url` for your own tile server.
- Names no longer pile on top of each other in a busy harbour: they are shown where they fit, the nearest and moving vessels first.
- A vessel that is not moving no longer shows a course, and ETAs left far in the past are hidden.
- README: screenshot of the map card.

## 1.7.0

### 🗺️ Vessel map card
- A new dashboard card, **Baltic Marine vessel map** (`custom:baltic-marine-map-card`), shows a map of your location with every vessel in range. It comes with the integration: just add it from **Add card**.
- Ship markers with the direction of travel and the vessel's name, the nearest vessel in a gold ring, and a wake behind moving vessels.
- Tap a vessel for its speed, course, destination, ETA, distance and length.
- Sea marks from OpenSeaMap (buoys, lights, fairways), the search radius and the alert radius on the map.
- Drag, zoom and jump back to your location. Light or dark map follows your theme. English and Finnish.
- The *Vessels in range* sensor has new attributes for the card: `center`, `alert_radius_km` and `min_speed_kn`.

## 1.6.2

### 🔔 Ready-made notifications
- Two blueprints that you can import with one button, no YAML needed: **vessel nearby** (choose by location, name or ship type) and **water close to the pier**. See [Automation examples](https://github.com/PilcQ/ha-baltic-marine#-automation-examples).
- The integration itself works as before.

## 1.6.1

### ⚡ Lighter updates
- Reading sea, wave and weather data, and the map marker files, no longer blocks Home Assistant. The difference is biggest on slow devices such as a Raspberry Pi.
- A test now fails if slow parsing is ever moved back into the event loop.

## 1.6.0

### 📏 Pier height without the maths
- Just measure how many cm the pier deck is **above the water now**. The current water level is added for you, by the sea and by lakes alike. There is no need to know reference levels such as N2000.
- If the water level is not available at that moment, you are told so and nothing is guessed.
- When a location changes between a sea gauge and a lake station, you are asked to measure again. Until then the pier sensors are unknown instead of showing a wrong flood risk, and a repair tells what to do.
- The exact height can still be typed in under **Configure**. It now accepts lake heights too, which were refused above 500 cm.
- Pier heights that are already saved keep working.

## 1.5.1

### 🏞️ No more sea data at lakes
- Locations far from the coast no longer show the water level, waves and water temperature of a distant sea station. The values are unknown when there is no station that describes the spot, and the pier sensors no longer use them.
- **Pier flood risk** is now unknown, instead of off, when the water level is not known.
- By a lake, the boating condition is based on the wind only.
- If your lake has no SYKE station within 15 km, you can set **Configure → Water body** to *Lake* to use one up to 60 km away. Check on the `lake` attribute that it is the right lake, and give the pier height in cm N2000.

## 1.5.0

### 📍 Move a location without adding it again
- Change the name or the spot of a location from its menu: **Reconfigure**. The entity IDs stay the same, so automations and dashboards keep working. Check the pier height under **Configure** after a move.
- README: troubleshooting and removal instructions.

## 1.4.0

### 🏞️ Real water level for lakes
- By a lake, the water level now comes from the nearest SYKE lake station (converted to N2000) instead of a far-away sea gauge. The card shows it in metres with the change over 24 h and 7 days, and a 7-day chart.
- New option **Water body**: automatic (default), sea or lake.
- Lake levels are daily values; on a lake the pier height is given in cm N2000.

## 1.3.3

### 💧 "Water level" instead of "Sea level"
- The sensors and the card now say **Water level** (fi: *Vedenkorkeus*), as the integration is also used by lakes.
- Existing installations keep their entity IDs (`sensor.<name>_sea_level…`), so automations and dashboards keep working. New installations get `sensor.<name>_water_level…`.

## 1.3.2

### ⭐ Nearest vessels stand out on the map
- The nearest vessel, nearest moving vessel and next passing vessel sensors now show on the map as the vessel's own marker with a gold ring (with the direction arrow when moving), instead of letters.

## 1.3.1

### 🧭 Direction of travel on the map
- Moving vessels now have an arrow on their map marker pointing in the direction of travel (course over ground, or heading). Vessels at rest show the plain marker.

## 1.3.0

### 🗺️ Vessels on the map
- Every vessel in the search radius now shows on the Home Assistant map, with a marker for its type (passenger, cargo, tanker, tug, high-speed, fishing, sailing, pilot, rescue, authority, special).
- Map card: `geo_location_sources: [baltic_marine]`. Name, distance, speed, course, destination and ETA are in the marker's details.
- Can be turned off in Configure → Show vessels on the map.

## 1.2.2

### 🚢 Card: vessel icons
- Tugs and high-speed craft now have their own icons in the vessel list (they were blank, as Material Design Icons has no tug or speedboat).
- Special craft (dredging, diving, port tenders, medical transport) use an anchor icon.

## 1.2.1

### 🎨 Icon
- The integration now has its own icon, shown in Settings → Devices & services and in the Marketplace (Home Assistant 2026.3 or newer).

## 1.2.0

This release includes everything from 1.1 (never published separately) and the Estonian north coast.

### 🇪🇪 Estonian north coast
- Sea level and water temperature from Estonian Environment Agency (Ilmateenistus) coastal stations such as Pirita, Loksa, Kunda, Narva-Jõesuu and Paldiski.
- Estonian stations report sea level vs. **EH2000**. The `reference` attribute of the sea level sensor tells which reference is in use, and the 24 h pier forecast is skipped when the two references would be mixed.
- Only sea stations are used, so an inland river station never wins the "nearest water temperature".

### 📍 Coverage: Finland and the Digitraffic area
- Setup checks that your location is in the supported area: Finland (coast and lakes), the Gulf of Finland (incl. the Estonian north coast), the Archipelago Sea, Åland and the Gulf of Bothnia. Other locations get a clear message.

### 🇸🇪 Swedish coast of the Gulf of Bothnia
- Sea level (vs. mean water), water temperature and wave height from SMHI stations. The nearest station is picked automatically across FMI, SMHI and Ilmateenistus.
- Sea level, water temperature and wave sensors show `source` and `station` attributes.

### 🔎 Easier to find
- Marketplace name "Baltic Marine – Finland / Suomi", plus a README coverage section and a Finnish summary.

## 1.0.0

First public release of **Baltic Marine**: a marine situational picture for your cottage, pier or boat, built on Finnish open data.

### 🚢 Vessel traffic (Fintraffic Digitraffic AIS)
- Vessels in range, nearest vessel, nearest moving vessel, next passing vessel and pass time (CPA/TCPA)
- Alert zone binary sensor and `baltic_marine_vessel_entered_alert_zone` / `_left_alert_zone` events

### 🌊 Marine weather and pier (FMI)
- Boating condition **Good / Windy / Warning**, now and for the next hours, with reasons and adjustable thresholds
- Sea level (nearest mareograph) with 48 h forecast, sea level forecast max
- Optional pier height: pier clearance and pier flood risk
- Wave height (buoy and WAM forecast), wind speed/gust/direction, water temperature

### 🦠 Water quality (SYKE)
- Cyanobacteria situation within a radius (last 7 days)
- Surface water temperature from the nearest SYKE station

### 🗺️ Marine Hub card
- `custom:baltic-marine-card` ships with the integration and loads automatically (en/fi)

Finland first. Sweden, Estonia, Germany, Poland and Denmark are on the roadmap.

**Note:** this is the first release, and the data sources have been tested with recorded fixtures. Please [open an issue](https://github.com/PilcQ/ha-baltic-marine/issues) if a sensor stays unknown in your area.

