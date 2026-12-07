(function (window) {
  "use strict";

  function escapeHtml(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function truncHash(h, head, tail) {
    if (!h) return "—";
    var s = String(h);
    var a = head || 10;
    var b = tail || 8;
    if (s.length <= a + b + 3) return s;
    return s.slice(0, a) + "…" + s.slice(-b);
  }

  function showToast(message) {
    var toast = document.getElementById("pe-toast");
    if (!toast) return;
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(toast._timer);
    toast._timer = setTimeout(function () {
      toast.hidden = true;
    }, 2200);
  }

  function copyText(text) {
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        function () {
          showToast("Copied to clipboard");
        },
        function () {
          fallbackCopy(text);
        }
      );
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast("Copied to clipboard");
    } catch (e) {
      showToast("Copy failed");
    }
    document.body.removeChild(ta);
  }

  function renderCopyableHash(hash, head, tail) {
    if (!hash) return '<span class="pe-muted">—</span>';
    var full = String(hash);
    var shortVal = truncHash(full, head, tail);
    return (
      '<span class="pe-hash-wrap">' +
      '<code class="pe-hash" title="' +
      escapeHtml(full) +
      '">' +
      escapeHtml(shortVal) +
      "</code>" +
      '<button type="button" class="pe-copy-btn" data-copy-value="' +
      escapeHtml(full) +
      '" title="Copy full hash">Copy</button>' +
      "</span>"
    );
  }

  function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.content) return meta.content;
    var hidden = document.querySelector('input[name="csrf_token"]');
    return hidden ? hidden.value : "";
  }

  async function fetchJson(url, options) {
    var opts = Object.assign({}, options || {});
    var headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
    if (opts.method && opts.method.toUpperCase() !== "GET") {
      var token = getCsrfToken();
      if (!token) {
        try {
          var tRes = await fetch("/get-csrf-token", { credentials: "same-origin" });
          if (tRes.ok) {
            var tData = await tRes.json();
            token = tData.csrf_token || "";
          }
        } catch (e) {
          // ignore
        }
      }
      if (token) headers["X-CSRFToken"] = token;
      if (opts.body && !headers["Content-Type"]) {
        headers["Content-Type"] = "application/json";
      }
    }
    opts.headers = headers;
    opts.credentials = opts.credentials || "same-origin";

    var res = await fetch(url, opts);
    var data = null;
    try {
      data = await res.json();
    } catch (e) {
      data = { success: false, error: "Invalid JSON response (HTTP " + res.status + ")" };
    }
    if (!res.ok && data && typeof data === "object" && data.success === undefined) {
      data.success = false;
    }
    return { ok: res.ok, status: res.status, data: data };
  }

  function setBanner(el, kind, html) {
    if (!el) return;
    el.className = "pe-banner pe-banner-" + kind;
    el.innerHTML =
      '<span class="pe-status-dot" aria-hidden="true"></span>' +
      '<div class="pe-banner-text">' +
      html +
      "</div>";
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-copy-value]");
    if (btn) {
      copyText(btn.getAttribute("data-copy-value"));
      return;
    }
    var targetBtn = ev.target.closest("[data-copy-target]");
    if (targetBtn) {
      var target = document.getElementById(targetBtn.getAttribute("data-copy-target"));
      if (target) copyText(target.textContent || "");
    }
  });

  window.PE = {
    escapeHtml: escapeHtml,
    truncHash: truncHash,
    showToast: showToast,
    copyText: copyText,
    renderCopyableHash: renderCopyableHash,
    fetchJson: fetchJson,
    setBanner: setBanner,
  };
})(window);
