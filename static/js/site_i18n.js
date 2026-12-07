(function () {
  'use strict';

  var DEFAULT_SCOPE = '#mc-i18n-content';
  var state = {
    locale: 'en',
    chromeLocale: 'en',
    scope: DEFAULT_SCOPE,
    catalog: {},
  };

  function csrfToken() {
    return (
      document.querySelector('meta[name="csrf-token"]')?.content ||
      document.querySelector('input[name="csrf_token"]')?.value ||
      ''
    );
  }

  function scopeRoot(customScope) {
    var sel = customScope || state.scope || DEFAULT_SCOPE;
    return document.querySelector(sel);
  }

  function t(key, fallback, catalog) {
    var bag = catalog || state.catalog || {};
    if (bag[key] != null) return bag[key];
    return fallback || key;
  }

  function formatMsg(text, vars) {
    if (!text || !vars) return text;
    return String(text).replace(/\{(\w+)\}/g, function (_, name) {
      return vars[name] != null ? String(vars[name]) : '{' + name + '}';
    });
  }

  function applyDataI18n(catalog, root) {
    if (!catalog) return;
    var scope = root || document;
    scope.querySelectorAll('[data-i18n]').forEach(function (el) {
      var key = el.getAttribute('data-i18n');
      if (!key || catalog[key] == null) return;
      var text = catalog[key];
      if (/\{[a-zA-Z_]+\}/.test(text)) {
        if (el.dataset.i18nVars) {
          try {
            text = formatMsg(text, JSON.parse(el.dataset.i18nVars));
          } catch (_err) {
            return;
          }
        } else {
          // Server already interpolated — do not clobber with raw placeholders.
          return;
        }
      }
      if (el.dataset.i18nPrefix) {
        el.textContent = el.dataset.i18nPrefix + text;
      } else {
        el.textContent = text;
      }
    });
    scope.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-placeholder');
      if (!key || catalog[key] == null) return;
      el.setAttribute('placeholder', catalog[key]);
    });
    scope.querySelectorAll('[data-i18n-aria]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-aria');
      if (!key || catalog[key] == null) return;
      el.setAttribute('aria-label', catalog[key]);
    });
  }

  function syncContentLang(locale) {
    var root = scopeRoot();
    if (root) {
      root.setAttribute('lang', locale || state.locale || 'en');
    }
  }

  function applyLocalePayload(payload) {
    if (!payload) return;
    if (payload.locale) state.locale = payload.locale;
    if (payload.chrome_locale) state.chromeLocale = payload.chrome_locale;
    if (payload.scope) state.scope = payload.scope;
    if (payload.messages) state.catalog = payload.messages;
    syncContentLang(state.locale);
    applyDataI18n(state.catalog);
    document.dispatchEvent(
      new CustomEvent('mc:locale-changed', {
        detail: {
          locale: state.locale,
          catalog: state.catalog,
        },
      })
    );
  }

  function showSavedToast(messageKey) {
    var msg = t(messageKey || 'lang.content_saved', 'Content language updated.');
    if (typeof window.KAI_TOAST === 'function') {
      window.KAI_TOAST(msg, 'success');
    }
  }

  function setLocale(locale) {
    var token = csrfToken();
    return fetch('/api/i18n/locale', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
        'X-CSRFToken': token || '',
        'X-Requested-With': 'XMLHttpRequest',
      },
      credentials: 'same-origin',
      body: JSON.stringify({ locale: locale }),
    })
      .then(function (res) {
        return res.json().then(function (data) {
          return { ok: res.ok, data: data };
        });
      })
      .then(function (result) {
        if (result.ok && result.data && result.data.success) {
          applyLocalePayload({
            locale: result.data.locale,
            scope: result.data.scope || state.scope,
            messages: result.data.messages || state.catalog,
          });
          document.querySelectorAll('#mc-lang-select').forEach(function (select) {
            select.value = result.data.locale;
          });
          showSavedToast(result.data.message_key);
          window.setTimeout(function () {
            window.location.reload();
          }, 400);
          return result.data;
        }
        var msg =
          (result.data && (result.data.error || result.data.message)) ||
          t('lang.change_error', 'Could not change language.');
        mcToast(msg, 'error');
      })
      .catch(function () {
        mcToast(t('lang.change_error', 'Could not change language.'), 'error');
      });
  }

  function wireSwitcher(root) {
    var scope = root || document;
    scope.querySelectorAll('#mc-lang-select').forEach(function (select) {
      if (select.dataset.bound === '1') return;
      select.dataset.bound = '1';
      select.addEventListener('change', function () {
        setLocale(select.value);
      });
    });
  }

  function dismissToast(el) {
    if (!el) return;
    el.classList.remove('mc-lang-login-toast-visible');
    window.setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 280);
  }

  function showLoginLanguageToast(payload) {
    if (!payload || !payload.login_toast) return;
    if (
      document.body.classList.contains('mc-mobile-web') ||
      document.documentElement.classList.contains('mc-mobile-web')
    ) {
      return;
    }

    var host = document.getElementById('kai-toast-host');
    if (!host || host.querySelector('.mc-lang-login-toast')) return;

    var catalog = payload.messages || state.catalog || {};
    var locales = payload.supported_locales || [];
    var current = payload.locale || state.locale || 'en';
    var currentLabel = current;
    locales.forEach(function (row) {
      if (row.code === current) currentLabel = row.label;
    });

    var toast = document.createElement('div');
    toast.className = 'kai-toast-system mc-lang-login-toast';
    toast.setAttribute('role', 'dialog');
    toast.setAttribute('aria-live', 'polite');

    var title = document.createElement('strong');
    title.textContent = t('lang.login_toast_title', 'Content language', catalog);
    toast.appendChild(title);

    var body = document.createElement('p');
    body.className = 'kai-toast-body';
    var lead = t(
      'lang.login_toast_lead',
      'Page content is shown in {language}.',
      catalog
    ).replace('{language}', currentLabel);
    body.textContent = lead;
    toast.appendChild(body);

    var sub = document.createElement('p');
    sub.className = 'kai-toast-sub';
    sub.textContent = t(
      'lang.login_toast_hint',
      'Navigation, footer, and page content follow your choice. Saved for next time.',
      catalog
    );
    toast.appendChild(sub);

    var row = document.createElement('div');
    row.className = 'mc-lang-login-toast-row';

    var select = document.createElement('select');
    select.className = 'mc-lang-select mc-lang-login-toast-select';
    select.setAttribute('aria-label', t('lang.label', 'Language', catalog));
    locales.forEach(function (item) {
      var opt = document.createElement('option');
      opt.value = item.code;
      opt.textContent = item.label;
      if (item.code === current) opt.selected = true;
      select.appendChild(opt);
    });
    select.addEventListener('change', function () {
      setLocale(select.value);
    });
    row.appendChild(select);

    var dismiss = document.createElement('button');
    dismiss.type = 'button';
    dismiss.className = 'mc-lang-login-toast-dismiss';
    dismiss.textContent = t('lang.login_toast_dismiss', 'Got it', catalog);
    dismiss.addEventListener('click', function () {
      dismissToast(toast);
    });
    row.appendChild(dismiss);
    toast.appendChild(row);

    var settings = document.createElement('a');
    settings.href = '/settings';
    settings.className = 'kai-toast-link';
    settings.textContent = t(
      'lang.login_toast_settings',
      'More in Settings',
      catalog
    );
    toast.appendChild(settings);

    host.appendChild(toast);
    requestAnimationFrame(function () {
      toast.classList.add('mc-lang-login-toast-visible');
    });

    window.setTimeout(function () {
      dismissToast(toast);
    }, 14000);
  }

  function mcToast(message, category) {
    var text =
      typeof message === 'string' && state.catalog[message]
        ? t(message, message)
        : message;
    if (typeof window.KAI_TOAST === 'function') {
      window.KAI_TOAST(text, category || 'info');
      return;
    }
    window.alert(text);
  }

  function mcAlert(message, fallback) {
    var text = t(message, fallback || message);
    window.alert(text);
  }

  document.addEventListener('DOMContentLoaded', function () {
    var boot = document.getElementById('mc-i18n-bootstrap');
    var payload = null;
    if (boot) {
      try {
        payload = JSON.parse(boot.textContent || '{}');
        applyLocalePayload(payload);
      } catch (_e) {
        /* ignore */
      }
    }
    document.documentElement.lang = state.chromeLocale || 'en';
    wireSwitcher();
    if (payload) {
      showLoginLanguageToast(payload);
    }
  });

  window.McSiteI18n = {
    t: t,
    formatMsg: formatMsg,
    setLocale: setLocale,
    applyDataI18n: applyDataI18n,
    applyLocalePayload: applyLocalePayload,
    showLoginLanguageToast: showLoginLanguageToast,
    toast: mcToast,
    alert: mcAlert,
    get locale() {
      return state.locale;
    },
    get catalog() {
      return state.catalog;
    },
  };
})();
