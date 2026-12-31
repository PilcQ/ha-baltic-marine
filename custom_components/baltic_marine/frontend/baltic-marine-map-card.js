/*
 * Baltic Marine vessel map card for Home Assistant.
 * Shipped with the Baltic Marine integration and loaded automatically.
 *
 *   type: custom:baltic-marine-map-card
 *   device_id: <optional, Baltic Marine location device>
 *   height: 400          # px
 *   zoom: <optional, 3-17; default fits the search radius>
 *   theme: auto          # auto | light | dark
 *   seamarks: true       # OpenSeaMap buoys, lights and fairways on top
 *   tile_url: <optional, own raster tiles: https://.../{z}/{x}/{y}.png>
 *   labels: true         # vessel names next to the markers
 *   trails: true         # wake of each vessel since the dashboard was opened
 *   show_radius: true    # search radius and alert radius circles
 *   warnings: true       # navigational warnings in force (Traficom)
 *
 * No libraries: tiles are plain images in Web Mercator, vessels and circles an
 * SVG layer on top.
 */

const MAP_VERSION = "1.9.0";
const MAP_DOMAIN = "baltic_marine";
const TILE = 256;
const MIN_ZOOM = 3;
const MAX_ZOOM = 17;
const TRAIL_POINTS = 40;
const MARKER_SIZE = 30;
const OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const ATTR_BASE = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>';
const ATTR_SEA = ' © <a href="https://www.openseamap.org" target="_blank" rel="noopener">OpenSeaMap</a>';
const ATTR_AIS = " · AIS: Fintraffic / digitraffic.fi";
const ATTR_WARN = " · Traficom (CC BY 4.0)";

const MAP_TEXT = {
  en: {
    vessels: "{n} vessels",
    no_device: "No Baltic Marine location found. Add the integration first.",
    speed: "Speed",
    course: "Course",
    destination: "Destination",
    distance: "Distance",
    length: "Length",
    eta: "ETA",
    details: "Details",
    recenter: "Back to location",
    zoom_in: "Zoom in",
    zoom_out: "Zoom out",
    stale: "Map data not updated",
    status: "Status",
    warning: "Navigational warning",
    incident: "Incident",
    published: "Published",
    full_screen: "Full screen",
    exit_full_screen: "Exit full screen",
    alert: {
      aground: "Aground (AIS status)",
      not_under_command: "Not under command (AIS status)",
      man_overboard: "Man overboard signal (AIS)",
      distress_beacon: "Distress signal (AIS)",
    },
    cat: {
      passenger: "Passenger", cargo: "Cargo", tanker: "Tanker", high_speed: "High-speed",
      tug: "Tug", fishing: "Fishing", sailing: "Sailing", pleasure: "Pleasure craft",
      pilot: "Pilot", search_and_rescue: "SAR", authority: "Authority", special: "Special",
      other: "Other", unknown: "Unknown",
    },
  },
  fi: {
    vessels: "{n} alusta",
    no_device: "Baltic Marine -sijaintia ei löytynyt. Lisää integraatio ensin.",
    speed: "Nopeus",
    course: "Kurssi",
    destination: "Määränpää",
    distance: "Etäisyys",
    length: "Pituus",
    eta: "Perillä",
    details: "Lisätiedot",
    recenter: "Takaisin sijaintiin",
    zoom_in: "Lähennä",
    zoom_out: "Loitonna",
    stale: "Kartan tiedot eivät päivity",
    status: "Tila",
    warning: "Merivaroitus",
    incident: "Vaaratilanne",
    published: "Julkaistu",
    full_screen: "Koko näyttö",
    exit_full_screen: "Poistu koko näytöstä",
    alert: {
      aground: "Karilla (AIS-tila)",
      not_under_command: "Ohjailukyvytön (AIS-tila)",
      man_overboard: "Mies yli laidan -signaali (AIS)",
      distress_beacon: "Hätäsignaali (AIS)",
    },
    cat: {
      passenger: "Matkustaja", cargo: "Rahti", tanker: "Säiliö", high_speed: "Pika-alus",
      tug: "Hinaaja", fishing: "Kalastus", sailing: "Purje", pleasure: "Huvivene",
      pilot: "Luotsi", search_and_rescue: "Meripelastus", authority: "Viranomainen",
      special: "Erikois", other: "Muu", unknown: "Tuntematon",
    },
  },
};

const mesc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const fmt = (v, d = 1) => {
  const n = Number(v);
  return Number.isFinite(n) ? n.toFixed(d) : null;
};

// --- Web Mercator ------------------------------------------------------------

const worldSize = (z) => TILE * 2 ** z;

/** Longitude/latitude -> world pixels at zoom z. */
function project(lat, lon, z) {
  const s = worldSize(z);
  const phi = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
  return {
    x: ((lon + 180) / 360) * s,
    y: ((1 - Math.log(Math.tan(phi) + 1 / Math.cos(phi)) / Math.PI) / 2) * s,
  };
}

/** World pixels at zoom z -> latitude/longitude. */
function unproject(x, y, z) {
  const s = worldSize(z);
  const lon = (x / s) * 360 - 180;
  const n = Math.PI - (2 * Math.PI * y) / s;
  const lat = (180 / Math.PI) * Math.atan(Math.sinh(n));
  return { lat, lon };
}

/** Screen pixels per metre at a latitude and zoom. */
const pxPerMetre = (lat, z) => worldSize(z) / (40075016.686 * Math.cos((lat * Math.PI) / 180));

/** Largest whole zoom at which a circle of radiusKm fits in w x h pixels. */
function fitZoom(lat, radiusKm, w, h) {
  const metresPerPx = (2 * radiusKm * 1000 * 1.15) / Math.max(64, Math.min(w, h));
  const z = Math.log2((40075016.686 * Math.cos((lat * Math.PI) / 180)) / (TILE * metresPerPx));
  return Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, Math.floor(z)));
}

class BalticMarineMapCard extends HTMLElement {
  static getConfigForm() {
    return {
      schema: [
        { name: "device_id", selector: { device: { integration: MAP_DOMAIN } } },
        {
          type: "grid",
          name: "",
          schema: [
            { name: "height", selector: { number: { min: 200, max: 1000, step: 10, mode: "box", unit_of_measurement: "px" } } },
            { name: "zoom", selector: { number: { min: MIN_ZOOM, max: MAX_ZOOM, mode: "box" } } },
          ],
        },
        {
          name: "touch_pan",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "one_finger", label: "One finger / Yhdellä sormella" },
                { value: "two_fingers", label: "Two fingers / Kahdella sormella" },
              ],
            },
          },
        },
        { name: "tile_url", selector: { text: {} } },
        {
          name: "theme",
          selector: { select: { mode: "dropdown", options: ["auto", "light", "dark"] } },
        },
        {
          type: "grid",
          name: "",
          schema: [
            { name: "seamarks", selector: { boolean: {} } },
            { name: "labels", selector: { boolean: {} } },
            { name: "trails", selector: { boolean: {} } },
            { name: "show_radius", selector: { boolean: {} } },
            { name: "warnings", selector: { boolean: {} } },
          ],
        },
      ],
      computeLabel: (s) => MAP_LABELS[s.name],
    };
  }

  static getStubConfig() {
    return { height: 400 };
  }

  constructor() {
    super();
    this._trails = new Map(); // mmsi -> [{lat, lon, t}]
    this._tiles = new Map(); // "z/x/y/layer" -> <img>
    this._view = null; // {lat, lon, z}; null = follow the location
    this._selected = null; // mmsi
    this._warning = null; // id of the selected navigational warning
  }

  setConfig(config) {
    this._config = {
      height: 400,
      theme: "auto",
      touch_pan: "one_finger",
      seamarks: true,
      labels: true,
      trails: true,
      show_radius: true,
      warnings: true,
      ...config,
    };
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this._build();
      if (this.isConnected) this.connectedCallback();
    }
    // A fixed height in masonry views; in the sections grid the card's rows decide
    this.shadowRoot.querySelector(".map").style.flexBasis = `${Number(this._config.height) || 400}px`;
    this.shadowRoot.querySelector(".map").classList.toggle("two-fingers", !this._oneFinger());
    this._view = null;
    this._lastKey = undefined;
    this._tileKey = undefined;
    this._draw();
  }

  set hass(hass) {
    this._hass = hass;
    const src = this._source();
    const key = src
      ? [src.list?.last_updated, src.abnormal?.last_updated, src.warnings?.last_updated, src.area?.last_updated, ...src.geo.map((g) => g.last_updated)].join("|")
      : "none";
    if (key === this._lastKey) return;
    this._lastKey = key;
    this._data = src ? this._collect(src) : null;
    this._recordTrails();
    this._draw();
  }

  connectedCallback() {
    if (!this._resize && this.shadowRoot) {
      this._resize = new ResizeObserver(() => this._draw());
      this._resize.observe(this.shadowRoot.querySelector(".map"));
    }
    this._draw();
  }

  disconnectedCallback() {
    if (this._isFull()) {
      this.shadowRoot.querySelector("dialog").close();
      this._leaveFull();
    }
    this._resize?.disconnect();
    this._resize = undefined;
  }

  getCardSize() {
    return Math.ceil((Number(this._config?.height) || 400) / 50);
  }

  getGridOptions() {
    // A sections row is 56 px with 8 px gaps
    const rows = Math.max(3, Math.round(((Number(this._config?.height) || 400) + 8) / 64));
    return { columns: 12, min_columns: 4, rows, min_rows: 3 };
  }

  _t(key, vars = {}) {
    const lang = (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
    const pick = (table) => key.split(".").reduce((o, k) => o?.[k], table);
    let s = pick(MAP_TEXT[lang] || MAP_TEXT.en) ?? pick(MAP_TEXT.en) ?? key;
    for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
    return s;
  }

  // --- Data --------------------------------------------------------------------

  /** The location's vessel list sensor and its vessels on the HA map. */
  _source() {
    const hass = this._hass;
    const reg = hass?.entities;
    if (!reg) return null;
    const ours = Object.values(reg).filter((e) => e.platform === MAP_DOMAIN);
    const deviceId = this._config.device_id || ours.find((e) => e.translation_key === "vessels_in_range")?.device_id;
    if (!deviceId) return null;
    const state = (key) => {
      const entry = ours.find((e) => e.device_id === deviceId && e.translation_key === key);
      return entry ? hass.states[entry.entity_id] : undefined;
    };
    const list = state("vessels_in_range");
    if (!list) return null;
    const device = hass.devices?.[deviceId];
    const title = device?.name;
    // geo_location entities have every vessel in range; the sensor lists the nearest 25
    const geo = Object.values(hass.states).filter(
      (s) =>
        s.entity_id.startsWith("geo_location.") &&
        s.attributes.source === MAP_DOMAIN &&
        s.attributes.location === title,
    );
    return {
      list,
      geo,
      name: device?.name_by_user || title,
      abnormal: state("vessel_abnormal_status"),
      warnings: state("navigational_warnings"),
      area: state("area_situation"),
    };
  }

  _collect({ list, geo, name, abnormal, warnings, area }) {
    const a = list.attributes || {};
    const center = a.center || {
      latitude: this._hass.config?.latitude,
      longitude: this._hass.config?.longitude,
    };
    const minSpeed = Number(a.min_speed_kn ?? 0.5);
    const vessels = new Map();
    for (const v of a.vessels || []) vessels.set(v.mmsi, { ...v });
    // Vessels in trouble are shown even when the ship type filter leaves them out
    for (const s of [area, abnormal]) for (const v of s?.attributes?.vessels || []) vessels.set(v.mmsi, { ...v });
    const notices = new Map();
    if (this._config.warnings)
      for (const s of [area, warnings]) for (const n of s?.attributes?.warnings || []) notices.set(n.id, n);
    for (const g of geo) {
      const at = g.attributes;
      const v = vessels.get(at.mmsi) || { mmsi: at.mmsi };
      vessels.set(at.mmsi, {
        ...v,
        name: v.name ?? at.friendly_name,
        category: v.category ?? at.category,
        latitude: at.latitude,
        longitude: at.longitude,
        speed_kn: at.speed_kn ?? v.speed_kn,
        course: at.course ?? v.course,
        heading: at.heading ?? v.heading,
        destination: at.destination ?? v.destination,
        eta: at.eta ?? v.eta,
        nav_status: at.nav_status ?? v.nav_status,
        length_m: at.length_m ?? v.length_m,
        distance_km: v.distance_km ?? Number(g.state),
        picture: at.entity_picture,
        entity_id: g.entity_id,
      });
    }
    // The nearest vessel gets the gold ring, like on the HA map
    let nearest = null;
    for (const v of vessels.values()) {
      if (!Number.isFinite(v.latitude) || !Number.isFinite(v.longitude)) continue;
      if (!nearest || (v.distance_km ?? Infinity) < (nearest.distance_km ?? Infinity)) nearest = v;
    }
    for (const v of vessels.values()) {
      const moving = (Number(v.speed_kn) || 0) >= minSpeed;
      const dir = moving ? (v.course ?? v.heading) : null;
      v.direction = Number.isFinite(Number(dir)) && dir !== null ? Number(dir) : null;
      v.nearest = v === nearest;
      v.marker = this._markerUrl(v.category, v.direction, v.nearest);
    }
    return {
      name,
      listId: list.entity_id,
      lat: Number(center.latitude),
      lon: Number(center.longitude),
      radius: Number(a.radius_km) || 10,
      alert: Number(a.alert_radius_km) || null,
      vessels: [...vessels.values()].filter((v) => Number.isFinite(v.latitude) && Number.isFinite(v.longitude)),
      warnings: [...notices.values()],
      area: area?.attributes?.area,
      stale: list.state === "unavailable",
    };
  }

  /** Same marker URLs as the integration's map entities (see markers.py). */
  _markerUrl(category, direction, highlight) {
    const cat = category || "unknown";
    if (direction === null && !highlight) return `/${MAP_DOMAIN}/markers/${cat}.svg`;
    const part = direction === null ? "still" : String((Math.round(direction / 10) * 10) % 360);
    return `/${MAP_DOMAIN}/marker/${cat}/${part}.svg${highlight ? "?highlight=1" : ""}`;
  }

  _recordTrails() {
    if (!this._data) return;
    const now = Date.now();
    const seen = new Set();
    for (const v of this._data.vessels) {
      seen.add(v.mmsi);
      const trail = this._trails.get(v.mmsi) || [];
      const last = trail[trail.length - 1];
      if (!last || last.lat !== v.latitude || last.lon !== v.longitude) {
        trail.push({ lat: v.latitude, lon: v.longitude, t: now });
        if (trail.length > TRAIL_POINTS) trail.shift();
      }
      this._trails.set(v.mmsi, trail);
    }
    for (const mmsi of this._trails.keys()) if (!seen.has(mmsi)) this._trails.delete(mmsi);
    if (this._selected !== null && !seen.has(this._selected)) this._selected = null;
  }

  // --- DOM ---------------------------------------------------------------------

  _build() {
    this.shadowRoot.innerHTML = `
      <ha-card>
        <div class="map" tabindex="0">
          <div class="tiles"></div>
          <svg class="overlay"></svg>
          <div class="markers"></div>
          <div class="popup" hidden></div>
          <div class="top">
            <span class="title"></span>
            <span class="count"></span>
          </div>
          <div class="controls">
            <button class="zin" type="button">+</button>
            <button class="zout" type="button">−</button>
            <button class="home" type="button"><ha-icon icon="mdi:crosshairs-gps"></ha-icon></button>
            <button class="full" type="button"><ha-icon icon="mdi:fullscreen"></ha-icon></button>
          </div>
          <div class="attr"></div>
          <div class="empty" hidden></div>
        </div>
      </ha-card>
      <dialog></dialog>${MAP_STYLE}`;
    const root = this.shadowRoot;
    const map = root.querySelector(".map");
    root.querySelector(".zin").addEventListener("click", () => this._zoomBy(1));
    root.querySelector(".zout").addEventListener("click", () => this._zoomBy(-1));
    root.querySelector(".home").addEventListener("click", () => {
      this._view = null;
      this._selected = null;
      this._warning = null;
      this._draw();
    });
    root.querySelector(".full").addEventListener("click", () => this._toggleFull());
    root.querySelector("dialog").addEventListener("close", () => this._leaveFull());
    map.addEventListener("dblclick", (ev) => {
      if (ev.target.closest(".controls, .popup")) return;
      const r = map.getBoundingClientRect();
      this._zoomBy(1, ev.clientX - r.left, ev.clientY - r.top);
    });
    map.addEventListener(
      "wheel",
      (ev) => {
        // Plain scrolling scrolls the dashboard; Ctrl/⌘ + wheel zooms the map
        if (!ev.ctrlKey && !ev.metaKey) return;
        ev.preventDefault();
        const r = map.getBoundingClientRect();
        this._zoomBy(ev.deltaY < 0 ? 1 : -1, ev.clientX - r.left, ev.clientY - r.top);
      },
      { passive: false },
    );
    map.addEventListener("keydown", (ev) => {
      const step = { ArrowLeft: [-64, 0], ArrowRight: [64, 0], ArrowUp: [0, -64], ArrowDown: [0, 64] }[ev.key];
      if (step) {
        ev.preventDefault();
        this._panBy(step[0], step[1]);
      } else if (ev.key === "+" || ev.key === "=") this._zoomBy(1);
      else if (ev.key === "-") this._zoomBy(-1);
      else if (ev.key === "Escape") this._select(null);
    });
    this._setupDrag(map);
  }

  /** Whether one finger moves the map on a touch screen (else it scrolls the dashboard). */
  _oneFinger() {
    return this._isFull() || this._config.touch_pan !== "two_fingers";
  }

  _isFull() {
    return Boolean(this.shadowRoot?.querySelector("dialog")?.open);
  }

  /** The map moves into a modal dialog: it covers the whole app, on phones too. */
  _toggleFull() {
    const dialog = this.shadowRoot.querySelector("dialog");
    if (dialog.open) {
      dialog.close();
      return;
    }
    dialog.appendChild(this.shadowRoot.querySelector(".map"));
    dialog.showModal();
    this._fullChanged();
  }

  _leaveFull() {
    this.shadowRoot.querySelector("ha-card").appendChild(this.shadowRoot.querySelector(".map"));
    this._fullChanged();
  }

  _fullChanged() {
    const map = this.shadowRoot.querySelector(".map");
    map.classList.toggle("two-fingers", !this._oneFinger());
    map.querySelector(".full ha-icon").setAttribute("icon", this._isFull() ? "mdi:fullscreen-exit" : "mdi:fullscreen");
    this._draw();
  }

  _setupDrag(map) {
    const pointers = new Map();
    let moved = false;
    let pinch = null;
    let downTarget = null;
    // With two-finger panning the browser may still scroll the page: stop it for two fingers
    map.addEventListener(
      "touchmove",
      (ev) => {
        if (!this._oneFinger() && ev.touches.length > 1) ev.preventDefault();
      },
      { passive: false },
    );
    map.addEventListener("pointerdown", (ev) => {
      if (ev.target.closest(".controls, .popup, .attr a")) return;
      pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      moved = false;
      downTarget = ev.composedPath()[0];
      if (ev.pointerType !== "touch" || this._oneFinger()) map.setPointerCapture(ev.pointerId);
      if (pointers.size === 2) {
        const [p1, p2] = [...pointers.values()];
        pinch = { d: Math.hypot(p1.x - p2.x, p1.y - p2.y), x: (p1.x + p2.x) / 2, y: (p1.y + p2.y) / 2 };
        for (const id of pointers.keys()) map.setPointerCapture(id);
      }
    });
    map.addEventListener("pointermove", (ev) => {
      const prev = pointers.get(ev.pointerId);
      if (!prev) return;
      // One finger is left to the page when the map is moved with two
      if (ev.pointerType === "touch" && !this._oneFinger() && pointers.size < 2) return;
      const cur = { x: ev.clientX, y: ev.clientY };
      pointers.set(ev.pointerId, cur);
      if (pointers.size === 2 && pinch) {
        const [p1, p2] = [...pointers.values()];
        const d = Math.hypot(p1.x - p2.x, p1.y - p2.y);
        const x = (p1.x + p2.x) / 2;
        const y = (p1.y + p2.y) / 2;
        // Both fingers moving together drag the map
        this._panBy(pinch.x - x, pinch.y - y);
        pinch.x = x;
        pinch.y = y;
        if (Math.abs(Math.log2(d / pinch.d)) >= 0.6) {
          const r = map.getBoundingClientRect();
          this._zoomBy(d > pinch.d ? 1 : -1, (p1.x + p2.x) / 2 - r.left, (p1.y + p2.y) / 2 - r.top);
          pinch.d = d;
        }
        moved = true;
        return;
      }
      const dx = cur.x - prev.x;
      const dy = cur.y - prev.y;
      if (!moved && Math.hypot(dx, dy) < 3) {
        pointers.set(ev.pointerId, prev);
        return;
      }
      moved = true;
      this._panBy(-dx, -dy);
    });
    const end = (ev) => {
      if (!pointers.has(ev.pointerId)) return;
      pointers.delete(ev.pointerId);
      if (pointers.size < 2) pinch = null;
      if (!moved && ev.type === "pointerup") this._click(downTarget);
    };
    map.addEventListener("pointerup", end);
    map.addEventListener("pointercancel", end);
  }

  _click(target) {
    const warning = target?.closest?.("[data-warning]");
    if (warning) {
      this._selected = null;
      this._warning = warning.dataset.warning;
      this._draw();
      return;
    }
    const marker = target?.closest?.(".vessel");
    this._select(marker ? Number(marker.dataset.mmsi) : null);
  }

  _select(mmsi) {
    this._selected = mmsi;
    this._warning = null;
    this._draw();
  }

  _currentView() {
    if (this._view) return this._view;
    const d = this._data;
    const map = this.shadowRoot.querySelector(".map");
    const z =
      Number(this._config.zoom) ||
      fitZoom(d.lat, d.radius, map.clientWidth || 400, map.clientHeight || 400);
    return { lat: d.lat, lon: d.lon, z: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, z)) };
  }

  _panBy(dx, dy) {
    if (!this._data) return;
    const v = this._currentView();
    const c = project(v.lat, v.lon, v.z);
    const p = unproject(c.x + dx, c.y + dy, v.z);
    this._view = { lat: p.lat, lon: p.lon, z: v.z };
    this._draw();
  }

  /** Zoom one step, keeping the point under (px, py) in place. */
  _zoomBy(step, px, py) {
    if (!this._data) return;
    const v = this._currentView();
    const z = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, v.z + step));
    if (z === v.z) return;
    const map = this.shadowRoot.querySelector(".map");
    const w = map.clientWidth;
    const h = map.clientHeight;
    const ox = px === undefined ? 0 : px - w / 2;
    const oy = py === undefined ? 0 : py - h / 2;
    const c = project(v.lat, v.lon, v.z);
    const anchor = unproject(c.x + ox, c.y + oy, v.z);
    const a = project(anchor.lat, anchor.lon, z);
    const p = unproject(a.x - ox, a.y - oy, z);
    this._view = { lat: p.lat, lon: p.lon, z };
    this._draw();
  }

  _dark() {
    if (this._config.theme === "dark") return true;
    if (this._config.theme === "light") return false;
    return Boolean(this._hass?.themes?.darkMode);
  }

  // --- Drawing -----------------------------------------------------------------

  _draw() {
    const root = this.shadowRoot;
    if (!root || !this._config) return;
    const empty = root.querySelector(".empty");
    const map = root.querySelector(".map");
    if (!this._hass) return;
    if (!this._data || !Number.isFinite(this._data.lat)) {
      empty.hidden = false;
      empty.textContent = this._t("no_device");
      return;
    }
    empty.hidden = true;
    const w = map.clientWidth;
    const h = map.clientHeight;
    if (!w || !h) return;
    const view = this._currentView();
    const c = project(view.lat, view.lon, view.z);
    // Screen position of a lat/lon
    this._toScreen = (lat, lon) => {
      const p = project(lat, lon, view.z);
      return { x: p.x - c.x + w / 2, y: p.y - c.y + h / 2 };
    };
    this._drawTiles(view, c, w, h);
    this._drawOverlay(view);
    this._drawMarkers();
    const d = this._data;
    root.querySelector(".title").textContent = d.name || "Baltic Marine";
    root.querySelector(".count").textContent = d.stale ? this._t("stale") : this._t("vessels", { n: d.vessels.length });
    root.querySelector(".count").classList.toggle("stale", d.stale);
    root.querySelector(".attr").innerHTML = ATTR_BASE + (this._config.seamarks ? ATTR_SEA : "") + ATTR_AIS + (this._config.warnings ? ATTR_WARN : "");
    root.querySelector(".zin").title = this._t("zoom_in");
    root.querySelector(".zout").title = this._t("zoom_out");
    root.querySelector(".home").title = this._t("recenter");
    root.querySelector(".full").title = this._t(this._isFull() ? "exit_full_screen" : "full_screen");
    map.classList.toggle("dark", this._dark());
    map.classList.toggle("own-tiles", Boolean(this._config.tile_url));
  }

  _drawTiles(view, c, w, h) {
    const layer = this.shadowRoot.querySelector(".tiles");
    const z = view.z;
    const n = 2 ** z;
    const baseUrl = this._config.tile_url || OSM_TILES;
    const x0 = Math.floor((c.x - w / 2) / TILE);
    const x1 = Math.floor((c.x + w / 2) / TILE);
    const y0 = Math.max(0, Math.floor((c.y - h / 2) / TILE));
    const y1 = Math.min(n - 1, Math.floor((c.y + h / 2) / TILE));
    const want = new Set();
    const layers = [["base", baseUrl]];
    if (this._config.seamarks) layers.push(["sea", "seamark"]);
    for (let tx = x0; tx <= x1; tx++) {
      for (let ty = y0; ty <= y1; ty++) {
        const wx = ((tx % n) + n) % n;
        for (const [kind, name] of layers) {
          const key = `${kind}/${name}/${z}/${tx}/${ty}`;
          want.add(key);
          let img = this._tiles.get(key);
          if (!img) {
            img = document.createElement("img");
            img.alt = "";
            img.draggable = false;
            img.className = kind;
            img.decoding = "async";
            // Home Assistant sends no Referer to other sites ("same-origin"), but the
            // OpenStreetMap tile usage policy requires one: send the origin only.
            img.referrerPolicy = "strict-origin-when-cross-origin";
            img.addEventListener("error", () => img.classList.add("missing"));
            img.src =
              kind === "base"
                ? name.replace("{z}", z).replace("{x}", wx).replace("{y}", ty).replace("{s}", "abc"[(tx + ty) % 3])
                : `https://tiles.openseamap.org/seamark/${z}/${wx}/${ty}.png`;
            this._tiles.set(key, img);
            layer.appendChild(img);
          }
          img.style.transform = `translate(${Math.round(tx * TILE - c.x + w / 2)}px, ${Math.round(ty * TILE - c.y + h / 2)}px)`;
        }
      }
    }
    for (const [key, img] of this._tiles) {
      if (!want.has(key)) {
        img.remove();
        this._tiles.delete(key);
      }
    }
  }

  _drawOverlay(view) {
    const svg = this.shadowRoot.querySelector(".overlay");
    const d = this._data;
    const o = this._toScreen(d.lat, d.lon);
    const ppm = pxPerMetre(d.lat, view.z);
    const parts = [];
    if (this._config.show_radius) {
      parts.push(`<circle class="radius" cx="${o.x}" cy="${o.y}" r="${d.radius * 1000 * ppm}"/>`);
      if (d.alert) parts.push(`<circle class="alert" cx="${o.x}" cy="${o.y}" r="${d.alert * 1000 * ppm}"/>`);
    }
    // The watched area, unless it is the search radius itself
    const home = d.area && Math.abs(d.area.latitude - d.lat) < 1e-4 && Math.abs(d.area.longitude - d.lon) < 1e-4;
    if (this._config.show_radius && d.area && !(home && Math.abs(d.area.radius_km - d.radius) < 0.01)) {
      const a = this._toScreen(d.area.latitude, d.area.longitude);
      const r = d.area.radius_km * 1000 * pxPerMetre(d.area.latitude, view.z);
      parts.push(`<circle class="watch" cx="${a.x}" cy="${a.y}" r="${r}"/>`);
    }
    for (const n of d.warnings) {
      const cls = `warning${n.incident ? " incident" : ""}${n.id === this._warning ? " selected" : ""}`;
      for (const s of n.shapes || []) {
        if (s.kind === "point") continue; // drawn as a marker
        const pts = s.points.map(([lat, lon]) => {
          const p = this._toScreen(lat, lon);
          return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
        });
        const tag = s.kind === "area" ? "polygon" : "polyline";
        parts.push(`<${tag} class="${cls} ${mesc(s.kind)}" data-warning="${mesc(n.id)}" points="${pts.join(" ")}"/>`);
      }
    }
    if (this._config.trails) {
      for (const v of d.vessels) {
        const trail = this._trails.get(v.mmsi);
        if (!trail || trail.length < 2) continue;
        const pts = trail.map((p) => {
          const s = this._toScreen(p.lat, p.lon);
          return `${s.x.toFixed(1)},${s.y.toFixed(1)}`;
        });
        parts.push(`<polyline class="trail" points="${pts.join(" ")}"/>`);
      }
    }
    // The location itself, e.g. the pier
    parts.push(`<circle class="home-ring" cx="${o.x}" cy="${o.y}" r="9"/><circle class="home-dot" cx="${o.x}" cy="${o.y}" r="5"/>`);
    svg.innerHTML = parts.join("");
  }

  _drawMarkers() {
    const root = this.shadowRoot;
    const layer = root.querySelector(".markers");
    const popup = root.querySelector(".popup");
    const d = this._data;
    if (!d || !this._toScreen) return;
    const map = root.querySelector(".map");
    const w = map.clientWidth;
    const h = map.clientHeight;
    // Names where they fit: selected, nearest and moving vessels first, no overlaps
    const labelled = new Set();
    if (this._config.labels) {
      const placed = [];
      const rank = (v) => (v.mmsi === this._selected || v.alert ? 0 : v.nearest ? 1 : v.direction !== null ? 2 : 3);
      const order = [...d.vessels].sort((a, b) => rank(a) - rank(b) || (a.distance_km ?? 0) - (b.distance_km ?? 0));
      for (const v of order) {
        const s = this._toScreen(v.latitude, v.longitude);
        const r = { x0: s.x + MARKER_SIZE / 2, y0: s.y - 10, x1: s.x + MARKER_SIZE / 2 + 14 + 6.6 * String(v.name).length, y1: s.y + 10 };
        const markerHit = (m) => {
          const ms = this._toScreen(m.latitude, m.longitude);
          return m !== v && ms.x + 12 > r.x0 && ms.x - 12 < r.x1 && ms.y + 12 > r.y0 && ms.y - 12 < r.y1;
        };
        if (placed.some((p) => r.x0 < p.x1 && r.x1 > p.x0 && r.y0 < p.y1 && r.y1 > p.y0)) continue;
        if (rank(v) > 1 && d.vessels.some(markerHit)) continue;
        placed.push(r);
        labelled.add(v.mmsi);
      }
    }
    // Nearest last, so it is drawn on top
    const vessels = [...d.vessels].sort((a, b) => (b.distance_km ?? 0) - (a.distance_km ?? 0));
    layer.innerHTML = this._warningMarkers(w, h) + vessels
      .map((v) => {
        const s = this._toScreen(v.latitude, v.longitude);
        if (s.x < -50 || s.y < -50 || s.x > w + 50 || s.y > h + 50) return "";
        const sel = v.mmsi === this._selected ? " selected" : "";
        const label = labelled.has(v.mmsi) ? `<span class="label">${mesc(v.name)}</span>` : "";
        return `<div class="vessel${sel}${v.nearest ? " nearest" : ""}${v.alert ? " trouble" : ""}" data-mmsi="${mesc(v.mmsi)}"
            style="transform: translate(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px)" title="${mesc(v.name)}">
            <img src="${mesc(v.marker)}" alt="${mesc(this._t(`cat.${v.category || "unknown"}`))}" draggable="false">${label}</div>`;
      })
      .join("");
    const v = d.vessels.find((x) => x.mmsi === this._selected);
    if (!v) {
      const warning = d.warnings.find((n) => n.id === this._warning);
      if (warning) this._warningPopup(popup, warning, w, h);
      else popup.hidden = true;
      return;
    }
    const s = this._toScreen(v.latitude, v.longitude);
    // AIS ETAs are typed in by the crew and often left at a default far in the past
    const eta = v.eta && new Date(v.eta).getTime() > Date.now() - 86400000 ? this._time(v.eta) : null;
    const rows = [
      [this._t("status"), v.alert ? this._t(`alert.${v.alert}`) : null],
      [this._t("speed"), fmt(v.speed_kn) !== null ? `${fmt(v.speed_kn)} kn` : null],
      [this._t("course"), v.direction !== null ? `${fmt(v.direction, 0)}°` : null],
      [this._t("destination"), v.destination],
      [this._t("eta"), eta],
      [this._t("distance"), fmt(v.distance_km, 2) !== null ? `${fmt(v.distance_km, 2)} km` : null],
      [this._t("length"), v.length_m ? `${v.length_m} m` : null],
    ].filter(([, val]) => val !== null && val !== undefined && val !== "");
    popup.innerHTML = `
      <div class="pname">${mesc(v.name)}</div>
      <div class="pcat">${mesc(this._t(`cat.${v.category || "unknown"}`))} · MMSI ${mesc(v.mmsi)}</div>
      <table>${rows.map(([k, val]) => `<tr><th>${mesc(k)}</th><td>${mesc(val)}</td></tr>`).join("")}</table>
      ${v.entity_id ? `<button type="button" class="more">${mesc(this._t("details"))}</button>` : ""}`;
    popup.hidden = false;
    this._placePopup(popup, s, w, h);
    popup.querySelector(".more")?.addEventListener("click", () => {
      // The full-screen map would cover the details
      if (this._isFull()) this._toggleFull();
      const ev = new Event("hass-more-info", { bubbles: true, composed: true });
      ev.detail = { entityId: v.entity_id };
      this.dispatchEvent(ev);
    });
  }

  /** Above the marker, kept inside the map. */
  _placePopup(popup, s, w, h) {
    const pw = popup.offsetWidth;
    const ph = popup.offsetHeight;
    const left = Math.min(Math.max(8, s.x - pw / 2), w - pw - 8);
    let top = s.y - ph - MARKER_SIZE / 2 - 8;
    if (top < 8) top = s.y + MARKER_SIZE / 2 + 8;
    popup.style.left = `${Math.max(8, left)}px`;
    popup.style.top = `${Math.max(8, Math.min(top, h - ph - 8))}px`;
  }

  /** Where the marker of a warning's shape goes: the point, or the middle of its box. */
  _anchor(shape) {
    const lats = shape.points.map((p) => p[0]);
    const lons = shape.points.map((p) => p[1]);
    const mid = (v) => (Math.min(...v) + Math.max(...v)) / 2;
    return this._toScreen(mid(lats), mid(lons));
  }

  _warningMarkers(w, h) {
    return this._data.warnings
      .flatMap((n) => (n.shapes || []).filter((s) => s.points?.length).map((s) => [n, this._anchor(s)]))
      .filter(([, s]) => s.x > -30 && s.y > -30 && s.x < w + 30 && s.y < h + 30)
      .map(
        ([n, s]) => `<div class="wmark${n.incident ? " incident" : ""}${n.id === this._warning ? " selected" : ""}"
          data-warning="${mesc(n.id)}" title="${mesc(this._t("warning"))}"
          style="transform: translate(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px)">
          <svg viewBox="0 0 24 24"><path d="M12 2.5 23 21.5H1z"/><path class="mark" d="M12 9.5v5.5M12 18v.5"/></svg></div>`,
      )
      .join("");
  }

  _warningPopup(popup, n, w, h) {
    const fi = (this._hass?.locale?.language || this._hass?.language || "en").startsWith("fi");
    const pick = (key) => (fi ? n[`${key}_fi`] || n[key] : n[key] || n[`${key}_fi`]);
    popup.innerHTML = `
      <div class="pname">${mesc(pick("area") || this._t("warning"))}</div>
      <div class="pcat">${n.incident ? `<b class="bad">${mesc(this._t("incident"))}</b> · ` : ""}${mesc(this._t("warning"))} ${mesc(n.number)}</div>
      <div class="ptext">${mesc(pick("text") || pick("type"))}</div>
      ${n.published ? `<div class="pcat">${mesc(this._t("published"))} ${mesc(this._time(n.published))}</div>` : ""}`;
    popup.hidden = false;
    const shape = (n.shapes || []).find((s) => s.points?.length);
    this._placePopup(popup, shape ? this._anchor(shape) : { x: w / 2, y: h / 2 }, w, h);
  }

  _time(iso) {
    const t = new Date(iso);
    if (Number.isNaN(t.getTime())) return iso;
    const lang = this._hass?.locale?.language || this._hass?.language || "en";
    return t.toLocaleString(lang, { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
  }
}

const MAP_LABELS = {
  device_id: "Location / Sijainti",
  height: "Height / Korkeus",
  zoom: "Zoom (empty = fit radius)",
  theme: "Map style / Kartan tyyli",
  seamarks: "Sea marks (OpenSeaMap) / Merimerkit",
  labels: "Vessel names / Alusten nimet",
  trails: "Trails / Vanavedet",
  touch_pan: "Moving the map on a phone / Kartan liikutus puhelimella",
  show_radius: "Radius circles / Säteet",
  warnings: "Navigational warnings / Merivaroitukset",
  tile_url: "Own map tiles URL (optional) / Oma karttapalvelin",
};

const MAP_STYLE = `<style>
  dialog { position: fixed; inset: 0; width: 100vw; height: 100vh; height: 100dvh; max-width: none; max-height: none;
    margin: 0; padding: 0; border: none; box-sizing: border-box; overflow: hidden; background: var(--card-background-color, #fff); }
  dialog .map { width: 100%; height: 100%; }
  dialog .top { top: calc(8px + env(safe-area-inset-top, 0px)); }
  dialog .controls { top: calc(8px + env(safe-area-inset-top, 0px)); }
  ha-card { overflow: hidden; height: 100%; display: flex; flex-direction: column; }
  /* In the sections view the grid can give more room than the height: the map takes it */
  .map { flex: 1 1 auto; min-height: 0; position: relative; overflow: hidden; touch-action: none; user-select: none; cursor: grab;
    background: #aad3df; outline: none; }
  .map.two-fingers { touch-action: pan-y; }
  .map.dark { background: #262b30; }
  .map:active { cursor: grabbing; }
  .tiles, .markers, .overlay { position: absolute; inset: 0; }
  .tiles img { position: absolute; top: 0; left: 0; width: ${TILE}px; height: ${TILE}px; pointer-events: none; }
  .tiles img.missing { visibility: hidden; }
  .map.dark:not(.own-tiles) .tiles img.base { filter: invert(1) hue-rotate(180deg) brightness(0.9) contrast(0.9); }
  .overlay { width: 100%; height: 100%; pointer-events: none; overflow: visible; }
  .radius { fill: color-mix(in srgb, var(--primary-color, #03a9f4) 6%, transparent);
    stroke: var(--primary-color, #03a9f4); stroke-width: 1.5; stroke-dasharray: 6 5; }
  .alert { fill: color-mix(in srgb, var(--warning-color, #ffa000) 10%, transparent);
    stroke: var(--warning-color, #ffa000); stroke-width: 1.5; }
  .watch { fill: none; stroke: #ad1457; stroke-width: 2; stroke-dasharray: 2 6; stroke-linecap: round; }
  .trail { fill: none; stroke: var(--primary-color, #03a9f4); stroke-width: 2; stroke-opacity: 0.55;
    stroke-linecap: round; stroke-linejoin: round; }
  .home-ring { fill: color-mix(in srgb, var(--accent-color, #ff9800) 30%, transparent); stroke: none; }
  .home-dot { fill: var(--accent-color, #ff9800); stroke: #fff; stroke-width: 2; }
  .markers { pointer-events: none; }
  .vessel { position: absolute; top: 0; left: 0; width: 0; height: 0; pointer-events: auto; cursor: pointer; }
  .vessel img { position: absolute; width: ${MARKER_SIZE}px; height: ${MARKER_SIZE}px;
    left: -${MARKER_SIZE / 2}px; top: -${MARKER_SIZE / 2}px; filter: drop-shadow(0 1px 2px rgba(0,0,0,.4)); }
  .vessel.nearest img { width: ${MARKER_SIZE + 6}px; height: ${MARKER_SIZE + 6}px;
    left: -${MARKER_SIZE / 2 + 3}px; top: -${MARKER_SIZE / 2 + 3}px; }
  .vessel.selected img { outline: 3px solid var(--primary-color, #03a9f4); border-radius: 50%; }
  .vessel.trouble::before { content: ""; position: absolute; width: 44px; height: 44px; left: -22px; top: -22px;
    box-sizing: border-box; border-radius: 50%; border: 4px solid #d50000; background: rgba(213,0,0,.2);
    animation: trouble 1.6s ease-out infinite; }
  @keyframes trouble { 50% { transform: scale(1.25); opacity: .55; } }
  @media (prefers-reduced-motion: reduce) { .vessel.trouble::before { animation: none; } }
  .vessel.trouble .label, .map.dark .vessel.trouble .label { color: #fff; background: #d50000; }
  .warning { pointer-events: visiblePainted; cursor: pointer; fill: rgba(173,20,87,.14); stroke: #ad1457; stroke-width: 2; }
  .warning.line { fill: none; stroke-width: 4; }
  .warning.incident { fill: rgba(213,0,0,.2); stroke: #d50000; }
  .warning.line.incident { fill: none; }
  .warning.selected { stroke-width: 4; }
  .wmark { position: absolute; top: 0; left: 0; width: 0; height: 0; pointer-events: auto; cursor: pointer; }
  .wmark svg { position: absolute; width: 24px; height: 24px; left: -12px; top: -13px; overflow: visible;
    filter: drop-shadow(0 1px 2px rgba(0,0,0,.4)); }
  .wmark path { fill: #ad1457; stroke: #fff; stroke-width: 1.5; stroke-linejoin: round; }
  .wmark.incident path { fill: #d50000; }
  .wmark path.mark { fill: none; stroke-width: 2.2; stroke-linecap: round; }
  .wmark.selected svg { transform: scale(1.3); }
  .vessel .label { position: absolute; left: ${MARKER_SIZE / 2 + 3}px; top: -9px; white-space: nowrap;
    font-size: 11px; font-weight: 600; line-height: 18px; padding: 0 5px; border-radius: 9px;
    color: #263238; background: rgba(255,255,255,.85); }
  .map.dark .vessel .label { color: #eceff1; background: rgba(38,50,56,.85); }
  .popup { position: absolute; z-index: 3; min-width: 180px; max-width: min(260px, calc(100% - 16px)); padding: 10px 12px;
    box-sizing: border-box; max-height: calc(100% - 16px); overflow-y: auto; touch-action: pan-y; overscroll-behavior: contain;
    border-radius: 12px; background: var(--card-background-color, #fff); color: var(--primary-text-color);
    box-shadow: 0 4px 16px rgba(0,0,0,.3); cursor: default; font-size: 0.9em; }
  .pname { font-weight: 600; font-size: 1.05em; }
  .pcat { color: var(--secondary-text-color); font-size: 0.85em; margin-bottom: 6px; }
  .ptext { white-space: pre-line; overflow-wrap: anywhere; margin-bottom: 6px; }
  .bad { color: var(--error-color, #db4437); }
  .popup table { border-collapse: collapse; width: 100%; }
  .popup th { text-align: left; font-weight: 400; color: var(--secondary-text-color); padding: 1px 8px 1px 0; white-space: nowrap; }
  .popup td { text-align: right; padding: 1px 0; }
  .popup .more { margin-top: 8px; width: 100%; }
  .top { position: absolute; z-index: 2; top: 8px; left: 8px; display: flex; gap: 6px; align-items: center;
    pointer-events: none; }
  .top span { padding: 3px 10px; border-radius: 14px; font-size: 0.85em; font-weight: 500;
    background: var(--card-background-color, #fff); color: var(--primary-text-color); box-shadow: 0 1px 4px rgba(0,0,0,.25); }
  .top .count.stale { color: var(--error-color, #db4437); }
  .controls { position: absolute; z-index: 2; top: 8px; right: 8px; display: flex; flex-direction: column; gap: 4px; }
  button { font: inherit; border: none; border-radius: 8px; cursor: pointer;
    background: var(--card-background-color, #fff); color: var(--primary-text-color); box-shadow: 0 1px 4px rgba(0,0,0,.25); }
  .controls button { width: 34px; height: 34px; font-size: 20px; line-height: 1; display: flex; align-items: center; justify-content: center; }
  .controls ha-icon { --mdc-icon-size: 20px; }
  .popup .more { background: var(--primary-color, #03a9f4); color: var(--text-primary-color, #fff); padding: 6px; box-shadow: none; }
  .attr { position: absolute; z-index: 2; right: 0; bottom: 0; padding: 1px 6px; font-size: 10px;
    background: rgba(255,255,255,.75); color: #333; border-top-left-radius: 6px; }
  .attr a { color: inherit; }
  .map.dark .attr { background: rgba(0,0,0,.55); color: #ddd; }
  .empty { position: absolute; inset: 0; z-index: 4; display: flex; align-items: center; justify-content: center;
    padding: 16px; text-align: center; color: var(--secondary-text-color); background: var(--card-background-color, #fff); }
  [hidden] { display: none !important; }
</style>`;

const registerCard = () => {
  if (customElements.get("baltic-marine-map-card")) return;
  customElements.define("baltic-marine-map-card", BalticMarineMapCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "baltic-marine-map-card",
    name: "Baltic Marine vessel map",
    description: "Sea chart of your location with the vessels in range, their names and wakes.",
    preview: true,
    documentationURL: "https://github.com/PilcQ/ha-baltic-marine#%EF%B8%8F-vessel-map-card",
  });
  console.info(`%c BALTIC-MARINE-MAP-CARD %c v${MAP_VERSION} `, "color:#fff;background:#01579b", "color:#01579b");
};

// Home Assistant swaps window.customElements for its own registry while it starts, and a
// card defined before that is lost ("Custom element doesn't exist"). So wait for the app.
if (document.querySelector("home-assistant") && !customElements.get("home-assistant")) {
  customElements.whenDefined("home-assistant").then(registerCard);
} else {
  registerCard();
}
