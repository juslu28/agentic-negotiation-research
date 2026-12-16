/* Applies the saved colour theme before the first paint (loaded synchronously in <head>; CSP forbids inline scripts). */
(function () {
  try { var m = localStorage.getItem("theme"); if (m === "light" || m === "dark") document.documentElement.setAttribute("data-theme", m); }
  catch (e) { /* storage may be unavailable */ }
})();
