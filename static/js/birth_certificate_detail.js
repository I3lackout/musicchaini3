(function () {
  const btn = document.getElementById('bcVerifyBtn');
  const out = document.getElementById('bcVerifyResult');
  const inclusionBtn = document.getElementById('bcInclusionBtn');
  const inclusionOut = document.getElementById('bcInclusionResult');
  if (!btn || !out) return;

  btn.addEventListener('click', async function () {
    const id = btn.getAttribute('data-cert-id');
    btn.disabled = true;
    btn.textContent = 'Verifying…';
    try {
      const res = await fetch(`/api/economic-history/birth-certificates/${id}/replay`);
      const data = await res.json();
      out.hidden = false;
      out.textContent = JSON.stringify(data, null, 2);
      btn.textContent = data.snapshot_valid && data.mainblock_valid ? '✓ Verified' : '⚠ Check hashes';
    } catch (err) {
      out.hidden = false;
      out.textContent = String(err);
      btn.textContent = 'Verify replay';
    }
    btn.disabled = false;
  });

  if (!inclusionBtn || !inclusionOut) return;

  inclusionBtn.addEventListener('click', async function () {
    const id = inclusionBtn.getAttribute('data-cert-id');
    inclusionBtn.disabled = true;
    inclusionBtn.textContent = 'Building proof…';
    try {
      const res = await fetch(`/api/economic-history/birth-certificates/${id}/inclusion-proof`);
      const data = await res.json();
      inclusionOut.hidden = false;
      inclusionOut.textContent = JSON.stringify(data, null, 2);
      if (data.status === 'verified') {
        inclusionBtn.textContent = '✓ Full inclusion verified';
      } else if (data.status === 'partial') {
        inclusionBtn.textContent = '◐ Partial proof (see chain)';
      } else if (data.status === 'pending_settlement' || data.status === 'pending_certificate') {
        inclusionBtn.textContent = 'Pending upstream settlement';
      } else {
        inclusionBtn.textContent = '⚠ Proof check';
      }
      if (Array.isArray(data.proof_chain)) {
        const lines = data.proof_chain.map(function (step) {
          if (step.layer === 'ethereum_tx') return 'Ethereum Tx ✔ ' + (step.hash || '').slice(0, 18) + '…';
          if (step.steps) return step.layer + ' (' + step.steps.length + ' steps)';
          if (step.hash) return step.layer + ': ' + String(step.hash).slice(0, 18) + '…';
          return step.layer;
        });
        inclusionOut.textContent = lines.join('\n') + '\n\n' + JSON.stringify(data, null, 2);
      }
    } catch (err) {
      inclusionOut.hidden = false;
      inclusionOut.textContent = String(err);
      inclusionBtn.textContent = 'Prove settlement inclusion';
    }
    inclusionBtn.disabled = false;
  });
})();
