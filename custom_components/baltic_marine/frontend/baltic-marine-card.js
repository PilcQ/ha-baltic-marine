/*
 * Baltic Marine card for Home Assistant.
 * Shipped with the Baltic Marine integration and loaded automatically.
 *
 *   type: custom:baltic-marine-card
 *   device_id: <optional, Baltic Marine location device>
 *   vessels: 5            # how many nearby vessels to list
 *   show_vessels: true
 *   show_weather: true
 *   show_sea_level: true
 *   show_algae: true
 *   show_warnings: true   # vessels in trouble and navigational warnings
 */

const VERSION = "1.10.0";
const DOMAIN = "baltic_marine";

const TEXT = {
  en: {
    boating: "Boating",
    good: "Good",
    windy: "Windy",
    warning: "Warning",
    unknown: "Unknown",
    ahead: "Next {h} h",
    wind: "Wind",
    gust: "gusts",
    waves: "Waves",
    water: "Water",
    air: "Air",
    sea_level: "Water level",
    pier: "Pier",
    clearance: "above water",
    flood_risk: "Water near the pier",
    forecast_max: "max 24 h",
    change_24h: "24 h",
    change_7d: "7 d",
    algae: "Cyanobacteria",
    algae_none: "No algae",
    algae_little: "Some algae",
    algae_abundant: "Abundant",
    algae_very_abundant: "Very abundant",
    algae_no_observations: "No recent observations",
    next_pass: "Next passing",
    in_min: "in {m} min",
    now: "now",
    vessels: "Vessels nearby",
    no_vessels: "No vessels in range",
    warnings: "Navigational warnings",
    incident: "Incident",
    inside: "here",
    alert: {
      aground: "Aground (AIS status)",
      not_under_command: "Not under command (AIS status)",
      man_overboard: "Man overboard signal (AIS)",
      distress_beacon: "Distress signal (AIS)",
    },
    no_device: "No Baltic Marine location found. Add the integration first.",
    reasons: {
      wind_fresh: "fresh wind",
      wind_strong: "strong wind",
      gusts_strong: "strong gusts",
      waves_moderate: "moderate waves",
      waves_high: "high waves",
    },
    cat: {
      passenger: "Passenger",
      cargo: "Cargo",
      tanker: "Tanker",
      high_speed: "High-speed",
      tug: "Tug",
      fishing: "Fishing",
      sailing: "Sailing",
      pleasure: "Pleasure craft",
      pilot: "Pilot",
      search_and_rescue: "SAR",
      authority: "Authority",
      special: "Special",
      other: "Other",
      unknown: "Unknown",
    },
  },
  fi: {
    boating: "Veneilykeli",
    good: "Hyvä",
    windy: "Tuulinen",
    warning: "Varoitus",
    unknown: "Ei tiedossa",
    ahead: "Seuraavat {h} h",
    wind: "Tuuli",
    gust: "puuskat",
    waves: "Aallot",
    water: "Vesi",
    air: "Ilma",
    sea_level: "Vedenkorkeus",
    pier: "Laituri",
    clearance: "veden yläpuolella",
    flood_risk: "Vesi lähellä laituria",
    forecast_max: "maks. 24 h",
    change_24h: "vrk",
    change_7d: "7 vrk",
    algae: "Sinilevä",
    algae_none: "Ei sinilevää",
    algae_little: "Vähän",
    algae_abundant: "Runsaasti",
    algae_very_abundant: "Erittäin runsaasti",
    algae_no_observations: "Ei tuoreita havaintoja",
    next_pass: "Seuraava ohittaja",
    in_min: "{m} min päästä",
    now: "nyt",
    vessels: "Lähellä olevat alukset",
    no_vessels: "Ei aluksia alueella",
    warnings: "Merivaroitukset",
    incident: "Vaaratilanne",
    inside: "tässä",
    alert: {
      aground: "Karilla (AIS-tila)",
      not_under_command: "Ohjailukyvytön (AIS-tila)",
      man_overboard: "Mies yli laidan -signaali (AIS)",
      distress_beacon: "Hätäsignaali (AIS)",
    },
    no_device: "Baltic Marine -sijaintia ei löytynyt. Lisää integraatio ensin.",
    reasons: {
      wind_fresh: "navakka tuuli",
      wind_strong: "kova tuuli",
      gusts_strong: "kovat puuskat",
      waves_moderate: "aallokkoa",
      waves_high: "korkea aallokko",
    },
    cat: {
      passenger: "Matkustaja",
      cargo: "Rahti",
      tanker: "Säiliö",
      high_speed: "Pika-alus",
      tug: "Hinaaja",
      fishing: "Kalastus",
      sailing: "Purje",
      pleasure: "Huvivene",
      pilot: "Luotsi",
      search_and_rescue: "Meripelastus",
      authority: "Viranomainen",
      special: "Erikois",
      other: "Muu",
      unknown: "Tuntematon",
    },
  },
};

// Material Design Icons has no tug or speedboat, so those two are drawn here
// (24x24, same style as mdi:ferry: vessel over a wave line).
const WAVE = '<path fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" d="M2.5 20.5c1.6 0 1.6-1 3.2-1s1.6 1 3.2 1 1.6-1 3.2-1 1.6 1 3.2 1 1.6-1 3.2-1 1.6 1 3.2 1"/>';
const CUSTOM_ICONS = {
  tug: '<path fill-rule="evenodd" d="M11 4h1.2v4H11zM16 5.5h2.6V13H16zM7.5 8h8v5h-8zM9 9.3v1.9h2.2V9.3zm3.4 0v1.9h2.2V9.3zM3 11.5h3v1.5H3zM2 13h20l-2.6 4.5H4.8z"/>' + WAVE,
  high_speed: '<path d="M2 14.5 22 12l-2.8 5H4.6zM9.5 12.6 12.8 9h2.6l-1.6 3.1z"/>' + WAVE,
};

const CAT_ICON = {
  passenger: "mdi:ferry",
  cargo: "mdi:ferry",
  tanker: "mdi:ferry",
  fishing: "mdi:fish",
  sailing: "mdi:sail-boat",
  pleasure: "mdi:sail-boat",
  pilot: "mdi:ship-wheel",
  search_and_rescue: "mdi:lifebuoy",
  authority: "mdi:shield-account",
  special: "mdi:anchor",
};

/** Icon for a vessel category: a drawn SVG or an MDI icon (ferry as fallback). */
function vesselIcon(category) {
  const svg = CUSTOM_ICONS[category];
  if (svg) {
    return `<svg class="vicon" viewBox="0 0 24 24" fill="currentColor" role="img" aria-hidden="true">${svg}</svg>`;
  }
  return `<ha-icon icon="${CAT_ICON[category] || "mdi:ferry"}"></ha-icon>`;
}

const CONDITION_COLOR = {
  good: "var(--success-color, #43a047)",
  windy: "var(--warning-color, #ffa000)",
  warning: "var(--error-color, #db4437)",
  unknown: "var(--disabled-text-color, #9e9e9e)",
};

const ALGAE_COLOR = {
  none: "var(--success-color, #43a047)",
  little: "#c0ca33",
  abundant: "var(--warning-color, #ffa000)",
  very_abundant: "var(--error-color, #db4437)",
  no_observations: "var(--disabled-text-color, #9e9e9e)",
};

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const num = (v, d = 1) => {
  const n = Number(v);
  return Number.isFinite(n) ? n.toFixed(d) : "–";
};

class BalticMarineCard extends HTMLElement {
  static getConfigForm() {
    return {
      schema: [
        { name: "device_id", selector: { device: { integration: DOMAIN } } },
        { name: "vessels", selector: { number: { min: 0, max: 15, mode: "box" } } },
        {
          type: "grid",
          name: "",
          schema: [
            { name: "show_weather", selector: { boolean: {} } },
            { name: "show_sea_level", selector: { boolean: {} } },
            { name: "show_algae", selector: { boolean: {} } },
            { name: "show_vessels", selector: { boolean: {} } },
            { name: "show_warnings", selector: { boolean: {} } },
          ],
        },
      ],
    };
  }

  static getStubConfig() {
    return { vessels: 5 };
  }

  setConfig(config) {
    this._config = {
      vessels: 5,
      show_weather: true,
      show_sea_level: true,
      show_algae: true,
      show_vessels: true,
      show_warnings: true,
      ...config,
    };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._lastKey = undefined;
  }

  set hass(hass) {
    this._hass = hass;
    const entities = this._entities();
    // Re-render only when one of our entities changed
    const key = entities
      ? Object.values(entities).map((id) => hass.states[id]?.last_updated).join("|")
      : "none";
    if (key === this._lastKey) return;
    this._lastKey = key;
    this._render(entities);
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  _t(key, vars = {}) {
    const lang = (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
    const table = TEXT[lang] || TEXT.en;
    let s = key.split(".").reduce((o, k) => o?.[k], table) ?? key.split(".").reduce((o, k) => o?.[k], TEXT.en) ?? key;
    for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
    return s;
  }

  /** Map translation_key -> entity_id for the configured device. */
  _entities() {
    const reg = this._hass?.entities;
    if (!reg) return null;
    let deviceId = this._config.device_id;
    const ours = Object.values(reg).filter((e) => e.platform === DOMAIN);
    if (!deviceId) deviceId = ours[0]?.device_id;
    if (!deviceId) return null;
    const map = {};
    for (const e of ours) {
      if (e.device_id === deviceId && e.translation_key) map[e.translation_key] = e.entity_id;
    }
    this._deviceName = this._hass.devices?.[deviceId]?.name_by_user || this._hass.devices?.[deviceId]?.name;
    return map;
  }

  _st(entities, key) {
    const id = entities[key];
    return id ? this._hass.states[id] : undefined;
  }

  _moreInfo(entityId) {
    if (!entityId) return;
    const ev = new Event("hass-more-info", { bubbles: true, composed: true });
    ev.detail = { entityId };
    this.dispatchEvent(ev);
  }

  _render(entities) {
    if (!this.shadowRoot) return;
    if (!entities || Object.keys(entities).length === 0) {
      this.shadowRoot.innerHTML = `<ha-card><div class="empty">${esc(this._t("no_device"))}</div></ha-card>${STYLE}`;
      return;
    }
    const c = this._config;
    const parts = [this._header(entities)];
    if (c.show_warnings) parts.push(this._abnormal(entities), this._warnings(entities));
    if (c.show_weather) parts.push(this._weather(entities));
    if (c.show_sea_level) parts.push(this._seaLevel(entities));
    if (c.show_algae) parts.push(this._algae(entities));
    if (c.show_vessels) parts.push(this._vessels(entities));
    this.shadowRoot.innerHTML = `<ha-card>${parts.join("")}</ha-card>${STYLE}`;
    this.shadowRoot.querySelectorAll("[data-entity]").forEach((el) =>
      el.addEventListener("click", () => this._moreInfo(el.dataset.entity)),
    );
  }

  _header(entities) {
    const cond = this._st(entities, "boating_condition");
    const ahead = this._st(entities, "boating_condition_ahead");
    const state = cond?.state ?? "unknown";
    const reasons = (cond?.attributes?.reasons || []).map((r) => this._t(`reasons.${r}`)).join(", ");
    const aheadState = ahead?.state;
    const hours = cond?.attributes?.forecast_hours ?? 6;
    const aheadBadge =
      aheadState && aheadState !== state
        ? `<span class="chip small" style="--chip:${CONDITION_COLOR[aheadState] || CONDITION_COLOR.unknown}">
             ${esc(this._t("ahead", { h: hours }))}: ${esc(this._t(aheadState))}</span>`
        : "";
    return `
      <div class="header" data-entity="${esc(entities.boating_condition || "")}">
        <div>
          <div class="title">${esc(this._deviceName || "Baltic Marine")}</div>
          <div class="sub">${esc(this._t("boating"))}${reasons ? ` · ${esc(reasons)}` : ""}</div>
        </div>
        <div class="badges">
          <span class="chip" style="--chip:${CONDITION_COLOR[state] || CONDITION_COLOR.unknown}">${esc(this._t(state))}</span>
          ${aheadBadge}
        </div>
      </div>`;
  }

  /** Vessels that report trouble over AIS, right under the header. */
  _abnormal(entities) {
    const s = this._st(entities, "vessel_abnormal_status");
    if (s?.state !== "on") return "";
    return (s.attributes?.vessels || [])
      .map(
        (v) => `
      <div class="trouble" data-entity="${esc(entities.vessel_abnormal_status)}">
        <ha-icon icon="mdi:ferry"></ha-icon>
        <div class="grow">
          <div class="vname">${esc(v.name)}</div>
          <div class="sub">${esc(this._t(`alert.${v.alert}`))}</div>
        </div>
        <div class="right">${num(v.distance_km)} km</div>
      </div>`,
      )
      .join("");
  }

  /** The number of navigational warnings, incidents first, then the nearest. */
  _warnings(entities) {
    const s = this._st(entities, "navigational_warnings");
    const list = [...(s?.attributes?.warnings || [])].sort((a, b) => Number(b.incident) - Number(a.incident));
    if (!list.length) return "";
    const fi = (this._hass?.locale?.language || this._hass?.language || "en").startsWith("fi");
    const pick = (w, key) => (fi ? w[`${key}_fi`] || w[key] : w[key] || w[`${key}_fi`]);
    const rows = list.slice(0, 3).map((w) => {
      const chip = w.incident
        ? `<span class="chip small" style="--chip:${CONDITION_COLOR.warning}">${esc(this._t("incident"))}</span> `
        : "";
      return `
        <div class="warn">
          <div class="grow">
            <div class="vname">${chip}${esc(pick(w, "area") || pick(w, "type") || w.number)}</div>
            <div class="sub two">${esc(pick(w, "text") || pick(w, "type"))}</div>
          </div>
          <div class="right sub">${Number(w.distance_km) > 0 ? `${num(w.distance_km)} km` : esc(this._t("inside"))}</div>
        </div>`;
    });
    return `
      <div class="warnings" data-entity="${esc(entities.navigational_warnings)}">
        <div class="label">${esc(this._t("warnings"))} (${esc(s.state)})</div>
        ${rows.join("")}
      </div>`;
  }

  _weather(entities) {
    const ws = this._st(entities, "wind_speed");
    const wg = this._st(entities, "wind_gust");
    const wd = this._st(entities, "wind_direction");
    const wave = this._st(entities, "wave_height_forecast");
    const waveObs = this._st(entities, "wave_height");
    // By a lake there is no sea temperature, so use the SYKE station's if it has one
    const hasValue = (key) => Number.isFinite(parseFloat(this._st(entities, key)?.state));
    const waterKey =
      !hasValue("water_temperature") && hasValue("surface_water_temperature")
        ? "surface_water_temperature"
        : entities.water_temperature
          ? "water_temperature"
          : "surface_water_temperature";
    const water = this._st(entities, waterKey);
    const windForecast = ws?.attributes?.forecast || [];
    const air = windForecast[0]?.temperature;
    const waveVal = wave && wave.state !== "unknown" && wave.state !== "unavailable" ? wave : waveObs;
    const dir = Number(wd?.state);
    const arrow = Number.isFinite(dir)
      ? `<ha-icon icon="mdi:navigation" style="transform: rotate(${(dir + 180) % 360}deg)"></ha-icon>`
      : "";
    const unit = ws?.attributes?.unit_of_measurement || "m/s";
    return `
      <div class="grid">
        <div class="tile" data-entity="${esc(entities.wind_speed || "")}">
          <div class="label">${esc(this._t("wind"))}</div>
          <div class="value">${arrow}${num(ws?.state)} <span class="unit">${esc(unit)}</span></div>
          <div class="sub">${esc(this._t("gust"))} ${num(wg?.state)} · ${esc(wd?.attributes?.compass || "")}</div>
        </div>
        <div class="tile" data-entity="${esc(entities.wave_height_forecast || entities.wave_height || "")}">
          <div class="label">${esc(this._t("waves"))}</div>
          <div class="value">${num(waveVal?.state)} <span class="unit">m</span></div>
          <div class="sub">${this._sparkline((wave?.attributes?.forecast || []).map((p) => p.value).slice(0, 12), "wind")}</div>
        </div>
        <div class="tile" data-entity="${esc(entities[waterKey] || "")}">
          <div class="label">${esc(this._t("water"))}</div>
          <div class="value">${num(water?.state)} <span class="unit">°C</span></div>
          <div class="sub">${esc(this._t("air"))} ${num(air)} °C</div>
        </div>
      </div>`;
  }

  _seaLevel(entities) {
    const sl = this._st(entities, "sea_level");
    if (!sl) return "";
    const fc = (sl.attributes?.forecast || []).map((p) => p.value);
    const pier = sl.attributes?.pier_height;
    const clearance = this._st(entities, "pier_clearance");
    const flood = this._st(entities, "pier_flood_risk");
    const max = sl.attributes?.forecast_max_24h;
    const sign = (v) => (Number(v) > 0 ? "+" : "") + num(v, 0);
    if (sl.attributes?.water_body === "lake") return this._lakeLevel(entities, sl, sign, pier, clearance, flood);
    const pierLine =
      pier !== undefined && pier !== null
        ? `<div class="sub">${esc(this._t("pier"))} ${sign(pier)} cm · ${num(clearance?.state, 0)} cm ${esc(this._t("clearance"))}</div>`
        : "";
    const floodChip =
      flood?.state === "on"
        ? `<span class="chip" style="--chip:${CONDITION_COLOR.warning}"><ha-icon icon="mdi:home-flood"></ha-icon>${esc(this._t("flood_risk"))}</span>`
        : "";
    return `
      <div class="row" data-entity="${esc(entities.sea_level)}">
        <div class="sea">
          <div class="label">${esc(this._t("sea_level"))}</div>
          <div class="value">${sign(sl.state)} <span class="unit">cm</span></div>
          <div class="sub">${esc(this._t("forecast_max"))} ${max !== null && max !== undefined ? sign(max) : "–"} cm</div>
          ${pierLine}
          ${floodChip}
        </div>
        <div class="chart">${this._sparkline(fc, "sea", pier)}</div>
      </div>`;
  }

  /** Lake: absolute level in metres (N2000) and the change, history as the chart. */
  _lakeLevel(entities, sl, sign, pier, clearance, flood) {
    const a = sl.attributes || {};
    const metres = Number(sl.state) / 100;
    const ref = a.reference === "N2000" ? "N2000" : "";
    const hist = (a.history || []).map((p) => p.value);
    const change = (v) => (v === null || v === undefined ? "–" : `${sign(v)} cm`);
    const pierLine =
      pier !== undefined && pier !== null
        ? `<div class="sub">${esc(this._t("pier"))} ${num(Number(pier) / 100, 2)} m · ${num(clearance?.state, 0)} cm ${esc(this._t("clearance"))}</div>`
        : "";
    const floodChip =
      flood?.state === "on"
        ? `<span class="chip" style="--chip:${CONDITION_COLOR.warning}"><ha-icon icon="mdi:home-flood"></ha-icon>${esc(this._t("flood_risk"))}</span>`
        : "";
    return `
      <div class="row" data-entity="${esc(entities.sea_level)}">
        <div class="sea">
          <div class="label">${esc(this._t("sea_level"))} · ${esc(a.lake || "")}</div>
          <div class="value">${Number.isFinite(metres) ? num(metres, 2) : "–"} <span class="unit">m ${esc(ref)}</span></div>
          <div class="sub">${esc(this._t("change_24h"))} ${change(a.change_24h_cm)} · ${esc(this._t("change_7d"))} ${change(a.change_7d_cm)}</div>
          ${pierLine}
          ${floodChip}
        </div>
        <div class="chart">${this._sparkline(hist, "lake", pier)}</div>
      </div>`;
  }

  _sparkline(values, kind, refLine) {
    const pts = values.map(Number).filter(Number.isFinite);
    if (pts.length < 2) return "";
    const w = 200;
    const h = kind === "sea" || kind === "lake" ? 70 : 24;
    const all = refLine !== undefined && refLine !== null ? [...pts, Number(refLine)] : pts;
    let lo = Math.min(...all);
    let hi = Math.max(...all);
    if (hi - lo < 1e-6) { hi += 1; lo -= 1; }
    const y = (v) => h - 4 - ((v - lo) / (hi - lo)) * (h - 8);
    const x = (i) => (i / (pts.length - 1)) * w;
    const d = pts.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
    const area = `${d} L${w},${h} L0,${h} Z`;
    const ref =
      refLine !== undefined && refLine !== null
        ? `<line x1="0" x2="${w}" y1="${y(refLine)}" y2="${y(refLine)}" class="ref"/>`
        : "";
    const zero = kind === "sea" && lo < 0 && hi > 0 ? `<line x1="0" x2="${w}" y1="${y(0)}" y2="${y(0)}" class="zero"/>` : "";
    return `<svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" class="spark ${kind}">
      <path d="${area}" class="area"/><path d="${d}" class="line"/>${zero}${ref}</svg>`;
  }

  _algae(entities) {
    const a = this._st(entities, "algae_situation");
    if (!a || a.state === "unavailable") return "";
    const nearest = a.attributes?.nearest;
    const where = nearest ? `${esc(nearest.place || "")} ${num(nearest.distance_km)} km` : "";
    return `
      <div class="row algae" data-entity="${esc(entities.algae_situation)}">
        <ha-icon icon="mdi:bacteria-outline"></ha-icon>
        <span class="label">${esc(this._t("algae"))}</span>
        <span class="chip small" style="--chip:${ALGAE_COLOR[a.state] || ALGAE_COLOR.no_observations}">${esc(this._t(`algae_${a.state}`))}</span>
        <span class="sub grow">${where}</span>
      </div>`;
  }

  _vessels(entities) {
    const list = this._st(entities, "vessels_in_range");
    const next = this._st(entities, "next_passing_vessel");
    const vessels = (list?.attributes?.vessels || []).slice(0, this._config.vessels);
    let nextHtml = "";
    if (next && next.state && !["unknown", "unavailable"].includes(next.state)) {
      const at = next.attributes || {};
      const mins = Number(at.tcpa_min);
      const when = Number.isFinite(mins) ? (mins < 1 ? this._t("now") : this._t("in_min", { m: Math.round(mins) })) : "";
      nextHtml = `
        <div class="next" data-entity="${esc(entities.next_passing_vessel)}">
          ${vesselIcon(at.category)}
          <div class="grow">
            <div class="label">${esc(this._t("next_pass"))}</div>
            <div class="vname">${esc(next.state)}</div>
            <div class="sub">${esc(this._t(`cat.${at.category || "unknown"}`))} · ${num(at.speed_kn)} kn${at.destination ? ` → ${esc(at.destination)}` : ""}</div>
          </div>
          <div class="when">${esc(when)}<div class="sub">${num(at.cpa_km, 2)} km</div></div>
        </div>`;
    }
    const rows = vessels.length
      ? vessels
          .map(
            (v) => `
        <div class="vessel">
          ${vesselIcon(v.category)}
          <div class="grow">
            <div class="vname">${esc(v.name)}</div>
            <div class="sub">${esc(this._t(`cat.${v.category}`))}${v.destination ? ` → ${esc(v.destination)}` : ""}</div>
          </div>
          <div class="right">
            <div>${num(v.distance_km)} km
              <ha-icon class="bearing" icon="mdi:navigation" style="transform: rotate(${Number(v.bearing) || 0}deg)"></ha-icon></div>
            <div class="sub">${v.speed_kn !== null && v.speed_kn !== undefined ? `${num(v.speed_kn)} kn` : ""}</div>
          </div>
        </div>`,
          )
          .join("")
      : `<div class="sub pad">${esc(this._t("no_vessels"))}</div>`;
    return `
      ${nextHtml}
      <div class="section" data-entity="${esc(entities.vessels_in_range || "")}">
        <div class="label">${esc(this._t("vessels"))} (${esc(list?.state ?? 0)})</div>
      </div>
      <div class="vessels">${rows}</div>`;
  }
}

const STYLE = `<style>
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .empty { color: var(--secondary-text-color); }
  [data-entity] { cursor: pointer; }
  .header { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .title { font-size: 1.25em; font-weight: 500; }
  .badges { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; }
  .chip { display: inline-flex; align-items: center; gap: 4px; padding: 4px 12px; border-radius: 16px;
    background: color-mix(in srgb, var(--chip) 20%, transparent); color: var(--chip);
    font-weight: 600; white-space: nowrap; }
  .chip.small { padding: 2px 8px; font-size: 0.85em; font-weight: 500; }
  .chip ha-icon { --mdc-icon-size: 18px; }
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .tile { background: var(--secondary-background-color); border-radius: 12px; padding: 8px 10px; min-width: 0; }
  .label { color: var(--secondary-text-color); font-size: 0.85em; }
  .value { font-size: 1.4em; font-weight: 500; display: flex; align-items: center; gap: 2px; }
  .value ha-icon { --mdc-icon-size: 20px; color: var(--primary-color); }
  .unit { font-size: 0.6em; color: var(--secondary-text-color); margin-left: 2px; }
  .sub { color: var(--secondary-text-color); font-size: 0.8em; overflow: hidden; text-overflow: ellipsis; }
  .row { display: flex; align-items: center; gap: 12px; }
  .sea { flex: 0 0 auto; display: flex; flex-direction: column; gap: 2px; }
  .chart { flex: 1 1 auto; min-width: 0; }
  .spark { width: 100%; display: block; }
  .spark.sea, .spark.lake { height: 70px; }
  .spark.wind { height: 24px; }
  .spark .line { fill: none; stroke: var(--primary-color); stroke-width: 2; vector-effect: non-scaling-stroke; }
  .spark .area { fill: color-mix(in srgb, var(--primary-color) 15%, transparent); stroke: none; }
  .spark .ref { stroke: var(--error-color, #db4437); stroke-dasharray: 4 3; stroke-width: 1.5; vector-effect: non-scaling-stroke; }
  .spark .zero { stroke: var(--divider-color); stroke-width: 1; vector-effect: non-scaling-stroke; }
  .algae ha-icon { color: var(--secondary-text-color); }
  .grow { flex: 1 1 auto; min-width: 0; }
  .next { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 12px;
    background: color-mix(in srgb, var(--primary-color) 12%, transparent); }
  .next > ha-icon { --mdc-icon-size: 32px; color: var(--primary-color); }
  .next > .vicon { width: 32px; height: 32px; flex: 0 0 auto; color: var(--primary-color); }
  .next .when { text-align: right; font-weight: 600; }
  .vname { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .vessels { display: flex; flex-direction: column; gap: 6px; }
  .vessel { display: flex; align-items: center; gap: 12px; }
  .vessel > ha-icon { color: var(--secondary-text-color); }
  .vessel > .vicon { width: 24px; height: 24px; flex: 0 0 auto; color: var(--secondary-text-color); }
  .right { text-align: right; white-space: nowrap; }
  .bearing { --mdc-icon-size: 14px; color: var(--secondary-text-color); }
  .trouble { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 12px;
    background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent); }
  .trouble > ha-icon { --mdc-icon-size: 28px; color: var(--error-color, #db4437); }
  .warnings { display: flex; flex-direction: column; gap: 6px; }
  .warn { display: flex; align-items: flex-start; gap: 12px; }
  .warn .right { flex: 0 0 auto; }
  .two { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
  .pad { padding: 4px 0; }
  @media (max-width: 420px) { .grid { grid-template-columns: repeat(2, 1fr); } }
</style>`;

const registerCard = () => {
  if (customElements.get("baltic-marine-card")) return;
  customElements.define("baltic-marine-card", BalticMarineCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "baltic-marine-card",
    name: "Baltic Marine",
    description: "Boating condition, water level, pier, cyanobacteria and passing ships.",
    preview: true,
    documentationURL: "https://github.com/PilcQ/ha-baltic-marine",
  });
  console.info(`%c BALTIC-MARINE-CARD %c v${VERSION} `, "color:#fff;background:#0277bd", "color:#0277bd");
};

// Home Assistant swaps window.customElements for its own registry while it starts, and a
// card defined before that is lost ("Custom element doesn't exist"). So wait for the app.
if (document.querySelector("home-assistant") && !customElements.get("home-assistant")) {
  customElements.whenDefined("home-assistant").then(registerCard);
} else {
  registerCard();
}
