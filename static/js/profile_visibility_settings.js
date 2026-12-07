(() => {
  'use strict';

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') || '' : '';
  }

  function initVisibilityPanel(panel) {
    if (!panel || panel.dataset.pvisInit === '1') return;
    panel.dataset.pvisInit = '1';

    const form = panel.querySelector('#pvis-form');
    if (!form) return;

    const apiUrl = panel.dataset.apiUrl || '/api/settings/profile-visibility';
    const statusEl = panel.querySelector('#pvis-status');
    const saveBtn = panel.querySelector('.pvis-save-btn');
    const presets = (() => {
      try {
        return JSON.parse(form.dataset.presets || '{}');
      } catch {
        return {};
      }
    })();

    const roles = ['activist', 'contributor', 'creator'];
    const keys = ['next_tier', 'stage_xp', 'public_economics'];

    function setStatus(message, kind) {
      if (!statusEl) return;
      statusEl.textContent = message || '';
      statusEl.className = 'pvis-status' + (kind ? ` pvis-status--${kind}` : '');
    }

    function getCheckboxes(role) {
      return Array.from(form.querySelectorAll(`input[type="checkbox"][data-pvis-role="${role}"]`));
    }

    function readAudiences() {
      const out = {};
      roles.forEach((role) => {
        out[role] = {};
        keys.forEach((key) => {
          const box = form.querySelector(`input[type="checkbox"][data-pvis-role="${role}"][data-pvis-key="${key}"]`);
          out[role][key] = Boolean(box && box.checked);
        });
      });
      return out;
    }

    function applyAudiences(audiences) {
      if (!audiences || typeof audiences !== 'object') return;
      roles.forEach((role) => {
        const cfg = audiences[role];
        if (!cfg) return;
        keys.forEach((key) => {
          const box = form.querySelector(`input[type="checkbox"][data-pvis-role="${role}"][data-pvis-key="${key}"]`);
          if (box && key in cfg) box.checked = Boolean(cfg[key]);
        });
      });
    }

    function syncPresetCards(selectedMode) {
      form.querySelectorAll('[data-preset-card]').forEach((card) => {
        card.classList.toggle('is-selected', card.dataset.presetCard === selectedMode);
      });
      const radio = form.querySelector(`input[name="general_mode"][value="${selectedMode}"]`);
      if (radio) radio.checked = true;
    }

    function detectMode(audiences) {
      const first = audiences[roles[0]];
      const uniform = roles.every((role) =>
        keys.every((key) => audiences[role][key] === first[key])
      );
      if (uniform) {
        for (const [modeKey, map] of Object.entries(presets)) {
          if (keys.every((key) => Boolean(map[key]) === Boolean(first[key]))) {
            return modeKey;
          }
        }
      }
      return 'custom';
    }

    form.querySelectorAll('input[name="general_mode"]').forEach((radio) => {
      radio.addEventListener('change', () => {
        const mode = radio.value;
        syncPresetCards(mode);
        if (presets[mode]) {
          const preset = presets[mode];
          roles.forEach((role) => {
            keys.forEach((key) => {
              const box = form.querySelector(`input[type="checkbox"][data-pvis-role="${role}"][data-pvis-key="${key}"]`);
              if (box) box.checked = Boolean(preset[key]);
            });
          });
        }
        setStatus('Unsaved changes — click Save Visibility Settings.', 'info');
      });
    });

    form.querySelectorAll('input[type="checkbox"][data-pvis-role]').forEach((box) => {
      box.addEventListener('change', () => {
        const mode = detectMode(readAudiences());
        syncPresetCards(mode);
        setStatus('Unsaved changes — click Save Visibility Settings.', 'info');
      });
    });

    form.querySelectorAll('[data-pvis-mark-all]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const role = btn.dataset.pvisMarkAll;
        getCheckboxes(role).forEach((box) => {
          box.checked = true;
        });
        syncPresetCards(detectMode(readAudiences()));
        setStatus('Unsaved changes — click Save Visibility Settings.', 'info');
      });
    });

    form.querySelectorAll('[data-pvis-demark-all]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const role = btn.dataset.pvisDemarkAll;
        getCheckboxes(role).forEach((box) => {
          box.checked = false;
        });
        syncPresetCards(detectMode(readAudiences()));
        setStatus('Unsaved changes — click Save Visibility Settings.', 'info');
      });
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (saveBtn) saveBtn.disabled = true;
      setStatus('Saving visibility settings…', 'info');

      const selectedRadio = form.querySelector('input[name="general_mode"]:checked');
      const selectedMode = selectedRadio ? selectedRadio.value : 'custom';
      const audiences = readAudiences();
      const applyPreset = Boolean(presets[selectedMode]) && selectedMode === detectMode(audiences);

      try {
        const headers = {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        };
        const csrf = getCsrfToken();
        if (csrf) headers['X-CSRFToken'] = csrf;

        const response = await fetch(apiUrl, {
          method: 'POST',
          credentials: 'same-origin',
          headers,
          body: JSON.stringify({
            general_mode: selectedMode,
            apply_preset: applyPreset,
            audiences,
          }),
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok || data.ok === false) {
          throw new Error(data.error || `Save failed (${response.status})`);
        }
        if (data.audiences) applyAudiences(data.audiences);
        if (data.general_mode) syncPresetCards(data.general_mode);
        setStatus('Saved! Your profile visibility settings are active.', 'success');
      } catch (err) {
        setStatus(err.message || 'Could not save visibility settings.', 'error');
      } finally {
        if (saveBtn) saveBtn.disabled = false;
      }
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('#profile-visibility-settings').forEach(initVisibilityPanel);
  });
})();
