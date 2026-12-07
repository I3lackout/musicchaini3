// mc_viz_overlay.js - Unified Visualizer + Relations Overlay
(() => {
  const overlay = document.getElementById("mc-viz-overlay");
  const panel   = document.getElementById("mc-viz-panel");
  const closeBtn= document.getElementById("mc-viz-close");
  const sideBtn = document.getElementById("mc-viz-side");
  const modeBtn = document.getElementById("mc-viz-mode");
  const subEl   = document.getElementById("mc-viz-sub");

  const canvas  = document.getElementById("mc-viz-canvas");
  const g = canvas?.getContext("2d", { alpha: true });

  const relList   = document.getElementById("mc-rel-list");
  const relSumm   = document.getElementById("mc-rel-summary");

  if (!overlay || !panel || !canvas || !g || overlay.dataset.vizInitialized) return;
  overlay.dataset.vizInitialized = "true";

  // ========== WebAudio state (shared) ==========
  let rafId    = null;

  const freq = new Uint8Array(256);
  let mode = "bars"; // bars | lines

  let activeMedia = null;
  let activeState = null;
  let activeTrackId = null;
  let announcedTrack = null;

  document.addEventListener("trackPlaying", event => {
    announcedTrack = event.detail;
  });

  function playingMedia() {
    const libraryMedia = window.MCLibraryPlayer?.getPlayingMedia?.();
    if (libraryMedia) return libraryMedia;
    return Array.from(document.querySelectorAll("audio, video"))
      .find(el => !el.paused && !el.ended && !el.muted) || null;
  }

  function getAnalyserState() {
    const live = playingMedia();
    if (live !== activeMedia) {
      activeMedia = live;
      activeState = live ? window.MCVisualizer?.attachToMediaElement(live) : null;
    }
    const isMini = live?.id === "mc-global-audio";
    const miniTrack = isMini ? window.MCGlobalPlayer?.currentTrack : null;
    const trackId = String(miniTrack?.id ?? live?.dataset?.trackId ?? "");
    const matchingAnnouncement = trackId && String(announcedTrack?.id) === trackId ? announcedTrack : null;
    const track = isMini ? miniTrack : live && (
      matchingAnnouncement || window.appData?.playlist?.find(item => String(item.id) === trackId)
    );
    const title = track?.title || track?.trackname;
    const creator = track?.artist || track?.artistname || track?.creator;
    const subtitle = live ? [title, creator].filter(Boolean).join(" — ") : "";
    if (subEl && subEl.textContent !== subtitle) subEl.textContent = subtitle;
    if (trackId !== activeTrackId) {
      activeTrackId = trackId;
      loadRelations(trackId);
    }
    return activeState || { analyser: null, freq };
  }

  // ========== Canvas drawing ==========
  const pixelRatioScale = 1.3;
  const minSpectrumRowHeight = 13.5;

  function resizeCanvas() {
    const dpr = Math.max(1, window.devicePixelRatio || 1) * pixelRatioScale;
    const bounds = canvas.getBoundingClientRect();
    const width = Math.max(1, bounds.width);
    const height = Math.max(1, bounds.height);
    const w = Math.round(width * dpr);
    const h = Math.round(height * dpr);
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    g.setTransform(w / width, 0, 0, h / height, 0, 0);
    return { width, height };
  }

  function draw() {
    const st = getAnalyserState();
    const { width: W, height: H } = resizeCanvas();
    g.clearRect(0, 0, W, H);

    // scanlines
    g.globalAlpha = 0.08;
    const step = Math.max(2, Math.floor(H / 90));
    for (let y = 0; y < H; y += step) g.fillRect(0, y, W, 1);
    g.globalAlpha = 1;

    if (!st?.analyser) {
      g.globalAlpha = 0.85;
      g.fillStyle = "rgba(255,255,255,0.9)";
      g.font = `${Math.max(14, Math.floor(H/28))}px system-ui, -apple-system, Segoe UI, Roboto`;
      g.fillText("Play a track to visualize.", Math.floor(W*0.06), Math.floor(H*0.14));
      g.globalAlpha = 1;
      rafId = requestAnimationFrame(draw);
      return;
    }

    st.analyser.getByteFrequencyData(st.freq);

    g.fillStyle = "#ff8c00";
    g.strokeStyle = "#00e5ff";
    const bins = st.freq.length;
    const padX = Math.floor(W * 0.04);
    const padY = Math.floor(H * 0.03);
    const usableW = W - padX * 2;
    const usableH = H - padY * 2;

    // Track-card style: vertical bars rise from the bottom (where the mode
    // controls sit) and read left-to-right from bass to highs.
    const activeBins = Math.max(1, bins - 6);
    const barWidth = 6;
    const barGap = 3;
    const barCount = Math.max(3, Math.min(activeBins, Math.floor(usableW / (barWidth + barGap))));
    const barStep = usableW / barCount;
    const levels = Array.from({ length: barCount }, (_, index) => {
      const firstBin = Math.floor(index * activeBins / barCount);
      const endBin = Math.max(firstBin + 1, Math.floor((index + 1) * activeBins / barCount));
      let peak = 0;
      for (let bin = firstBin; bin < endBin && bin < activeBins; bin++) {
        peak = Math.max(peak, st.freq[bin]);
      }
      return peak / 255;
    });

    const baseY = H - padY;
    if (mode === "lines") {
      g.globalAlpha = 0.9;
      g.lineWidth = Math.max(3, Math.min(6, barStep * 0.38));
      g.beginPath();
      for (let index = 0; index < barCount; index++) {
        const strength = Math.min(1, levels[index] * (1.25 - (index / barCount) * 0.4));
        const x = padX + index * barStep + barStep / 2;
        const y = baseY - Math.max(4, strength * usableH);
        if (index === 0) g.moveTo(x, y);
        else g.lineTo(x, y);
      }
      g.stroke();
      g.globalAlpha = 1;
    } else {
      for (let index = 0; index < barCount; index++) {
        const strength = Math.min(1, levels[index] * (1.25 - (index / barCount) * 0.4));
        const barHeight = Math.max(4, strength * usableH);
        const x = padX + index * barStep + (barStep - barWidth) / 2;
        const y = baseY - barHeight;

        g.globalAlpha = 0.18 + strength * 0.62;
        g.fillRect(x, y, barWidth, barHeight);

        g.globalAlpha = 0.60 + strength * 0.40;
        g.fillRect(x, y, barWidth, Math.min(5, barHeight));
      }
      g.globalAlpha = 1;
    }

    rafId = requestAnimationFrame(draw);
  }

  // ========== Relations UI ==========
  function esc(s){
    return String(s ?? "").replace(/[&<>"']/g, m => ({
      "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
    }[m]));
  }
  function fmt(n){
    const x = Number(n || 0);
    if (!Number.isFinite(x)) return "0";
    if (Math.abs(x) < 0.0001) return x.toExponential(2);
    return x.toFixed(4);
  }

  async function loadRelations(trackId) {
    if (!relList || !relSumm) return;
    if (!trackId) {
      relSumm.innerHTML = `<div>No active track.</div>`;
      relList.innerHTML = ``;
      return;
    }

    relList.innerHTML = `<div style="opacity:.7;font-size:11px;padding:8px;">Loading relations…</div>`;
    relSumm.innerHTML = `<div style="opacity:.7;">Window: 13d</div>`;

    try {
      const res = await fetch(`/api/track/${trackId}/relations`, { credentials: "same-origin" });
      if (!res.ok) throw new Error("bad status");
      const data = await res.json();

      relSumm.innerHTML = `
        <div class="mc-rel-metric">Window: <b>${data.window_days}d</b></div>
        <div class="mc-rel-metric">This track MCCC: <b>${fmt(data.totals?.mccc)}</b></div>
        <div class="mc-rel-metric">Fuel: <b>${fmt(data.totals?.fuel)}</b> · Gas: <b>${fmt(data.totals?.gas)}</b></div>
      `;

      const items = data.relations || [];
      if (!items.length) {
        relList.innerHTML = `<div style="opacity:.7;font-size:11px;padding:8px;">No relations found yet.</div>`;
        return;
      }

      relList.innerHTML = items.map(r => `
        <div class="mc-rel-card" data-track-id="${r.track_id}">
          <div class="mc-rel-row1">
            <div class="mc-rel-name" title="${esc(r.title)}">${esc(r.title)}</div>
            <div class="mc-rel-tag">${esc(r.relation_type || "REL")}</div>
          </div>

          <div class="mc-rel-row2">
            <div class="mc-rel-metric">Weight: <b>${r.weight ?? ""}</b></div>
            <div class="mc-rel-metric">Creator: <b>${esc(r.creator || "")}</b></div>
            <div class="mc-rel-metric">MCCC: <b>${fmt(r.resources_13d?.mccc)}</b></div>
            <div class="mc-rel-metric">Fuel/Gas: <b>${fmt(r.resources_13d?.fuel)}</b> / <b>${fmt(r.resources_13d?.gas)}</b></div>
          </div>

          <div class="mc-rel-why">${(r.why || []).map(esc).join(" · ")}</div>
        </div>
      `).join("");

      // click relation -> play via your player hook (optional)
      relList.querySelectorAll(".mc-rel-card").forEach(card => {
        card.addEventListener("click", () => {
          const tid = Number(card.dataset.trackId);
          // adapt this to your unified player API:
          window.MCPlayer?.playTrackById?.(tid);

          // refresh sidebar on selection
          setTimeout(() => loadRelations(tid), 250);
        });
      });

    } catch (e) {
      relList.innerHTML = `<div style="opacity:.7;font-size:11px;padding:8px;">Failed to load relations.</div>`;
    }
  }

  // ========== Overlay open/close ==========
  function openOverlay() {
    overlay.classList.add("is-open");
    overlay.setAttribute("aria-hidden", "false");
    activeMedia = undefined;
    activeTrackId = null;
    if (!rafId) rafId = requestAnimationFrame(draw);
  }

  function closeOverlay() {
    overlay.classList.remove("is-open");
    overlay.setAttribute("aria-hidden", "true");
    if (rafId) cancelAnimationFrame(rafId);
    rafId = null;
  }

  // close on click outside panel
  overlay.addEventListener("click", (e) => { if (e.target === overlay) closeOverlay(); });
  closeBtn?.addEventListener("click", closeOverlay);
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && overlay.classList.contains("is-open")) closeOverlay();
  });

  // mode toggle only (side toggle removed)
  modeBtn?.addEventListener("click", () => {
    mode = (mode === "bars") ? "lines" : "bars";
    modeBtn.textContent = mode === "bars" ? "Mode: Bars" : "Mode: Lines";
  });

  // Playback must not open the panel. A click on empty page space was
  // starting or resuming media, and that play event popped the visualizer.

  function isVisibleControl(el) {
    if (!el || !el.getBoundingClientRect) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0) return false;
    if (style.pointerEvents === "none") return false;
    const rect = el.getBoundingClientRect();
    if (rect.width < 8 || rect.height < 8) return false;
    if (rect.width > window.innerWidth * 0.45 || rect.height > window.innerHeight * 0.45) return false;
    const x = ePoint.x;
    const y = ePoint.y;
    return x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom;
  }

  let ePoint = { x: 0, y: 0 };

  // ===== Click to toggle visualizer overlay =====
  document.addEventListener("click", (e) => {
    ePoint = { x: e.clientX, y: e.clientY };

    const hit =
      e.target.closest("#i3-domino-loader.mc-loader-btn") ||
      e.target.closest("button#mc-loader-btn") ||
      e.target.closest("#mc-dock-viz-btn") ||
      e.target.closest("#mc-mini-viz-btn") ||
      e.target.closest("#dp-open-visualizer-btn");

    if (overlay.classList.contains("is-open")) {
      if (hit && isVisibleControl(hit)) {
        e.preventDefault();
        e.stopPropagation();
        closeOverlay();
      }
      return;
    }

    if (e.target.closest(".sidebar-cube")) return;

    if (!hit) return;
    if (!isVisibleControl(hit)) return;

    e.preventDefault();
    e.stopPropagation();
    openOverlay(hit);
  });

  
  // Expose minimal API
  window.MCVizOverlay = { open: openOverlay, close: closeOverlay, loadRelations };
})();
