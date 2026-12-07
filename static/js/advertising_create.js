document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("adCreateContainer");
  let rewardModes = {};
  if (container && container.dataset.rewardModes) {
    try {
      rewardModes = JSON.parse(container.dataset.rewardModes);
    } catch (err) {
      console.warn("Failed to parse reward modes", err);
    }
  }

  const modeSelect = document.getElementById("rewardModeSelect");
  const defaultModeMeta = { resources: ["mccc"] };
  if (!modeSelect) return;

  const rewardInputs = {
    mccc: document.querySelector('input[name="reward_mccc"]'),
    fuel: document.querySelector('input[name="reward_fuel"]'),
    gas: document.querySelector('input[name="reward_gas"]')
  };

  const budgetInputs = {
    mccc: document.querySelector('input[name="budget_mccc"]'),
    fuel: document.querySelector('input[name="budget_fuel"]'),
    gas: document.querySelector('input[name="budget_gas"]')
  };

  const ensureNumber = (value, fallback = 0) => {
    const parsed = parseFloat(value);
    return Number.isFinite(parsed) ? parsed : fallback;
  };

  const applyMode = (modeKey) => {
    const meta = rewardModes[modeKey] || rewardModes.mccc || defaultModeMeta;
    const active = new Set(meta.resources && meta.resources.length ? meta.resources : ["mccc"]);

    Object.entries(rewardInputs).forEach(([resource, input]) => {
      if (!input) return;
      const shouldEnable = active.has(resource);
      input.disabled = !shouldEnable;
      if (!shouldEnable) input.value = "0";
      else if (ensureNumber(input.value) === 0 && resource === "mccc") input.value = "0.000001";
    });

    Object.entries(budgetInputs).forEach(([resource, input]) => {
      if (!input) return;
      const shouldEnable = active.has(resource);
      input.disabled = !shouldEnable;
      if (!shouldEnable) input.value = "0";
      else if (ensureNumber(input.value) === 0 && resource === "mccc") input.value = "1.0";
    });
  };

  modeSelect.addEventListener("change", (event) => applyMode(event.target.value));
  applyMode(modeSelect.value);

  // ---- Creative inputs ----
  const adTypeSelect = document.querySelector('select[name="ad_type"]');
  const creativeFileInput = document.getElementById("creativeInput");
  const creativeUrlInput = document.getElementById("creativeUrlInput");
  const previewContainer = document.getElementById("creativePreview");
  const previewBody = document.getElementById("creativePreviewBody");

  const isAbsoluteHttp = (u) => /^https?:\/\/\S+/i.test(u);
  const isAllowedRelative = (u) =>
    /^\/advertising\/media\/[\w.-]+\.(mp3|m4a|wav|ogg|opus|mp4|webm|mov|mkv|avi|gif|png|jpg|jpeg|webp)$/i.test(u);
  const toAbsolute = (u) =>
    isAbsoluteHttp(u) ? u : new URL(u, window.location.origin).href;

  const hidePreview = () => {
    if (previewContainer) previewContainer.hidden = true;
    if (previewBody) previewBody.innerHTML = `<span class="text-muted">No preview yet.</span>`;
  };

  const renderPreview = (type, src) => {
    if (!previewContainer || !previewBody || !src) return hidePreview();
    previewContainer.hidden = false;
    previewBody.innerHTML = "";

    let el;
    const t = (type || "").toLowerCase();
    if (t === "audio") {
      el = document.createElement("audio");
      el.controls = true;
      el.className = "w-100";
      el.src = src;
    } else if (t === "banner") {
      el = document.createElement("img");
      el.src = src;
      el.alt = "Banner preview";
      el.className = "img-fluid rounded";
      el.style.maxHeight = "280px";
    } else {
      el = document.createElement("video");
      el.controls = true;
      el.className = "w-100 rounded";
      el.playsInline = true;
      el.src = src;
    }
    previewBody.appendChild(el);
  };

  if (previewContainer && previewBody) hidePreview();

  const applyAdType = (type) => {
    const v = type.toLowerCase();
    if (v === "banner") {
      if (creativeFileInput) creativeFileInput.accept = "image/png,image/jpeg,image/gif,image/webp";
      if (creativeUrlInput) creativeUrlInput.placeholder = "https://example.com/banner.png or /advertising/media/banner.webp";
    } else if (v === "audio") {
      if (creativeFileInput) creativeFileInput.accept = "audio/*";
      if (creativeUrlInput) creativeUrlInput.placeholder = "https://example.com/ad.mp3 or /advertising/media/ad.m4a";
    } else {
      if (creativeFileInput) creativeFileInput.accept = "video/*";
      if (creativeUrlInput) creativeUrlInput.placeholder = "https://example.com/ad.mp4 or /advertising/media/ad.mp4";
    }
  };

  if (adTypeSelect) {
    applyAdType(adTypeSelect.value || "video");
    adTypeSelect.addEventListener("change", (e) => applyAdType(e.target.value));
  }

  // File preview
  if (creativeFileInput) {
    creativeFileInput.addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (!file) return hidePreview();
      const extType = file.type.startsWith("video/")
        ? "video"
        : file.type.startsWith("audio/")
        ? "audio"
        : "banner";
      adTypeSelect.value = extType;
      renderPreview(extType, URL.createObjectURL(file));
    });
  }

  // URL preview (supports relative paths)
  if (creativeUrlInput) {
    creativeUrlInput.addEventListener("input", () => {
      const raw = creativeUrlInput.value.trim();
      if (!raw) return hidePreview();

      if (!isAbsoluteHttp(raw) && !isAllowedRelative(raw)) {
        creativeUrlInput.setCustomValidity("Enter a full URL or a path like /advertising/media/…");
        creativeUrlInput.reportValidity();
        return hidePreview();
      } else {
        creativeUrlInput.setCustomValidity("");
      }

      renderPreview(adTypeSelect?.value || "video", toAbsolute(raw));
    });
  }

  // ---- Import External Media ----
  const importForm = document.getElementById("mediaImportForm");
  const importUrlInput = document.getElementById("mediaImportUrl");
  const importStatus = document.getElementById("mediaImportStatus");
  const titleInput = document.querySelector('input[name="title"]');

  const getCsrfToken = () =>
    document.querySelector('meta[name="csrf-token"]')?.content ||
    document.querySelector('input[name="csrf_token"]')?.value ||
    "";

  if (importForm && importUrlInput && importStatus) {
    importForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const url = importUrlInput.value.trim();
      if (!url) {
        importStatus.textContent = "Please paste a media URL first.";
        importStatus.className = "small text-danger mt-2";
        return;
      }

      importStatus.textContent = "⏳ Converting…";
      importStatus.className = "small text-info mt-2";

      try {
        const response = await fetch("/advertising/import", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken()
          },
          body: JSON.stringify({ url })
        });

        const result = await response.json();
        if (!response.ok) throw new Error(result.error || "Conversion failed.");

        if (creativeUrlInput) {
          creativeUrlInput.value = result.content_url || "";
          creativeUrlInput.dispatchEvent(new Event("input")); // trigger preview + validation
        }

        if (titleInput && !titleInput.value) {
          titleInput.value = result.title || titleInput.value;
        }

        if (adTypeSelect && result.ad_type) {
          adTypeSelect.value = result.ad_type;
          applyAdType(result.ad_type);
        }

        const resolvedHref = toAbsolute(result.content_url);
        const safeHref = /^https?:\/\/|^\//i.test(resolvedHref) ? resolvedHref : "#";
        importStatus.textContent = "✅ Hosted on MusicChain: ";
        const assetLink = document.createElement("a");
        assetLink.href = safeHref;
        assetLink.target = "_blank";
        assetLink.rel = "noopener noreferrer";
        assetLink.textContent = String(result.title || "View Asset");
        importStatus.appendChild(assetLink);
        importStatus.className = "small text-success mt-2";
      } catch (err) {
        importStatus.textContent = `❌ ${err.message}`;
        importStatus.className = "small text-danger mt-2";
      }
    });
  }
});
