import {changes, lang, setLang, tables} from "/static/locale.js";

export function t(key, values = {}) {
  return (tables[lang][key] ?? tables.en[key] ?? key).replace(/\{(\w+)\}/g, (_, name) => values[name]);
}

function translatePage() {
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  for (const node of document.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for (const node of document.querySelectorAll("[data-i18n-title]")) node.title = t(node.dataset.i18nTitle);
  for (const node of document.querySelectorAll("[data-i18n-alt]")) node.alt = t(node.dataset.i18nAlt);
  for (const node of document.querySelectorAll("[data-i18n-aria]")) node.setAttribute("aria-label", t(node.dataset.i18nAria));
  for (const node of document.querySelectorAll("[data-i18n-default]")) {
    const untouched = node.value === node.defaultValue;
    node.defaultValue = t(node.dataset.i18nDefault);
    if (untouched) node.value = node.defaultValue;
  }
  for (const node of document.querySelectorAll("[data-lang]")) node.classList.toggle("on", node.dataset.lang === lang);
}

document.getElementById("lang").addEventListener("click", () => setLang(lang === "en" ? "zh" : "en"));
changes.addEventListener("change", translatePage);
translatePage();
