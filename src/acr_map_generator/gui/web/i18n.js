// The app's text in the user's language (#234): i18next (vendor/i18next), one file per language in locales/<lang>.json
// (i18next's JSON v4: flat keys, {{name}} for what is put in, _one / _few / _many / _other for plurals), English the
// reference and the fallback. The page marks its text: data-i18n (the text), data-i18n-html (text with <b> or <code>),
// data-i18n-title, data-i18n-placeholder; the English stays in the page too, so it reads before the language is in.
// Scripts use t("key", {count, ...}), and what they made redraw with onLanguage(fn) when the language changes (Settings:
// at once). Not translated: the co-driver's calls, the stage file's keys, the logs.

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

// what the scripts made with t(), drawn again when the language changes: fn() each, after the page's marked text
const languageHooks = [];
function onLanguage(fn) {
  languageHooks.push(fn);
}

const loadLanguage = async (code) => (await fetch(`locales/${code}.json`)).json();

// a language's strings into i18next, once; false when its file fails to load (it then reads in English)
async function haveLanguage(code) {
  if (i18next.hasResourceBundle(code, "translation")) return true;
  try {
    i18next.addResourceBundle(code, "translation", await loadLanguage(code));
    return true;
  } catch {
    return false;
  }
}

// i18next with the language chosen (Settings; English when it is not one the app has), then the page in it.
// Resolves when the text is in; a language file that fails to load leaves the page in English.
async function initI18n(lang) {
  await i18next.init({
    lng: "en",
    fallbackLng: "en",
    keySeparator: false, // flat keys: "settings.workFolder" and "settings.workFolder.help" side by side
    nsSeparator: false, // a ":" in a key is not a namespace
    resources: { en: { translation: await loadLanguage("en") } },
    interpolation: { escapeValue: false }, // put in with textContent, or html the app's own files hold
    returnEmptyString: false, // a key not translated yet ("") reads in English
  });
  await setLanguage(lang);
}

// the page in another language, at once: its marked text, then what the scripts made (onLanguage); the code used
async function setLanguage(lang) {
  const code = LANGUAGES[lang] && (await haveLanguage(lang)) ? lang : "en";
  await i18next.changeLanguage(code);
  document.documentElement.lang = code;
  translatePage();
  for (const fn of languageHooks) {
    try {
      fn(code);
    } catch (e) {
      reportError(`redrawing in ${code}: ${e.message}`);
    }
  }
  return code;
}
