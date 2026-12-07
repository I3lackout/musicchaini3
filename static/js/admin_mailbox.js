(function () {
  "use strict";

  function csrfToken() {
    return (
      document.querySelector('meta[name="csrf-token"]')?.content ||
      document.querySelector('input[name="csrf_token"]')?.value ||
      ""
    );
  }

  document.addEventListener("DOMContentLoaded", function () {
    var root = document.getElementById("admin-mailbox");
    if (!root) return;

    var listUrl = root.getAttribute("data-list-url");
    var detailTemplate = root.getAttribute("data-detail-url");
    var sendUrl = root.getAttribute("data-send-url");
    var syncUrl = root.getAttribute("data-sync-url");
    var newsletterStatsUrl = root.getAttribute("data-newsletter-stats-url");
    var newsletterSendUrl = root.getAttribute("data-newsletter-send-url");
    var listEl = document.getElementById("admin-mailbox-list");
    var detailEl = document.getElementById("admin-mailbox-detail");
    var mailboxSelect = document.getElementById("admin-mailbox-select");
    var direction = "inbound";
    var activeId = null;
    var replyToId = null;

    function detailUrl(id) {
      return detailTemplate.replace("/0", "/" + id);
    }

    function loadList() {
      if (!listUrl) return;
      var params = new URLSearchParams({
        direction: direction,
        mailbox: mailboxSelect ? mailboxSelect.value : "",
        limit: "60",
      });
      fetch(listUrl + "?" + params.toString(), { credentials: "same-origin" })
        .then(function (res) {
          return res.json();
        })
        .then(function (data) {
          renderList(data.messages || []);
        })
        .catch(function () {
          if (listEl) listEl.innerHTML = "<li>Could not load messages.</li>";
        });
    }

    function escHtml(value) {
      return window.escapeHtml ? window.escapeHtml(value) : String(value ?? '');
    }

    function renderList(messages) {
      if (!listEl) return;
      listEl.innerHTML = "";
      if (!messages.length) {
        listEl.innerHTML = '<li class="admin-mailbox-empty">No messages.</li>';
        return;
      }
      messages.forEach(function (msg) {
        var li = document.createElement("li");
        li.className = "admin-mailbox-item" + (msg.is_read === false ? " unread" : "");
        if (msg.id === activeId) li.classList.add("is-active");
        li.innerHTML =
          "<strong>" +
          escHtml(msg.subject || "(no subject)") +
          "</strong>" +
          '<div class="admin-mailbox-item-meta">' +
          escHtml(direction === "inbound" ? msg.from_address : (msg.to_addresses || []).join(", ")) +
          " · " +
          escHtml(msg.created_at || "") +
          "</div>";
        li.addEventListener("click", function () {
          activeId = msg.id;
          loadDetail(msg.id);
          loadList();
        });
        listEl.appendChild(li);
      });
    }

    function loadDetail(id) {
      fetch(detailUrl(id), { credentials: "same-origin" })
        .then(function (res) {
          return res.json();
        })
        .then(function (msg) {
          renderDetail(msg);
        });
    }

    function renderDetail(msg) {
      if (!detailEl) return;
      var esc = window.escapeHtml || function (v) { return String(v ?? ""); };
      var toLine = (msg.to_addresses || []).join(", ");
      detailEl.innerHTML =
        "<h2>" +
        esc(msg.subject || "(no subject)") +
        "</h2>" +
        '<div class="admin-mailbox-meta">' +
        "<div><strong>From:</strong> " +
        esc(msg.from_address) +
        "</div>" +
        "<div><strong>To:</strong> " +
        esc(toLine) +
        "</div>" +
        "<div><strong>Mailbox:</strong> " +
        esc(msg.mailbox_address) +
        " · " +
        esc(msg.direction) +
        " · " +
        esc(msg.provider) +
        "</div>" +
        "<div><strong>When:</strong> " +
        esc(msg.created_at || "") +
        "</div>" +
        "</div>" +
        '<pre class="admin-mailbox-body"></pre>' +
        (msg.direction === "inbound"
          ? '<button type="button" class="admin-mailbox-btn admin-mailbox-btn-primary" id="admin-mailbox-reply">Reply</button>'
          : "");

      var bodyPre = detailEl.querySelector(".admin-mailbox-body");
      if (bodyPre) {
        bodyPre.textContent = msg.body_text || msg.preview || "";
      }

      var replyBtn = document.getElementById("admin-mailbox-reply");
      if (replyBtn) {
        replyBtn.addEventListener("click", function () {
          openCompose({
            to: msg.from_address,
            subject: msg.subject && !/^re:/i.test(msg.subject) ? "Re: " + msg.subject : msg.subject,
            reply_to_id: msg.id,
          });
        });
      }
    }

    function openCompose(opts) {
      opts = opts || {};
      replyToId = opts.reply_to_id || null;
      document.getElementById("compose-to").value = opts.to || "";
      document.getElementById("compose-subject").value = opts.subject || "";
      document.getElementById("compose-body").value = opts.body || "";
      document.getElementById("admin-mailbox-compose-modal").hidden = false;
    }

    function closeCompose() {
      document.getElementById("admin-mailbox-compose-modal").hidden = true;
      replyToId = null;
    }

    document.querySelectorAll(".admin-mailbox-tab").forEach(function (tab) {
      tab.addEventListener("click", function () {
        document.querySelectorAll(".admin-mailbox-tab").forEach(function (t) {
          t.classList.remove("is-active");
        });
        tab.classList.add("is-active");
        direction = tab.getAttribute("data-direction") || "inbound";
        activeId = null;
        if (detailEl) {
          detailEl.innerHTML = '<p class="admin-mailbox-empty">Select a message.</p>';
        }
        loadList();
      });
    });

    if (mailboxSelect) {
      mailboxSelect.addEventListener("change", loadList);
    }

    function closeNewsletter() {
      var modal = document.getElementById("admin-mailbox-newsletter-modal");
      if (modal) modal.hidden = true;
    }

    function loadNewsletterStats() {
      var statsEl = document.getElementById("newsletter-stats");
      if (!newsletterStatsUrl || !statsEl) return;
      fetch(newsletterStatsUrl, { credentials: "same-origin" })
        .then(function (res) {
          return res.json();
        })
        .then(function (data) {
          statsEl.textContent =
            (data.total_recipients || 0) +
            " recipients (" +
            (data.user_opt_in || 0) +
            " users · " +
            (data.external_subscribers || 0) +
            " blog/API)";
        })
        .catch(function () {
          statsEl.textContent = "Could not load subscriber count.";
        });
    }

    function openNewsletter() {
      document.getElementById("admin-mailbox-newsletter-modal").hidden = false;
      loadNewsletterStats();
    }

    function sendNewsletter(testOnly) {
      var statusEl = document.getElementById("newsletter-status");
      var payload = {
        subject: document.getElementById("newsletter-subject").value,
        body: document.getElementById("newsletter-body").value,
      };
      var testTo = document.getElementById("newsletter-test-to").value;
      if (testOnly && testTo) {
        payload.test_to = testTo;
      } else if (testOnly && !testTo) {
        if (statusEl) {
          statusEl.hidden = false;
          statusEl.textContent = "Enter a test email address first.";
        }
        return;
      }
      if (!newsletterSendUrl) return;
      fetch(newsletterSendUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        body: JSON.stringify(payload),
      })
        .then(function (res) {
          return res.json().then(function (data) {
            return { ok: res.ok, data: data };
          });
        })
        .then(function (result) {
          if (!statusEl) return;
          statusEl.hidden = false;
          if (result.ok && result.data.test) {
            statusEl.textContent = "Test sent to " + result.data.sent_to + ".";
          } else if (result.ok && result.data.queued) {
            statusEl.textContent =
              "Broadcast queued for " + result.data.recipient_count + " recipients.";
            closeNewsletter();
          } else if (result.ok) {
            statusEl.textContent = "Sent to " + (result.data.sent || 0) + " recipients.";
          } else {
            statusEl.textContent = result.data.error || "Send failed.";
          }
        });
    }

    document.getElementById("admin-mailbox-compose")?.addEventListener("click", function () {
      openCompose({ mailbox: "support" });
    });
    document.getElementById("compose-cancel")?.addEventListener("click", closeCompose);

    document.getElementById("compose-send")?.addEventListener("click", function () {
      var statusEl = document.getElementById("compose-status");
      var payload = {
        to: document.getElementById("compose-to").value,
        mailbox: document.getElementById("compose-mailbox").value,
        subject: document.getElementById("compose-subject").value,
        body: document.getElementById("compose-body").value,
        reply_to_id: replyToId,
      };
      fetch(sendUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        body: JSON.stringify(payload),
      })
        .then(function (res) {
          return res.json().then(function (data) {
            return { ok: res.ok, data: data };
          });
        })
        .then(function (result) {
          if (statusEl) {
            statusEl.hidden = false;
            statusEl.textContent = result.ok
              ? "Sent."
              : result.data.error || "Send failed.";
          }
          if (result.ok) {
            closeCompose();
            direction = "outbound";
            document.querySelectorAll(".admin-mailbox-tab").forEach(function (t) {
              t.classList.toggle("is-active", t.getAttribute("data-direction") === "outbound");
            });
            loadList();
          }
        });
    });

    document.getElementById("admin-mailbox-sync")?.addEventListener("click", function () {
      if (!syncUrl) return;
      fetch(syncUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": csrfToken() },
      })
        .then(function (res) {
          return res.json();
        })
        .then(function (data) {
          alert(
            data.success
              ? "Imported " + (data.imported || 0) + " message(s)."
              : data.error || "Sync failed."
          );
          loadList();
        });
    });

    document.getElementById("admin-mailbox-newsletter")?.addEventListener("click", openNewsletter);
    document.getElementById("newsletter-cancel")?.addEventListener("click", closeNewsletter);
    document.getElementById("newsletter-test-send")?.addEventListener("click", function () {
      sendNewsletter(true);
    });
    document.getElementById("newsletter-broadcast")?.addEventListener("click", function () {
      if (
        !window.confirm(
          "Send this newsletter to all subscribers from newsletter@musicchaini3.com?"
        )
      ) {
        return;
      }
      sendNewsletter(false);
    });

    loadList();
  });
})();
