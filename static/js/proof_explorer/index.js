(function () {
  "use strict";

  var PE = window.PE;
  var banner = document.getElementById("audit-banner");
  var tbody = document.getElementById("epochs-body");
  var recentBody = document.getElementById("recent-proofs-body");
  var btnReplay = document.getElementById("btn-replay-audit");

  var kpiEpochs = document.getElementById("pe-kpi-epochs");
  var kpiProofs = document.getElementById("pe-kpi-proofs");
  var kpiLatestEdge = document.getElementById("pe-kpi-latest-edge");
  var kpiValidators = document.getElementById("pe-kpi-validators");
  var kpiQcs = document.getElementById("pe-kpi-qcs");
  var kpiChainRoot = document.getElementById("pe-kpi-chain-root");
  var kpiCheckpoints = document.getElementById("pe-kpi-checkpoints");
  var epochsCountPill = document.getElementById("epochs-count-pill");
  var recentProofsPill = document.getElementById("recent-proofs-count-pill");

  var transitionForm = document.getElementById("pe-transition-form");
  var transitionInput = document.getElementById("pe-transition-input");
  var inclusionForm = document.getElementById("pe-inclusion-form");
  var inclusionInput = document.getElementById("pe-inclusion-input");
  var accountForm = document.getElementById("pe-account-form");
  var accountInput = document.getElementById("pe-account-input");
  var accountResultEl = document.getElementById("pe-account-result");

  var lastAccountProofPayload = null;

  function renderTelemetry(telemetry) {
    if (!telemetry) return;
    if (kpiEpochs) kpiEpochs.textContent = telemetry.epochs_finalized ?? 0;
    if (kpiProofs) kpiProofs.textContent = telemetry.transition_proofs ?? 0;
    if (kpiLatestEdge) {
      kpiLatestEdge.textContent = telemetry.latest_edge_sequence
        ? "Latest edge: #" + telemetry.latest_edge_sequence
        : "Latest edge: none yet";
    }
    if (kpiValidators) kpiValidators.textContent = telemetry.active_validators ?? 0;
    if (kpiQcs) {
      var qcText = "Quorum certs: " + (telemetry.quorum_certificates ?? 0);
      var ledger = telemetry.protocol_ledger || {};
      if (ledger.i3_main_blocks != null) {
        qcText += " · I³ Main Blocks: " + ledger.i3_main_blocks;
      }
      kpiQcs.textContent = qcText;
    }
    if (kpiChainRoot) {
      kpiChainRoot.innerHTML = telemetry.latest_chain_root
        ? PE.renderCopyableHash(telemetry.latest_chain_root, 8, 6)
        : "—";
    }
    if (kpiCheckpoints) {
      kpiCheckpoints.textContent = "Checkpoints: " + (telemetry.checkpoints ?? 0);
    }
  }

  async function loadAuditStatus() {
    try {
      var res = await PE.fetchJson("/api/v1/audit/status");
      if (!res.ok) {
        PE.setBanner(banner, "warn", "Audit status endpoint returned HTTP " + PE.escapeHtml(res.status) + ".");
        return;
      }
      var data = res.data || {};
      var safe = Boolean(data.safe_mode);
      var startup = data.startup_audit;
      var cfcm = data.cfcm_report;

      var html = safe
        ? "<strong>SAFE_MODE active</strong> — economic state mutations are halted pending audit resolution."
        : "<strong>Operational</strong> — Economic VM consensus verification active.";

      if (startup && startup.epochs_audited != null) {
        html += " Epochs audited: <strong>" + PE.escapeHtml(startup.epochs_audited) + "</strong>.";
      }
      if (startup && startup.message) {
        html += " <span class=\"pe-muted\">(" + PE.escapeHtml(startup.message) + ")</span>";
      }
      if (cfcm && cfcm.primary_mode) {
        html +=
          " CFCM: <code>" +
          PE.escapeHtml(cfcm.primary_mode) +
          "</code> @ <code>" +
          PE.escapeHtml(cfcm.primary_layer) +
          "</code>.";
      }

      PE.setBanner(banner, safe ? "error" : "ok", html);
      renderTelemetry(data.telemetry);
    } catch (e) {
      PE.setBanner(banner, "warn", "Could not load consensus audit status.");
    }
  }

  async function loadEpochs() {
    try {
      var res = await PE.fetchJson("/api/v1/epochs");
      if (!res.ok) {
        tbody.innerHTML =
          '<tr><td colspan="6" class="pe-muted">Failed to load epochs (HTTP ' +
          PE.escapeHtml(res.status) +
          ").</td></tr>";
        return;
      }
      var epochs = (res.data && res.data.epochs) || [];
      if (epochsCountPill) {
        epochsCountPill.textContent = epochs.length + (epochs.length === 1 ? " epoch" : " epochs");
      }
      if (!epochs.length) {
        tbody.innerHTML =
          '<tr><td colspan="6">' +
          '<div class="pe-empty-box">' +
          "<strong>No finalized Economic VM epochs sealed yet</strong>" +
          "Epochs appear here once sealed by validator quorum. You can still inspect the CFCM matrix, verify account Merkle proofs, or check Inclusion Proofs above." +
          "</div>" +
          "</td></tr>";
        return;
      }
      tbody.innerHTML = epochs
        .map(function (ep) {
          var badge = ep.finalized
            ? '<span class="pe-verify-chip is-ok">Finalized</span>'
            : '<span class="pe-verify-chip is-bad">Pending</span>';
          return (
            "<tr>" +
            '<td class="pe-mono"><strong>#' +
            PE.escapeHtml(ep.epoch_id) +
            "</strong></td>" +
            "<td>" +
            PE.renderCopyableHash(ep.system_root, 10, 8) +
            "</td>" +
            "<td>" +
            PE.renderCopyableHash(ep.snapshot_root, 10, 8) +
            "</td>" +
            '<td class="pe-mono">' +
            (ep.edge_sequence != null ? "#" + PE.escapeHtml(ep.edge_sequence) : "—") +
            "</td>" +
            "<td>" +
            badge +
            "</td>" +
            '<td><a class="pe-btn pe-btn-ghost pe-btn-sm" href="/proof-explorer/epoch/' +
            encodeURIComponent(ep.epoch_id) +
            '">Inspect Epoch →</a></td>' +
            "</tr>"
          );
        })
        .join("");
    } catch (e) {
      tbody.innerHTML =
        '<tr><td colspan="6" class="pe-muted">Failed to load finalized epochs.</td></tr>';
    }
  }

  async function loadRecentProofs() {
    if (!recentBody) return;
    try {
      var res = await PE.fetchJson("/api/v1/proofs/recent?limit=15");
      if (!res.ok) {
        recentBody.innerHTML =
          '<tr><td colspan="5" class="pe-muted">Failed to load recent transition proofs.</td></tr>';
        return;
      }
      var proofs = (res.data && res.data.proofs) || [];
      if (recentProofsPill) {
        recentProofsPill.textContent = proofs.length + (proofs.length === 1 ? " proof" : " proofs");
      }
      if (!proofs.length) {
        recentBody.innerHTML =
          '<tr><td colspan="5">' +
          '<div class="pe-empty-box">' +
          "<strong>No persisted state transition proofs yet</strong>" +
          "Deterministic transition proofs are recorded as Economic VM edges execute." +
          "</div>" +
          "</td></tr>";
        return;
      }
      recentBody.innerHTML = proofs
        .map(function (p) {
          return (
            "<tr>" +
            '<td class="pe-mono"><strong>#' +
            PE.escapeHtml(p.edge_sequence) +
            "</strong></td>" +
            "<td>" +
            PE.renderCopyableHash(p.transition_hash, 10, 8) +
            "</td>" +
            "<td>" +
            PE.renderCopyableHash(p.pre_state_hash, 8, 6) +
            "</td>" +
            "<td>" +
            PE.renderCopyableHash(p.post_state_hash, 8, 6) +
            "</td>" +
            '<td><a class="pe-btn pe-btn-cyan pe-btn-sm" href="/proof-explorer/transition/' +
            encodeURIComponent(p.edge_sequence) +
            '">Verify Proof →</a></td>' +
            "</tr>"
          );
        })
        .join("");
    } catch (e) {
      recentBody.innerHTML =
        '<tr><td colspan="5" class="pe-muted">Failed to load transition proofs.</td></tr>';
    }
  }

  function renderAccountProofResult(data) {
    if (!accountResultEl) return;
    accountResultEl.hidden = false;

    if (!data || !data.success) {
      lastAccountProofPayload = null;
      accountResultEl.innerHTML =
        '<div class="pe-account-result-head">' +
        '<span class="pe-verify-chip is-bad">Not Found</span>' +
        '<span class="pe-muted pe-mono">' +
        PE.escapeHtml((data && data.error) || "Account not present in current Merkle state") +
        "</span>" +
        "</div>";
      return;
    }

    lastAccountProofPayload = data;
    var balances = data.balances || {};
    var balanceKeys = Object.keys(balances);
    var balanceHtml = balanceKeys.length
      ? balanceKeys
          .map(function (k) {
            return (
              '<span class="pe-balance-chip pe-mono">' +
              PE.escapeHtml(k) +
              ": " +
              PE.escapeHtml(balances[k]) +
              "</span>"
            );
          })
          .join("")
      : '<span class="pe-muted">No token balances recorded</span>';

    var verifiedChip = data.verified
      ? '<span class="pe-verify-chip is-ok">Included ✓</span>'
      : '<span class="pe-verify-chip is-bad">Unverified ✕</span>';

    accountResultEl.innerHTML =
      '<div class="pe-account-result-head">' +
      '<strong class="pe-mono">' +
      PE.escapeHtml(data.leaf_key || data.account) +
      "</strong>" +
      verifiedChip +
      "</div>" +
      '<div class="pe-balance-chips">' +
      balanceHtml +
      "</div>" +
      '<dl class="pe-dl">' +
      "<dt>Merkle Root</dt><dd>" +
      PE.renderCopyableHash(data.root, 12, 10) +
      "</dd>" +
      "<dt>Leaf Hash</dt><dd>" +
      PE.renderCopyableHash(data.leaf_hash, 12, 10) +
      "</dd>" +
      "<dt>Leaf Index / Path</dt><dd class=\"pe-mono\">#" +
      PE.escapeHtml(data.leaf_index) +
      " (" +
      PE.escapeHtml((data.proof || []).length) +
      " sibling hashes)</dd>" +
      "</dl>" +
      '<div class="pe-hero-actions">' +
      '<button type="button" class="pe-btn pe-btn-gold pe-btn-sm" id="pe-btn-verify-merkle">Verify Proof Cryptographically</button>' +
      '<span id="pe-verify-merkle-status" class="pe-muted pe-mono"></span>' +
      "</div>";

    var verifyBtn = document.getElementById("pe-btn-verify-merkle");
    var verifyStatus = document.getElementById("pe-verify-merkle-status");
    if (verifyBtn) {
      verifyBtn.addEventListener("click", async function () {
        if (!lastAccountProofPayload) return;
        verifyBtn.disabled = true;
        verifyStatus.textContent = "Verifying…";
        try {
          var vRes = await PE.fetchJson("/api/v1/proof/account/verify", {
            method: "POST",
            body: JSON.stringify(lastAccountProofPayload),
          });
          var vData = vRes.data || {};
          if (vRes.ok && vData.verified) {
            verifyStatus.innerHTML =
              '<span class="pe-verify-chip is-ok">CRYPTOGRAPHICALLY VERIFIED ✓</span>';
          } else {
            verifyStatus.innerHTML =
              '<span class="pe-verify-chip is-bad">VERIFICATION FAILED ✕</span>';
          }
        } catch (err) {
          verifyStatus.textContent = "Verification request failed.";
        } finally {
          verifyBtn.disabled = false;
        }
      });
    }
  }

  if (btnReplay) {
    btnReplay.addEventListener("click", async function () {
      btnReplay.disabled = true;
      btnReplay.textContent = "Replaying audit…";
      try {
        var res = await PE.fetchJson("/api/v1/audit/replay", { method: "POST" });
        var data = res.data || {};
        if (!res.ok) {
          PE.setBanner(
            banner,
            "warn",
            "Audit replay returned HTTP " + PE.escapeHtml(res.status) + ": " + PE.escapeHtml(data.error || "error")
          );
          return;
        }
        var ok = Boolean(data.success);
        var cfcmReport = data.cfcm_report || {};
        PE.setBanner(
          banner,
          ok ? "ok" : "error",
          ok
            ? "<strong>Full replay audit passed</strong> (" +
              PE.escapeHtml(data.epochs_audited || 0) +
              " finalized epochs verified)."
            : "<strong>Audit replay failed</strong> — CFCM mode: <code>" +
              PE.escapeHtml(cfcmReport.primary_mode || data.cfcm_primary_mode || "unknown") +
              "</code>."
        );
        loadEpochs();
        loadRecentProofs();
      } catch (e) {
        PE.setBanner(banner, "warn", "Audit replay request failed.");
      } finally {
        btnReplay.disabled = false;
        btnReplay.textContent = "↻ Replay Audit";
      }
    });
  }

  if (transitionForm && transitionInput) {
    transitionForm.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var seq = parseInt(transitionInput.value, 10);
      if (!seq || seq < 1) {
        PE.showToast("Enter a valid edge sequence (>= 1)");
        return;
      }
      window.location.href = "/proof-explorer/transition/" + encodeURIComponent(seq);
    });
  }

  if (inclusionForm && inclusionInput) {
    inclusionForm.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var q = (inclusionInput.value || "").trim();
      window.location.href = q
        ? "/economic-history/inclusion-proof?q=" + encodeURIComponent(q)
        : "/economic-history/inclusion-proof";
    });
  }

  if (accountForm && accountInput) {
    accountForm.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var accountId = (accountInput.value || "").trim();
      if (!accountId) return;
      accountResultEl.hidden = false;
      accountResultEl.innerHTML = '<p class="pe-muted">Computing Merkle inclusion proof…</p>';
      try {
        var res = await PE.fetchJson("/api/v1/proof/account/" + encodeURIComponent(accountId));
        renderAccountProofResult(res.data);
      } catch (err) {
        renderAccountProofResult({ success: false, error: "Lookup request failed." });
      }
    });
  }

  loadAuditStatus();
  loadEpochs();
  loadRecentProofs();
})();
