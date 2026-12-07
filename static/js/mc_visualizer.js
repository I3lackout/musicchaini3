// mc_visualizer.js
(() => {
  let ctx, analyser, rafId;
  let freq = new Uint8Array(128);
  const mediaAnalysers = new WeakMap();

  function connectElementMedia(el) {
    if (!el) return;
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    ctx ||= new AudioContext();
    if (ctx.state !== "running") {
      // A blocked AudioContext would silence the element if connected immediately.
      ctx.resume().then(() => {
        if (!el.paused && ctx.state === "running") connectElementMedia(el);
      }).catch(() => {});
      return;
    }

    let sourceAnalyser = mediaAnalysers.get(el);
    if (!sourceAnalyser) {
      try {
        if (window.MCAudioNormalizer && typeof window.MCAudioNormalizer.connectMediaElement === "function") {
          const normInfo = window.MCAudioNormalizer.connectMediaElement(ctx, el);
          if (normInfo && normInfo.analyser) {
            sourceAnalyser = normInfo.analyser;
            mediaAnalysers.set(el, sourceAnalyser);
          }
        }
        if (!sourceAnalyser) {
          const source = ctx.createMediaElementSource(el);
          sourceAnalyser = ctx.createAnalyser();
          sourceAnalyser.fftSize = 256;
          sourceAnalyser.smoothingTimeConstant = 0.85;
          source.connect(sourceAnalyser);
          sourceAnalyser.connect(ctx.destination);
          mediaAnalysers.set(el, sourceAnalyser);
        }
      } catch (error) {
        console.warn("[MCVisualizer] Could not attach media:", error);
        return;
      }
    }
    analyser = sourceAnalyser;
    if (freq.length !== analyser.frequencyBinCount) freq = new Uint8Array(analyser.frequencyBinCount);
    if (!rafId) tick();
    return { analyser, freq, audioCtx: ctx };
  }

  function setCubeVars(volume01, bass01) {
    const cubes = document.querySelectorAll("#i3-domino-loader .mc-btn-cube, #mc-nowplaying .mc-btn-cube");
    if (!cubes.length) return;

    cubes.forEach((cube) => {
      cube.style.setProperty("--mcGlow", (volume01 * 14).toFixed(2) + "px");
      cube.style.setProperty("--mcTiltX", ((bass01 - 0.5) * 10).toFixed(2) + "deg");
      cube.style.setProperty("--mcTiltY", ((volume01 - 0.5) * 12).toFixed(2) + "deg");

      cube.querySelectorAll(".mc-viz-bar").forEach((bar, i) => {
        const v = freq[(i * 3) % freq.length] / 255;
        bar.style.transform = `scaleY(${(0.25 + v * 0.75).toFixed(2)})`;
        bar.style.opacity = (0.35 + v * 0.65).toFixed(2);
      });
      cube.querySelectorAll(".mc-viz-wave").forEach(wave => {
        wave.style.opacity = (0.15 + volume01 * 0.65).toFixed(2);
      });
      cube.querySelectorAll(".mc-viz-core").forEach(core => {
        core.style.transform = `translateZ(3px) scale(${(0.85 + volume01 * 0.35).toFixed(2)})`;
        core.style.opacity = (0.35 + volume01 * 0.65).toFixed(2);
      });
    });
  }

  function tick() {
    if (!analyser) {
      rafId = requestAnimationFrame(tick);
      return;
    }

    analyser.getByteFrequencyData(freq);

    let sum = 0;
    for (let i = 0; i < freq.length; i++) sum += freq[i];
    const volume01 = sum / (freq.length * 255);

    let bass = 0;
    for (let i = 0; i < Math.min(12, freq.length); i++) bass += freq[i];
    const bass01 = bass / (Math.min(12, freq.length) * 255);

    setCubeVars(volume01, bass01);
    rafId = requestAnimationFrame(tick);
  }

  function ensureNowPlayingCubeFromButton() {
    const np = document.getElementById("mc-nowplaying");
    if (!np) return;

    const target = np.querySelector(".mc-nowplaying-cube");
    if (target && target.children.length) return;

    const btnCube = document.querySelector("#i3-domino-loader .mc-btn-cube, #mc-loader-btn .mc-btn-cube");
    if (!btnCube) return;

    const clone = btnCube.cloneNode(true);
    clone.classList.add("mc-nowplaying-cube");
    clone.id = "mc-viz-cube";
    if (target) target.replaceWith(clone);
    else np.prepend(clone);
  }

  window.MCVisualizer = {
    attachToMediaElement: connectElementMedia,

    // Expose audio context for resume functionality
    get audioCtx() {
      return ctx;
    },

    setPaused(isPaused) {
      const np = document.getElementById("mc-nowplaying");
      if (!np) return;
      np.classList.toggle("is-paused", !!isPaused);
      // Do NOT stop raf on pause; keep drawing (freq will become low/zero)
    },

    showNowPlaying(title, artist) {
      const np = document.getElementById("mc-nowplaying");
      if (!np) return;

      document.getElementById("mc-np-title") && (document.getElementById("mc-np-title").textContent = title || "");
      document.getElementById("mc-np-artist") && (document.getElementById("mc-np-artist").textContent = artist || "");

      np.classList.add("visible");
      ensureNowPlayingCubeFromButton();
      if (!rafId) tick();
    },

    hideNowPlaying() {
      const np = document.getElementById("mc-nowplaying");
      if (!np) return;
      np.classList.remove("visible");
    },

    stop() {
      if (rafId) cancelAnimationFrame(rafId);
      rafId = null;
    },

    _getAnalyserState() {
      return { analyser: analyser || null, freq, audioCtx: ctx };
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener('DOMContentLoaded', ensureNowPlayingCubeFromButton);
  } else {
    ensureNowPlayingCubeFromButton();
  }
})();
