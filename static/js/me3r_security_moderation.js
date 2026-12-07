/* ME3R Security Console: UGC Moderation Reports & I3 Guardian Enforcement */
(function () {
  'use strict';

  function csrf() {
    return document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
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

  async function apiPost(url, body) {
    const res = await fetch(url, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'X-CSRFToken': csrf(),
      },
      body: JSON.stringify(body || {}),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || 'Action failed.');
    }
    return data;
  }

  async function loadReports() {
    const list = document.getElementById('me3rModerationReports');
    const filter = document.getElementById('me3rReportStatusFilter')?.value || 'open';
    if (!list) return;
    list.textContent = 'Loading reports...';
    try {
      const data = await apiGet(`/api/admin/moderation/reports?status=${encodeURIComponent(filter)}`);
      const reports = Array.isArray(data.reports) ? data.reports : [];
      if (!reports.length) {
        list.innerHTML = '<p class="me3r-security-events__empty">No moderation reports matching filter.</p>';
        return;
      }
      list.innerHTML = '';
      reports.forEach((rep) => {
        const card = document.createElement('article');
        card.className = 'me3r-security-event severity-medium';
        card.innerHTML = `
          <div class="me3r-security-event__meta">
            <strong>Report #${esc(rep.id)} · ${esc(rep.target_type)} #${esc(rep.target_id)}</strong>
            <span class="me3r-security-event__badge">${esc(rep.category)} · ${esc(rep.status)}</span>
          </div>
          <p class="me3r-security-event__reason">${esc(rep.details || 'No details provided.')}</p>
          <div class="me3r-security-event__details">
            <span>Reporter: ${esc(rep.reporter_username || ('User #' + rep.reporter_user_id))}</span>
            <span>Target User: ${esc(rep.target_username || (rep.target_user_id ? 'User #' + rep.target_user_id : 'Unknown'))}</span>
            <span>${esc(rep.created_at || '')}</span>
          </div>
        `;
        if (rep.status === 'open') {
          const actions = document.createElement('div');
          actions.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:8px;';

          const dismissBtn = document.createElement('button');
          dismissBtn.type = 'button';
          dismissBtn.className = 'me3r-mod-btn';
          dismissBtn.textContent = 'Dismiss';
          dismissBtn.onclick = async () => {
            await apiPost('/api/admin/moderation/resolve', { report_id: rep.id, action: 'dismiss' });
            await refreshAll();
          };

          const removeBtn = document.createElement('button');
          removeBtn.type = 'button';
          removeBtn.className = 'me3r-mod-btn me3r-mod-btn--warn';
          removeBtn.textContent = 'Remove Content';
          removeBtn.onclick = async () => {
            await apiPost('/api/admin/moderation/resolve', { report_id: rep.id, action: 'remove_content' });
            await refreshAll();
          };

          const sanctionBtn = document.createElement('button');
          sanctionBtn.type = 'button';
          sanctionBtn.className = 'me3r-mod-btn me3r-mod-btn--danger';
          sanctionBtn.textContent = 'Remove + I3 Guardian Cooldown (1h)';
          sanctionBtn.onclick = async () => {
            await apiPost('/api/admin/moderation/resolve', {
              report_id: rep.id,
              action: 'remove_content',
              issue_sanction: true,
              sanction_severity: 'cooldown',
              duration_seconds: 3600,
            });
            await refreshAll();
          };

          actions.appendChild(dismissBtn);
          actions.appendChild(removeBtn);
          actions.appendChild(sanctionBtn);
          card.appendChild(actions);
        }
        list.appendChild(card);
      });
    } catch (_) {
      list.innerHTML = '<p class="me3r-security-events__empty">Could not load moderation reports.</p>';
    }
  }

  async function loadGuardianState() {
    const sanctionsEl = document.getElementById('me3rGuardianSanctions');
    const appealsEl = document.getElementById('me3rGuardianAppeals');
    const auditEl = document.getElementById('me3rGuardianAudit');
    if (!sanctionsEl) return;
    try {
      const data = await apiGet('/api/admin/guardian/sanctions?status=active');
      const sanctions = Array.isArray(data.sanctions) ? data.sanctions : [];
      const appeals = Array.isArray(data.appeals) ? data.appeals : [];
      const audit = Array.isArray(data.audit) ? data.audit : [];

      if (!sanctions.length) {
        sanctionsEl.innerHTML = '<p class="me3r-security-events__empty">No active I3 Guardian sanctions.</p>';
      } else {
        sanctionsEl.innerHTML = '';
        sanctions.forEach((s) => {
          const item = document.createElement('article');
          item.className = 'me3r-security-event severity-high';
          item.innerHTML = `
            <div class="me3r-security-event__meta">
              <strong>Sanction #${esc(s.id)} · ${esc(s.username || ('User #' + s.user_id))}</strong>
              <span class="me3r-security-event__badge">${esc(s.scope)} · ${esc(s.severity)} · ${esc(s.source)}</span>
            </div>
            <p class="me3r-security-event__reason">${esc(s.reason)}</p>
            <div class="me3r-security-event__details">
              <span>Expires: ${esc(s.expires_at || 'Indefinite (admin)')}</span>
            </div>
          `;
          const liftBtn = document.createElement('button');
          liftBtn.type = 'button';
          liftBtn.className = 'me3r-mod-btn';
          liftBtn.style.marginTop = '8px';
          liftBtn.textContent = 'Lift Sanction';
          liftBtn.onclick = async () => {
            await apiPost('/api/admin/guardian/lift', { sanction_id: s.id });
            await refreshAll();
          };
          item.appendChild(liftBtn);
          sanctionsEl.appendChild(item);
        });
      }

      if (appealsEl) {
        if (!appeals.length) {
          appealsEl.innerHTML = '<p class="me3r-security-events__empty">No pending appeals.</p>';
        } else {
          appealsEl.innerHTML = '';
          appeals.forEach((a) => {
            const item = document.createElement('article');
            item.className = 'me3r-security-event severity-medium';
            item.innerHTML = `
              <div class="me3r-security-event__meta">
                <strong>Appeal #${esc(a.id)} (Sanction #${esc(a.sanction_id)}) · ${esc(a.username || ('User #' + a.user_id))}</strong>
              </div>
              <p class="me3r-security-event__reason">${esc(a.message)}</p>
            `;
            const row = document.createElement('div');
            row.style.cssText = 'display:flex;gap:8px;margin-top:8px;';
            const approveBtn = document.createElement('button');
            approveBtn.type = 'button';
            approveBtn.className = 'me3r-mod-btn';
            approveBtn.textContent = 'Approve & Lift';
            approveBtn.onclick = async () => {
              await apiPost('/api/admin/guardian/appeal/review', { appeal_id: a.id, decision: 'approved' });
              await refreshAll();
            };
            const rejectBtn = document.createElement('button');
            rejectBtn.type = 'button';
            rejectBtn.className = 'me3r-mod-btn me3r-mod-btn--danger';
            rejectBtn.textContent = 'Reject';
            rejectBtn.onclick = async () => {
              await apiPost('/api/admin/guardian/appeal/review', { appeal_id: a.id, decision: 'rejected' });
              await refreshAll();
            };
            row.appendChild(approveBtn);
            row.appendChild(rejectBtn);
            item.appendChild(row);
            appealsEl.appendChild(item);
          });
        }
      }

      if (auditEl) {
        if (!audit.length) {
          auditEl.innerHTML = '<p class="me3r-security-events__empty">No Guardian audit events yet.</p>';
        } else {
          auditEl.innerHTML = '';
          audit.slice(0, 20).forEach((au) => {
            const item = document.createElement('article');
            item.className = 'me3r-security-event severity-info';
            item.innerHTML = `
              <div class="me3r-security-event__meta">
                <strong>${esc(au.action)}</strong>
                <span>${esc(au.username || ('User #' + au.user_id))} · ${esc(au.created_at || '')}</span>
              </div>
              <div class="me3r-security-event__details">
                <span>${esc(JSON.stringify(au.details || {}))}</span>
              </div>
            `;
            auditEl.appendChild(item);
          });
        }
      }
    } catch (_) {
      sanctionsEl.innerHTML = '<p class="me3r-security-events__empty">Could not load I3 Guardian state.</p>';
    }
  }

  async function loadCouncilIdeas() {
    const list = document.getElementById('me3rGuardianIdeasList');
    const filter = document.getElementById('me3rIdeaFilter')?.value || 'review';
    if (!list) return;
    list.textContent = 'Loading Council ideas...';
    try {
      const data = await apiGet(`/me3r/api/guardian/ideas?filter=${encodeURIComponent(filter)}`);
      const ideas = Array.isArray(data.ideas) ? data.ideas : [];
      if (!ideas.length) {
        list.innerHTML = '<p class="me3r-security-events__empty">No Council ideas matching filter.</p>';
        return;
      }
      list.innerHTML = '';
      ideas.forEach((idea) => {
        const sevClass = idea.primary_classification === 'ABUSIVE_OR_INJECTION' ? 'severity-critical' : 'severity-medium';
        const card = document.createElement('article');
        card.className = `me3r-security-event ${sevClass}`;
        card.innerHTML = `
          <div class="me3r-security-event__meta">
            <strong>Idea #${esc(idea.id)} · L${esc(idea.level_target)} · ${esc(idea.username)}</strong>
            <span class="me3r-security-event__badge">${esc(idea.workflow_status)} · ${esc(idea.primary_classification)} (${esc(Math.round((idea.ai_confidence || 0) * 100))}%)</span>
          </div>
          <p class="me3r-security-event__reason">${esc(idea.idea_text)}</p>
          <div class="me3r-security-event__details">
            <span>Visibility: ${esc(idea.publication_status)} · Version ${esc(idea.current_version || 1)}</span>
            <span>Mission Eligible: ${idea.mission_eligible ? 'Yes' : 'No'}</span>
            <span>${esc(idea.created_at || '')}</span>
          </div>
        `;
        const row = document.createElement('div');
        row.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;';

        const history = document.createElement('details');
        history.className = 'guardian-history';
        const summary = document.createElement('summary');
        summary.textContent = 'Original versions & decision history';
        history.appendChild(summary);
        const historyBody = document.createElement('div');
        history.appendChild(historyBody);
        let historyLoaded = false;
        history.addEventListener('toggle', async () => {
          if (!history.open || historyLoaded) return;
          historyBody.textContent = 'Loading history…';
          try {
            const response = await fetch(`/on_chain/api/governance/idea/${idea.id}/history`, {credentials: 'include'});
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Could not load history.');
            historyBody.replaceChildren();
            (data.versions || []).forEach((version) => {
              const entry = document.createElement('p');
              entry.textContent = `Version ${version.version_number} · ${version.status} — ${version.idea_text}`;
              historyBody.appendChild(entry);
            });
            (data.decisions || []).forEach((decision) => {
              const entry = document.createElement('p');
              const before = decision.previous?.workflow_status || '';
              const after = decision.new?.workflow_status || '';
              entry.textContent = `${decision.created_at || ''} · ${decision.action} · ${before}${after ? ' → ' + after : ''} · ${decision.reason}`;
              historyBody.appendChild(entry);
            });
            const note = document.createElement('p');
            note.textContent = 'Showing the latest 100 decisions; all versions are retained.';
            historyBody.appendChild(note);
            historyLoaded = true;
          } catch (error) { historyBody.textContent = error.message; }
        });
        card.appendChild(history);
        const reasonLabel = document.createElement('label');
        reasonLabel.className = 'guardian-decision-reason';
        reasonLabel.textContent = 'Decision reason';
        const reason = document.createElement('textarea');
        reason.className = 'me3r-input';
        reason.rows = 2;
        reason.maxLength = 1000;
        reason.placeholder = 'Explain this decision for the audit trail';
        reasonLabel.appendChild(reason);
        card.appendChild(reasonLabel);
        const status = document.createElement('p');
        status.setAttribute('role', 'status');
        status.setAttribute('aria-live', 'polite');
        card.appendChild(status);
        const labels = {'Integrity Check': 'Start integrity check', 'Under Review': 'Review',
          Published: 'Publish', Rejected: 'Reject', Archived: 'Archive'};
        (idea.allowed_transitions || []).forEach((target) => {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'me3r-mod-btn' + (target === 'Rejected' ? ' me3r-mod-btn--danger' : '');
          button.textContent = labels[target] || target;
          button.onclick = async () => {
            if (!reason.value.trim()) {
              status.textContent = 'Enter a decision reason first.';
              reason.focus();
              return;
            }
            row.querySelectorAll('button').forEach((b) => { b.disabled = true; });
            try {
              await apiPost(`/on_chain/api/governance/idea/${idea.id}/moderate`, {
                workflow_status: target,
                expected_workflow_status: idea.workflow_status,
                publication_status: target === 'Published' ? 'published' : 'hidden',
                primary_classification: idea.primary_classification,
                reason: reason.value.trim(),
              });
              await refreshAll();
            } catch (error) {
              status.textContent = error.message;
              row.querySelectorAll('button').forEach((b) => { b.disabled = false; });
            }
          };
          row.appendChild(button);
        });
        card.appendChild(row);
        list.appendChild(card);
      });
    } catch (_) {
      list.innerHTML = '<p class="me3r-security-events__empty">Could not load Council ideas.</p>';
    }
  }

  function wireCloudProbeButtons() {
    const out = document.getElementById('me3rCloudProbeOutput');
    document.querySelectorAll('[data-cloud-probe-mode]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const mode = btn.getAttribute('data-cloud-probe-mode') || 'readiness';
        const signal = btn.getAttribute('data-cloud-probe-signal') || 'normal';
        if (out) out.textContent = `Running WIF probe (${mode} / ${signal}) against musicchain-i3-guardian…`;
        btn.disabled = true;
        try {
          const res = await fetch('/on_chain/api/governance/guardian-cloud-probe', {
            method: 'POST',
            credentials: 'include',
            headers: {
              'Content-Type': 'application/json',
              Accept: 'application/json',
              'X-CSRFToken': csrf(),
            },
            body: JSON.stringify({ mode, signal }),
          });
          const data = await res.json().catch(() => ({}));
          if (out) {
            out.textContent = `HTTP ${res.status} · verified=${data.verified} · outcome=${data.outcome || '—'} · reason=${data.reason || '—'} · authorized=${data.authorized} · enforcement=${data.enforcement} · pii_exported=${data.pii_exported}`;
          }
        } catch (err) {
          if (out) out.textContent = `Probe request failed: ${err?.message || err}`;
        } finally {
          btn.disabled = false;
        }
      });
    });
  }

  function wireQuickSanctionForm() {
    const form = document.getElementById('me3rQuickSanctionForm');
    if (!form) return;
    const statusEl = document.getElementById('me3rQuickSanctionStatus');
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const fd = new FormData(form);
      const userId = parseInt(String(fd.get('user_id') || '0'), 10);
      const scope = String(fd.get('scope') || 'governance');
      const severity = String(fd.get('severity') || 'cooldown');
      const durationRaw = String(fd.get('duration_seconds') || '3600').trim();
      const reason = String(fd.get('reason') || '').trim();
      const payload = {
        user_id: userId,
        scope,
        severity,
        duration_seconds: durationRaw ? parseInt(durationRaw, 10) : 3600,
        reason,
      };
      if (statusEl) statusEl.textContent = 'Submitting sanction…';
      try {
        const res = await apiPost('/api/admin/guardian/sanction', payload);
        if (statusEl) statusEl.textContent = `Sanction #${res.sanction_id || ''} active (${scope} / ${severity}).`;
        form.reset();
        await refreshAll();
      } catch (err) {
        if (statusEl) statusEl.textContent = `Rejected: ${err?.message || err}`;
      }
    });
  }

  async function refreshAll() {
    await Promise.all([loadReports(), loadGuardianState(), loadCouncilIdeas()]);
  }

  document.addEventListener('DOMContentLoaded', () => {
    const filter = document.getElementById('me3rReportStatusFilter');
    if (filter) filter.addEventListener('change', loadReports);
    const ideaFilter = document.getElementById('me3rIdeaFilter');
    if (ideaFilter) ideaFilter.addEventListener('change', loadCouncilIdeas);
    wireCloudProbeButtons();
    wireQuickSanctionForm();
    refreshAll();
  });
})();
