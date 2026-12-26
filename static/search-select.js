(function () {
  function normalize(value) {
    return (value || "").toString().trim().toLowerCase();
  }

  function compact(value) {
    return normalize(value).replace(/[\s\-_]/g, "");
  }

  function poleMatches(item, fdt, fat) {
    var text = compact(item.textContent);
    if (fat && text.indexOf(compact(fat)) === -1) return false;
    if (fdt && text.indexOf(compact(fdt)) === -1) return false;
    return Boolean(fat || fdt);
  }

  function fillTicketFields(select) {
    var option = select.options[select.selectedIndex];
    var form = select.form;
    if (!option || !option.value || !form) return;
    [
      ["customer", "data-name"],
      ["phone", "data-phone"],
      ["area", "data-area"],
      ["address", "data-address"],
    ].forEach(function (pair) {
      var field = form.querySelector('[name="' + pair[0] + '"]');
      var value = option.getAttribute(pair[1]) || "";
      if (field && value) field.value = value;
    });
    var fat = option.getAttribute("data-fat") || "";
    var fdt = option.getAttribute("data-fdt") || "";
    var fatSelect = form.querySelector('[name="fat_id"]');
    if ((!fat && !fdt) || !fatSelect) return;
    var match = Array.prototype.find.call(fatSelect.options, function (item) {
      return item.value && poleMatches(item, fdt, fat);
    });
    if (match) fatSelect.value = match.value;
  }

  document.querySelectorAll("[data-search-select]").forEach(function (wrap) {
    var input = wrap.querySelector("[data-search-select-input]");
    var select = wrap.querySelector("select");
    if (!input || !select) return;
    var options = Array.prototype.slice.call(select.options);

    function filter() {
      var query = normalize(input.value);
      var selected = select.value;
      select.innerHTML = "";
      options.forEach(function (option) {
        var haystack = normalize(option.getAttribute("data-search") || option.textContent);
        if (!option.value || !query || haystack.indexOf(query) !== -1) {
          select.appendChild(option);
        }
      });
      if (Array.prototype.some.call(select.options, function (option) { return option.value === selected; })) {
        select.value = selected;
      }
    }

    input.addEventListener("input", filter);
    input.addEventListener("keydown", function (event) {
      if (event.key !== "Enter") return;
      event.preventDefault();
      var match = Array.prototype.find.call(select.options, function (option) { return option.value; });
      if (!match) return;
      select.value = match.value;
      fillTicketFields(select);
    });
    select.addEventListener("change", function () {
      fillTicketFields(select);
    });
    if (select.value) fillTicketFields(select);
  });
})();
