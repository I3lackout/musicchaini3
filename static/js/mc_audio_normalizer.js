/* MusicChain Unified Audio Volume & Loudness Normalizer
 * Ensures identical volume scale, perceptual gain curve, and real-time
 * loudness normalization across both the Mini Media Player and all Library
 * track blocks (WaveSurfer audio, HTML5 video, and fallback audio elements).
 */
(function () {
  'use strict';

  if (window.MCAudioNormalizer) return;

  const STORAGE_KEY = 'mc_normalized_volume_v1';
  const MUTE_STORAGE_KEY = 'mc_normalized_muted_v1';
  const DEFAULT_VOLUME = 0.75;
  const MASTER_REFERENCE_TRIM = 0.85;
  const VOLUME_EXPONENT = 1.35;

  // Real-time loudness leveling parameters (feedforward post-compressor RMS)
  const TARGET_RMS = 0.16;       // ~ -15.9 dBFS reference loudness
  const MIN_NORM_GAIN = 0.55;    // ~ -5.2 dB max trim for hot tracks
  const MAX_NORM_GAIN = 1.45;    // ~ +3.2 dB max lift for quiet tracks
  const NOISE_GATE_RMS = 0.015;  // ignore silence / quiet intros
  const RMS_INTERVAL_MS = 120;

  function clamp01(value, fallback = DEFAULT_VOLUME) {
    const n = typeof value === 'number' ? value : parseFloat(value);
    if (!Number.isFinite(n)) return fallback;
    return Math.max(0, Math.min(1, n));
  }

  function volumeToGain(volume) {
    const v = clamp01(volume, DEFAULT_VOLUME);
    if (v <= 0.001) return 0;
    return Math.pow(v, VOLUME_EXPONENT) * MASTER_REFERENCE_TRIM;
  }

  function loadStoredVolume() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw !== null && raw !== '') {
        return clamp01(parseFloat(raw), DEFAULT_VOLUME);
      }
    } catch (_) {}
    return DEFAULT_VOLUME;
  }

  function loadStoredMuted() {
    try {
      return localStorage.getItem(MUTE_STORAGE_KEY) === '1';
    } catch (_) {
      return false;
    }
  }

  function persistState() {
    try {
      localStorage.setItem(STORAGE_KEY, masterVolume.toFixed(4));
      localStorage.setItem(MUTE_STORAGE_KEY, muted ? '1' : '0');
    } catch (_) {}
  }

  function isCrossOriginWithoutCors(el) {
    const src = el?.currentSrc || el?.src || '';
    if (!src || src.startsWith('blob:') || src.startsWith('data:')) return false;
    try {
      const parsed = new URL(src, window.location.href);
      if (parsed.origin !== window.location.origin && !el.crossOrigin) {
        return true;
      }
    } catch (_) {}
    return false;
  }

  let masterVolume = loadStoredVolume();
  let muted = loadStoredMuted();
  let standaloneCtx = null;
  let rmsTimer = null;

  const registeredElements = new Set();
  const nodeMap = new WeakMap();
  const connectedElements = new Set();

  function measureRms(analyser, buf) {
    if (typeof analyser.getFloatTimeDomainData === 'function') {
      analyser.getFloatTimeDomainData(buf);
      let sumSq = 0;
      for (let i = 0; i < buf.length; i++) {
        const s = buf[i];
        sumSq += s * s;
      }
      return Math.sqrt(sumSq / buf.length);
    }
    const byteBuf = new Uint8Array(analyser.fftSize);
    analyser.getByteTimeDomainData(byteBuf);
    let sumSq = 0;
    for (let i = 0; i < byteBuf.length; i++) {
      const s = (byteBuf[i] - 128) / 128;
      sumSq += s * s;
    }
    return Math.sqrt(sumSq / byteBuf.length);
  }

  function ensureRmsLoop() {
    if (rmsTimer) return;
    rmsTimer = window.setInterval(() => {
      let anyActive = false;
      connectedElements.forEach((el) => {
        const info = nodeMap.get(el);
        if (!info) {
          connectedElements.delete(el);
          return;
        }
        if (el.paused || el.ended || info.ctx.state !== 'running') return;
        anyActive = true;

        const now = info.ctx.currentTime;
        const srcNow = el.currentSrc || el.src || '';
        if (srcNow && srcNow !== info.lastSrc) {
          info.lastSrc = srcNow;
          info.normGain.gain.setTargetAtTime(1.0, now, 0.25);
          return;
        }

        const rms = measureRms(info.meterAnalyser, info.timeDomainBuf);
        if (rms >= NOISE_GATE_RMS) {
          const targetGain = Math.max(
            MIN_NORM_GAIN,
            Math.min(MAX_NORM_GAIN, TARGET_RMS / rms)
          );
          info.normGain.gain.setTargetAtTime(targetGain, now, 0.55);
        }
      });

      if (!anyActive && rmsTimer) {
        window.clearInterval(rmsTimer);
        rmsTimer = null;
      }
    }, RMS_INTERVAL_MS);
  }

  function applyGainToNode(info, immediate = false) {
    const target = muted ? 0 : volumeToGain(masterVolume);
    try {
      const now = info.ctx.currentTime;
      if (immediate) {
        info.userGain.gain.cancelScheduledValues(now);
        info.userGain.gain.setValueAtTime(target, now);
      } else {
        info.userGain.gain.setTargetAtTime(target, now, 0.015);
      }
    } catch (_) {
      info.userGain.gain.value = target;
    }
  }

  function registerMediaElement(el) {
    if (!el || !(el instanceof HTMLMediaElement)) return;
    if (!registeredElements.has(el)) {
      registeredElements.add(el);
      el.addEventListener('play', () => {
        if (nodeMap.has(el)) {
          ensureRmsLoop();
        }
      });
    }
    applyVolume(el, masterVolume);
  }

  function applyVolume(el, vol = masterVolume) {
    if (!el || !(el instanceof HTMLMediaElement)) return;
    if (el.dataset && el.dataset.mcLoudness === 'skip') return;
    const v = clamp01(vol, masterVolume);
    const info = nodeMap.get(el);
    if (info) {
      // Keep media element at unity so the compressor & RMS meter see true track level.
      if (Math.abs(el.volume - 1) > 0.001) {
        el.volume = 1;
      }
      el.muted = muted;
      const target = muted ? 0 : volumeToGain(v);
      try {
        info.userGain.gain.setTargetAtTime(target, info.ctx.currentTime, 0.015);
      } catch (_) {
        info.userGain.gain.value = target;
      }
    } else {
      el.volume = muted ? 0 : volumeToGain(v);
      el.muted = muted;
    }
  }

  function connectMediaElement(ctx, el) {
    if (!el || !(el instanceof HTMLMediaElement)) return null;
    registerMediaElement(el);

    if (!ctx || isCrossOriginWithoutCors(el)) {
      applyVolume(el, masterVolume);
      return null;
    }

    const existing = nodeMap.get(el);
    if (existing) {
      if (Math.abs(el.volume - 1) > 0.001) el.volume = 1;
      el.muted = muted;
      applyGainToNode(existing, false);
      if (!el.paused) ensureRmsLoop();
      return existing;
    }

    try {
      const source = ctx.createMediaElementSource(el);

      const compressor = ctx.createDynamicsCompressor();
      compressor.threshold.value = -18;
      compressor.knee.value = 18;
      compressor.ratio.value = 3.5;
      compressor.attack.value = 0.008;
      compressor.release.value = 0.22;

      const meterAnalyser = ctx.createAnalyser();
      meterAnalyser.fftSize = 512;
      meterAnalyser.smoothingTimeConstant = 0.8;

      const normGain = ctx.createGain();
      normGain.gain.value = 1.0;

      const vizAnalyser = ctx.createAnalyser();
      vizAnalyser.fftSize = 256;
      vizAnalyser.smoothingTimeConstant = 0.85;

      const userGain = ctx.createGain();
      userGain.gain.value = muted ? 0 : volumeToGain(masterVolume);

      source.connect(compressor);
      compressor.connect(meterAnalyser);
      meterAnalyser.connect(normGain);
      normGain.connect(vizAnalyser);
      vizAnalyser.connect(userGain);
      userGain.connect(ctx.destination);

      // Switch element to unity gain synchronously so there is zero loudness jump
      el.volume = 1;
      el.muted = muted;

      const info = {
        ctx,
        source,
        compressor,
        meterAnalyser,
        normGain,
        vizAnalyser,
        userGain,
        analyser: vizAnalyser,
        timeDomainBuf: new Float32Array(meterAnalyser.fftSize),
        lastSrc: el.currentSrc || el.src || '',
      };

      nodeMap.set(el, info);
      connectedElements.add(el);
      applyGainToNode(info, true);
      if (!el.paused) ensureRmsLoop();
      return info;
    } catch (err) {
      console.warn('[MCAudioNormalizer] Fallback to element volume:', err);
      applyVolume(el, masterVolume);
      return null;
    }
  }

  function attachStandalone(el) {
    if (!el || !(el instanceof HTMLMediaElement)) return null;
    registerMediaElement(el);
    if (nodeMap.has(el)) {
      const info = nodeMap.get(el);
      if (!el.paused) ensureRmsLoop();
      return info;
    }
    if (window.MCVisualizer && typeof window.MCVisualizer.attachToMediaElement === 'function') {
      window.MCVisualizer.attachToMediaElement(el);
      return nodeMap.get(el) || null;
    }
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx || isCrossOriginWithoutCors(el)) return null;
    standaloneCtx ||= new AudioCtx();
    if (standaloneCtx.state !== 'running') {
      standaloneCtx.resume().then(() => {
        if (!el.paused && standaloneCtx.state === 'running') {
          connectMediaElement(standaloneCtx, el);
        }
      }).catch(() => {});
      return null;
    }
    return connectMediaElement(standaloneCtx, el);
  }

  function syncAllSliders(excludeEl) {
    const pct = Math.round(masterVolume * 100);
    const valStr = masterVolume.toFixed(2);

    const miniSlider = document.getElementById('mc-mini-volume-slider');
    if (miniSlider && miniSlider !== excludeEl) {
      miniSlider.value = String(pct);
    }

    const miniMuteBtn = document.getElementById('mc-mini-mute-btn');
    if (miniMuteBtn) {
      miniMuteBtn.textContent = (muted || masterVolume <= 0.001) ? '🔇' : '🔊';
    }

    document.querySelectorAll('.volume-slider').forEach((slider) => {
      if (slider === excludeEl) return;
      if (slider.max && parseFloat(slider.max) < 1) {
        slider.max = '1';
      }
      slider.value = valStr;
    });

    const dpSlider = document.getElementById('dp-vol-slider');
    if (dpSlider && dpSlider !== excludeEl) {
      dpSlider.value = valStr;
    }
    const dpPct = document.getElementById('dp-vol-pct');
    if (dpPct) {
      dpPct.textContent = `${pct}%`;
    }
  }

  function applyToAllMedia() {
    registeredElements.forEach((el) => {
      applyVolume(el, masterVolume);
    });
    const globalAudio = document.getElementById('mc-global-audio');
    if (globalAudio) {
      registerMediaElement(globalAudio);
    }
    document.querySelectorAll('audio[data-track-id], video[data-track-id]').forEach((el) => {
      if (el.dataset && el.dataset.mcLoudness === 'skip') return;
      if (!registeredElements.has(el)) {
        registerMediaElement(el);
      }
    });
  }

  function dispatchChange(source) {
    document.dispatchEvent(new CustomEvent('mc:volume-changed', {
      detail: {
        volume: masterVolume,
        muted,
        gain: muted ? 0 : volumeToGain(masterVolume),
        source: source || 'normalizer',
      },
    }));
  }

  function setMasterVolume(vol, opts = {}) {
    masterVolume = clamp01(vol, masterVolume);
    if (masterVolume > 0.001 && muted && opts.unmute !== false) {
      muted = false;
    }
    persistState();
    applyToAllMedia();
    syncAllSliders(opts.excludeEl || null);
    dispatchChange(opts.source || 'normalizer');
    return masterVolume;
  }

  function setMuted(nextMuted, opts = {}) {
    muted = !!nextMuted;
    persistState();
    applyToAllMedia();
    syncAllSliders(opts.excludeEl || null);
    dispatchChange(opts.source || 'mute');
    return muted;
  }

  function getMasterVolume() {
    return masterVolume;
  }

  function isMuted() {
    return muted;
  }

  function isConnected(el) {
    return !!(el && nodeMap.has(el));
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => syncAllSliders());
  } else {
    syncAllSliders();
  }

  window.MCAudioNormalizer = {
    DEFAULT_VOLUME,
    MASTER_REFERENCE_TRIM,
    VOLUME_EXPONENT,
    TARGET_RMS,
    MIN_NORM_GAIN,
    MAX_NORM_GAIN,
    clamp01,
    volumeToGain,
    getMasterVolume,
    setMasterVolume,
    isMuted,
    setMuted,
    registerMediaElement,
    applyVolume,
    connectMediaElement,
    attachStandalone,
    isConnected,
    syncAllSliders,
  };
})();
