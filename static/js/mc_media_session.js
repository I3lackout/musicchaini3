/* Publishes the playing track cover to the OS lock screen, media hub, and calendar panel. */
(function () {
  if (!('mediaSession' in navigator) || typeof MediaMetadata === 'undefined') return;

  function absoluteUrl(src) {
    const value = src || '/static/img/default_cover.jpg';
    try {
      return new URL(value, window.location.origin).href;
    } catch (e) {
      return value;
    }
  }

  function artworkType(url) {
    return /\.png($|\?)/i.test(url) ? 'image/png' : 'image/jpeg';
  }

  function publish(detail) {
    const track = detail && detail.track;
    if (!track) {
      navigator.mediaSession.playbackState = 'none';
      navigator.mediaSession.metadata = null;
      return;
    }
    const art = absoluteUrl(track.image_url || track.cover_art || track.artworkUrl);
    const type = artworkType(art);
    const sizes = ['96x96', '128x128', '192x192', '256x256', '512x512'];
    navigator.mediaSession.metadata = new MediaMetadata({
      title: track.title || track.trackname || 'MusicChain',
      artist: track.artist || track.artistname || 'MusicChain',
      album: 'MusicChain',
      artwork: sizes.map(function (size) {
        return { src: art, sizes: size, type: type };
      })
    });
    navigator.mediaSession.playbackState = detail.isPlaying ? 'playing' : 'paused';
    const duration = Number(detail.duration);
    const position = Number(detail.currentTime);
    if (typeof navigator.mediaSession.setPositionState === 'function' && duration > 0 && position >= 0) {
      try {
        navigator.mediaSession.setPositionState({
          duration: duration,
          playbackRate: 1,
          position: Math.min(duration, position)
        });
      } catch (e) {}
    }
  }

  document.addEventListener('mc:global-player-state', function (event) {
    publish(event.detail || {});
  });

  document.addEventListener('mc:playback-position', function (event) {
    const detail = event.detail || {};
    const duration = Number(detail.duration);
    const position = Number(detail.currentTime);
    if (typeof navigator.mediaSession.setPositionState !== 'function' || !(duration > 0) || position < 0) return;
    try {
      navigator.mediaSession.setPositionState({
        duration: duration,
        playbackRate: 1,
        position: Math.min(duration, position)
      });
    } catch (e) {}
  });

  function player() {
    return window.MCGlobalPlayer;
  }

  function whenReady(run) {
    const current = player();
    if (current) run(current);
  }

  const handlers = {
    play: function () {
      whenReady(function (gp) {
        if (!gp.getState().isPlaying) gp.togglePlay();
      });
    },
    pause: function () {
      whenReady(function (gp) {
        if (gp.getState().isPlaying) gp.togglePlay();
      });
    },
    previoustrack: function () {
      whenReady(function (gp) { gp.prevTrack(); });
    },
    nexttrack: function () {
      whenReady(function (gp) { gp.nextTrack(); });
    },
    seekbackward: function (details) {
      whenReady(function (gp) {
        const state = gp.getState();
        gp.seekTo(Math.max(0, (state.currentTime || 0) - ((details && details.seekOffset) || 10)));
      });
    },
    seekforward: function (details) {
      whenReady(function (gp) {
        const state = gp.getState();
        const next = (state.currentTime || 0) + ((details && details.seekOffset) || 10);
        const cap = state.duration > 0 ? state.duration : next;
        gp.seekTo(Math.min(cap, next));
      });
    },
    seekto: function (details) {
      if (details && typeof details.seekTime === 'number') {
        whenReady(function (gp) { gp.seekTo(details.seekTime); });
      }
    }
  };

  Object.keys(handlers).forEach(function (name) {
    try {
      navigator.mediaSession.setActionHandler(name, handlers[name]);
    } catch (e) {}
  });
})();
