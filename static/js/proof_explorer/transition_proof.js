(function () {
  "use strict";

  var PE = window.PE;
  var root = document.getElementById("transition-root");
  if (!root) return;

  var edgeSequence = parseInt(root.dataset.edgeSequence, 10);
  var banner = document.getElementById("verify-banner");
  var hashFields = document.getElementById("hash-fields");
  var deltaJson = document.getElementById("delta-json");
  var verifyJson = document.getElementById("verify-json");
  var chainFlow = document.getElementById("pe-chain-flow");
  var flowPre = document.getElementById("pe-flow-pre");
  var flowEdge = document.getElementById("pe-flow-edge");
  var flowPost = document.getElementById("pe-flow-post");
  var flowTx = document.getElementById("pe-flow-tx");

  function dlRow(label, valueHtml) {
    return "<dt>" + PE.escapeHtml(label) + "</dt><dd>" + valueHtml + "</dd>";
  }

  function textVal(val) {
    if (val === null || val === undefined || val === "") return '<span class="pe-muted">—</span>';
    return '<span class="pe-mono">' + PE.escapeHtml(val) + "</span>";
  }

  async function load() {
    try {
      var res = await PE.fetchJson("/api/v1/proof/transition/" + encodeURIComponent(edgeSequence));
      var data = res.data || {};
      if (!res.ok || !data.success) {
        PE.setBanner(
          banner,
          "error",
          PE.escapeHtml(data.error || "Transition proof #" + edgeSequence + " not found.")
        );
        hashFields.innerHTML = dlRow("Status", '<span class="pe-muted">Not found</span>');
        deltaJson.textContent = "{}";
        verifyJson.textContent = JSON.stringify(data, null, 2);
        return;
      }

      var proof = data.proof || {};
      var verify = data.verification || {};
      var persisted = data.persisted || {};
      var valid = Boolean(verify.valid || verify.verified);

      PE.setBanner(
        banner,
        valid ? "ok" : "error",
        valid
          ? "<strong>Transition proof #" + PE.escapeHtml(edgeSequence) + " verified ✓</strong> — pre/post state commitment and hash integrity match."
          : "<strong>Verification failed ✕</strong> — transition hash integrity check failed."
      );

      if (chainFlow) {
        chainFlow.hidden = false;
        if (flowPre) flowPre.textContent = PE.truncHash(proof.pre_state_hash, 10, 8);
        if (flowEdge) flowEdge.textContent = PE.truncHash(proof.edge_hash, 10, 8);
        if (flowPost) flowPost.textContent = PE.truncHash(proof.post_state_hash, 10, 8);
        if (flowTx) flowTx.textContent = PE.truncHash(proof.transition_hash, 10, 8);
      }

      hashFields.innerHTML =
        dlRow("Pre-State Hash", PE.renderCopyableHash(proof.pre_state_hash, 16, 14)) +
        dlRow("Post-State Hash", PE.renderCopyableHash(proof.post_state_hash, 16, 14)) +
        dlRow("Edge Hash", PE.renderCopyableHash(proof.edge_hash, 16, 14)) +
        dlRow("Transition Hash", PE.renderCopyableHash(proof.transition_hash, 16, 14)) +
        dlRow("Merkle Root", PE.renderCopyableHash(persisted.merkle_root || verify.merkle_root, 16, 14)) +
        dlRow("Engine Version", textVal(proof.engine_version)) +
        dlRow("Kernel Version", textVal(proof.kernel_version));

      deltaJson.textContent = JSON.stringify(proof.delta || {}, null, 2);
      verifyJson.textContent = JSON.stringify(verify, null, 2);
    } catch (e) {
      PE.setBanner(banner, "warn", "Failed to load transition proof.");
    }
  }

  load();
})();
