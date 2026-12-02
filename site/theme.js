// light / dark toggle: shows "Dark" while in light mode, "Bright" while in dark mode
(function () {
  const toggle = document.getElementById("theme-toggle");
  const html = document.documentElement;
  if (!toggle) return;

  function setLabel() {
    toggle.textContent = html.getAttribute("data-theme") === "dark" ? "Bright" : "Dark";
  }

  toggle.addEventListener("click", () => {
    const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
    html.setAttribute("data-theme", next);
    try { localStorage.setItem("theme", next); } catch (e) {}
    setLabel();
  });

  setLabel();
})();
