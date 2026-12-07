(function () {
  const form = document.getElementById('proofLookupForm');
  const input = document.getElementById('proofQueryInput');
  const btn = document.getElementById('proofLookupBtn');
  const banner = document.getElementById('proofStatusBanner');
  const chainWrap = document.getElementById('proofChainVisual');
  const chainSteps = document.getElementById('proofChainSteps');
  const metaGrid = document.getElementById('proofMeta');
  const rawDetails = document.getElementById('proofRawDetails');
  const rawJson = document.getElementById('proofRawJson');

  const LAYER_LABELS = {
    interaction: 'Interaction',
    interaction_merkle_proof: 'Merkle proof → Chunk',
    chunk: 'Triad chunk',
    chunk_layer_merkle_proof: 'Merkle proof → Certificate layer',
    subblock: 'ITC SubBlock',
    i3_block: 'I3 Block',
    main_block: 'Main Block',
    birth_certificate: 'Birth certificate',
    replay_hash: 'Replay hash',
    settlement_merkle_proof: 'Merkle proof → Settlement',
    settlement_root: 'Settlement root',
    ethereum_tx: 'Ethereum transaction',
    merkle_proof: 'Settlement Merkle proof',
  };

  function shortHash(value) {
    if (!value) return '—';
    const s = String(value);
    if (s.length <= 22) return s;
    return s.slice(0, 12) + '…' + s.slice(-8);
  }

  function statusClass(status) {
    if (status === 'verified') return 'is-verified';
    if (status === 'partial') return 'is-partial';
    if (status && status.indexOf('pending') === 0) return 'is-pending';
    return 'is-invalid';
  }

  function statusLabel(data) {
    if (data.inclusion_verified) return 'Verified ✔ — cryptographically included in Ethereum settlement';
    if (data.status === 'partial') return 'Partial proof — some layers verified, settlement may be pending';
    if (data.status === 'pending_certificate') return 'Chunk found — waiting for birth certificate in this epoch';
    if (data.status === 'pending_settlement') return 'Certificate found — waiting for 31-day settlement epoch';
    if (data.error) return data.error;
    return 'Proof could not be fully verified';
  }

  function renderChain(data) {
    const steps = Array.isArray(data.proof_chain) ? data.proof_chain : [];
    if (!steps.length) {
      chainWrap.hidden = true;
      return;
    }

    chainSteps.innerHTML = steps.map(function (step, index) {
      const label = LAYER_LABELS[step.layer] || step.layer;
      let detail = '';
      let verified = step.verified === true || step.snapshot_valid === true;

      if (step.serial) {
        detail = step.serial;
      } else if (step.hash) {
        detail = shortHash(step.hash);
      } else if (step.steps) {
        detail = step.steps.length + ' Merkle step' + (step.steps.length === 1 ? '' : 's');
        verified = true;
      } else if (step.main_index != null) {
        detail = 'Main #' + step.main_index;
      } else if (step.role) {
        detail = step.role + ' chunk #' + (step.chunk_index || step.id || '');
      }

      const state = verified ? 'verified' : (step.verified === false ? 'failed' : 'neutral');
      const link = buildStepLink(step, data);

      return (
        '<li class="proof-step proof-step--' + state + '">' +
          '<span class="proof-step-num">' + (index + 1) + '</span>' +
          '<div class="proof-step-body">' +
            '<strong>' + label + '</strong>' +
            (link ? '<a class="proof-step-link" href="' + link + '">' + detail + '</a>' : '<code>' + detail + '</code>') +
          '</div>' +
        '</li>'
      );
    }).join('');

    chainWrap.hidden = false;
  }

  function buildStepLink(step, data) {
    if (step.layer === 'birth_certificate' && data.certificate_id) {
      return '/economic-history/birth-certificates/' + data.certificate_id;
    }
    if (step.layer === 'settlement_root' && data.settlement_epoch_id) {
      return '/economic-history/settlements/' + data.settlement_epoch_id;
    }
    return '';
  }

  function renderMeta(data) {
    const items = [];
    if (data.query_type) items.push({ label: 'Query type', value: data.query_type });
    if (data.certificate_serial) items.push({ label: 'Certificate', value: data.certificate_serial });
    if (data.settlement_epoch_index != null) items.push({ label: 'Settlement epoch', value: '#' + data.settlement_epoch_index });
    if (data.interaction_inclusion_verified != null) items.push({ label: 'Interaction layer', value: data.interaction_inclusion_verified ? '✔' : '—' });
    if (data.chunk_in_layer_verified != null) items.push({ label: 'Chunk in certificate', value: data.chunk_in_layer_verified ? '✔' : '—' });
    if (data.settlement_inclusion_verified != null) items.push({ label: 'Settlement Merkle', value: data.settlement_inclusion_verified ? '✔' : '—' });
    if (data.ethereum_tx_hash) items.push({ label: 'Ethereum tx', value: shortHash(data.ethereum_tx_hash) });

    if (!items.length) {
      metaGrid.hidden = true;
      return;
    }

    metaGrid.innerHTML = items.map(function (item) {
      return '<div class="proof-meta-item"><span>' + item.label + '</span><strong>' + item.value + '</strong></div>';
    }).join('');
    metaGrid.hidden = false;
  }

  function renderResult(data) {
    const klass = data.error ? 'is-invalid' : statusClass(data.status);
    banner.className = 'proof-status-banner ' + klass;
    banner.textContent = statusLabel(data);
    banner.hidden = false;

    if (data.error && !data.proof_chain) {
      chainWrap.hidden = true;
      metaGrid.hidden = true;
      rawDetails.hidden = !data.error;
      rawJson.textContent = JSON.stringify(data, null, 2);
      return;
    }

    renderChain(data);
    renderMeta(data);
    rawJson.textContent = JSON.stringify(data, null, 2);
    rawDetails.hidden = false;
  }

  async function runLookup(query) {
    btn.disabled = true;
    btn.textContent = 'Building proof…';
    try {
      const res = await fetch('/api/economic-history/inclusion-proof/lookup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: query }),
      });
      const data = await res.json();
      renderResult(data);

      const url = new URL(window.location.href);
      url.searchParams.set('q', query);
      window.history.replaceState({}, '', url.toString());
    } catch (err) {
      renderResult({ error: String(err), status: 'invalid' });
    }
    btn.disabled = false;
    btn.textContent = 'Build proof chain';
  }

  if (form && input) {
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      const query = input.value.trim();
      if (!query) return;
      runLookup(query);
    });
  }

  const initial = (window.INCLUSION_PROOF_INITIAL_QUERY || '').trim();
  if (initial) {
    runLookup(initial);
  }
})();
