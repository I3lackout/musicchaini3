/* Global UI/UX Guard for CSRF, Expired Auth, I3 Guardian, Rate Limits, and Server Errors */
(function () {
  'use strict';

  if (window.__mcCsrfSessionGuardInstalled) return;
  window.__mcCsrfSessionGuardInstalled = true;

  const CSRF_PATTERN = /csrf.*(missing|invalid|expired)|invalid.*csrf|csrf_expired/i;
  let activeModalKey = null;
  let lastToastAt = 0;

  function isCsrfPayload(data) {
    if (!data || typeof data !== 'object') return false;
    if (data.code === 'csrf_expired' || data.session_expired === true) return true;
    const msg = String(data.error || data.message || data.detail || '');
    return CSRF_PATTERN.test(msg);
  }

  function isGuardianPayload(data) {
    return Boolean(data && typeof data === 'object' && data.reason === 'guardian_restricted');
  }

  function showNoticeToast(message, isError) {
    const now = Date.now();
    if (now - lastToastAt < 3500) return;
    lastToastAt = now;
    if (typeof window.showToast === 'function') {
      window.showToast(message, isError ? 'warning' : 'info');
      return;
    }
    const prev = document.getElementById('mcGlobalErrToast');
    if (prev) prev.remove();
    const el = document.createElement('div');
    el.id = 'mcGlobalErrToast';
    el.textContent = message;
    el.style.cssText = [
      'position:fixed',
      'bottom:22px',
      'right:22px',
      'z-index:2147483647',
      'max-width:360px',
      'background:#081c27',
      'color:#effcff',
      'border:1px solid ' + (isError ? '#ff9944' : '#00ffff'),
      'border-radius:11px',
      'padding:11px 15px',
      'font-size:13px',
      'line-height:1.4',
      'box-shadow:0 12px 30px rgba(0,0,0,0.6)',
      'font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif',
    ].join(';');
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 4500);
  }

  function showActionModal(opts) {
    if (!opts || !opts.key) return;
    if (activeModalKey === opts.key) return;
    activeModalKey = opts.key;

    let dlg = document.getElementById('mcSessionExpiredDialog');
    if (!dlg) {
      dlg = document.createElement('dialog');
      dlg.id = 'mcSessionExpiredDialog';
      dlg.setAttribute('aria-labelledby', 'mcSessionExpiredTitle');
      dlg.style.cssText = [
        'width:min(440px, calc(100vw - 28px))',
        'border:1px solid #1b5365',
        'border-radius:16px',
        'padding:0',
        'background:#081c27',
        'color:#effcff',
        'box-shadow:0 24px 64px rgba(0,0,0,0.75), 0 0 28px rgba(0,255,255,0.16)',
        'margin:auto',
        'font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif',
      ].join(';');
      document.body.appendChild(dlg);
    }

    dlg.innerHTML = '';
    const card = document.createElement('div');
    card.style.cssText = 'padding:24px 22px;text-align:center;display:flex;flex-direction:column;gap:12px;';

    const iconEl = document.createElement('div');
    iconEl.style.cssText = 'font-size:36px;line-height:1;';
    iconEl.setAttribute('aria-hidden', 'true');
    iconEl.textContent = opts.icon || '⏳';

    const titleEl = document.createElement('h3');
    titleEl.id = 'mcSessionExpiredTitle';
    titleEl.style.cssText = 'margin:0;font-size:19px;font-weight:700;color:#00ffff;';
    titleEl.textContent = opts.title || 'Your session has expired';

    const msgEl = document.createElement('p');
    msgEl.style.cssText = 'margin:0;font-size:13.5px;line-height:1.5;color:#b9d5dd;';
    msgEl.textContent = opts.message || 'Please refresh the site to continue.';

    const actions = document.createElement('div');
    actions.style.cssText = 'display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:6px;';

    const primaryBtn = document.createElement('button');
    primaryBtn.type = 'button';
    primaryBtn.id = 'mcSessionRefreshBtn';
    primaryBtn.style.cssText = 'padding:10px 18px;border-radius:10px;border:1px solid #00ffff;background:rgba(0,255,255,0.2);color:#effcff;font-weight:700;font-size:13.5px;cursor:pointer;';
    primaryBtn.textContent = opts.primaryLabel || '🔄 Refresh Site';

    const dismissBtn = document.createElement('button');
    dismissBtn.type = 'button';
    dismissBtn.id = 'mcSessionDismissBtn';
    dismissBtn.style.cssText = 'padding:10px 14px;border-radius:10px;border:1px solid #1b5365;background:#0c2531;color:#9fc4cf;font-weight:600;font-size:13px;cursor:pointer;';
    dismissBtn.textContent = 'Dismiss';

    const closeModal = () => {
      activeModalKey = null;
      if (typeof dlg.close === 'function') {
        try { dlg.close(); } catch (_) { dlg.removeAttribute('open'); }
      } else {
        dlg.removeAttribute('open');
      }
    };

    primaryBtn.addEventListener('click', () => {
      if (typeof opts.onPrimary === 'function') {
        opts.onPrimary();
      } else {
        window.location.reload();
      }
    });
    dismissBtn.addEventListener('click', closeModal);
    dlg.onclick = (e) => {
      if (e.target === dlg) closeModal();
    };

    actions.appendChild(primaryBtn);
    actions.appendChild(dismissBtn);
    card.appendChild(iconEl);
    card.appendChild(titleEl);
    card.appendChild(msgEl);
    card.appendChild(actions);
    dlg.appendChild(card);

    if (typeof dlg.showModal === 'function') {
      try {
        if (!dlg.open) dlg.showModal();
      } catch (_) {
        dlg.setAttribute('open', '');
      }
    } else {
      dlg.setAttribute('open', '');
    }
  }

  function showSessionExpiredModal() {
    showActionModal({
      key: 'csrf_expired',
      icon: '⏳',
      title: 'Your session has expired',
      message: 'Please refresh the site to get a fresh security token and continue.',
      primaryLabel: '🔄 Refresh Site',
      onPrimary: () => window.location.reload(),
    });
  }

  function handleStatusAndPayload(status, payload, requestUrl) {
    if (isCsrfPayload(payload)) {
      showSessionExpiredModal();
      return;
    }

    if (status === 401 && document.body?.dataset?.userId) {
      const nextUrl = encodeURIComponent(window.location.pathname + window.location.search);
      showActionModal({
        key: 'auth_expired',
        icon: '🔐',
        title: 'Login session expired',
        message: 'You were signed out or your session ended. Please sign in again to continue.',
        primaryLabel: '🔑 Sign In',
        onPrimary: () => {
          window.location.href = `/login?next=${nextUrl}`;
        },
      });
      return;
    }

    if (status === 403 && isGuardianPayload(payload)) {
      showActionModal({
        key: 'guardian_restricted',
        icon: '🛡️',
        title: 'Action Restricted by I3 Guardian',
        message: payload.error || 'This action is temporarily restricted on your account.',
        primaryLabel: '🛡️ View Status & Appeal',
        onPrimary: () => {
          window.location.href = '/settings/safety';
        },
      });
      return;
    }

    if (status === 429) {
      const msg = (payload && (payload.error || payload.message)) || 'Slow down a moment — please wait before trying again.';
      showNoticeToast(`⏱️ ${msg}`, true);
      return;
    }

    if (status === 413) {
      showNoticeToast('📦 File is too large. Please choose a smaller file.', true);
      return;
    }

    if (status >= 500 && status <= 504 && !String(requestUrl || '').includes('/telemetry')) {
      showNoticeToast('⚠️ Temporary server hiccup — please retry or refresh in a moment.', true);
    }
  }

  window.MCShowSessionExpiredModal = showSessionExpiredModal;

  // 1. Intercept window.fetch error responses
  if (typeof window.fetch === 'function') {
    const origFetch = window.fetch;
    window.fetch = async function (...args) {
      const reqUrl = typeof args[0] === 'string' ? args[0] : (args[0] && args[0].url) || '';
      let response;
      try {
        response = await origFetch.apply(this, args);
      } catch (err) {
        if (typeof navigator !== 'undefined' && navigator.onLine === false) {
          showNoticeToast('📡 You appear to be offline. Reconnect and try again.', true);
        }
        throw err;
      }
      if (response && response.status >= 400) {
        let payload = null;
        try {
          const ct = (response.headers && response.headers.get('content-type')) || '';
          if (ct.includes('application/json')) {
            payload = await response.clone().json();
          }
        } catch (_) {}
        handleStatusAndPayload(response.status, payload, reqUrl);
      }
      return response;
    };
  }

  // 2. Intercept XMLHttpRequest (covers jQuery $.ajax too)
  if (typeof window.XMLHttpRequest === 'function') {
    const origOpen = window.XMLHttpRequest.prototype.open;
    window.XMLHttpRequest.prototype.open = function (method, url, ...rest) {
      this.__mcReqUrl = url;
      this.addEventListener('load', function () {
        if (this.status >= 400) {
          let payload = null;
          try {
            const ct = (this.getResponseHeader('content-type') || '').toLowerCase();
            if (ct.includes('application/json') && typeof this.responseText === 'string') {
              payload = JSON.parse(this.responseText);
            }
          } catch (_) {}
          handleStatusAndPayload(this.status, payload, this.__mcReqUrl);
        }
      });
      return origOpen.apply(this, [method, url, ...rest]);
    };
  }
})();
