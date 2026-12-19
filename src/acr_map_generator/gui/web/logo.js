// The location's logo in the game's menu (logo_style.py): 6 · Menu picks the style of the generated rally plate, each
// style shown with the location's name as the builder draws it (logo_previews, PowerShell). An image of the user's
// own, kept as the project's logo.png (choose_own_logo), is used instead of any style: its tile ends the list and the
// preview shows it as the builder fits it (own_logo_preview).
"use strict";

const logo = {
  previews: null, // {name, previews: style -> data URL} for the name they were drawn with
  loading: false,
  error: "",
  own: null, // {stamp, preview} of the own logo the preview was drawn from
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
  const ownPic = info.own && logo.own && logo.own.stamp === info.own_stamp ? logo.own.preview : null;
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
  const showOwn = () => {
    const acts = [];
    if (info.own_where === "project") {
      const again = el("button", { type: "button", textContent: t("menu.logo.ownAgain") });
      again.onclick = () => logo.chooseOwn();
      const rm = el("button", { type: "button", textContent: t("menu.logo.ownRemove") });
      rm.onclick = () => logo.removeOwn();
      acts.push(el("div", { className: "acts" }, again, rm));
    }
    preview.classList.remove("dim");
    preview.replaceChildren(
      el("div", { className: "big" }, ownImg()),
      el("div", { className: "small-row" }, ownImg(), el("span", { textContent: t("menu.logo.menuSize") })),
      el("div", { className: "caption", textContent: `${t("menu.logo.ownName")} · ${t("menu.logo.picked")}` }),
      el("p", { className: "muted small", textContent: info.own }),
      ...acts
    );
  };
  const show = (key) => {
    preview.classList.toggle("dim", !!info.own); // a style is not used while there is an own logo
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
    : el("button", { type: "button", className: "logo-row own add", title: t("menu.logo.ownHint") }, el("span", { className: "logo-thumb", textContent: t("menu.logo.ownChoose") }));
  ownTile.onmouseenter = ownTile.onfocus = () => (info.own ? showOwn() : show(info.choice));
  ownTile.onclick = () => (info.own ? showOwn() : logo.chooseOwn());
  if (info.own) for (const r of rows) r.classList.add("dim");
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

logo.loadOwn = async function () {
  logo.ownLoading = true;
  logo.render();
  try {
    const r = await api("own_logo_preview");
    logo.own = r.preview ? { stamp: r.stamp, preview: r.preview } : null;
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
