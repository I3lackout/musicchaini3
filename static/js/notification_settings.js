(function () {
  "use strict";

  function csrfToken() {
    return (
      document.querySelector('meta[name="csrf-token"]')?.content ||
      document.querySelector('input[name="csrf_token"]')?.value ||
      ""
    );
  }

  function parseDefaults() {
    var el = document.getElementById("notif-curated-defaults");
    if (!el) return {};
    try {
      return JSON.parse(el.textContent || "{}");
    } catch (e) {
      return {};
    }
  }

  function collectPayload(form) {
    var payload = {
      categories: {},
      browser_notifications: !!form.querySelector('[name="browser_notifications"]')?.checked,
      push_notifications: !!form.querySelector('[name="push_notifications"]')?.checked,
      email_newsletter: !!form.querySelector('[name="email_newsletter"]')?.checked,
    };
    form.querySelectorAll("[data-pref-key]").forEach(function (input) {
      payload.categories[input.getAttribute("data-pref-key")] = !!input.checked;
    });
    return payload;
  }

  function setStatus(text, isError) {
    var status = document.getElementById("notif-prefs-status");
    if (!status) return;
    status.textContent = text || "";
    status.classList.toggle("is-error", !!isError);
  }

  function applyDefaults(form, defaults) {
    form.querySelectorAll("[data-pref-key]").forEach(function (input) {
      var key = input.getAttribute("data-pref-key");
      if (Object.prototype.hasOwnProperty.call(defaults, key)) {
        input.checked = !!defaults[key];
      }
    });
  }

  function t(key, fallback) {
    if (window.McSiteI18n && typeof window.McSiteI18n.t === "function") {
      return window.McSiteI18n.t(key, fallback);
    }
    return fallback || key;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("notif-prefs-form");
    if (!form) return;

    var saveUrl = form.getAttribute("data-save-url");
    var defaults = parseDefaults();
    var resetBtn = document.getElementById("notif-prefs-reset");

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        applyDefaults(form, defaults);
        setStatus(t("notif_settings.reset_hint", "Restored curated defaults — click Save to apply."), false);
      });
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      setStatus(t("notif_settings.saving", "Saving…"), false);
      fetch(saveUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        credentials: "same-origin",
        body: JSON.stringify(collectPayload(form)),
      })
        .then(function (res) {
          return res.json().then(function (data) {
            return { ok: res.ok, data: data };
          });
        })
        .then(function (result) {
          if (!result.ok || !result.data.ok) {
            throw new Error(result.data.error || t("notif_settings.save_failed", "Save failed"));
          }
          setStatus(t("notif_settings.saved", "✓ Preferences saved"), false);
        })
        .catch(function (err) {
          setStatus(err.message || t("notif_settings.save_failed", "Save failed"), true);
        });
    });
  });
})();
