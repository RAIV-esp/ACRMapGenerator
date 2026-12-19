// The location's logo in the game's menu (logo_style.py): 6 · Menu picks the style of the generated rally plate, each
// style shown with the location's name as the builder draws it (logo_previews, PowerShell). An image of the user's
// own, kept as the project's logo.png (choose_own_logo), is used instead: put in the plate of the style (with or without
// the ACRMG band) or fitted as it is (set_logo_frame). Its tile ends the list (a dashed plate to choose one) and the
// preview shows it as the builder draws it (own_logo_preview).
"use strict";

const logo = {
  previews: null, // {name, previews: style -> data URL} for the name they were drawn with
  loading: false,
  error: "",
  own: null, // {key, preview}: the own logo's preview and what it was drawn from (info.own_key)
  ownLoading: false,
};

function logoInfo() {
  return state.file && state.file.logo;
}

logo.render = function () {
  const box = $("menu-logo");
  const info = logoInfo();
  box.hidden = !info;
  if (!info) return;
  const name = state.file.location ? (state.file.location.name || "").split(",")[0].trim().toUpperCase() : "";
  const have = logo.previews && logo.previews.name === name ? logo.previews.previews : null;
  if (!have && !logo.loading && !logo.error && state.stepNo === STEP.menu) logo.load(); // PowerShell: only when shown
  const ownPic = info.own && logo.own && logo.own.key === info.own_key ? logo.own.preview : null;
  const framed = !!info.own && info.frame; // the styles pick the plate's frame; not used when it is fitted as it is
  if (info.own && !ownPic && !logo.ownLoading && !logo.error && state.stepNo === STEP.menu) logo.loadOwn();
  const label = (key) => t(`menu.logo.style.${key}`);
  const pic = (key, cls) =>
    have && have[key] ? el("img", { src: have[key], alt: label(key), className: cls || "" }) : el("span", { className: "muted small", textContent: logo.loading ? t("menu.logo.drawing") : "" });
  const notes = [];
  if (info.own && info.own_where === "local") notes.push(el("p", { className: "notice small", textContent: t("menu.logo.ownLocal", { file: info.own }) }));
  if (info.error) notes.push(el("p", { className: "error small", textContent: t("menu.logo.error", { error: info.error }) }));
  if (logo.error) notes.push(el("p", { className: "error small", textContent: t("menu.logo.previewError", { error: logo.error }) }));
  // the right side: the style pointed at in the list, else the one in use; large, and about the menu's size
  const preview = el("div", { className: "logo-preview" });
  const ownImg = () =>
    ownPic ? el("img", { src: ownPic, alt: t("menu.logo.ownName") }) : el("span", { className: "muted small", textContent: logo.ownLoading ? t("menu.logo.drawing") : "" });
  const check = (label, on, disabled, change) => {
    const box = el("input", { type: "checkbox", checked: on, disabled });
    box.onchange = () => change(box.checked);
    return el("label", { className: "check" + (disabled ? " muted" : "") }, box, el("span", { textContent: label }));
  };
  const showOwn = () => {
    const acts = [];
    if (info.own_where === "project") {
      const again = el("button", { type: "button", textContent: t("menu.logo.ownAgain") });
      again.onclick = () => logo.chooseOwn();
      const rm = el("button", { type: "button", textContent: t("menu.logo.ownRemove") });
      rm.onclick = () => logo.removeOwn();
      acts.push(el("div", { className: "acts" }, again, rm)); // over the large preview
    }
    const opts = el(
      "div",
      { className: "opts" },
      check(t("menu.logo.ownFrame"), info.frame, false, (on) => logo.setFrame(on, info.tag)),
      check(t("menu.logo.ownTag"), info.tag, !info.frame, (on) => logo.setFrame(info.frame, on))
    );
    preview.classList.remove("dim");
    preview.replaceChildren(
      el("div", { className: "big" }, ownImg(), ...acts),
      el("div", { className: "small-row" }, ownImg(), el("span", { textContent: t("menu.logo.menuSize") })),
      el("div", { className: "caption", textContent: `${t("menu.logo.ownName")} · ${t("menu.logo.picked")}` + (framed ? ` · ${label(info.choice)}` : "") }),
      opts,
      el("p", { className: "muted small", textContent: info.own })
    );
  };
  const show = (key) => {
    if (framed) return showOwn(); // the style is the plate's frame: the own logo shows it
    preview.classList.toggle("dim", !!info.own); // a style is not used while there is an own logo fitted as it is
    const tags = [key === info.choice ? t("menu.logo.picked") : "", key === info.default ? t("menu.logo.default") : ""].filter(Boolean);
    preview.replaceChildren(
      el("div", { className: "big" }, pic(key)),
      el("div", { className: "small-row" }, pic(key), el("span", { textContent: t("menu.logo.menuSize") })),
      el("div", { className: "caption", textContent: label(key) + (tags.length ? ` · ${tags.join(" · ")}` : "") })
    );
  };
  const rows = Object.keys(info.styles).map((key) => {
    // a thumbnail only; its name (and in use, default) on hover
    const tags = [key === info.choice ? t("menu.logo.picked") : "", key === info.default ? t("menu.logo.default") : ""].filter(Boolean);
    const b = el(
      "button",
      { type: "button", className: "logo-row" + (info.choice === key ? " on" : ""), title: label(key) + (tags.length ? ` · ${tags.join(" · ")}` : ""), "aria-label": label(key) },
      el("span", { className: "logo-thumb" }, pic(key))
    );
    b.onmouseenter = () => show(key);
    b.onfocus = () => show(key);
    b.onclick = () => logo.set(key);
    return b;
  });
  // the own image: its tile when there is one (in use), else a tile to choose one
  const ownTile = info.own
    ? el("button", { type: "button", className: "logo-row own on", title: `${t("menu.logo.ownName")} · ${t("menu.logo.picked")}` }, el("span", { className: "logo-thumb" }, ownImg()))
    : el("button", { type: "button", className: "logo-row own add", title: t("menu.logo.ownHint") }, el("span", { className: "logo-thumb" }, plateOutline(), el("span", { className: "add-label", textContent: t("menu.logo.ownChoose") })));
  ownTile.onmouseenter = ownTile.onfocus = () => (info.own ? showOwn() : show(info.choice));
  ownTile.onclick = () => (info.own ? showOwn() : logo.chooseOwn());
  if (info.own && !framed) for (const r of rows) r.classList.add("dim");
  const list = el("div", { className: "logo-list" }, ...rows, ownTile);
  const rest = () => (info.own ? showOwn() : show(info.choice));
  list.onmouseleave = rest;
  rest();
  box.replaceChildren(
    el("h3", { textContent: t("menu.logo.heading") }),
    el("p", { className: "muted small", textContent: t("menu.logo.intro") }),
    ...notes,
    el("div", { className: "logo-pick" }, list, preview)
  );
};

logo.load = async function () {
  logo.loading = true;
  logo.render();
  try {
    logo.previews = await api("logo_previews");
  } catch (e) {
    logo.error = e.message;
  }
  logo.loading = false;
  logo.render();
};

logo.set = async function (key) {
  if (logoInfo().choice === key) return;
  try {
    const r = await api("set_logo_style", key);
    state.file = r.file;
    logo.render();
    setStatus(t("menu.logo.set", { style: t(`menu.logo.style.${key}`), step: `${STEP.install} · ${t("steps.install")}` }));
  } catch (e) {
    reportError(e.message);
  }
};

// the plate's outline (the template's round banner, scaled into the 485x218 logo as the builder does), dashed
function plateOutline() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "40 377.5 800 359.6"); // 800x352 centred in the logo's 485:218
  svg.setAttribute("class", "plate-outline");
  const path = document.createElementNS(ns, "path");
  path.setAttribute(
    "d",
    "M53.196 497.174 C53.196 479.339 67.966 464.881 86.186 464.881 L201.649 464.881 C270.928 380.917 609.072 380.917 678.351 464.881 L793.814 464.881 C812.034 464.881 826.804 479.339 826.804 497.174 L826.804 674.789 C826.804 692.624 812.034 707.083 793.814 707.083 L86.186 707.083 C67.966 707.083 53.196 692.624 53.196 674.789 Z"
  );
  svg.append(path);
  return svg;
}

logo.setFrame = async function (frame, tag) {
  try {
    const r = await api("set_logo_frame", frame, tag);
    state.file = r.file;
    logo.render();
    setStatus(t("menu.logo.ownFrameSet", { step: `${STEP.install} · ${t("steps.install")}` }));
  } catch (e) {
    reportError(e.message);
  }
};

logo.loadOwn = async function () {
  logo.ownLoading = true;
  logo.render();
  try {
    const r = await api("own_logo_preview");
    logo.own = r.preview ? { key: r.key, preview: r.preview } : null;
  } catch (e) {
    logo.error = e.message;
  }
  logo.ownLoading = false;
  logo.render();
};

logo.chooseOwn = async function () {
  try {
    const r = await api("choose_own_logo");
    if (!r) return; // the dialog was closed
    state.file = r.file;
    logo.own = null;
    logo.render();
    setStatus(t("menu.logo.ownSet", { step: `${STEP.install} · ${t("steps.install")}` }));
  } catch (e) {
    reportError(e.message);
  }
};

logo.removeOwn = async function () {
  if (!confirm(t("menu.logo.ownRemoveConfirm"))) return;
  try {
    const r = await api("remove_own_logo");
    state.file = r.file;
    logo.own = null;
    logo.render();
    setStatus(t("menu.logo.ownRemoved", { step: `${STEP.install} · ${t("steps.install")}` }));
  } catch (e) {
    reportError(e.message);
  }
};

logo.enter = function () {
  logo.error = ""; // try again: PowerShell may have been installed since
  logo.render();
};
