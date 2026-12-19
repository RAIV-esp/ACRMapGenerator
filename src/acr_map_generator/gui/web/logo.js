// The location's logo in the game's menu (logo_style.py): 6 · Menu picks the style of the generated rally plate, each
// style shown with the location's name as the builder draws it (logo_previews, PowerShell). A logo.png of the
// project's own is used instead of any style; the panel says so.
"use strict";

const logo = {
  previews: null, // {name, previews: style -> data URL} for the name they were drawn with
  loading: false,
  error: "",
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
  const label = (key) => t(`menu.logo.style.${key}`);
  const pic = (key, cls) =>
    have && have[key] ? el("img", { src: have[key], alt: label(key), className: cls || "" }) : el("span", { className: "muted small", textContent: logo.loading ? t("menu.logo.drawing") : "" });
  const notes = [];
  if (info.own) notes.push(el("p", { className: "notice small", textContent: t("menu.logo.own", { file: info.own }) }));
  if (info.error) notes.push(el("p", { className: "error small", textContent: t("menu.logo.error", { error: info.error }) }));
  if (logo.error) notes.push(el("p", { className: "error small", textContent: t("menu.logo.previewError", { error: logo.error }) }));
  // the right side: the style pointed at in the list, else the one in use; large, and about the menu's size
  const preview = el("div", { className: "logo-preview" + (info.own ? " dim" : "") });
  const show = (key) => {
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
  const list = el("div", { className: "logo-list" + (info.own ? " dim" : "") }, ...rows);
  list.onmouseleave = () => show(info.choice);
  show(info.choice);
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

logo.enter = function () {
  logo.error = ""; // try again: PowerShell may have been installed since
  logo.render();
};
