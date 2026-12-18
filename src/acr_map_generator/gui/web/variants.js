"use strict";
// --- 1 · Route, Variants: the stage's other ways to drive it ([[variants]]), beside it in the game's menu: a shorter one, the
// other direction, or both. The one clicked in the list is on the map, its start and finish to drag along the road. ---
const VARIANT_COLOR = "#1a73e8";
const variants = { of: null, list: [], most: 0, file: false, open: null };

variants.load = async function (o) {
  if (variants.of !== o) variants.open = null;
  variants.of = o;
  let r = null;
  try {
    r = await api("variants", o.label);
  } catch (e) {
    reportError(e.message);
  }
  if (state.stage === o) variants.show(r);
};

variants.show = function (r) {
  Object.assign(variants, { list: (r && r.variants) || [], most: (r && r.most) || 0, file: !!(r && r.file) });
  variants.rows();
  variants.draw();
};

// as the stage file has it: the points it gives itself (the others follow the full stage's)
variants.raw = function (v) {
  const p = (n) => (v.given.includes(n) ? { lon: v.points[n][0], lat: v.points[n][1] } : null);
  const splits = v.given.filter((n) => n.startsWith("split")).map(p);
  return { name: v.name, label: v.label, reverse: v.reverse, start: p("start"), splits, finish: p("finish"), stop: p("stop") };
};

// change(list): the whole list as raw() gives it, changed in place
variants.edit = async function (change) {
  const o = state.stage;
  const before = variants.list.map(variants.raw);
  const list = JSON.parse(JSON.stringify(before));
  change(list);
  if (await variants.commit(o, list)) pushUndo(o, { variants: before });
};
variants.commit = async function (o, list) {
  let r;
  try {
    r = await api("set_variants", o.label, list);
  } catch (e) {
    reportError(e.message);
    if (state.stage === o) variants.show(variants); // a point dragged goes back
    return false;
  }
  terrain.markUnsaved(o); // kept in the same draft as Terrain's edits until Save
  if (state.stage === o) variants.show(r);
  return true;
};

variants.add = async function (reverse) {
  const had = new Set(variants.list.map((v) => v.name));
  await variants.edit((vs) => vs.push(reverse ? { reverse: true, label: "" } : { reverse: false, label: "", ...variants.middle() }));
  const added = variants.list.find((v) => !had.has(v.name));
  if (added) variants.pick(added.name, true);
};
// the stage's line as drawn: the nearest point on it, and its km along the line
variants.onLine = function (lat, lon) {
  const { trace } = state.stage;
  const cum = cumulativeKm(trace);
  const cos = Math.cos((lat * Math.PI) / 180);
  let best = { d: Infinity };
  for (let i = 1; i < trace.length; i++) {
    const [ax, ay, bx, by] = [(trace[i - 1][0] - lon) * cos, trace[i - 1][1] - lat, (trace[i][0] - lon) * cos, trace[i][1] - lat];
    const [dx, dy] = [bx - ax, by - ay];
    const u = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
    const d = Math.hypot(ax + u * dx, ay + u * dy);
    if (d < best.d) best = { d, km: cum[i - 1] + u * (cum[i] - cum[i - 1]), lon: lon + (ax + u * dx) / cos, lat: lat + ay + u * dy };
  }
  return best;
};
// where a new shorter one starts: the middle half of the stage, to drag from there
variants.middle = function () {
  const { trace, marks } = state.stage;
  const cum = cumulativeKm(trace);
  const mark = (timing, none) => {
    const m = marks.find((x) => x.timing === timing);
    return m ? variants.onLine(m.lat, m.lon).km : none;
  };
  const a = mark("start", 0),
    b = mark("finish", cum[cum.length - 1]);
  const at = (k) => {
    const j = Math.max(1, cum.findIndex((c) => c >= k));
    const u = (k - cum[j - 1]) / (cum[j] - cum[j - 1] || 1);
    return { lon: trace[j - 1][0] + u * (trace[j][0] - trace[j - 1][0]), lat: trace[j - 1][1] + u * (trace[j][1] - trace[j - 1][1]) };
  };
  return { start: at(a + (b - a) / 4), finish: at(b - (b - a) / 4) };
};

variants.pick = function (name, on = variants.open !== name) {
  variants.open = on ? name : null;
  variants.rows();
  variants.draw();
};

variants.rows = function () {
  const box = $("variants");
  box.replaceChildren(
    ...variants.list.map((v, i) => {
      const open = v.name === variants.open;
      const li = el(
        "li",
        { className: open ? "on" : "" },
        el("span", { className: "km", textContent: (v.length_m / 1000).toFixed(2) }),
        el("button", { className: "variant-name", title: t("route.variants.pick"), textContent: `${v.reverse ? "⇄ " : ""}${v.title}`, onclick: () => variants.pick(v.name) }),
        el("button", {
          className: "variant-drop",
          title: t("route.variants.remove"),
          textContent: "×",
          onclick: () => variants.edit((vs) => vs.splice(i, 1)),
        })
      );
      if (v.error) li.append(el("div", { className: "error", textContent: v.error }));
      if (open) li.append(variants.form(v, i));
      return li;
    })
  );
  if (!variants.list.length) box.append(el("li", { className: "muted", textContent: t(variants.file ? "route.variants.none" : "route.variants.noFile") }));
  const full = !variants.file || variants.list.length >= variants.most;
  for (const id of ["variant-short", "variant-reverse"]) $(id).disabled = full;
  $("variants-most").textContent = variants.file && full ? t("route.variants.most", { most: variants.most }) : "";
};
variants.form = function (v, i) {
  const label = el("input", { value: v.label, placeholder: `${placeOf(state.stage) || shown(state.stage)} (${v.title})`, title: t("route.variants.label.title"), autocomplete: "off" });
  label.onchange = () => variants.edit((vs) => (vs[i].label = label.value.trim()));
  const back = el("input", { type: "checkbox", checked: v.reverse });
  // turned round where it is: its finish is the start
  back.onchange = () =>
    variants.edit((vs) => {
      const at = (n) => ({ lon: v.points[n][0], lat: v.points[n][1] });
      Object.assign(vs[i], { reverse: back.checked, start: at("finish"), finish: at("start"), splits: vs[i].splits.reverse(), stop: null });
    });
  return el(
    "div",
    { className: "variant-form" },
    el("label", { className: "row" }, el("span", { textContent: t("route.variants.label") }), label),
    el("label", { className: "row", title: t("route.variants.reversed.title") }, back, el("span", { textContent: t("route.variants.reversed") })),
    el("div", { className: "muted", textContent: t("route.variants.hint") })
  );
};

variants.draw = function () {
  layers.variant.clearLayers();
  const i = variants.list.findIndex((v) => v.name === variants.open);
  const v = variants.list[i];
  if (!v || !state.stage || state.stage !== variants.of) return;
  const line = v.line.map(ll);
  L.polyline(line, { color: "#fff", weight: 8, opacity: 0.9, interactive: false, pane: "lineEdit" }).addTo(layers.variant);
  L.polyline(line, { color: VARIANT_COLOR, weight: 5, interactive: false, pane: "lineEdit" }).addTo(layers.variant);
  for (const [n, [lon, lat]] of Object.entries(v.points)) {
    const split = n.startsWith("split") ? Number(n.slice(6)) : null;
    const timing = split ? "split" : n;
    const mk = mapBadge({ timing, lon, lat }, split, { draggable: true, title: `${v.title}: ${n}<br><span class="muted">${t("route.variants.drag")}</span>` });
    mk.setZIndexOffset(2000); // over the full stage's own badges
    mk.on("dragend", () => {
      const { lng, lat } = mk.getLatLng();
      const on = variants.onLine(lat, lng);
      const p = { lon: on.lon, lat: on.lat };
      variants.edit((vs) => (split ? (vs[i].splits[split - 1] = p) : (vs[i][n] = p)));
    });
    mk.addTo(layers.variant);
  }
};

$("variant-short").onclick = () => variants.add(false);
$("variant-reverse").onclick = () => variants.add(true);
onLanguage(() => {
  if (variants.of && variants.of === state.stage) variants.show(variants);
});
