// KAI Flash Messages - extracted from inline script for CSP compliance

window.__KAI_FLASH__ = [];

(function () {
  const PRECISION = 13;
  const RESOURCE_LABELS = [
    ["McCC", "💎"],
    ["FUEL", "⛽"],
    ["GAS", "🛢️"],
    ["ITC", "💠"],
    ["Mc", "🪙"],
  ];
  const CATEGORY_PREFIX = {
    success: "✅",
    error: "❌",
    danger: "❌",
    warning: "⚠️",
    info: "ℹ️",
    notice: "ℹ️",
  };
  const RESOURCE_CONTEXT_RE = /\b(McCC|FUEL|GAS|ITC|Mc)\b/i;
  const NUMERIC_RE = /(?<![\w@./])([+-]?)(\d*\.\d+|\d+)(?![\w@.])/g;
  const EMOJI_PREFIX_RE =
    /^[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE00}-\u{FE0F}\u{200D}]+/u;

  function nearResourceKeyword(text, endIndex) {
    const tail = text.slice(endIndex, endIndex + 12);
    return /^\s*(McCC|FUEL|GAS|ITC|Mc)\b/i.test(tail);
  }

  function shouldFormatNumber(sign, body, start, fullLen, text) {
    if (body.includes(".")) return true;
    if (sign === "+") return true;
    if (sign === "-" && nearResourceKeyword(text, start + fullLen)) return true;
    if (!sign && nearResourceKeyword(text, start + fullLen)) return true;
    return false;
  }

  function formatDecimal(valueStr, sign) {
    const raw = `${sign || ""}${valueStr}`;
    const num = Number(raw);
    if (!Number.isFinite(num)) return `${sign || ""}${valueStr}`;
    const absFormatted = Math.abs(num).toFixed(PRECISION);
    if (num < 0) return `-${absFormatted}`;
    if (sign === "+") return `+${absFormatted}`;
    if (sign === "-") return `-${absFormatted}`;
    return absFormatted;
  }

  function formatNumbers(text) {
    return text.replace(NUMERIC_RE, (full, sign, body, offset) => {
      if (!shouldFormatNumber(sign || "", body, offset, full.length, text)) {
        return full;
      }
      return formatDecimal(body, sign || "");
    });
  }

  function injectResourceEmojis(text) {
    RESOURCE_LABELS.forEach(([label, emoji]) => {
      const escaped = label.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const pattern =
        label === "Mc"
          ? new RegExp(`(?<![\\w])Mc\\b(?!\\s*${emoji})`)
          : new RegExp(`(?<!\\p{Extended_Pictographic})${escaped}(?!\\s*${emoji})`, "gi");
      text = text.replace(pattern, `${emoji} ${label}`);
    });
    return text;
  }

  function formatFlashMessage(msg, category) {
    if (msg == null) return "";
    let text = String(msg);
    if (!text) return text;

    text = formatNumbers(text);
    text = injectResourceEmojis(text);

    const prefix = CATEGORY_PREFIX[String(category || "").toLowerCase()] || "";
    if (prefix && !EMOJI_PREFIX_RE.test(text.trim()) && !text.trim().startsWith(prefix)) {
      text = `${prefix} ${text}`;
    }
    return text;
  }

  window.formatFlashMessage = formatFlashMessage;

  const host = document.getElementById("kai-toast-host");
  if (!host) return;

  function playBrbbb() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.connect(g);
      g.connect(ctx.destination);
      o.frequency.value = 800;
      o.type = "square";
      g.gain.setValueAtTime(0.1, ctx.currentTime);
      g.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.1);
      o.start(ctx.currentTime);
      o.stop(ctx.currentTime + 0.1);
    } catch (e) {}
  }

  function toast(msg, category) {
    const display = formatFlashMessage(msg, category);
    const toastEl = document.createElement("div");
    toastEl.className = "kai-toast";
    toastEl.textContent = display;
    host.appendChild(toastEl);
    playBrbbb();

    toastEl.style.opacity = "0";
    toastEl.style.transform = "translateY(20px)";
    toastEl.style.transition = "all 0.3s ease";

    requestAnimationFrame(() => {
      toastEl.style.opacity = "1";
      toastEl.style.transform = "translateY(0)";
    });

    setTimeout(() => {
      toastEl.style.opacity = "0";
      toastEl.style.transform = "translateY(20px)";
      setTimeout(() => {
        if (host.contains(toastEl)) {
          host.removeChild(toastEl);
        }
      }, 300);
    }, 3000);
  }

  const list = window.__KAI_FLASH__ || [];
  list.forEach((msg) => toast(msg, "kai"));

  window.KAI_TOAST = toast;
})();
