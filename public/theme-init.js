// Pre-paint theme init: applies the stored mode before first render so
// there is no flash of the wrong theme. Keep the storage key and mode
// names in sync with src/lib/theme.ts.
(function () {
  var mode = "auto";
  try {
    var stored = window.localStorage.getItem("cover-disc-catalog-theme");
    if (stored === "light" || stored === "dark" || stored === "auto") {
      mode = stored;
    }
  } catch (error) {
    mode = "auto";
  }
  var prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  var resolved = mode === "auto" ? (prefersDark ? "dark" : "light") : mode;
  document.documentElement.dataset.theme = resolved;
  document.documentElement.dataset.themeMode = mode;
})();
