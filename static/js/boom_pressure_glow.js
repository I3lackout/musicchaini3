/**
 * Boom Pressure glow — maps 0..1 glow_intensity to visual aura.
 */
(function (global) {
  'use strict';

  function applyBoomGlow(el, glow) {
    if (!el) return;
    var g = Math.max(0, Math.min(1, Number(glow) || 0));
    el.style.setProperty('--boom-glow', String(g));
    if (g <= 0.01) {
      el.classList.remove('boom-glow-active', 'boom-glow-viral');
      el.style.boxShadow = '';
      el.style.transform = '';
      return;
    }
    el.classList.add('boom-glow-active');
    if (g >= 0.75) {
      el.classList.add('boom-glow-viral');
    } else {
      el.classList.remove('boom-glow-viral');
    }
    el.style.boxShadow = [
      '0 0 ' + (g * 10) + 'px rgba(255, 120, 0, ' + g + ')',
      '0 0 ' + (g * 30) + 'px rgba(0, 255, 255, ' + (g * 0.5) + ')',
    ].join(', ');
    el.style.transform = 'scale(' + (1 + g * 0.03) + ')';
  }

  function applyBoomGlowToSelector(selector, glowMap) {
    if (!glowMap) return;
    document.querySelectorAll(selector).forEach(function (el) {
      var tid = parseInt(el.getAttribute('data-track-id'), 10);
      if (!tid) return;
      applyBoomGlow(el, glowMap[tid] != null ? glowMap[tid] : 0);
    });
  }

  global.applyBoomGlow = applyBoomGlow;
  global.applyBoomGlowToSelector = applyBoomGlowToSelector;
})(typeof window !== 'undefined' ? window : this);
