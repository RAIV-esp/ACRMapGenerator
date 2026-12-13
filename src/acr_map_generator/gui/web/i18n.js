// The app's text in the user's language (#234): i18next (vendor/i18next), one file per language in locales/<lang>.json
// (i18next's JSON v4: flat keys, {{name}} for what is put in, _one / _few / _many / _other for plurals), English the
// reference and the fallback. The page marks its text: data-i18n (the text), data-i18n-html (text with <b> or <code>),
// data-i18n-title, data-i18n-placeholder; the English stays in the page too, so it reads before the language is in.
// Scripts use t("key", {count, ...}). Not translated: the co-driver's calls, the stage file's keys, the logs.

// the languages the app has, by code: each its own name (shown in Settings as it is written in that language)
const LANGUAGES = { en: "English", ko: "한국어" };

// the text of a key in the language chosen ({{name}} filled from opts); before i18next is ready, the key itself
function t(key, opts) {
  return window.i18next && i18next.isInitialized ? i18next.t(key, opts) : key;
}

// the page's marked text in the language chosen, under root (the whole page, or a part made later)
function translatePage(root = document) {
  for (const e of root.querySelectorAll("[data-i18n]")) e.textContent = t(e.dataset.i18n);
  for (const e of root.querySelectorAll("[data-i18n-html]")) e.innerHTML = t(e.dataset.i18nHtml);
  for (const e of root.querySelectorAll("[data-i18n-title]")) e.title = t(e.dataset.i18nTitle);
  for (const e of root.querySelectorAll("[data-i18n-placeholder]")) e.placeholder = t(e.dataset.i18nPlaceholder);
}

// i18next with the language chosen (Settings; English when it is not one the app has), then the page in it.
// Resolves when the text is in; a language file that fails to load leaves the page in English.
async function initI18n(lang) {
  const code = LANGUAGES[lang] ? lang : "en";
  const load = async (c) => (await fetch(`locales/${c}.json`)).json();
  const resources = { en: { translation: await load("en") } };
  if (code !== "en") {
    try {
      resources[code] = { translation: await load(code) };
    } catch {
      /* the English, then */
    }
  }
  await i18next.init({
    lng: code,
    fallbackLng: "en",
    keySeparator: false, // flat keys: "settings.workFolder" and "settings.workFolder.help" side by side
    nsSeparator: false, // a ":" in a key is not a namespace
    resources,
    interpolation: { escapeValue: false }, // put in with textContent, or html the app's own files hold
    returnEmptyString: false, // a key not translated yet ("") reads in English
  });
  document.documentElement.lang = code;
  translatePage();
}
