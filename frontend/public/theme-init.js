/* Runs before first paint so a dark-theme user never sees a white flash.
 * Same key and rules as src/lib/theme.ts; light is the default. */
(function () {
  var theme = null;
  try {
    theme = localStorage.getItem('ai-smart-bus.ui.theme');
  } catch (e) {
    /* storage unavailable: keep the default */
  }
  var dark =
    theme === 'dark' ||
    (theme === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.classList.toggle('dark', !!dark);
})();
