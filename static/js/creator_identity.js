(() => {
  'use strict';

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') || '' : '';
  }

  function escHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  async function copyText(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      if (btn) {
        const orig = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(() => {
          btn.textContent = orig;
        }, 1600);
      }
    } catch (_err) {
      // Fallback for non-HTTPS contexts
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand('copy');
      } finally {
        document.body.removeChild(ta);
      }
    }
  }

  function initPanel(panel) {
    if (!panel || panel.dataset.cidInitialized === '1') return;
    panel.dataset.cidInitialized = '1';

    const username = panel.dataset.username || '';
    const isOwner = panel.dataset.owner === '1';
    const apiBase = (panel.dataset.apiBase || '/api/identity').replace(/\/+$/, '');

    const badgeEl = panel.querySelector('.cid-badge');
    const titleEl = panel.querySelector('.cid-title');
    const subEl = panel.querySelector('.cid-loading');
    const summaryEl = panel.querySelector('.cid-summary');
    const tokenEl = panel.querySelector('.cid-token');
    const hostedEl = panel.querySelector('.cid-hosted-option');
    const slotsEl = panel.querySelector('.cid-slots');
    const msgEl = panel.querySelector('.cid-msg');

    function setMsg(text, kind) {
      if (!msgEl) return;
      msgEl.textContent = text || '';
      msgEl.className = 'cid-msg' + (kind ? ` cid-msg--${kind}` : '');
    }

    async function apiFetch(path, options = {}) {
      const headers = Object.assign(
        { Accept: 'application/json' },
        options.headers || {}
      );
      if (options.method && options.method !== 'GET') {
        headers['Content-Type'] = 'application/json';
        const csrf = getCsrfToken();
        if (csrf) headers['X-CSRFToken'] = csrf;
      }
      const res = await fetch(`${apiBase}${path}`, {
        credentials: 'same-origin',
        ...options,
        headers,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data.ok === false) {
        throw new Error(data.error || `Request failed (${res.status})`);
      }
      return data;
    }

    function render(data) {
      const identity = data.identity || {};
      const verification = data.verification || {};
      const slots = verification.slots || [];
      const summary = verification.summary || {};
      const token = verification.challenge_token || identity.challenge_token || '';

      if (badgeEl) badgeEl.textContent = identity.level_badge || '⚪';
      if (titleEl) {
        const lvl = identity.level_label || 'Creator Identity';
        titleEl.textContent = `Creator Identity — ${lvl}`;
      }
      if (subEl) {
        const score = typeof identity.score === 'number' ? `${Math.round(identity.score)}%` : '0%';
        subEl.textContent = `Level ${identity.level ?? 0} • Trust Score ${score}`;
      }

      if (summaryEl) {
        summaryEl.innerHTML = `
          <span class="cid-chip cid-chip--verified">✅ Verified: <strong>${summary.verified ?? 0}</strong></span>
          <span class="cid-chip cid-chip--ready">🟡 Ready: <strong>${summary.ready ?? 0}</strong></span>
          <span class="cid-chip">🔗 Configured: <strong>${summary.configured ?? 0}</strong></span>
          <span class="cid-chip cid-chip--muted">⚪ Missing: <strong>${summary.missing ?? 0}</strong></span>
        `;
      }

      if (tokenEl && isOwner) {
        if (token) {
          const bioSnippet = `#MusicChainVerify ${token}`;
          tokenEl.hidden = false;
          tokenEl.innerHTML = `
            <div class="cid-token-box">
              <div class="cid-token-label">Your MC-I3 Verification Code</div>
              <div class="cid-token-row">
                <code class="cid-token-code">${escHtml(token)}</code>
                <button type="button" class="cid-btn cid-btn--ghost cid-copy-token">Copy Code</button>
                <button type="button" class="cid-btn cid-btn--gold cid-copy-bio">Copy Bio Tag (#MusicChainVerify)</button>
              </div>
              <p class="cid-token-hint">
                Paste <code>${escHtml(bioSnippet)}</code> into your Instagram, YouTube, SoundCloud, or other profile bio / public post, then press <strong>Verify</strong> below.
              </p>
            </div>
          `;
          tokenEl.querySelector('.cid-copy-token')?.addEventListener('click', (e) => {
            copyText(token, e.currentTarget);
          });
          tokenEl.querySelector('.cid-copy-bio')?.addEventListener('click', (e) => {
            copyText(bioSnippet, e.currentTarget);
          });
        } else {
          tokenEl.hidden = true;
        }
      }

      if (hostedEl && isOwner) {
        const hosted = verification.hosted_proof;
        if (hosted && hosted.url) {
          hostedEl.hidden = false;
          hostedEl.innerHTML = `
            <div class="cid-hosted-box">
              <div>
                <strong>Option ${escHtml(hosted.option || 'A')} — Instant MusicChain Profile Proof</strong>
                <p class="cid-hosted-desc">${escHtml(hosted.summary || '')}</p>
              </div>
              <button type="button" class="cid-btn cid-btn--gold cid-verify-hosted">Verify with MusicChain Profile</button>
            </div>
          `;
          hostedEl.querySelector('.cid-verify-hosted')?.addEventListener('click', async (e) => {
            const btn = e.currentTarget;
            btn.disabled = true;
            setMsg('Verifying hosted MusicChain profile proof…', 'info');
            try {
              await apiFetch('/proof/hosted', {
                method: 'POST',
                body: JSON.stringify({ save_website: true }),
              });
              setMsg('Hosted profile proof verified!', 'success');
              await load();
            } catch (err) {
              setMsg(err.message || 'Verification failed.', 'error');
              btn.disabled = false;
            }
          });
        } else {
          hostedEl.hidden = true;
        }
      }

      if (slotsEl) {
        if (!slots.length) {
          slotsEl.innerHTML = `<li class="cid-slot cid-slot--empty">No external profile links configured yet. Add links in Biography first.</li>`;
          return;
        }
        slotsEl.innerHTML = slots
          .map((slot) => {
            const status = slot.init_status || 'missing';
            const statusLabel = {
              verified: 'Verified',
              ready: 'Ready to verify',
              pending: 'Pending',
              failed: 'Check failed',
              missing: 'Not linked yet',
              link_only: 'Link only',
            }[status] || status;

            const instr = slot.instructions || {};
            const snippet = instr.snippet || '';
            const stepsHtml = Array.isArray(instr.steps) && instr.steps.length
              ? `<ol class="cid-steps">${instr.steps.map((s) => `<li>${escHtml(s)}</li>`).join('')}</ol>`
              : '';

            const showActions = isOwner && slot.verifiable && slot.proof_url;
            const showPostInput = showActions && slot.method === 'social_bio';

            return `
              <li class="cid-slot cid-slot--${escHtml(status)}" data-slot-key="${escHtml(slot.key)}">
                <div class="cid-slot-top">
                  <div class="cid-slot-title">
                    <span class="cid-slot-icon">${escHtml(slot.icon || '🔗')}</span>
                    <strong>${escHtml(slot.label || slot.platform)}</strong>
                    <span class="cid-status cid-status--${escHtml(status)}">${escHtml(statusLabel)}</span>
                  </div>
                  ${
                    slot.proof_url
                      ? `<a class="cid-slot-url" href="${escHtml(slot.proof_url)}" target="_blank" rel="noopener noreferrer">${escHtml(slot.proof_url)}</a>`
                      : `<span class="cid-slot-missing">Add your ${escHtml(slot.label)} URL in Biography &amp; save.</span>`
                  }
                </div>
                ${
                  isOwner && instr.summary
                    ? `<div class="cid-slot-instr">
                         <p>${escHtml(instr.summary)}</p>
                         ${
                           snippet
                             ? `<div class="cid-snippet-row">
                                  <code class="cid-snippet">${escHtml(snippet)}</code>
                                  <button type="button" class="cid-btn cid-btn--sm cid-btn--ghost cid-copy-snippet" data-snippet="${escHtml(snippet)}">Copy</button>
                                </div>`
                             : ''
                         }
                         ${stepsHtml}
                       </div>`
                    : ''
                }
                ${
                  showActions
                    ? `<div class="cid-slot-actions">
                         ${
                           showPostInput
                             ? `<input type="url" class="cid-post-input" placeholder="${slot.requires_post_url ? 'Public post URL (required)' : 'Optional public post/reel URL (fallback)'}" />`
                             : ''
                         }
                         <button type="button" class="cid-btn cid-btn--gold cid-verify-slot"
                           data-method="${escHtml(slot.method)}"
                           data-platform="${escHtml(slot.platform)}"
                           data-url="${escHtml(slot.proof_url)}">
                           ${slot.verified ? 'Re-Verify' : 'Verify'} ${escHtml(slot.label)}
                         </button>
                       </div>`
                    : ''
                }
              </li>
            `;
          })
          .join('');

        slotsEl.querySelectorAll('.cid-copy-snippet').forEach((btn) => {
          btn.addEventListener('click', (e) => {
            copyText(btn.dataset.snippet || '', e.currentTarget);
          });
        });

        slotsEl.querySelectorAll('.cid-verify-slot').forEach((btn) => {
          btn.addEventListener('click', async () => {
            const method = btn.dataset.method;
            const platform = btn.dataset.platform;
            const url = btn.dataset.url;
            const slotEl = btn.closest('.cid-slot');
            const postUrl = slotEl?.querySelector('.cid-post-input')?.value?.trim() || '';

            btn.disabled = true;
            setMsg(`Verifying ${platform}…`, 'info');
            try {
              if (method === 'meta_tag') {
                await apiFetch('/proof/website', {
                  method: 'POST',
                  body: JSON.stringify({ url }),
                });
              } else {
                await apiFetch('/proof/social', {
                  method: 'POST',
                  body: JSON.stringify({ url, platform, post_url: postUrl }),
                });
              }
              setMsg(`${platform} verification updated!`, 'success');
              await load();
            } catch (err) {
              setMsg(err.message || `${platform} verification failed.`, 'error');
              btn.disabled = false;
            }
          });
        });
      }
    }

    async function load() {
      try {
        const endpoint = isOwner
          ? '/init'
          : `/user/${encodeURIComponent(username)}`;
        const data = await apiFetch(endpoint);
        render(data);
      } catch (err) {
        if (subEl) subEl.textContent = 'Could not load verification state.';
        setMsg(err.message || 'Failed to load Creator Identity.', 'error');
      }
    }

    load();
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('#creator-identity-panel').forEach(initPanel);
  });
})();
