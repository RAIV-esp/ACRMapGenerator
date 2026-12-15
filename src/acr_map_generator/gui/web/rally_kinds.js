// Props' rally day: its kinds (core/rally.py), their names, colours and size on the map, the panel's groups and the
// pictures shown on the mouse over. rally.js has the tools; terrain.js's tables (ROADSIDE, ROADSIDE_PICTURE) take these
// kinds too, for the map's split buttons and their pickers (view.js PROP_SETS). Loaded before all three.
"use strict";

// kind -> name, plural, colour on the map, its size seen from above in metres (across, along where it looks);
// top: what it is drawn as from above (RALLY_TOP; a plain box without); other: the same thing pointing the other way. The names here are the English the page has before its language is in;
// name and plural are read in the language chosen (locales/<lang>/props.json: props.kind.<kind>, .plural)
const RALLY = {
  start: { name: "Start sign", plural: "Start signs", color: "#e53935" },
  time_control: { name: "Time control sign", plural: "Time control signs", color: "#fdd835" },
  zone_end: { name: "End of control sign", plural: "End of control signs", color: "#ffb74d" },
  finish_warning: { name: "Finish warning", plural: "Finish warnings", color: "#fdd835" },
  finish: { name: "Flying finish sign", plural: "Flying finish signs", color: "#e53935" },
  stop_3: { name: "STOP ahead, three stripes", plural: "STOP ahead, three stripes", color: "#ef9a9a" },
  stop_2: { name: "STOP ahead, two stripes", plural: "STOP ahead, two stripes", color: "#ef9a9a" },
  stop_1: { name: "STOP ahead, one stripe", plural: "STOP ahead, one stripe", color: "#ef9a9a" },
  stop: { name: "STOP sign", plural: "STOP signs", color: "#e53935" },
  radio_warning: { name: "Radio point warning", plural: "Radio point warnings", color: "#fdd835" },
  radio_point: { name: "Radio point", plural: "Radio points", color: "#42a5f5" },
  medical_warning: { name: "Medical point warning", plural: "Medical point warnings", color: "#fdd835" },
  medical_point: { name: "Medical point", plural: "Medical points", color: "#42a5f5" },
  tape: { name: "Tape", plural: "Tapes", color: "#e53935", casing: "#ffffff" },
  crowd_barrier: { name: "Crowd barrier", plural: "Crowd barriers", color: "#e0e0e0", casing: "#424242" },
  no_public: { name: "No-public sign", plural: "No-public signs", color: "#ba68c8", size: [0.5, 0.1] },
  plastic_barrier: { name: "Plastic barrier", plural: "Plastic barriers", color: "#eceff1", size: [1.52, 0.54] },
  hay_bale: { name: "Hay bale", plural: "Hay bales", color: "#d4a94a", size: [1.5, 1.75] },
  ambulance: { name: "Ambulance", plural: "Ambulances", color: "#ffffff", size: [2.5, 6], top: "ambulance" },
  intervention_car: { name: "Intervention car", plural: "Intervention cars", color: "#ef5350", size: [2.4, 5.1], top: "suv" },
  service_car: { name: "Security car", plural: "Security cars", color: "#90caf9", size: [2.2, 5.1], top: "sedan" },
  parked_car: { name: "Parked car", plural: "Parked cars", color: "#f2f2f2", size: [2.05, 4.75], top: "sedan" },
  crew_van: { name: "Crew van", plural: "Crew vans", color: "#f2f2f2", size: [2.5, 6.1], top: "van" },
  recovery_tractor: { name: "Recovery tractor", plural: "Recovery tractors", color: "#1b6b2a", size: [2.7, 5.4], top: "tractor" },
  bale_left: { name: "Chicane bale ◄", plural: "Chicane bales ◄", color: "#e53935", size: [1.6, 1.6], other: "bale_right" },
  bale_right: { name: "Chicane bale ►", plural: "Chicane bales ►", color: "#e53935", size: [1.6, 1.6], other: "bale_left" },
  chevron_left: { name: "Chevron board ◄", plural: "Chevron boards ◄", color: "#e53935", size: [0.9, 0.1], other: "chevron_right" },
  chevron_right: { name: "Chevron board ►", plural: "Chevron boards ►", color: "#e53935", size: [0.9, 0.1], other: "chevron_left" },
  cone: { name: "Cone", plural: "Cones", color: "#ff7043", size: [0.34, 0.34] },
  spectator: { name: "Spectator", plural: "Spectators", color: "#ffd54f", size: [0.5, 0.3] },
};
// a key's text in the language chosen, or the English given while i18next is not ready (terrain.js names the map's
// buttons as it loads)
const rallyText = (key, english) => {
  const s = t(key);
  return s === key ? english : s;
};
for (const [kind, d] of Object.entries(RALLY)) {
  d.size = d.size || [0.76, 0.1];
  d.casing = d.casing || "#212121";
  const { name, plural } = d;
  Object.defineProperties(d, {
    name: { get: () => rallyText(`props.kind.${kind}`, name), enumerable: true },
    plural: { get: () => rallyText(`props.kind.${kind}.plural`, plural), enumerable: true },
  });
}
// what each kind is for: a button each on the map with its picker (view.js PROP_SETS, names props.category.<cat>) and
// the colour it has on the map (a badge's, a dot's, a footprint's edge: rally.icon) and under its button. What a
// kind is for shows by its colour, which one it is by its picture (view.js ICONS); ink: the picture's colour on it
const RALLY_CATEGORIES = {
  control: { color: "#e53935", kinds: ["start", "time_control", "zone_end", "finish_warning", "finish", "stop_3", "stop_2", "stop_1", "stop"] },
  safety: { color: "#1e88e5", kinds: ["radio_warning", "radio_point", "medical_warning", "medical_point"] },
  course: { color: "#8e24aa", kinds: ["no_public", "plastic_barrier"] },
  chicane: { color: "#fb8c00", kinds: ["bale_left", "bale_right", "chevron_left", "chevron_right", "cone", "hay_bale"] },
  vehicles: { color: "#546e7a", kinds: ["ambulance", "intervention_car", "service_car", "parked_car", "crew_van", "recovery_tractor"] },
  spectators: { color: "#fbc02d", ink: "#212121", kinds: ["spectator"] },
  lines: { color: "#c62828", kinds: ["tape", "crowd_barrier"] },
};
for (const c of Object.values(RALLY_CATEGORIES)) c.ink = c.ink || "#fff";
// a kind's category (its key), or null for the road's own (guardrails, walls...)
const rallyCategory = (kind) => Object.keys(RALLY_CATEGORIES).find((c) => RALLY_CATEGORIES[c].kinds.includes(kind)) || null;
// a tape's colours on the map (core/rally.py RallyObject.color; "": red and white), chosen on its card
const TAPE_COLORS = { "": "#d50000", red: "#b71c1c", green: "#2e7d32" };
// drawn as a line, point by point (core/rally.py LINES); the others are put at a place
const RALLY_LINES = RALLY_CATEGORIES.lines.kinds;
const RALLY_BY_HAND = ["chicane", "crowd_barriers", "parked"]; // the groups no rule places (core/rally.py BY_HAND)
const RALLY_ROUND = ["bale_left", "bale_right", "cone", "spectator"];
const RALLY_CARS = RALLY_CATEGORIES.vehicles.kinds;
// the vehicles from above, in a box of 24 x 60 stretched to their size, the nose up: bonnet, windscreen, roof, rear window
const rallyTop = (body, glass, more = "") => `<path class="body" d="${body}"/><path class="glass" d="${glass}"/>${more}`;
const RT_CAR = "M5 2Q12 0 19 2Q22 4 22 9V52Q22 57 19 58.5Q12 60 5 58.5Q2 57 2 52V9Q2 4 5 2Z";
const RT_VAN = "M6 2Q12 .8 18 2Q22 4 22.5 10V57Q22.5 59 20.5 59H3.5Q1.5 59 1.5 57V10Q2 4 6 2Z";
const RT_VAN_GLASS = "M3.5 12Q12 7 20.5 12L19 18.5Q12 16 5 18.5Z";
const RALLY_TOP = {
  sedan: rallyTop(RT_CAR, "M4 21Q12 16 20 21L18 28Q12 25.5 6 28ZM6 45Q12 47 18 45L19.5 51Q12 54 4.5 51Z"),
  suv: rallyTop(RT_CAR, "M4 19Q12 14 20 19L18.5 26Q12 23.5 5.5 26ZM6 53.5Q12 55 18 53.5L19 57Q12 58.5 5 57Z", '<path class="line" d="M5 29V51M19 29V51"/>'),
  hatchback: rallyTop(RT_CAR, "M4 21Q12 16 20 21L18 28Q12 25.5 6 28ZM6 52Q12 54 18 52L19 56.5Q12 58.5 5 56.5Z"),
  van: rallyTop(RT_VAN, RT_VAN_GLASS, '<path class="line" d="M4 24H20M4 54H20"/>'),
  motorhome: rallyTop(RT_VAN, "M4 6Q12 3 20 6L19 9Q12 7 5 9Z", '<path class="line" d="M3 13H21M8 22h8v7H8zM8 42h8v7H8z"/>'),
  tractor: rallyTop("M8.5 3Q12 1 15.5 3L16 24H20V50H16V57H8V50H4V24H8Z", "M6 27H18L17 31H7Z", '<path d="M1 8h5v13H1zM18 8h5v13h-5zM0 33h5v22H0zM19 33h5v22h-5z" fill="#212121"/>'),
  ambulance: rallyTop(RT_VAN, RT_VAN_GLASS, '<path d="M4 21h7v3.5H4zM13 21h7v3.5h-7z" fill="#1e66ff"/><path d="M10 32h4v5h5v5h-5v5h-4v-5H5v-5h5z" fill="#d32f2f"/>'),
};
// the models of the kinds that have several (core/rally.py MODELS: which, and in what colours, comes with the stage's
// rally day): their size and shape, named props.model.<model>; and the colours' on the map (props.card.color.<color>)
const RALLY_MODELS = {
  hatchback: { size: [1.97, 4.4], top: "hatchback" },
  sedan: { size: [2.07, 4.75], top: "sedan" },
  estate: { size: [2.07, 4.72], top: "hatchback" },
  mpv: { size: [2.24, 5.0], top: "suv" },
  suv: { size: [2.38, 5.1], top: "suv" },
  motorhome: { size: [2.52, 6.93], top: "motorhome" },
  cargo: { size: [2.48, 6.08], top: "van" },
  passenger: { size: [2.48, 6.08], top: "van" },
  tractor: { size: [2.72, 5.44], top: "tractor" },
};
const RALLY_PAINT = { white: "#f2f2f2", gray: "#757f81", black: "#26282a", blue: "#1f5f99", red: "#a82020", beige: "#b5a78f", brown: "#5d3b17", yellow: "#e8b82b", green: "#1b6b2a" };
// the panel's rows: the server's groups (core/rally.py GROUPS) -> the icon's kind; the row's name and what Place by
// rules does are props.group.<group> and props.group.<group>.title (drawn after the language is in)
const RALLY_GROUPS = {
  signs: "stop",
  points: "radio_point",
  tape: "tape",
  crowd_barriers: "crowd_barrier",
  no_public: "no_public",
  barriers: "plastic_barrier",
  vehicles: "ambulance",
  parked: "parked_car",
  chicane: "bale_left",
  public: "spectator",
};

// --- the pictures, as terrain.js ROADSIDE_PICTURE: [text, svg], 1 m = 20 px, the road on the left ---
const RP_GROUND = '<path class="g" d="M0 62h160v28H0z"/><path class="r" d="M0 58h72v4H0z"/>';
const rpBoard = (fill, mark, w = 24, h = 23) =>
  `${RP_GROUND}<rect x="${100 - w / 2}" y="${62 - h}" width="${w}" height="${h}" rx="1" fill="${fill}" stroke="#222"/><g transform="translate(100 ${62 - h / 2})">${mark}</g>`;
const RP = {
  flag: '<path d="M-5 8V-8l10 4-10 4" fill="none" stroke="#111" stroke-width="1.6"/>',
  chequer: '<path d="M-6-5h4v4h-4zM2-5h4v4H2zM-2-1h4v4h-4z" fill="#111"/><path d="M-6-5H6V3H-6z" fill="none" stroke="#111"/>',
  clock: '<circle r="7" fill="none" stroke="#111" stroke-width="1.4"/><path d="M0-5V0l3 2" fill="none" stroke="#111" stroke-width="1.4"/>',
  end: '<path d="M-7 5L3-7M-3 6L7-6" stroke="#111" stroke-width="1.6"/>',
  stop: '<text y="3" text-anchor="middle" font-size="7.5" font-weight="700" fill="#fff">STOP</text>',
  radio: '<path d="M2-6l-5 7h3l-2 6 6-8H1z" fill="#111"/>',
  cross: '<path d="M-2-7h4v5h5v4H2v5h-4V2h-5v-4h5z" fill="#111"/>',
  no: '<circle r="7" fill="#fff" stroke="#d32f2f" stroke-width="2"/><path d="M-5 5L5-5" stroke="#d32f2f" stroke-width="2"/>',
};
const rpStripes = (n) =>
  `${RP_GROUND}<rect x="97" y="36" width="7" height="26" fill="#fff" stroke="#222" stroke-width=".7"/>` +
  Array.from({ length: n }, (_, i) => `<path d="M97 ${45 + i * 6}l7-4v3l-7 4z" fill="#d32f2f"/>`).join("");
const rpChevrons = (x, y, w, h, left) =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#fff" stroke="#222" stroke-width=".7"/>` +
  Array.from({ length: Math.floor(w / 9) }, (_, i) => {
    const a = x + 2 + i * 9;
    return `<path d="M${left ? a + 5 : a} ${y + 1}l${left ? -4 : 4} ${h / 2 - 1} ${left ? 4 : -4} ${h / 2 - 1}" fill="none" stroke="#d32f2f" stroke-width="2.6"/>`;
  }).join("");
const rpCar = (body, tall, mark = "") =>
  `${RP_GROUND}<path d="M80 58V${tall ? 15 : 27}h${tall ? 46 : 34}l14 ${tall ? 20 : 12} 12 5v14z" fill="${body}" stroke="#222"/>` +
  `<circle cx="94" cy="57" r="6" fill="#222"/><circle cx="140" cy="57" r="6" fill="#222"/>${mark}`;
const RP_FEET = '<path d="M93 56v6M108 56v6" stroke="#555" stroke-width="1.5"/>';
const RALLY_PICTURE = {
  start: ["Where the stage starts, on both sides of the road", rpBoard("#e53935", RP.flag)],
  time_control: ["The clock before the start: the time control is coming", rpBoard("#fdd835", RP.clock)],
  zone_end: ["The end of the control zone, 25 m after the start", rpBoard("#ffcc80", RP.end)],
  finish_warning: ["The flying finish is coming, 100 m before it", rpBoard("#fdd835", RP.chequer)],
  finish: ["The flying finish: the time is taken here", rpBoard("#e53935", RP.chequer)],
  stop_3: ["The STOP is coming: the first of its three boards", rpStripes(3)],
  stop_2: ["The STOP is coming: the second of its three boards", rpStripes(2)],
  stop_1: ["The STOP is coming: the last of its three boards", rpStripes(1)],
  stop: ["Where the car stops after the finish", rpBoard("#e53935", RP.stop)],
  radio_warning: ["A radio point is coming, 100 m before it", rpBoard("#fdd835", RP.radio, 18, 24)],
  radio_point: ["A radio point", rpBoard("#64b5f6", RP.radio, 18, 24)],
  medical_warning: ["A medical point is coming, 100 m before it", rpBoard("#fdd835", RP.cross, 18, 24)],
  medical_point: ["A medical point, by its ambulance", rpBoard("#64b5f6", RP.cross, 18, 24)],
  tape: [
    "Red and white tape, or all red or green (on its card), 1 m high, on a pole every 4 m at most: stakes in soft ground, plastic poles on their foot on a road. The car breaks it and knocks its poles over",
    RP_GROUND + '<path d="M84 41v21M116 41v21M148 41v21" stroke="#8d6e3f" stroke-width="1.6"/><path d="M84 43q16 2.5 32 0t32 0" fill="none" stroke="#fff" stroke-width="3"/><path d="M84 43q16 2.5 32 0t32 0" fill="none" stroke="#d32f2f" stroke-width="3" stroke-dasharray="4 4"/>',
  ],
  crowd_barrier: [
    "The service park's metal crowd barriers end to end, 1.1 m high, along the line you draw, on the road too. Solid",
    RP_GROUND +
      '<path class="bar" d="' +
      [76, 118].map((x) => `M${x} 61v-19q0-2 2-2h36q2 0 2 2v19M${x} 59h40` + Array.from({ length: 13 }, (_, i) => `M${x + 3 + i * 3} 42v17`).join("") + `M${x - 3} 62h6M${x + 37} 62h6`).join("") +
      '"/>',
  ],
  no_public: ["No spectators here", `${RP_GROUND}<path d="M100 40v22" stroke="#8d6e3f" stroke-width="2"/><g transform="translate(100 34)">${RP.no}</g>`],
  plastic_barrier: ["A white plastic barrier, 1.5 m wide: the car knocks it over", RP_GROUND + '<path d="M85 62l3-16h24l3 16z" fill="#f5f5f5" stroke="#555"/>'],
  hay_bale: [
    "A round bale of hay, 1.5 m. Solid",
    RP_GROUND + '<circle cx="100" cy="47" r="15" fill="#d4a94a" stroke="#7a5a1c"/><circle cx="100" cy="47" r="9" fill="none" stroke="#7a5a1c"/><circle cx="100" cy="47" r="4" fill="none" stroke="#7a5a1c"/>',
  ],
  ambulance: ["The ambulance, in the livery of the stage's country. Solid", rpCar("#fff", true, '<path d="M100 24h4v5h5v4h-5v5h-4v-5h-5v-4h5z" fill="#d32f2f"/>')],
  intervention_car: ["The intervention car: an SUV. Solid", rpCar("#ef5350", false)],
  service_car: ["The security car. Solid", rpCar("#90caf9", false)],
  parked_car: ["A car parked: hatchback, saloon, estate, MPV, SUV or motorhome, each its own colour (on its card). Solid", rpCar("#b5a78f", false)],
  crew_van: ["A van, for goods or with windows, in five colours (on its card). Solid", rpCar("#757f81", true)],
  recovery_tractor: [
    "A farm tractor to pull cars out, green, red or blue (on its card). Solid",
    RP_GROUND + '<path d="M88 44V20h26l4 20h24l6 6v10H88z" fill="#1b6b2a" stroke="#222"/><path d="M93 24h18l3 15H93z" fill="#cfd8dc" stroke="#222"/><circle cx="96" cy="46" r="16" fill="#222"/><circle cx="96" cy="46" r="8" fill="#eee"/><circle cx="138" cy="52" r="10" fill="#222"/><circle cx="138" cy="52" r="5" fill="#eee"/>',
  ],
  bale_left: ["The chicane's round bale with red and white chevrons pointing left, 1.6 m wide. Solid", RP_GROUND + rpChevrons(84, 37, 32, 25, true)],
  bale_right: ["The chicane's round bale with red and white chevrons pointing right, 1.6 m wide. Solid", RP_GROUND + rpChevrons(84, 37, 32, 25, false)],
  chevron_left: ["A board with chevrons pointing left, 0.9 m wide", RP_GROUND + rpChevrons(91, 42, 19, 14, true) + RP_FEET],
  chevron_right: ["A board with chevrons pointing right, 0.9 m wide", RP_GROUND + rpChevrons(91, 42, 19, 14, false) + RP_FEET],
  cone: ["An orange and white cone, 0.7 m high: the car knocks it over", RP_GROUND + '<path d="M96 61l3-13h2l3 13z" fill="#ff7043"/><path d="M97.7 55h4.6l.7 3h-6z" fill="#fff"/><path d="M93 61h14v1.5H93z" fill="#333"/>'],
  spectator: [
    "A spectator: one of the game's, dressed for the stage (winter clothes on snow)",
    RP_GROUND + '<g fill="#5c6bc0"><circle cx="100" cy="30.5" r="3.4"/><rect x="95.5" y="35" width="9" height="13" rx="3"/><rect x="96" y="47" width="3.5" height="15" rx="1"/><rect x="100.5" y="47" width="3.5" height="15" rx="1"/></g>',
  ],
};
// a picture's text in the language chosen (props.picture.<kind>), read where terrain.js shows it
for (const [kind, p] of Object.entries(RALLY_PICTURE)) {
  const english = p[0];
  Object.defineProperty(p, 0, { get: () => rallyText(`props.picture.${kind}`, english), enumerable: true });
}
