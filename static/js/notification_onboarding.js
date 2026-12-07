(function () {
  "use strict";

  function csrfToken() {
    return (
      document.querySelector('meta[name="csrf-token"]')?.content ||
      document.querySelector('input[name="csrf_token"]')?.value ||
      ""
    );
  }

  function hideOverlay() {
    var overlay = document.getElementById("notif-onboard-overlay");
    if (overlay) overlay.hidden = true;
  }

  document.addEventListener("DOMContentLoaded", function () {
    var overlay = document.getElementById("notif-onboard-overlay");
    if (!overlay) return;

    var prefsUrl = overlay.getAttribute("data-prefs-url");
    var saveUrl = overlay.getAttribute("data-save-url");
    if (!prefsUrl || !saveUrl) return;

    function tryShowNotificationOnboarding() {
      fetch(prefsUrl, { credentials: "same-origin" })
        .then(function (res) {
          return res.json();
        })
        .then(function (prefs) {
          if (prefs && prefs.onboarding_completed) return;
          overlay.hidden = false;
        })
        .catch(function () {
          /* no modal on API failure */
        });
    }

    document.addEventListener(
      "freebie-tutorial-closed",
      tryShowNotificationOnboarding,
      { once: true }
    );

    var enableBtn = document.getElementById("notif-onboard-enable");
    var skipBtn = document.getElementById("notif-onboard-skip");

    function saveOnboarding(completeOnly) {
      var payload = {
        complete_onboarding: true,
        browser_notifications: !!document.getElementById("notif-onboard-browser")?.checked,
        push_notifications: !!document.getElementById("notif-onboard-push")?.checked,
        email_newsletter: !!document.getElementById("notif-onboard-email")?.checked,
      };
      if (completeOnly) {
        payload.browser_notifications = false;
        payload.push_notifications = false;
        payload.email_newsletter = false;
      }
      return fetch(saveUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        credentials: "same-origin",
        body: JSON.stringify(payload),
      }).finally(hideOverlay);
    }

    if (enableBtn) {
      enableBtn.addEventListener("click", function () {
        saveOnboarding(false);
      });
    }
    if (skipBtn) {
      skipBtn.addEventListener("click", function () {
        saveOnboarding(true);
      });
    }
  });
})();
