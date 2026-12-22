(function () {
  var key = "MGM_theme";

  function theme() {
    return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }

  function apply(next) {
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(key, next);
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.textContent = next === "dark" ? "فاتح" : "داكن";
      btn.setAttribute("aria-label", next === "dark" ? "الوضع الفاتح" : "الوضع الداكن");
    });
  }

  document.documentElement.lang = "ar";
  document.documentElement.dir = "rtl";
  var saved = localStorage.getItem(key);
  apply(saved === "dark" ? "dark" : "light");

  document.addEventListener("click", function (event) {
    var toggle = event.target.closest("[data-theme-toggle]");
    if (toggle) apply(theme() === "dark" ? "light" : "dark");

    var menu = event.target.closest("[data-menu]");
    if (menu) document.body.classList.toggle("menu-open");

    if (!event.target.closest(".side") && !event.target.closest("[data-menu]")) {
      document.body.classList.remove("menu-open");
    }
  });
})();
