/* Desktop Safety, Moderation, Report & Block Modal (parity with mobile ReportBlockModal) */
(function () {
  'use strict';

  const REPORT_CATEGORIES = [
    { key: 'harassment_hate', label: 'Harassment, hate speech, or abusive behavior' },
    { key: 'nudity_sexual', label: 'Nudity or sexual content' },
    { key: 'graphic_violence', label: 'Graphic violence or threats' },
    { key: 'drugs_weapons', label: 'Illegal drugs or weapons' },
    { key: 'spam_scam', label: 'Spam, bots, or scam' },
    { key: 'copyright', label: 'Copyright infringement' },
    { key: 'other', label: 'Other safety issue' },
  ];

  let dialogEl = null;
  let currentOpts = null;
  let selectedCategory = 'harassment_hate';
  let blockConfirmArmed = false;
  let submitting = false;

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute('content')) return meta.getAttribute('content');
    const hidden = document.getElementById('csrf_token') || document.querySelector('input[name="csrf_token"]');
    return hidden ? hidden.value || '' : '';
  }

  function getCurrentUserId() {
    const raw = document.body?.dataset?.userId || '';
    const parsed = parseInt(raw, 10);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  }

  function notifyToast(message, type) {
    if (typeof window.showToast === 'function') {
      window.showToast(message, type || 'info');
      return;
    }
    const existing = document.getElementById('mcModerationToast');
    if (existing) existing.remove();
    const el = document.createElement('div');
    el.id = 'mcModerationToast';
    el.textContent = message;
    el.style.cssText = [
      'position:fixed',
      'bottom:22px',
      'right:22px',
      'z-index:2147483647',
      'background:#081c27',
      'color:#effcff',
      'border:1px solid ' + (type === 'error' ? '#ff7777' : '#00ffff'),
      'border-radius:10px',
      'padding:10px 14px',
      'font-size:13px',
      'box-shadow:0 10px 28px rgba(0,0,0,0.55)',
    ].join(';');
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  }

  function ensureDialog() {
    if (dialogEl && document.body.contains(dialogEl)) return dialogEl;

    dialogEl = document.getElementById('mcModerationDialog');
    if (!dialogEl) {
      dialogEl = document.createElement('dialog');
      dialogEl.id = 'mcModerationDialog';
      dialogEl.className = 'mc-mod-dialog';
      dialogEl.setAttribute('aria-labelledby', 'mcModTitle');
      dialogEl.innerHTML = `
        <div class="mc-mod-card">
          <div class="mc-mod-header">
            <h3 id="mcModTitle" class="mc-mod-title">Safety &amp; Moderation</h3>
            <button type="button" class="mc-mod-close-x" aria-label="Close">&times;</button>
          </div>
          <p id="mcModSubtitle" class="mc-mod-subtitle"></p>
          <p class="mc-mod-guardian-note">
            Reports are logged with the <strong>I3 Guardian</strong> security engine to review abusive behavior and protect community safety.
          </p>
          <div id="mcModCategories" class="mc-mod-categories" role="radiogroup" aria-label="Report category"></div>
          <textarea
            id="mcModDetails"
            class="mc-mod-details"
            maxlength="500"
            placeholder="Optional details about abusive behavior or policy violation (max 500 chars)..."
          ></textarea>
          <p id="mcModStatus" class="mc-mod-status" role="status" aria-live="polite"></p>
          <div class="mc-mod-actions">
            <button type="button" id="mcModSubmitBtn" class="mc-mod-submit-btn">Submit Report</button>
            <button type="button" id="mcModBlockBtn" class="mc-mod-block-btn" hidden>Block User</button>
          </div>
          <div class="mc-mod-footer">
            <a href="/settings/safety" class="mc-mod-safety-link">Blocked users &amp; reports</a>
            <button type="button" id="mcModCancelBtn" class="mc-mod-cancel-btn">Close</button>
          </div>
        </div>
      `;
      document.body.appendChild(dialogEl);
    }

    const closeAll = () => close();
    dialogEl.querySelector('.mc-mod-close-x').onclick = closeAll;
    dialogEl.querySelector('#mcModCancelBtn').onclick = closeAll;
    dialogEl.addEventListener('click', (e) => {
      if (e.target === dialogEl) closeAll();
    });
    dialogEl.querySelector('#mcModSubmitBtn').onclick = handleSubmitReport;
    dialogEl.querySelector('#mcModBlockBtn').onclick = handleBlockUser;

    return dialogEl;
  }

  function renderCategories() {
    const container = dialogEl.querySelector('#mcModCategories');
    container.innerHTML = '';
    REPORT_CATEGORIES.forEach((opt) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'mc-mod-cat-btn' + (selectedCategory === opt.key ? ' is-selected' : '');
      btn.textContent = opt.label;
      btn.setAttribute('role', 'radio');
      btn.setAttribute('aria-checked', selectedCategory === opt.key ? 'true' : 'false');
      btn.onclick = () => {
        selectedCategory = opt.key;
        renderCategories();
      };
      container.appendChild(btn);
    });
  }

  function setStatus(message, kind) {
    const el = dialogEl?.querySelector('#mcModStatus');
    if (!el) return;
    el.textContent = message || '';
    el.className = 'mc-mod-status' + (kind ? ' is-' + kind : '');
  }

  function setBusy(busy) {
    submitting = busy;
    const submitBtn = dialogEl.querySelector('#mcModSubmitBtn');
    const blockBtn = dialogEl.querySelector('#mcModBlockBtn');
    submitBtn.disabled = busy;
    blockBtn.disabled = busy;
    submitBtn.textContent = busy ? 'Submitting...' : 'Submit Report';
  }

  async function submitReportRequest(params) {
    const res = await fetch('/api/moderation/report', {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-CSRFToken': getCsrfToken(),
      },
      body: JSON.stringify({
        target_type: params.targetType,
        target_id: Number(params.targetId),
        target_user_id: params.targetUserId ? Number(params.targetUserId) : null,
        category: params.category || 'other',
        details: (params.details || '').trim(),
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || data.message || 'Could not submit report.');
    }
    return data;
  }

  async function blockUserRequest(blockedUserId, reason) {
    const res = await fetch('/api/moderation/block', {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-CSRFToken': getCsrfToken(),
      },
      body: JSON.stringify({
        blocked_user_id: Number(blockedUserId),
        reason: reason || '',
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || data.message || 'Could not block user.');
    }
    return data;
  }

  async function handleSubmitReport() {
    if (submitting || !currentOpts || !currentOpts.targetId) return;
    const details = dialogEl.querySelector('#mcModDetails').value.trim();
    setBusy(true);
    setStatus('Sending report to I3 Guardian...', 'info');
    try {
      const data = await submitReportRequest({
        targetType: currentOpts.targetType,
        targetId: currentOpts.targetId,
        targetUserId: currentOpts.targetUserId,
        category: selectedCategory,
        details,
      });
      const msg = data.duplicate
        ? 'You already have an open report for this item.'
        : data.security_engine?.auto_sanction_issued
          ? 'Report submitted. I3 Guardian applied an automatic protective cooldown.'
          : 'Report submitted to I3 Guardian for moderation review.';
      setStatus(msg, 'success');
      notifyToast(msg, 'success');
      dialogEl.querySelector('#mcModDetails').value = '';
      if (typeof currentOpts.onReported === 'function') {
        currentOpts.onReported(data);
      }
      setTimeout(() => close(), 900);
    } catch (err) {
      setStatus(err.message || 'Report failed.', 'error');
    } finally {
      setBusy(false);
    }
  }

  async function handleBlockUser() {
    if (submitting || !currentOpts || !currentOpts.targetUserId) return;
    const blockBtn = dialogEl.querySelector('#mcModBlockBtn');
    if (!blockConfirmArmed) {
      blockConfirmArmed = true;
      blockBtn.textContent = 'Confirm Block User?';
      setStatus('Click "Confirm Block User?" again to hide their comments and content.', 'info');
      return;
    }
    setBusy(true);
    try {
      const data = await blockUserRequest(
        currentOpts.targetUserId,
        `Blocked from ${currentOpts.targetType || 'desktop'}`,
      );
      const msg = data.message || 'User blocked.';
      setStatus(msg, 'success');
      notifyToast(msg, 'success');
      if (typeof currentOpts.onBlocked === 'function') {
        currentOpts.onBlocked(Number(currentOpts.targetUserId), data);
      }
      setTimeout(() => close(), 750);
    } catch (err) {
      setStatus(err.message || 'Block failed.', 'error');
    } finally {
      blockConfirmArmed = false;
      blockBtn.textContent = 'Block User';
      setBusy(false);
    }
  }

  function open(opts) {
    if (!opts || !opts.targetType || !opts.targetId) return;
    ensureDialog();
    currentOpts = opts;
    selectedCategory = opts.defaultCategory || 'harassment_hate';
    blockConfirmArmed = false;
    submitting = false;

    dialogEl.querySelector('#mcModSubtitle').textContent = `Target: ${opts.targetLabel || `${opts.targetType} #${opts.targetId}`}`;
    dialogEl.querySelector('#mcModDetails').value = '';
    setStatus('', '');

    const selfId = getCurrentUserId();
    const targetUid = opts.targetUserId ? Number(opts.targetUserId) : null;
    const blockBtn = dialogEl.querySelector('#mcModBlockBtn');
    if (targetUid && (!selfId || targetUid !== selfId)) {
      blockBtn.hidden = false;
      blockBtn.textContent = 'Block User';
    } else {
      blockBtn.hidden = true;
    }

    renderCategories();

    if (typeof dialogEl.showModal === 'function') {
      try {
        if (!dialogEl.open) dialogEl.showModal();
      } catch (_) {
        dialogEl.setAttribute('open', '');
      }
    } else {
      dialogEl.setAttribute('open', '');
    }
  }

  function close() {
    if (!dialogEl) return;
    if (typeof dialogEl.close === 'function') {
      try {
        if (dialogEl.open) dialogEl.close();
      } catch (_) {
        dialogEl.removeAttribute('open');
      }
    } else {
      dialogEl.removeAttribute('open');
    }
  }

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-mc-report]');
    if (!trigger) return;
    event.preventDefault();
    event.stopPropagation();
    const targetType = trigger.dataset.targetType || 'user';
    const targetId = parseInt(trigger.dataset.targetId || '0', 10);
    const targetUserId = trigger.dataset.targetUserId ? parseInt(trigger.dataset.targetUserId, 10) : null;
    const targetLabel = trigger.dataset.targetLabel || `${targetType} #${targetId}`;
    open({ targetType, targetId, targetUserId, targetLabel });
  });

  window.MCModeration = {
    open,
    close,
    submitReport: submitReportRequest,
    blockUser: blockUserRequest,
    categories: REPORT_CATEGORIES,
  };
})();
