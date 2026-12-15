/* Shared header behaviour for every page (HaggleLab and the research page): the colour theme button cycles
   auto -> light -> dark and remembers the choice (localStorage key "theme", as on iteration 1's site). */
(function () {
  "use strict";
  var btn = document.getElementById("theme");
  if (!btn) return;
  var mode = "auto";
  try { mode = localStorage.getItem("theme") || "auto"; } catch (e) { /* ignore */ }
  var use = btn.querySelector("use"), label = { auto: "automatic", light: "light", dark: "dark" };
  function apply() {
    if (mode === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", mode);
    btn.setAttribute("aria-label", "Colour theme: " + label[mode] + " (click to change)");
    btn.title = "Theme: " + label[mode];
    if (use) use.setAttribute("href", use.getAttribute("href").replace(/#i-\w+$/, "#i-" + (mode === "auto" ? "auto" : mode === "light" ? "sun" : "moon")));
  }
  btn.addEventListener("click", function () {
    mode = mode === "auto" ? "light" : mode === "light" ? "dark" : "auto";
    try { localStorage.setItem("theme", mode); } catch (e) { /* ignore */ }
    apply();
  });
  apply();
})();
