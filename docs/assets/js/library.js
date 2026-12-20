// The articles page: switch between tiles, thumbnails, a list and a table,
// grouped or newest first, and remember the reader's choice.
(function () {
  var KEY = "lib-view";

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { return {}; }
  }

  function save(view) {
    try {
      localStorage.setItem(KEY, JSON.stringify({ view: view.dataset.view, order: view.dataset.order }));
    } catch (e) { /* private browsing: the choice lasts for this page only */ }
  }

  function mark(view) {
    view.querySelectorAll("[data-set-view]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.dataset.setView === view.dataset.view));
    });
    view.querySelectorAll("[data-set-order]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.dataset.setOrder === view.dataset.order));
    });
  }

  function sortTable(button) {
    var table = button.closest("table");
    var col = Number(button.dataset.sort);
    var up = button.getAttribute("aria-sort") !== "ascending";
    table.querySelectorAll("th button").forEach(function (b) { b.removeAttribute("aria-sort"); });
    button.setAttribute("aria-sort", up ? "ascending" : "descending");
    var body = table.tBodies[0];
    var rows = Array.prototype.slice.call(body.rows);
    rows.sort(function (a, b) {
      var x = a.cells[col].dataset.key, y = b.cells[col].dataset.key;
      var nx = Number(x), ny = Number(y);
      var c = (x !== "" && y !== "" && !isNaN(nx) && !isNaN(ny)) ? nx - ny : x.localeCompare(y, "fa");
      return up ? c : -c;
    });
    rows.forEach(function (r) { body.appendChild(r); });
  }

  function init() {
    document.querySelectorAll(".lib-view").forEach(function (view) {
      if (view.dataset.ready) return;
      view.dataset.ready = "1";
      var saved = load();
      if (saved.view && view.querySelector('[data-set-view="' + saved.view + '"]')) view.dataset.view = saved.view;
      if (saved.order && view.querySelector('[data-set-order="' + saved.order + '"]')) view.dataset.order = saved.order;
      mark(view);
      view.addEventListener("click", function (e) {
        var b = e.target.closest("button");
        if (!b || !view.contains(b)) return;
        if (b.dataset.setView) view.dataset.view = b.dataset.setView;
        else if (b.dataset.setOrder) view.dataset.order = b.dataset.setOrder;
        else if (b.dataset.sort !== undefined) { sortTable(b); return; }
        else return;
        mark(view);
        save(view);
      });
    });
  }

  // Material's instant navigation swaps pages without reloading: run on each one.
  if (window.document$ && window.document$.subscribe) window.document$.subscribe(init);
  else document.addEventListener("DOMContentLoaded", init);
})();
