(function () {
  "use strict";

  var SESSION_SKIP_KEY = "mc_continuity_restore_skipped";

  function csrfToken() {
    return (
      document.querySelector('meta[name="csrf-token"]')?.content ||
      document.querySelector('input[name="csrf_token"]')?.value ||
      ""
    );
  }

  function overlayEl() {
    return document.getElementById("continuity-restore-overlay");
  }

  function dispatchClosed() {
    document.dispatchEvent(new CustomEvent("continuity-restore-closed"));
  }

  function hideOverlay() {
    var overlay = overlayEl();
    if (overlay) overlay.hidden = true;
    dispatchClosed();
  }

  function sessionSkipped() {
    try {
      return sessionStorage.getItem(SESSION_SKIP_KEY) === "1";
    } catch (e) {
      return false;
    }
  }

  function markSessionSkipped() {
    try {
      sessionStorage.setItem(SESSION_SKIP_KEY, "1");
    } catch (e) {
      /* ignore */
    }
  }

  function showStep(step) {
    var claim = document.getElementById("continuity-restore-step-claim");
    var invite = document.getElementById("continuity-restore-step-invite");
    if (claim) claim.hidden = step !== "claim";
    if (invite) invite.hidden = step !== "invite";
  }

  function needsInvitePrompt(data) {
    var prompt = (data && data.invite_prompt) || {};
    return !!(data && (data.needs_invite_prompt || prompt.show_invite_prompt));
  }

  function shouldShowModal(data) {
    if (!data) return false;
    return !!(
      data.show_restore ||
      data.show_claim_upgrade ||
      data.show_continuity_modal ||
      needsInvitePrompt(data)
    );
  }

  function configureClaimStep(data) {
    var note = document.getElementById("continuity-restore-claim-note");
    var btn = document.getElementById("continuity-restore-apply");
    var freebie = (data && data.new_era_freebie) || {};

    if (data && data.show_claim_upgrade && !data.show_restore) {
      if (note) {
        note.textContent =
          "Your pre-reset balances are already back. Claim the new-era freebie pack: " +
          (freebie.mccc || "3.1333") +
          " McCC · " +
          (freebie.fuel || "15") +
          " Fuel · " +
          (freebie.gas || "31") +
          " Gas · 130 PIA · 130 TIA.";
      }
      if (btn) btn.textContent = "Claim new-era freebie";
    } else if (note) {
      note.textContent =
        "Your email stays verified. Pre-reset balance is claimed as one amount, plus the new-era pack: " +
        "3.1333 McCC · 15 Fuel · 31 Gas · 130 PIA · 130 TIA.";
      if (btn) btn.textContent = "Claim my balances";
    }
  }

  function renderStatus(data) {
    var overlay = overlayEl();
    if (!overlay) return;

    var lead = document.getElementById("continuity-restore-lead");
    var list = document.getElementById("continuity-restore-list");
    var statusEl = document.getElementById("continuity-restore-status");
    var version = data.platform_version_label || data.platform_version || "beta";

    configureClaimStep(data);

    if (lead) {
      lead.textContent =
        "musicchaini3 refreshed — this is now " +
        version +
        ". Claim any pending balances, then link an inviter if you have one.";
    }

    if (list) {
      list.innerHTML = "";
      var lines = data.summary_lines || [];
      if (lines.length) {
        list.hidden = false;
        lines.forEach(function (line) {
          var li = document.createElement("li");
          li.textContent = line;
          list.appendChild(li);
        });
      } else {
        list.hidden = true;
      }
    }

    if (statusEl) {
      if (data.legacy_username) {
        statusEl.hidden = false;
        statusEl.textContent = "Welcome back, " + data.legacy_username + ".";
      } else {
        statusEl.hidden = true;
      }
    }
  }

  function openInviteOnly(data) {
    var overlay = overlayEl();
    if (!overlay || sessionSkipped()) {
      dispatchClosed();
      return;
    }
    renderStatus(data || {});
    var lead = document.getElementById("continuity-restore-lead");
    var prompt = (data && data.invite_prompt) || {};
    if (lead && (data.new_user_invite || prompt.new_user_invite)) {
      lead.textContent =
        "Welcome to MusicChain. Were you invited by a friend? Link them within 72 hours, or grow your own node.";
    }
    showInviteStep({ message: "Were you invited?", invite_prompt: data.invite_prompt || data });
    overlay.hidden = false;
  }

  function openOverlay(data) {
    var overlay = overlayEl();
    if (!overlay || sessionSkipped()) {
      dispatchClosed();
      return;
    }
    renderStatus(data || {});
    if (needsInvitePrompt(data) && !data.show_restore && !data.show_claim_upgrade) {
      showInviteStep({ message: "Were you invited?", invite_prompt: data.invite_prompt || data });
    } else {
      showStep("claim");
    }
    overlay.hidden = false;
  }

  function showInviteStep(result) {
    var hint = document.getElementById("continuity-restore-invite-hint");
    var statusEl = document.getElementById("continuity-restore-status");
    var prompt = (result && result.invite_prompt) || {};
    var hours = prompt.invite_hours_left || 72;

    if (statusEl) {
      statusEl.hidden = false;
      statusEl.textContent = result.message || "Balances claimed.";
    }
    if (hint) {
      hint.hidden = false;
      hint.textContent = "You can link an inviter for the next " + hours + " hours.";
    }
    showStep("invite");
  }

  function shouldAdvanceToInvite(result) {
    var prompt = (result && result.invite_prompt) || {};
    var applied = (result && result.applied) || [];
    return !!(
      prompt.show_invite_prompt ||
      result.needs_invite_prompt ||
      applied.indexOf("invite_window") >= 0
    );
  }

  function restoreNow(btn) {
    var overlay = overlayEl();
    if (!overlay) return;
    var restoreUrl = overlay.getAttribute("data-restore-url");
    if (!restoreUrl) return;

    btn.disabled = true;
    var prior = btn.textContent;
    btn.textContent = "Claiming…";

    fetch(restoreUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
      },
      credentials: "same-origin",
      body: "{}",
    })
      .then(function (res) {
        return res.json().then(function (data) {
          return { ok: res.ok, data: data };
        });
      })
      .then(function (result) {
        btn.disabled = false;
        btn.textContent = prior;
        if (result.ok && result.data && result.data.success) {
          if (shouldAdvanceToInvite(result.data)) {
            showInviteStep(result.data);
            return;
          }
          hideOverlay();
          return;
        }
        window.alert(
          (result.data && (result.data.error || result.data.message)) ||
            "Claim failed. Try again or contact support."
        );
      })
      .catch(function () {
        btn.disabled = false;
        btn.textContent = prior;
        window.alert("Could not claim balances. Please try again.");
      });
  }

  function postInvite(body) {
    var overlay = overlayEl();
    if (!overlay) return Promise.reject();
    var inviteUrl = overlay.getAttribute("data-invite-url");
    return fetch(inviteUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
      },
      credentials: "same-origin",
      body: JSON.stringify(body),
    }).then(function (res) {
      return res.json().then(function (data) {
        return { ok: res.ok, data: data };
      });
    });
  }

  function submitInvite(btn) {
    var input = document.getElementById("continuity-restore-invite-code");
    var code = (input && input.value || "").trim();
    if (!code) {
      window.alert("Enter a username or invite code (e.g. MC-8523B).");
      return;
    }
    btn.disabled = true;
    btn.textContent = "Linking…";
    postInvite({ code: code })
      .then(function (result) {
        btn.disabled = false;
        btn.textContent = "Link my inviter";
        if (result.ok && result.data && result.data.success) {
          var statusEl = document.getElementById("continuity-restore-status");
          if (statusEl) {
            statusEl.textContent = result.data.message || "Inviter linked.";
          }
          setTimeout(hideOverlay, 1800);
          return;
        }
        window.alert((result.data && result.data.error) || "Could not link inviter.");
      })
      .catch(function () {
        btn.disabled = false;
        btn.textContent = "Link my inviter";
        window.alert("Could not link inviter. Try again.");
      });
  }

  function skipInvite(btn) {
    btn.disabled = true;
    postInvite({ skip: true })
      .then(function () {
        hideOverlay();
      })
      .catch(function () {
        btn.disabled = false;
        hideOverlay();
      });
  }

  function parseInitial(overlay) {
    var raw = overlay.getAttribute("data-initial");
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch (e) {
      return null;
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var overlay = overlayEl();
    if (!overlay) {
      dispatchClosed();
      return;
    }

    var statusUrl = overlay.getAttribute("data-status-url");
    var showOnLoad = overlay.getAttribute("data-show-on-load") === "true";
    var initial = parseInitial(overlay);
    var opened = false;

    function maybeOpen(data) {
      if (!shouldShowModal(data) || sessionSkipped()) {
        if (!opened) dispatchClosed();
        return;
      }
      opened = true;
      if (needsInvitePrompt(data) && !data.show_restore && !data.show_claim_upgrade) {
        openInviteOnly(data);
        return;
      }
      openOverlay(data);
    }

    if (showOnLoad && initial && shouldShowModal(initial)) {
      setTimeout(function () {
        maybeOpen(initial);
      }, 250);
    }

    var applyBtn = document.getElementById("continuity-restore-apply");
    var laterBtn = document.getElementById("continuity-restore-later");
    var inviteBtn = document.getElementById("continuity-restore-invite-submit");
    var skipBtn = document.getElementById("continuity-restore-invite-skip");

    if (applyBtn) {
      applyBtn.addEventListener("click", function () {
        restoreNow(applyBtn);
      });
    }
    if (laterBtn) {
      laterBtn.addEventListener("click", function () {
        markSessionSkipped();
        hideOverlay();
      });
    }
    if (inviteBtn) {
      inviteBtn.addEventListener("click", function () {
        submitInvite(inviteBtn);
      });
    }
    if (skipBtn) {
      skipBtn.addEventListener("click", function () {
        skipInvite(skipBtn);
      });
    }

    if (!statusUrl) {
      if (!opened) dispatchClosed();
      return;
    }

    fetch(statusUrl, {
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    })
      .then(function (res) {
        if (!res.ok) throw new Error("status");
        return res.json();
      })
      .then(function (data) {
        maybeOpen(data);
      })
      .catch(function () {
        if (!opened) dispatchClosed();
      });
  });
})();
