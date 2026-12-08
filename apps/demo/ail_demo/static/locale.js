// All three demo pages share this preference, including pages restored by the back button.
const preference = "ail-lang";
function savedLanguage() {
  try { return localStorage.getItem(preference) === "zh" ? "zh" : "en"; }
  catch { return "en"; }
}
export let lang = savedLanguage();
export const tables = Object.fromEntries(await Promise.all(["en", "zh"].map(async code => {
  const response = await fetch(`/static/strings.${code}.json`);
  if (!response.ok) throw new Error(`Language table unavailable: ${code}`);
  return [code, await response.json()];
})));
export const changes = new EventTarget();
function useLanguage(next) {
  if (lang === next) return;
  lang = next;
  changes.dispatchEvent(new Event("change"));
}
export function setLang(next) {
  try { localStorage.setItem(preference, next); } catch { /* Keep the choice for this page. */ }
  useLanguage(next);
}
window.addEventListener("storage", event => {
  if (event.key === preference || event.key === null) useLanguage(savedLanguage());
});
window.addEventListener("pageshow", event => {
  if (event.persisted) useLanguage(savedLanguage());
});
