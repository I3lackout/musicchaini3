(function () {
  'use strict';

  if (!document.body || !document.body.classList.contains('page-track')) return;

  const root = document.getElementById('library-container');
  if (!root) return;

  function trackEls() {
    return Array.from(root.querySelectorAll('.track[data-track-id]'));
  }

  function trackEl(id) {
    if (id === null || id === undefined || id === '') return null;
    return root.querySelector('.track[data-track-id="' + String(id) + '"]');
  }

  function currentEl() {
    return root.querySelector('.track[data-track-id]:not([hidden])') || trackEls()[0] || null;
  }

  function titleLink(el) {
    return el ? el.querySelector('a[data-track-title-link]') : null;
  }

  function hrefOf(el) {
    const link = titleLink(el);
    return link ? link.getAttribute('href') : null;
  }

  function titleOf(el) {
    const link = titleLink(el);
    return link ? link.textContent.trim() : '';
  }

  function idFromPath() {
    const match = window.location.pathname.match(/\/track\/(\d+)(?:\/|$)/);
    return match ? match[1] : null;
  }

  function currentMode() {
    const el = currentEl();
    const pressed = el ? el.querySelector('.playback-switcher button[data-playback][aria-pressed="true"]') : null;
    return pressed ? pressed.dataset.playback : null;
  }

  function updateDocument(el) {
    const title = titleOf(el);
    if (!title) return;
    document.title = title;
    const heading = document.getElementById('track-page-title');
    if (heading) heading.textContent = '🏛️📚 ' + title + ' 📚🏛️';
  }

  function updateUrl(el, mode) {
    const href = hrefOf(el);
    if (!href) return;
    if (mode === 'push') {
      window.history.pushState({ trackId: el.dataset.trackId }, '', href);
    } else if (mode === 'replace') {
      window.history.replaceState({ trackId: el.dataset.trackId }, '', href);
    }
  }

  function showTrack(id, options) {
    const target = trackEl(id);
    if (!target) return false;
    trackEls().forEach(function (el) {
      if (el === target) {
        el.removeAttribute('hidden');
      } else {
        el.setAttribute('hidden', '');
      }
    });
    updateDocument(target);
    updateUrl(target, (options && options.history) || 'none');
    return true;
  }

  function playWhenReady(id, mode) {
    const target = trackEl(id);
    if (!target) return false;

    if (mode) {
      const modeButton = target.querySelector('.playback-switcher button[data-playback="' + mode + '"]');
      if (modeButton) modeButton.click();
    }

    const playButton = target.querySelector('.play-button[data-track-id="' + String(id) + '"]');
    const waveform = target.querySelector('.waveform-container[data-track-id="' + String(id) + '"]');
    let attempts = 0;

    function attempt() {
      if (!trackEl(id)) return;
      const waveformReady = !waveform || waveform.childElementCount > 0;
      if (waveformReady || attempts >= 120) {
        if (playButton) playButton.click();
        return;
      }
      attempts += 1;
      window.setTimeout(attempt, 25);
    }

    attempt();
    return true;
  }

  function activate(id, options) {
    if (!trackEl(id)) return false;
    const mode = (options && options.mode) || currentMode();
    showTrack(id, options);
    playWhenReady(id, mode);
    return true;
  }

  function previousTrackId() {
    const els = trackEls();
    if (els.length < 2) return null;
    const index = els.indexOf(currentEl());
    if (index < 0) return els[els.length - 1].dataset.trackId;
    return els[(index - 1 + els.length) % els.length].dataset.trackId;
  }

  function nextPickId() {
    const referenceId = currentEl() ? currentEl().dataset.trackId : null;
    const els = trackEls();
    if (els.length < 2) return null;
    const player = window.MCLibraryPlayer;
    const candidates = player && player.getNextCandidates ? player.getNextCandidates(referenceId) : null;
    if (Array.isArray(candidates) && candidates.length) {
      const candidate = candidates[0];
      if (candidate && String(candidate.id) !== String(referenceId)) return candidate.id;
    }
    const index = els.indexOf(currentEl());
    if (index < 0) return els[0].dataset.trackId;
    return els[(index + 1) % els.length].dataset.trackId;
  }

  function restartIfPast(seconds) {
    const player = window.MCLibraryPlayer;
    if (!player) return false;
    const time = player.getCurrentTime ? player.getCurrentTime() : 0;
    if (time > seconds) {
      if (player.seek) player.seek(0);
      return true;
    }
    return false;
  }

  // Remove ?play_next / ?play_previous before library.js reads them on
  // DOMContentLoaded. On this page the requested track is already the current
  // one, so we start the correct leg ourselves instead of letting the library
  // player autoplay the first track in the catalog.
  let requestedMode = null;
  try {
    const url = new URL(window.location.href);
    requestedMode = url.searchParams.get('play_next') || url.searchParams.get('play_previous');
    if (requestedMode || url.searchParams.has('play_next') || url.searchParams.has('play_previous')) {
      url.searchParams.delete('play_next');
      url.searchParams.delete('play_previous');
      window.history.replaceState(window.history.state, '', url);
    }
  } catch (error) {}

  const initialId = idFromPath();
  if (initialId) showTrack(initialId, { history: 'none' });

  if (requestedMode) {
    window.addEventListener('DOMContentLoaded', function () {
      window.setTimeout(function () {
        activate(initialId, { history: 'none', mode: requestedMode });
      }, 0);
    }, { once: true });
  }

  // Prev/next controls inside the rendered catalog switch in-page.
  root.addEventListener('click', function (event) {
    const skip = event.target.closest('a.library-previous-track, a.library-next-track');
    if (skip) {
      const targetId = skip.dataset.trackId;
      if (targetId && trackEl(targetId)) {
        event.preventDefault();
        event.stopImmediatePropagation();
        activate(targetId, { history: 'push' });
      }
      return;
    }

    const titleLinkEl = event.target.closest('.track[data-track-id] a[data-track-title-link]');
    if (!titleLinkEl) return;
    const trackElement = titleLinkEl.closest('.track[data-track-id]');
    const href = titleLinkEl.getAttribute('href') || '';
    const match = href.match(/\/track\/(\d+)(?:\/|$)/);
    if (trackElement && match && String(trackElement.dataset.trackId) === match[1]) {
      event.preventDefault();
      event.stopImmediatePropagation();
      showTrack(match[1], { history: 'push' });
    }
  }, true);

  // Keep the page, URL and title in sync with playback started by the library
  // player or by the mini media player navigating the same catalog.
  document.addEventListener('trackPlaying', function (event) {
    const detail = event.detail;
    if (!detail || detail.source !== 'library' || detail.id === undefined) return;
    showTrack(detail.id, { history: 'replace' });
  });

  window.addEventListener('popstate', function () {
    const id = idFromPath();
    if (id) showTrack(id, { history: 'none' });
  });

  window.MCTrackPage = {
    currentId: function () {
      const el = currentEl();
      return el ? el.dataset.trackId : null;
    },
    showTrack: function (id, options) {
      return showTrack(id, options || {});
    },
    activate: function (id, options) {
      return activate(id, options || {});
    },
    previousTrackId: previousTrackId,
    nextPickId: nextPickId,
    restartIfPast: restartIfPast
  };
})();
