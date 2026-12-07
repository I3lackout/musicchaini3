(function () {
  "use strict";
  document.addEventListener("DOMContentLoaded", function () {
    var links = document.querySelectorAll(".guide-nav-link");
    if (!links.length) return;
    function setActive(id) {
      links.forEach(function (a) {
        a.classList.toggle("is-active", a.getAttribute("data-layer") === id);
      });
    }
    links.forEach(function (a) {
      a.addEventListener("click", function () {
        setActive(a.getAttribute("data-layer"));
      });
    });
    if (location.hash) {
      var m = location.hash.match(/^#layer-(.+)$/);
      if (m) setActive(m[1]);
    }
  });
})();
