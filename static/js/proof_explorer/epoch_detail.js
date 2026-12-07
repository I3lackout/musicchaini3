(function () {
  "use strict";

  var PE = window.PE;
  var root = document.getElementById("epoch-detail-root");
  if (!root) return;

  var epochId = parseInt(root.dataset.epochId, 10);
  var banner = document.getElementById("epoch-audit-banner");
  var sealFields = document.getElementById("seal-fields");
  var cfcmFields = document.getElementById("cfcm-fields");
  var proofsList = document.getElementById("proofs-list");
  var rangeCaption = document.getElementById("epoch-range-caption");
  var proofsCountPill = document.getElementById("epoch-proofs-count-pill");

  function dlRow(label, valueHtml) {
    return "<dt>" + PE.escapeHtml(label) + "</dt><dd>" + valueHtml + "</dd>";
  }

  function textVal(val) {
    if (val === null || val === undefined || val === "") return '<span class="pe-muted">—</span>';
    return '<span class="pe-mono">' + PE.escapeHtml(val) + "</span>";
  }

  async function load() {
    try {
      var res = await PE.fetchJson("/api/v1/epochs/" + encodeURIComponent(epochId));
      var data = res.data || {};
      if (!res.ok || !data.success) {
        PE.setBanner(banner, "error", PE.escapeHtml(data.error || "Epoch #" + epochId + " not found."));
        sealFields.innerHTML = dlRow("Status", '<span class="pe-muted">Unavailable</span>');
        cfcmFields.innerHTML = dlRow("Status", '<span class="pe-muted">Unavailable</span>');
        proofsList.innerHTML = '<div class="pe-empty-box"><strong>No epoch data</strong></div>';
        return;
      }

      var seal = data.seal || {};
      var audit = data.audit || {};
      var cfcm = data.cfcm_classification || {};
      var ok = Boolean(audit.success);

      PE.setBanner(
        banner,
        ok ? "ok" : "error",
        ok
          ? "<strong>Epoch #" + PE.escapeHtml(epochId) + " audit passed</strong> — system root, signatures, and quorum verified."
          : "<strong>Audit failed:</strong> " +
            PE.escapeHtml(cfcm.failure_kind || "unknown") +
            (cfcm.byzantine_mode ? " (<code>" + PE.escapeHtml(cfcm.byzantine_mode) + "</code>)" : "")
      );

      sealFields.innerHTML =
        dlRow("System Root", PE.renderCopyableHash(seal.system_root, 14, 12)) +
        dlRow("Snapshot Root", PE.renderCopyableHash(seal.snapshot_root, 14, 12)) +
        dlRow("Snapshot Hash", PE.renderCopyableHash(seal.snapshot_hash, 14, 12)) +
        dlRow("Edge Sequence", textVal(seal.edge_sequence != null ? "#" + seal.edge_sequence : null)) +
        dlRow(
          "Finalized",
          seal.finalized
            ? '<span class="pe-verify-chip is-ok">Finalized ✓</span>'
            : '<span class="pe-verify-chip is-bad">Unfinalized</span>'
        );

      var invariants = (cfcm.invariants_violated || []).length
        ? '<div class="pe-tags">' +
          cfcm.invariants_violated
            .map(function (inv) {
              return '<span class="pe-tag">' + PE.escapeHtml(inv) + "</span>";
            })
            .join("") +
          "</div>"
        : '<span class="pe-muted">None violated</span>';

      cfcmFields.innerHTML =
        dlRow("Byzantine Mode", textVal(cfcm.byzantine_mode || "none")) +
        dlRow("Detection Layer", textVal(cfcm.detection_layer)) +
        dlRow("Mechanism", textVal(cfcm.detection_mechanism)) +
        dlRow("Expected Outcome", textVal(cfcm.expected_outcome)) +
        dlRow("Severity", textVal(cfcm.severity != null ? cfcm.severity + " / 10" : null)) +
        dlRow("Invariants", invariants);

      var range = data.chain_range || {};
      if (rangeCaption && range.start != null && range.end != null) {
        rangeCaption.textContent =
          "Deterministic transitions in range #" + range.start + " – #" + range.end + ".";
      }

      var proofsRes = await PE.fetchJson(
        "/api/v1/epochs/" +
          encodeURIComponent(epochId) +
          "/proofs?start=" +
          encodeURIComponent(range.start || 1) +
          "&end=" +
          encodeURIComponent(range.end || 0)
      );
      var proofs = (proofsRes.data && proofsRes.data.proofs) || [];
      if (proofsCountPill) {
        proofsCountPill.textContent = proofs.length + (proofs.length === 1 ? " proof" : " proofs");
      }

      if (!proofs.length) {
        proofsList.innerHTML =
          '<div class="pe-empty-box"><strong>No transition proofs in range</strong></div>';
        return;
      }

      proofsList.innerHTML = proofs
        .map(function (p) {
          return (
            '<div class="pe-proof-item">' +
            '<div><strong class="pe-mono">Edge #' +
            PE.escapeHtml(p.edge_sequence) +
            "</strong> · " +
            PE.renderCopyableHash(p.transition_hash, 12, 10) +
            "</div>" +
            '<a class="pe-btn pe-btn-cyan pe-btn-sm" href="/proof-explorer/transition/' +
            encodeURIComponent(p.edge_sequence) +
            '">View Proof →</a>' +
            "</div>"
          );
        })
        .join("");
    } catch (e) {
      PE.setBanner(banner, "warn", "Failed to load epoch detail.");
    }
  }

  load();
})();
