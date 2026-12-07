(function () {
  function t(key, fallback) {
    var i18n = window.McSiteI18n;
    if (i18n && typeof i18n.t === "function") {
      return i18n.t(key, fallback);
    }
    return fallback || key;
  }

  function renderTree(node, prefix, isLast) {
    if (!node) return "";
    var branch = prefix + (isLast ? "└── " : "├── ");
    var line = branch + node.username;
    if (node.state && node.state !== "root") {
      line += " (" + node.state + ")";
    }
    line += "\n";
    var kids = node.children || [];
    var nextPrefix = prefix + (isLast ? "    " : "│   ");
    kids.forEach(function (child, i) {
      line += renderTree(child, nextPrefix, i === kids.length - 1);
    });
    return line;
  }

  var el = document.getElementById("networkTree");
  if (el) {
    var emptyKey = el.getAttribute("data-empty-key") || "seed_node.no_branches_yet";
    var errorKey = el.getAttribute("data-error-key") || "seed_node.tree_unavailable";
    try {
      var tree = JSON.parse(el.getAttribute("data-tree") || "{}");
      el.textContent =
        renderTree(tree, "", true).trim() ||
        t(emptyKey, "No branches yet — seed your first node.");
    } catch (e) {
      el.textContent = t(errorKey, "Tree unavailable.");
    }
  }

  var btn = document.getElementById("btnValidateNode");
  if (btn) {
    btn.addEventListener("click", function () {
      btn.disabled = true;
      fetch("/api/network/validate", { method: "POST", credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (data.state === "validated") {
            window.location.reload();
          } else if (data.state === "error") {
            window.alert(
              data.message ||
                t(
                  "seed_node.validation_error",
                  "Validation could not complete. Please refresh and try again."
                )
            );
          } else {
            window.alert(
              t(
                "seed_node.still_growing",
                "Still growing — complete all activation steps first."
              )
            );
          }
        })
        .catch(function () {
          window.alert(
            t("seed_node.could_not_check", "Could not check validation.")
          );
        })
        .finally(function () { btn.disabled = false; });
    });
  }
})();
