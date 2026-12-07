(function () {
  "use strict";

  var PE = window.PE;
  var tbody = document.getElementById("cfcm-body");
  var filterGroup = document.getElementById("cfcm-outcome-filters");
  var searchInput = document.getElementById("cfcm-search-input");

  var allRows = [];
  var activeOutcome = "ALL";
  var searchTerm = "";

  function outcomeBadge(outcome) {
    var val = String(outcome || "UNKNOWN");
    var cls = "pe-outcome-" + val.toLowerCase().replace(/[^a-z0-9_]/g, "_");
    return '<span class="pe-outcome-pill ' + cls + '">' + PE.escapeHtml(val) + "</span>";
  }

  function severityMeter(severity) {
    var num = Math.max(0, Math.min(10, Number(severity) || 0));
    var pct = num * 10;
    return (
      '<div class="pe-severity-wrap">' +
      '<div class="pe-severity-bar"><div class="pe-severity-fill" style="width:' +
      pct +
      '%"></div></div>' +
      '<span class="pe-mono">' +
      PE.escapeHtml(num) +
      "/10</span>" +
      "</div>"
    );
  }

  function renderTable() {
    if (!tbody) return;
    var filtered = allRows.filter(function (item) {
      if (activeOutcome !== "ALL" && item.expected_outcome !== activeOutcome) {
        return false;
      }
      if (searchTerm) {
        var hay = (
          item.mode +
          " " +
          item.detection_layer +
          " " +
          item.detection_mechanism +
          " " +
          item.expected_outcome +
          " " +
          (item.invariants_violated || []).join(" ")
        ).toLowerCase();
        return hay.indexOf(searchTerm) !== -1;
      }
      return true;
    });

    if (!filtered.length) {
      tbody.innerHTML =
        '<tr><td colspan="6" class="pe-muted">No matching CFCM failure classes.</td></tr>';
      return;
    }

    tbody.innerHTML = filtered
      .map(function (row) {
        var invTags = (row.invariants_violated || [])
          .map(function (inv) {
            return '<span class="pe-tag">' + PE.escapeHtml(inv) + "</span>";
          })
          .join("");

        return (
          "<tr>" +
          '<td><strong class="pe-mono">' +
          PE.escapeHtml(row.mode) +
          "</strong></td>" +
          '<td><span class="pe-tag">' +
          PE.escapeHtml(row.detection_layer) +
          "</span></td>" +
          '<td class="pe-mono">' +
          PE.escapeHtml(row.detection_mechanism) +
          "</td>" +
          "<td>" +
          outcomeBadge(row.expected_outcome) +
          "</td>" +
          "<td>" +
          severityMeter(row.severity) +
          "</td>" +
          '<td><div class="pe-tags">' +
          (invTags || '<span class="pe-muted">—</span>') +
          "</div></td>" +
          "</tr>"
        );
      })
      .join("");
  }

  async function load() {
    try {
      var res = await PE.fetchJson("/api/v1/cfcm/matrix");
      if (!res.ok) {
        tbody.innerHTML =
          '<tr><td colspan="6" class="pe-muted">Failed to load CFCM matrix (HTTP ' +
          PE.escapeHtml(res.status) +
          ").</td></tr>";
        return;
      }
      var matrix = res.data || {};
      var modes = Object.keys(matrix).sort();
      allRows = modes.map(function (mode) {
        var row = matrix[mode] || {};
        return Object.assign({ mode: mode }, row);
      });
      renderTable();
    } catch (e) {
      tbody.innerHTML = '<tr><td colspan="6" class="pe-muted">Failed to load CFCM matrix.</td></tr>';
    }
  }

  if (filterGroup) {
    filterGroup.addEventListener("click", function (ev) {
      var btn = ev.target.closest("[data-outcome]");
      if (!btn) return;
      activeOutcome = btn.getAttribute("data-outcome") || "ALL";
      var buttons = filterGroup.querySelectorAll("[data-outcome]");
      buttons.forEach(function (b) {
        b.classList.toggle("is-active", b === btn);
      });
      renderTable();
    });
  }

  if (searchInput) {
    searchInput.addEventListener("input", function () {
      searchTerm = (searchInput.value || "").trim().toLowerCase();
      renderTable();
    });
  }

  load();
})();
