// Apply the saved theme before CSS paints. Until there is a choice, follow the system.
(() => {
  const key = "ail-color-theme";
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  function savedTheme() {
    try {
      const value = localStorage.getItem(key);
      return value === "dark" || value === "light" ? value : null;
    } catch {
      return null;
    }
  }

  let preference = savedTheme();
  let toggle;
  function apply() {
    const dark = preference ? preference === "dark" : system.matches;
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    toggle?.setAttribute("aria-pressed", String(dark));
  }
  apply();

  document.addEventListener("DOMContentLoaded", () => {
    toggle = document.getElementById("theme-toggle");
    toggle?.addEventListener("click", () => {
      preference = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem(key, preference); } catch { /* Keep the choice on this page. */ }
      apply();
    });
    apply();
  });
  system.addEventListener("change", apply);
  window.addEventListener("storage", event => {
    if (event.key !== key && event.key !== null) return;
    preference = savedTheme();
    apply();
  });
})();
