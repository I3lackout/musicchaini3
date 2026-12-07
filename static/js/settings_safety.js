/* Desktop Safety, Blocked Users, Reports & I3 Guardian Appeals */
(function () {
  'use strict';

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute('content')) return meta.getAttribute('content');
    const hidden = document.querySelector('input[name="csrf_token"]');
    return hidden ? hidden.value || '' : '';
  }

  function esc(val) {
    const div = document.createElement('div');
    div.textContent = String(val ?? '');
    return div.innerHTML;
  }

  async function apiGet(url) {
    const res = await fetch(url, { credentials: 'include', headers: { Accept: 'application/json' } });
    return res.json();
  }

  async function apiPost(url, payload) {
    const res = await fetch(url, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'X-CSRFToken': getCsrfToken(),
      },
      body: JSON.stringify(payload || {}),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || data.message || 'Request failed.');
    }
    return data;
  }

  async function loadBlockedUsers() {
    const el = document.getElementById('mcBlockedUsersList');
    if (!el) return;
    try {
      const data = await apiGet('/api/moderation/blocked');
      const items = Array.isArray(data.blocked_users) ? data.blocked_users : [];
      if (!items.length) {
        el.innerHTML = '<p class="mc-safety-muted">No blocked users.</p>';
        return;
      }
      el.innerHTML = '';
      items.forEach((entry) => {
        const row = document.createElement('div');
        row.className = 'mc-safety-row';
        row.innerHTML = `
          <div>
            <strong>@${esc(entry.username)}</strong>
            <span class="mc-safety-muted" style="margin-left:8px;">${esc(entry.reason || '')}</span>
          </div>
        `;
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'mc-safety-btn';
        btn.textContent = 'Unblock';
        btn.onclick = async () => {
          btn.disabled = true;
          try {
            await apiPost('/api/moderation/unblock', { blocked_user_id: entry.blocked_user_id });
            await loadBlockedUsers();
          } catch (err) {
            alert(err.message);
            btn.disabled = false;
          }
        };
        row.appendChild(btn);
        el.appendChild(row);
      });
    } catch (_) {
      el.innerHTML = '<p class="mc-safety-muted">Could not load blocked users.</p>';
    }
  }

  async function loadMyReports() {
    const el = document.getElementById('mcMyReportsList');
    if (!el) return;
    try {
      const data = await apiGet('/api/moderation/my-reports');
      const reports = Array.isArray(data.reports) ? data.reports : [];
      if (!reports.length) {
        el.innerHTML = '<p class="mc-safety-muted">No reports submitted yet.</p>';
        return;
      }
      el.innerHTML = '';
      reports.forEach((rep) => {
        const row = document.createElement('div');
        row.className = 'mc-safety-row';
        const statusCls = rep.status === 'open' ? 'is-active' : 'is-ok';
        row.innerHTML = `
          <div>
            <strong>#${esc(rep.id)} · ${esc(rep.target_type)} #${esc(rep.target_id)}</strong>
            <span class="mc-safety-badge" style="margin-left:6px;">${esc(rep.category)}</span>
            <div class="mc-safety-muted" style="margin-top:4px;">${esc(rep.details || 'No details provided')}</div>
          </div>
          <span class="mc-safety-badge ${statusCls}">${esc(rep.status)}</span>
        `;
        el.appendChild(row);
      });
    } catch (_) {
      el.innerHTML = '<p class="mc-safety-muted">Could not load reports.</p>';
    }
  }

  async function loadMySanctions() {
    const el = document.getElementById('mcMySanctionsList');
    if (!el) return;
    try {
      const data = await apiGet('/api/moderation/my-sanctions');
      const sanctions = Array.isArray(data.sanctions) ? data.sanctions : [];
      const appeals = Array.isArray(data.appeals) ? data.appeals : [];
      const appealBySanction = new Map(appeals.map((a) => [a.sanction_id, a]));
      if (!sanctions.length) {
        el.innerHTML = '<p class="mc-safety-muted">Your account is in good standing with I3 Guardian.</p>';
        return;
      }
      el.innerHTML = '';
      sanctions.forEach((s) => {
        const row = document.createElement('div');
        row.className = 'mc-safety-row';
        const existingAppeal = appealBySanction.get(s.id);
        row.innerHTML = `
          <div style="flex:1 1 260px;">
            <strong>Scope: ${esc(s.scope)} · ${esc(s.severity)}</strong>
            <span class="mc-safety-badge ${s.status === 'active' ? 'is-active' : 'is-ok'}" style="margin-left:6px;">${esc(s.status)}</span>
            <div class="mc-safety-muted" style="margin-top:4px;">${esc(s.reason)} ${s.expires_at ? '· Expires: ' + esc(s.expires_at) : ''}</div>
            ${existingAppeal ? `<div class="mc-safety-muted">Appeal (${esc(existingAppeal.status)}): ${esc(existingAppeal.message)}</div>` : ''}
          </div>
        `;
        if (s.status === 'active' && !existingAppeal) {
          const box = document.createElement('div');
          box.className = 'mc-appeal-box';
          const input = document.createElement('input');
          input.type = 'text';
          input.className = 'mc-safety-input';
          input.placeholder = 'Explain your appeal to I3 Guardian...';
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'mc-safety-btn';
          btn.textContent = 'Submit Appeal';
          btn.onclick = async () => {
            const msg = input.value.trim();
            if (!msg) return;
            btn.disabled = true;
            try {
              await apiPost('/api/moderation/appeal', { sanction_id: s.id, message: msg });
              await loadMySanctions();
            } catch (err) {
              alert(err.message);
              btn.disabled = false;
            }
          };
          box.appendChild(input);
          box.appendChild(btn);
          row.appendChild(box);
        }
        el.appendChild(row);
      });
    } catch (_) {
      el.innerHTML = '<p class="mc-safety-muted">Could not load Guardian status.</p>';
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('mcDirectReportForm');
    if (form) {
      form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const statusEl = document.getElementById('mcDirectReportStatus');
        const targetType = document.getElementById('mcDirectTargetType').value;
        const targetId = Number(document.getElementById('mcDirectTargetId').value || 0);
        const category = document.getElementById('mcDirectCategory').value;
        const details = document.getElementById('mcDirectDetails').value.trim();
        if (!targetId) return;
        statusEl.textContent = 'Submitting to I3 Guardian...';
        try {
          const res = await apiPost('/api/moderation/report', {
            target_type: targetType,
            target_id: targetId,
            category,
            details,
          });
          statusEl.textContent = res.duplicate
            ? 'You already have an open report for this target.'
            : 'Report submitted to I3 Guardian.';
          document.getElementById('mcDirectDetails').value = '';
          await loadMyReports();
        } catch (err) {
          statusEl.textContent = err.message || 'Could not submit report.';
        }
      });
    }
    loadBlockedUsers();
    loadMyReports();
    loadMySanctions();
  });
})();
