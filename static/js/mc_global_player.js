/**
 * MusicChain Persistent Mini Media Player (YouTube Premium / PiP style)
 * Handles site-wide continuous audio/video playback, favourites looping, and state persistence.
 */

(function () {
  'use strict';

  const STORAGE_KEY = 'mc_global_player_state_v1';
  const NAVIGATION_KEY = 'mc_global_player_navigation_v1';
  const MUTEX_STORAGE_KEY = 'mc_active_playing_tab_v1';
  const TAB_ID = 'mc_tab_' + Math.random().toString(36).substring(2, 9) + '_' + Date.now();
  let playbackChannel = null;

  try {
    if (typeof BroadcastChannel !== 'undefined') {
      playbackChannel = new BroadcastChannel('mc_playback_mutex_v1');
    }
  } catch (e) {
    playbackChannel = null;
  }

  function claimPlaybackLock() {
    if (playbackChannel) {
      try {
        playbackChannel.postMessage({
          type: 'MC_PLAY_CLAIM',
          tabId: TAB_ID,
          timestamp: Date.now()
        });
      } catch (e) {}
    }

    try {
      localStorage.setItem(MUTEX_STORAGE_KEY, JSON.stringify({
        tabId: TAB_ID,
        timestamp: Date.now()
      }));
    } catch (e) {}
  }

  function pauseLibraryPlayback() {
    const library = window.MCLibraryPlayer;
    try {
      if (typeof library?.pauseAll === 'function') library.pauseAll();
      else if (library?.isLibraryPlaying?.() || library?.getPlayingMedia?.()) library.pause?.();
    } catch (error) {
      console.warn('[MCGlobalPlayer] Could not pause Library playback:', error);
    }
  }

  function handleRemotePlaybackClaim(claimTabId) {
    if (!claimTabId || claimTabId === TAB_ID) return;

    // Another tab took over playback: pause local audio/video immediately!
    if (state.isPlaying || (audioEl && !audioEl.paused) || (videoEl && !videoEl.paused)) {
      console.log('[MCGlobalPlayer] Another tab started playback. Pausing this tab.');
      if (audioEl && !audioEl.paused) {
        audioEl.pause();
      }
      if (videoEl && !videoEl.paused) {
        videoEl.pause();
      }
      state.isPlaying = false;
      syncDominoPlay(false, state.currentTrack);
      updateUI();
    }

    // Exclusivity: Also pause library WaveSurfer or playlist manager if playing in this tab
    pauseLibraryPlayback();
    if (window.playlistManager && window.playlistManager.audio && !window.playlistManager.audio.paused) {
      try {
        window.playlistManager.audio.pause();
        window.playlistManager.isPlaying = false;
        window.playlistManager.updatePlayPauseButton?.();
      } catch (e) {}
    }

    const otherMedias = document.querySelectorAll('audio, video');
    otherMedias.forEach(el => {
      if (el !== audioEl && el !== videoEl && !el.paused) {
        try { el.pause(); } catch (e) {}
      }
    });
  }

  // Cross-tab single playback listeners (BroadcastChannel + LocalStorage event)
  if (playbackChannel) {
    playbackChannel.onmessage = (event) => {
      if (event.data && event.data.type === 'MC_PLAY_CLAIM') {
        handleRemotePlaybackClaim(event.data.tabId);
      }
    };
  }

  window.addEventListener('storage', (e) => {
    if (e.key === MUTEX_STORAGE_KEY && e.newValue) {
      try {
        const data = JSON.parse(e.newValue);
        if (data && data.tabId) {
          handleRemotePlaybackClaim(data.tabId);
        }
      } catch (err) {}
    }
  });

  const state = {
    currentTrack: null,
    isPlaying: false,
    currentTime: 0,
    duration: 0,
    volume: window.MCAudioNormalizer ? window.MCAudioNormalizer.getMasterVolume() : 0.75,
    isMuted: window.MCAudioNormalizer ? window.MCAudioNormalizer.isMuted() : false,
    isLoopFavourites: false,
    isWindowOpen: false,
    miniView: 'video',
    isPlayerHidden: false,
    queue: [],
    queueIndex: 0,
    currentPlaylistId: null
  };

  let audioEl = null;
  let videoEl = null;
  let playbackClock;
  let resumeAfterNavigation = false;
  let libraryTrack = null;
  let libraryPlaying = false;
  let yieldAudioToLibrary = false;
  let miniFrameAnchor = null;
  let lastCommittedPlaytime = 0;
  let activeTrackIdForCommit = null;
  let commitGeneration = 0;
  let commitInFlight = false;
  let inflightCursor = null;
  let swapLock = false;
  let consecutiveQueueErrors = 0;
  const retryQueue = [];
  const MIN_COMMIT_SECONDS = 5;

  function normalizeQueueTrack(t) {
    if (!t || typeof t !== 'object') return null;
    const audioUrl = t.audio_url ||
      t.audioSrc ||
      (t.audio_filename ? `/static/uploads/${t.audio_filename}` : null) ||
      (t.video_filename ? `/convert-video-to-mp3/${t.video_filename}` : null);
    if (!audioUrl) return null;
    const rawImg = t.image_url || t.cover_art || t.artworkUrl;
    const imageUrl = rawImg ||
      (t.track_image_filename && t.track_image_filename !== 'default_cover.jpg'
        ? `/static/uploads/${t.track_image_filename}`
        : '/static/img/default_cover.jpg');
    return {
      id: t.id,
      title: t.title || t.trackname || `Track #${t.id}`,
      trackname: t.trackname || t.title || '',
      artist: t.artist || t.artistname || 'MusicChain',
      artistname: t.artistname || t.artist || 'MusicChain',
      audio_url: audioUrl,
      image_url: imageUrl,
      video_url: t.video_url && t.video_url !== 'null' ? t.video_url : null,
      playback_mode: t.playback_mode || t.effective_playback_mode || null,
      video_resolution: t.video_resolution || '720p',
      bpm: t.bpm || null,
      mood_tag: t.mood_tag || null,
      duration: t.duration || null,
      playtime: t.playtime || 0
    };
  }

  function compactQueue(tracks) {
    if (!Array.isArray(tracks)) return [];
    return tracks.map(normalizeQueueTrack).filter(Boolean);
  }

  // Fullscreen visualizer state
  let miniVizRaf = null;
  let miniVizEnabled = true;
  let miniVizState = null; // { media, analyser, freq }
  let miniVizFallbackPhase = 0;

  // Fullscreen RT resource tracker state
  let miniRtTimer = null;
  let miniRtEls = null;

  function browserId() {
    const key = 'mc_browser_id_v1';
    try {
      let id = localStorage.getItem(key);
      if (!id) {
        id = 'mc_' + Math.random().toString(36).slice(2) + '_' + Date.now();
        localStorage.setItem(key, id);
      }
      return id;
    } catch (e) {
      return TAB_ID;
    }
  }

  function formatScoreTime(seconds) {
    const total = Math.max(0, Math.round(Number(seconds) || 0));
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    return `${m}:${String(s).padStart(2, '0')}`;
  }

  function setScoreValue(el, value) {
    if (!el) return;
    const label = el.querySelector('[data-i18n]');
    const emoji = (el.textContent.match(/[🎵🎶📼💥⛽🛢️💎]/u) || [''])[0];
    if (label) {
      el.textContent = '';
      el.appendChild(label);
      el.append(' ' + value + (emoji ? emoji : ''));
      return;
    }
    el.textContent = value + (emoji ? emoji : '');
  }

  function refreshScoreboard() {
    fetch('/api/scoreboard/today', { credentials: 'same-origin' })
      .then(res => res.ok ? res.json() : null)
      .then(data => {
        if (!data) return;
        const playtime = formatScoreTime(data.playtime);
        const headerPlay = document.querySelector('#score-playtime .score-board-playtime-span');
        const headerListens = document.querySelector('#score-listens .score-board-listens-span');
        const headerIa = document.querySelector('.score-board-ia .score-board-ia-span');
        if (headerPlay) headerPlay.textContent = `${playtime}🎵`;
        if (headerListens) headerListens.textContent = `${data.listens}🎶`;
        if (headerIa) headerIa.textContent = `${data.interactions}💥`;
        setScoreValue(document.getElementById('scoreboard-playtime'), playtime);
        setScoreValue(document.getElementById('scoreboard-listens'), data.listens);
        setScoreValue(document.getElementById('scoreboard-interactions'), data.interactions);
        const fuel = Number(data.fuel || 0).toFixed(9);
        const gas = Number(data.gas || 0).toFixed(9);
        const mccc = Number(data.mccc || 0).toFixed(9);
        const headerFuel = document.querySelector('#score-fuel .score-board-fuel-span');
        const headerGas = document.querySelector('#score-gas .score-board-gas-span');
        const headerMccc = document.querySelector('#score-mccc .score-board-mccc-span');
        const headerItc = document.querySelector('#score-total_itc .score-board-total_itc-span');
        if (headerFuel) headerFuel.textContent = `${fuel}⛽`;
        if (headerGas) headerGas.textContent = `${gas}🛢️`;
        if (headerMccc) headerMccc.textContent = `${mccc}💎`;
        if (headerItc && data.itc !== undefined) headerItc.textContent = `${Number(data.itc || 0).toFixed(9)}🏆`;
        setScoreValue(document.getElementById('scoreboard-fuel'), fuel);
        setScoreValue(document.getElementById('scoreboard-gas'), gas);
        setScoreValue(document.getElementById('scoreboard-mccc'), mccc);
      })
      .catch(err => console.warn('[MCGlobalPlayer] scoreboard refresh failed', err));
  }
  window.mcRefreshScoreboard = refreshScoreboard;

  function readCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta?.content) return meta.content;
    return '';
  }

  async function fetchCsrfToken() {
    const existing = readCsrfToken();
    if (existing) return existing;
    try {
      const res = await fetch('/get-csrf-token', { credentials: 'same-origin' });
      const data = await res.json();
      return data.csrf_token || '';
    } catch {
      return '';
    }
  }

  function resolvePlaylistId() {
    return state.currentPlaylistId ||
      (window.playlistManager && window.playlistManager.currentPlaylistId) ||
      window.currentPlaylistId ||
      (window.currentPlaylist && window.currentPlaylist.id) ||
      new URLSearchParams(window.location.search).get('playlist_id') ||
      document.querySelector('[data-active-playlist-id]')?.getAttribute('data-active-playlist-id') ||
      (window.location.pathname.match(/\/playlist\/(\d+)/)?.[1]) ||
      null;
  }

  function uncommittedSeconds(trackId, position) {
    const sameTrack = String(activeTrackIdForCommit) === String(trackId);
    const cursor = sameTrack ? lastCommittedPlaytime : 0;
    const coveredTo = inflightCursor && String(inflightCursor.trackId) === String(trackId)
      && inflightCursor.generation === commitGeneration
      ? Math.max(cursor, inflightCursor.sentCur)
      : cursor;
    return Math.max(0, (position || 0) - coveredTo);
  }

  function resolveMiniActivePlayback(track) {
    if (!track) return 'audio';
    if (track.playback_mode === 'video') return 'video';
    const hasVideo = Boolean(track.video_url);
    if (hasVideo) {
      return state.miniView === 'cover' ? 'audio' : 'both';
    }
    return 'audio';
  }

  function sendCommit(snapshot) {
    const trackId = snapshot.trackId;
    const seconds = snapshot.seconds;
    if (!trackId || !(seconds > 0.05)) return;

    const activePlayback = snapshot.activePlayback || resolveMiniActivePlayback(libraryTrack || state.currentTrack);
    const commitBody = {
      current_playtime: seconds,
      end_track: !!snapshot.endTrack,
      source: 'mc_global_player',
      browser_id: browserId(),
      active_playback: activePlayback
    };
    const parsedPlaylistId = parseInt(snapshot.playlistId, 10);
    if (Number.isFinite(parsedPlaylistId)) {
      commitBody.playlist_id = parsedPlaylistId;
    }

    const generation = snapshot.generation;
    const sentCur = snapshot.sentCur;
    const token = readCsrfToken();
    const send = (csrfToken) => {
      if (!snapshot.useKeepAlive) {
        commitInFlight = true;
        inflightCursor = { trackId, sentCur, generation };
      }
      return fetch(`/track/${trackId}/playtime`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken || ''
        },
        body: JSON.stringify(commitBody),
        keepalive: !!snapshot.useKeepAlive
      });
    };

    const request = token ? send(token) : fetchCsrfToken().then(send);
    request
    .then(async (res) => {
      let data = null;
      try {
        data = await res.json();
      } catch (parseErr) {
        data = null;
      }
      if (!res || !res.ok || !data || data.error) {
        console.error(
          `[MCGlobalPlayer] playtime commit failed track=${trackId} status=${res?.status} delta=${seconds.toFixed(2)}s; retry stays on this track`,
          data
        );
        scheduleRetry(snapshot);
        return;
      }
      console.log(
        `[MCGlobalPlayer] playtime commit track=${trackId} delta=${seconds.toFixed(2)}s committed=${!!data.committed} block=${data.block?.id || 'none'}`,
        data
      );
      // Only advance past audio the server actually kept. A zeroed own-track
      // response used to move the cursor anyway, so the rest of the listen
      // was never sent again.
      const storedSeconds = Number(data.delta_seconds);
      const pendingSeconds = Number(data.pending_seconds);
      const serverKeptSeconds = data.committed || storedSeconds > 0 || pendingSeconds > 0;
      if (
        !data.zero_commit &&
        serverKeptSeconds &&
        String(activeTrackIdForCommit) === String(trackId) &&
        generation === commitGeneration
      ) {
        lastCommittedPlaytime = Math.max(lastCommittedPlaytime, sentCur);
      }
      if (data.committed && !data.block) {
        console.error(`[MCGlobalPlayer] server accepted track ${trackId} without a listening pentablock`, data);
        scheduleRetry(snapshot);
        return;
      }
      if (data.committed && data.block) {
        console.log(`[⛓️ MCGlobalPlayer COMMIT] +${seconds.toFixed(2)}s for track ${trackId} pentablock=${data.block.id}`, data);
        refreshScoreboard();
        window.dispatchEvent(new CustomEvent('trackRewardsUpdated', {
          detail: {
            trackId,
            rewards: data.rewards,
            totals: data.totals,
            block: data.block,
            fieldBoost: data.field_boost || null,
            savingsSummary: data.savings_summary || '',
            flashMessages: data.flash_messages || [],
          }
        }));
        if (window.resourceTracker && typeof window.resourceTracker.updateAllResourceData === 'function') {
          window.resourceTracker.updateAllResourceData();
        } else if (window.resourceTracker && typeof window.resourceTracker.extractResourcesFromPage === 'function') {
          window.resourceTracker.extractResourcesFromPage();
        }
      } else if (!data.committed) {
        console.warn(`[MCGlobalPlayer] playtime stored on track ${trackId}, listening pentablock not mined yet`, data);
      }
    })
    .catch(err => {
      console.error(`[MCGlobalPlayer] Playtime commit error for track ${trackId}; retry stays on this track`, err);
      scheduleRetry(snapshot);
    })
    .finally(() => {
      if (!snapshot.useKeepAlive) {
        commitInFlight = false;
        if (inflightCursor && inflightCursor.trackId === trackId && inflightCursor.sentCur === sentCur) {
          inflightCursor = null;
        }
      }
      pumpRetryQueue();
    });
  }

  function scheduleRetry(snapshot) {
    const attempts = (snapshot.attempts || 0) + 1;
    if (attempts > 4 || !(snapshot.seconds > 0.05)) {
      console.error('[MCGlobalPlayer] dropped playtime commit after retries', snapshot);
      return;
    }
    retryQueue.push({
      trackId: snapshot.trackId,
      seconds: snapshot.seconds,
      playlistId: snapshot.playlistId,
      endTrack: !!snapshot.endTrack,
      sentCur: snapshot.sentCur,
      generation: snapshot.generation,
      attempts
    });
    window.setTimeout(pumpRetryQueue, 800 * attempts);
  }

  function pumpRetryQueue() {
    if (commitInFlight || swapLock || !retryQueue.length) return;
    sendCommit(retryQueue.shift());
  }

  function commitPlaytime(endTrack = false, useKeepAlive = false) {
    if (swapLock || !audioEl || !state.currentTrack) return;
    const trackId = state.currentTrack.id;
    if (!trackId) return;

    if (String(activeTrackIdForCommit) !== String(trackId)) {
      activeTrackIdForCommit = trackId;
      lastCommittedPlaytime = 0;
    }

    const cur = playbackClock?.read() ?? 0;
    const delta = uncommittedSeconds(trackId, cur);
    if (!(delta > 0.05)) return;
    // Playback only buffers. Pause, track end, a track change, and leaving
    // the page send one commit for the whole listen.
    if (!endTrack && !useKeepAlive && delta < MIN_COMMIT_SECONDS) return;

    const snapshot = {
      trackId,
      seconds: delta,
      playlistId: resolvePlaylistId(),
      activePlayback: resolveMiniActivePlayback(state.currentTrack),
      endTrack: !!endTrack,
      useKeepAlive: !!useKeepAlive,
      sentCur: cur,
      generation: commitGeneration,
      attempts: 0
    };
    if (commitInFlight && !useKeepAlive) {
      if (endTrack) retryQueue.push(snapshot);
      return;
    }
    sendCommit(snapshot);
  }

  function flushPreviousTrack(previousTrack) {
    if (!previousTrack || !previousTrack.id || !audioEl) return;
    const trackId = previousTrack.id;
    const cur = playbackClock?.read() ?? 0;
    const seconds = uncommittedSeconds(trackId, cur);
    if (!(seconds > 0.05)) return;
    const snapshot = {
      trackId,
      seconds,
      playlistId: resolvePlaylistId(),
      activePlayback: resolveMiniActivePlayback(previousTrack),
      endTrack: true,
      useKeepAlive: false,
      sentCur: cur,
      generation: commitGeneration,
      attempts: 0
    };
    if (commitInFlight) retryQueue.push(snapshot);
    else sendCommit(snapshot);
  }

  function loadState() {
    try {
      let navigation;
      try {
        navigation = JSON.parse(sessionStorage.getItem(NAVIGATION_KEY) || 'null');
        sessionStorage.removeItem(NAVIGATION_KEY);
      } catch (error) {
        // Persistent player preferences can still be available.
      }
      const canResume = navigation &&
        navigation.username === (document.body.dataset.username || '') &&
        Date.now() - navigation.savedAt < 30000;
      const saved = canResume ? navigation.player : localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        state.currentTrack = parsed.currentTrack || null;
        state.currentTime = parsed.currentTime || 0;
        state.duration = parsed.duration || 0;
        if (window.MCAudioNormalizer) {
          state.volume = window.MCAudioNormalizer.getMasterVolume();
          state.isMuted = window.MCAudioNormalizer.isMuted();
        } else {
          state.volume = parsed.volume !== undefined ? parsed.volume : 0.75;
          state.isMuted = !!parsed.isMuted;
        }
        state.isLoopFavourites = !!parsed.isLoopFavourites;
        state.isWindowOpen = false; // Always default window to closed/collapsed on fresh load
        state.isPlayerHidden = !!parsed.isPlayerHidden;
        state.miniView = parsed.miniView === 'cover' ? 'cover' : 'video';
        state.queue = Array.isArray(parsed.queue) ? compactQueue(parsed.queue) : [];
        const rawIdx = parseInt(parsed.queueIndex, 10) || 0;
        state.queueIndex = state.queue.length > 0 ? Math.max(0, Math.min(rawIdx, state.queue.length - 1)) : 0;
        const storedPlaylistId = parseInt(parsed.currentPlaylistId, 10);
        state.currentPlaylistId = Number.isFinite(storedPlaylistId) ? storedPlaylistId : null;
        resumeAfterNavigation = Boolean(canResume && state.currentTrack?.audio_url);
      }
    } catch (e) {
      console.warn('[MCGlobalPlayer] Failed to load saved state:', e);
    }
  }

  function saveState(rememberNavigation = false) {
    try {
      const libraryMedia = rememberNavigation && libraryTrack
        ? window.MCLibraryPlayer?.getPlayingMedia?.()
        : null;
      const media = libraryMedia || audioEl;
      const track = libraryMedia ? libraryTrack : state.currentTrack;
      const compactTracks = libraryMedia ? [] : compactQueue(state.queue);
      const player = JSON.stringify({
        currentTrack: track,
        currentTime: media?.currentTime ?? state.currentTime,
        duration: media?.duration ?? state.duration,
        volume: state.volume,
        isMuted: state.isMuted,
        isLoopFavourites: state.isLoopFavourites,
        isWindowOpen: state.isWindowOpen,
        miniView: state.miniView,
        isPlayerHidden: state.isPlayerHidden,
        queue: compactTracks,
        queueIndex: libraryMedia ? 0 : state.queueIndex,
        currentPlaylistId: libraryMedia ? null : state.currentPlaylistId
      });
      localStorage.setItem(STORAGE_KEY, player);
      if (rememberNavigation) {
        sessionStorage.removeItem(NAVIGATION_KEY);
        if (media && !media.paused && !media.ended && track?.audio_url) {
          sessionStorage.setItem(NAVIGATION_KEY, JSON.stringify({
            player,
            username: document.body.dataset.username || '',
            savedAt: Date.now()
          }));
        }
      }
    } catch (e) {}
  }

  function formatTime(seconds) {
    if (!seconds || isNaN(seconds) || seconds < 0) return '00:00';
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  }

  let lastPositionPublish = 0;
  let displayOpen = false;
  let displayMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
  let displayClockTimer = null;
  let displayCoverKey = '';

  function setCover(img, url) {
    if (!img) return;
    const next = url || '/static/img/default_cover.jpg';
    if (img.getAttribute('src') !== next) img.src = next;
  }

  function renderDisplayCalendar(cover) {
    const grid = document.getElementById('mc-cal-grid');
    const label = document.getElementById('mc-cal-label');
    if (!grid || !label) return;
    const monthKey = `${displayMonth.getFullYear()}-${displayMonth.getMonth()}-${cover || ''}`;
    if (grid.dataset.key === monthKey) return;
    grid.dataset.key = monthKey;
    label.textContent = displayMonth.toLocaleDateString(undefined, { month: 'long', year: 'numeric' });
    const year = displayMonth.getFullYear();
    const month = displayMonth.getMonth();
    const firstWeekday = (new Date(year, month, 1).getDay() + 6) % 7;
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const today = new Date();
    grid.replaceChildren();
    for (let i = 0; i < firstWeekday; i += 1) {
      const blank = document.createElement('span');
      blank.className = 'mc-cal-day is-out';
      grid.appendChild(blank);
    }
    for (let day = 1; day <= daysInMonth; day += 1) {
      const cell = document.createElement('span');
      cell.className = 'mc-cal-day';
      const isToday = today.getFullYear() === year && today.getMonth() === month && today.getDate() === day;
      if (isToday) {
        cell.classList.add('is-today');
        if (cover) {
          const art = document.createElement('img');
          art.src = cover;
          art.alt = '';
          cell.appendChild(art);
        }
      }
      const number = document.createElement('span');
      number.textContent = String(day);
      cell.appendChild(number);
      grid.appendChild(cell);
    }
  }

  function syncDisplayStage(track, isPlaying, current, duration) {
    const stage = document.getElementById('mc-display-stage');
    if (!stage) return;
    document.getElementById('mc-mini-player-container')?.classList.toggle('is-display-open', displayOpen);
    if (!displayOpen) {
      stage.hidden = true;
      return;
    }
    stage.hidden = false;
    const cover = track?.image_url || '/static/img/default_cover.jpg';
    const title = track?.title || track?.trackname || 'MusicChain';
    const artist = track?.artist || track?.artistname || 'MusicChain';
    setCover(document.getElementById('mc-display-cover'), cover);
    setCover(document.getElementById('mc-cal-cover'), cover);
    const bg = document.getElementById('mc-display-bg');
    if (bg && displayCoverKey !== cover) {
      displayCoverKey = cover;
      bg.style.backgroundImage = `url("${cover.replace(/"/g, '\\"')}")`;
    }
    const titleEl = document.getElementById('mc-display-title');
    const artistEl = document.getElementById('mc-display-artist');
    const calTitle = document.getElementById('mc-cal-title');
    const calArtist = document.getElementById('mc-cal-artist');
    if (titleEl) titleEl.textContent = title;
    if (artistEl) artistEl.textContent = artist;
    if (calTitle) calTitle.textContent = title;
    if (calArtist) calArtist.textContent = artist;
    const now = new Date();
    const clock = document.getElementById('mc-display-clock');
    const date = document.getElementById('mc-display-date');
    if (clock) clock.textContent = now.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
    if (date) date.textContent = now.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
    const currentEl = document.getElementById('mc-display-current');
    const totalEl = document.getElementById('mc-display-total');
    if (currentEl) currentEl.textContent = formatTime(current);
    if (totalEl) totalEl.textContent = formatTime(duration);
    const bar = document.getElementById('mc-display-progress');
    if (bar) bar.style.width = `${duration > 0 ? Math.min(100, (current / duration) * 100) : 0}%`;
    const playIcon = document.getElementById('mc-display-play-icon');
    if (playIcon) playIcon.textContent = isPlaying ? '⏸' : '▶';
    renderDisplayCalendar(cover);
  }

  function setDisplayOpen(open) {
    displayOpen = open;
    if (displayClockTimer) {
      clearInterval(displayClockTimer);
      displayClockTimer = null;
    }
    if (displayOpen) {
      displayClockTimer = setInterval(() => updateUI(), 1000);
    }
    updateUI();
  }

  function getDOMElements() {
    return {
      container: document.getElementById('mc-mini-player-container'),
      dock: document.getElementById('mc-mini-player-dock'),
      dockPlayBtn: document.getElementById('mc-dock-play-btn'),
      dockPlayIcon: document.getElementById('mc-dock-play-icon'),
      dockCover: document.getElementById('mc-dock-cover'),
      dockTitle: document.getElementById('mc-dock-title'),
      dockArtist: document.getElementById('mc-dock-artist'),
      dockLoopBtn: document.getElementById('mc-dock-loop-btn'),
      dockVizBtn: document.getElementById('mc-dock-viz-btn'),
      dockRtBtn: document.getElementById('mc-dock-rt-btn'),
      dockExpandBtn: document.getElementById('mc-dock-expand-btn'),
      dockCloseBtn: document.getElementById('mc-dock-close-btn'),
      dockInfoToggle: document.getElementById('mc-dock-info-toggle'),

      window: document.getElementById('mc-mini-player-window'),
      closeBtn: document.getElementById('mc-mini-close-btn'),
      minimizeBtn: document.getElementById('mc-mini-minimize-btn'),
      vizBtn: document.getElementById('mc-mini-viz-btn'),
      rtBtn: document.getElementById('mc-mini-rt-btn'),
      badge: document.getElementById('mc-mini-badge'),
      cover: document.getElementById('mc-mini-cover'),
      video: document.getElementById('mc-mini-video'),
      title: document.getElementById('mc-mini-title'),
      artist: document.getElementById('mc-mini-artist'),
      bpmPill: document.getElementById('mc-mini-bpm-pill'),
      moodPill: document.getElementById('mc-mini-mood-pill'),
      currentTime: document.getElementById('mc-mini-current-time'),
      totalTime: document.getElementById('mc-mini-total-time'),
      progressBar: document.getElementById('mc-mini-progress-bar'),
      seekInput: document.getElementById('mc-mini-seek'),

      playBtn: document.getElementById('mc-mini-play-btn'),
      playIcon: document.getElementById('mc-mini-play-icon'),
      prevBtn: document.getElementById('mc-mini-prev-btn'),
      nextBtn: document.getElementById('mc-mini-next-btn'),
      loopBtn: document.getElementById('mc-mini-loop-favs'),
      openLink: document.getElementById('mc-mini-open-link'),
      muteBtn: document.getElementById('mc-mini-mute-btn'),
      volumeSlider: document.getElementById('mc-mini-volume-slider'),
      queueText: document.getElementById('mc-mini-queue-text')
    };
  }

  function syncDominoPlay(isPlaying, track) {
    const dominoPlay = document.getElementById('i3-domino-play');
    const dominoPlayIcon = dominoPlay?.querySelector('.i3-domino-play-icon');
    if (!dominoPlay) return;

    const t = track || state.currentTrack;
    const title = t?.title || t?.trackname || '';
    const artist = t?.artist || t?.artistname || '';
    const label = title ? (artist ? `"${title}" ~ ${artist}` : `"${title}"`) : 'Media Player';

    dominoPlay.classList.toggle('is-playing', !!isPlaying);
    dominoPlay.setAttribute('data-state', isPlaying ? 'playing' : 'paused');
    dominoPlay.setAttribute('aria-label', isPlaying ? `Pause ${label}` : `Play ${label}`);
    dominoPlay.title = isPlaying
      ? `Pause ${label} (Click to pause, double-click to locate song)`
      : `Resume ${label} (Click to play, double-click to locate)`;

    if (dominoPlayIcon) {
      dominoPlayIcon.textContent = isPlaying ? '⏸' : '▶';
    }
  }

  function syncMiniVideoTime(video) {
    if (!video || video.seeking || libraryPlaying) return;
    if (!audioEl || !Number.isFinite(video.duration) || video.duration <= 0) return;
    const position = audioEl.currentTime;
    const target = position % video.duration;
    if (Math.abs(video.currentTime - target) > 0.35) video.currentTime = target;
  }

  function fitMiniVideoFrame(video) {
    const frame = document.getElementById('mc-mini-frame');
    if (!frame) return;
    const portrait = !video.hidden && video.videoWidth > 0 && video.videoHeight > video.videoWidth;
    frame.classList.toggle('is-portrait-video', portrait);
    if (portrait) frame.style.setProperty('--mc-mini-video-aspect', `${video.videoWidth} / ${video.videoHeight}`);
  }

  // ========== Fullscreen Visualizer ==========
  function getMiniVizAnalyser() {
    // The mini video is a silent picture. Tapping it into the audio graph
    // plays its soundtrack on top of the library track.
    const libraryMedia = libraryPlaying ? window.MCLibraryPlayer?.getPlayingMedia?.() : null;
    const media = (libraryMedia && libraryMedia !== videoEl) ? libraryMedia
      : ((audioEl && !audioEl.paused && !audioEl.ended) ? audioEl : null);
    if (!media || media === videoEl) return null;
    if (!miniVizState || miniVizState.media !== media) {
      const attached = window.MCVisualizer?.attachToMediaElement?.(media);
      if (attached?.analyser) {
        // Use a SEPARATE freq array — MCVisualizer shares one across all elements,
        // which causes the wrong element's data to be read.
        miniVizState = {
          media,
          analyser: attached.analyser,
          freq: new Uint8Array(attached.analyser.frequencyBinCount || 128),
        };
      } else {
        miniVizState = null;
      }
    }
    return miniVizState;
  }

  function drawMiniViz() {
    const canvas = document.getElementById('mc-mini-viz-canvas');
    if (!canvas) { miniVizRaf = null; return; }
    const ctx = canvas.getContext('2d');
    if (!ctx) { miniVizRaf = null; return; }

    const dpr = Math.max(1, window.devicePixelRatio || 1);
    const rect = canvas.getBoundingClientRect();
    const w = Math.max(1, Math.round(rect.width * dpr));
    const h = Math.max(1, Math.round(rect.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, rect.width, rect.height);

    const st = getMiniVizAnalyser();
    const hasAudio = st?.analyser && st.freq;

    if (hasAudio) {
      st.analyser.getByteFrequencyData(st.freq);
      const bins = st.freq.length;
      const padX = Math.floor(rect.width * 0.04);
      const padY = Math.floor(rect.height * 0.05);
      const usableW = rect.width - padX * 2;
      const usableH = rect.height - padY * 2;
      const activeBins = Math.max(1, bins - 6);
      const barWidth = 6;
      const barGap = 3;
      const barCount = Math.max(3, Math.min(activeBins, Math.floor(usableW / (barWidth + barGap))));
      const barStep = usableW / barCount;
      const baseY = rect.height - padY;

      for (let i = 0; i < barCount; i++) {
        const firstBin = Math.floor(i * activeBins / barCount);
        const endBin = Math.max(firstBin + 1, Math.floor((i + 1) * activeBins / barCount));
        let peak = 0;
        for (let b = firstBin; b < endBin && b < activeBins; b++) peak = Math.max(peak, st.freq[b]);
        const strength = Math.min(1, (peak / 255) * (1.25 - (i / barCount) * 0.4));
        const barHeight = Math.max(4, strength * usableH);
        const x = padX + i * barStep + (barStep - barWidth) / 2;
        const y = baseY - barHeight;
        ctx.globalAlpha = 0.18 + strength * 0.62;
        ctx.fillStyle = '#ff8c00';
        ctx.fillRect(x, y, barWidth, barHeight);
        ctx.globalAlpha = 0.60 + strength * 0.40;
        ctx.fillStyle = '#00e5ff';
        ctx.fillRect(x, y, barWidth, Math.min(5, barHeight));
      }
      ctx.globalAlpha = 1;
    } else {
      // Fallback for video-only / silent tracks: animated pulse bars.
      miniVizFallbackPhase += 0.03;
      const barCount = 48;
      const barWidth = 6;
      const barGap = 3;
      const usableW = rect.width * 0.92;
      const usableH = rect.height * 0.7;
      const baseY = rect.height * 0.9;
      const step = usableW / barCount;
      for (let i = 0; i < barCount; i++) {
        const wave = Math.sin(miniVizFallbackPhase + i * 0.35) * 0.5 + 0.5;
        const wave2 = Math.sin(miniVizFallbackPhase * 0.7 + i * 0.2) * 0.5 + 0.5;
        const strength = Math.min(1, (wave * 0.6 + wave2 * 0.4) * 0.8);
        const barHeight = Math.max(4, strength * usableH);
        const x = rect.width * 0.04 + i * step + (step - barWidth) / 2;
        const y = baseY - barHeight;
        ctx.globalAlpha = 0.15 + strength * 0.55;
        ctx.fillStyle = '#00e5ff';
        ctx.fillRect(x, y, barWidth, barHeight);
      }
      ctx.globalAlpha = 1;
    }

    miniVizRaf = requestAnimationFrame(drawMiniViz);
  }

  function startMiniViz() {
    if (miniVizRaf || !miniVizEnabled) return;
    miniVizRaf = requestAnimationFrame(drawMiniViz);
  }

  function stopMiniViz() {
    if (miniVizRaf) cancelAnimationFrame(miniVizRaf);
    miniVizRaf = null;
  }

  function isMiniFrameFullscreen() {
    const frame = document.getElementById('mc-mini-frame');
    return !!(frame && document.fullscreenElement === frame);
  }

  function syncMiniVizVisibility() {
    const canvas = document.getElementById('mc-mini-viz-canvas');
    if (!canvas) return;
    const fs = isMiniFrameFullscreen();
    canvas.classList.toggle('is-hidden', !fs || !miniVizEnabled);
    if (fs && miniVizEnabled) startMiniViz();
    else stopMiniViz();
    syncMiniRtOverlay(fs);
  }

  // ========== Fullscreen RT Resource Tracker ==========
  function getMiniRtEls() {
    if (miniRtEls) return miniRtEls;
    const overlay = document.getElementById('mc-mini-rt-overlay');
    if (!overlay) return null;
    miniRtEls = {
      fuel: overlay.querySelector('.rt-fuel b'),
      gas: overlay.querySelector('.rt-gas b'),
      mccc: overlay.querySelector('.rt-mccc b'),
      session: overlay.querySelector('.rt-session b'),
    };
    return miniRtEls;
  }

  async function pollMiniRt() {
    if (!isMiniFrameFullscreen()) { stopMiniRt(); return; }
    const els = getMiniRtEls();
    if (!els) { stopMiniRt(); return; }
    try {
      const [bal, sess] = await Promise.all([
        fetch('/user_current_balances', { credentials: 'same-origin' }).then(r => r.json()).catch(() => null),
        fetch('/user_session_stats', { credentials: 'same-origin' }).then(r => r.json()).catch(() => null),
      ]);
      if (bal) {
        if (els.fuel) els.fuel.textContent = Number(bal.fuel || 0).toFixed(2);
        if (els.gas) els.gas.textContent = Number(bal.gas || 0).toFixed(2);
        if (els.mccc) els.mccc.textContent = Number(bal.mccc || 0).toFixed(2);
      }
      if (sess && els.session) {
        els.session.textContent = Math.round(Number(sess.session_duration || 0)) + 's';
      }
    } catch (e) { /* RT unavailable */ }
    miniRtTimer = setTimeout(pollMiniRt, 5000);
  }

  function startMiniRt() {
    if (miniRtTimer) return;
    pollMiniRt();
  }

  function stopMiniRt() {
    if (miniRtTimer) { clearTimeout(miniRtTimer); miniRtTimer = null; }
  }

  function syncMiniRtOverlay(fs) {
    if (fs) startMiniRt();
    else stopMiniRt();
  }

  let miniVideoCheckedTrack = null;

  function refreshMiniVideo(track) {
    if (!track?.id || miniVideoCheckedTrack === track) return;
    miniVideoCheckedTrack = track;
    fetch(`/api/mini-player/track/${encodeURIComponent(track.id)}/video`, {
      credentials: 'same-origin', cache: 'no-store'
    }).then(response => {
      if (!response.ok) throw new Error('Could not check track video');
      return response.json();
    }).then(({video_url, playback_mode, video_resolution}) => {
      if ((libraryTrack || state.currentTrack) !== track) return;
      if (playback_mode) track.playback_mode = playback_mode;
      if (video_resolution) track.video_resolution = video_resolution;
      if (track.video_url === video_url) return;
      track.video_url = video_url;
      syncMiniVisual();
      saveState();
    }).catch(() => {
      if (miniVideoCheckedTrack === track) miniVideoCheckedTrack = null;
    });
  }

  function silenceMiniVideo(video) {
    if (!video) return;
    video.dataset.mcLoudness = 'skip';
    if (!video.muted) video.muted = true;
    if (video.volume !== 0) video.volume = 0;
  }

  function parkMiniFrameForFullscreen(frame) {
    if (!frame || frame.parentElement === document.body) return;
    miniFrameAnchor = { parent: frame.parentElement, next: frame.nextSibling };
    document.body.appendChild(frame);
    document.body.classList.add('mc-mini-fs-active');
  }

  function restoreMiniFrame(frame) {
    document.body.classList.remove('mc-mini-fs-active');
    if (!frame || !miniFrameAnchor) return;
    const { parent, next } = miniFrameAnchor;
    miniFrameAnchor = null;
    if (!parent || !parent.isConnected) return;
    if (next && next.parentElement === parent) parent.insertBefore(frame, next);
    else parent.appendChild(frame);
  }

  function syncLibraryPicture(position) {
    const video = videoEl || document.getElementById('mc-mini-video');
    if (!video || video.hidden || !libraryPlaying || !isMiniFrameFullscreen()) return;
    silenceMiniVideo(video);
    if (Number.isFinite(video.duration) && video.duration > 0 && !video.seeking && Number.isFinite(position)) {
      const target = ((position % video.duration) + video.duration) % video.duration;
      if (Math.abs(video.currentTime - target) > 0.5) video.currentTime = target;
    }
    if (video.paused) video.play().catch(() => {});
  }

  function syncMiniVisual(els = getDOMElements()) {
    if (!els.video) return;
    const track = libraryTrack || state.currentTrack;
    const hasVideo = Boolean(track?.video_url);
    const showVideo = hasVideo && state.miniView === 'video';
    const viewLabel = document.getElementById('mc-mini-view-label');
    const viewSelect = document.getElementById('mc-mini-view');
    if (viewLabel) viewLabel.hidden = !hasVideo;
    if (viewSelect) viewSelect.value = showVideo ? 'video' : 'cover';

    if (els.cover) {
      const cover = track?.image_url || '/static/img/default_cover.jpg';
      if (els.cover.getAttribute('src') !== cover) els.cover.src = cover;
      els.cover.hidden = showVideo;
    }
    els.video.hidden = !showVideo;
    fitMiniVideoFrame(els.video);
    if (!showVideo) {
      els.video.pause();
      if (!hasVideo && els.video.hasAttribute('src')) {
        els.video.removeAttribute('src');
        els.video.load();
      }
      return;
    }
    if (els.video.getAttribute('src') !== track.video_url) {
      els.video.src = track.video_url;
      els.video.load();
    }
    // Picture only. The file's soundtrack stays silent so it cannot double
    // the library block. While the block owns playback the reel runs only in
    // fullscreen, synced to that block.
    silenceMiniVideo(els.video);
    const frameFullscreen = isMiniFrameFullscreen();
    const miniOwnsPlayback = !libraryPlaying && state.isPlaying && !state.isPlayerHidden && state.isWindowOpen;
    if (miniOwnsPlayback || (libraryPlaying && frameFullscreen)) {
      if (libraryPlaying) {
        syncLibraryPicture(window.MCLibraryPlayer?.getCurrentTime?.());
      } else if (els.video.paused) {
        syncMiniVideoTime(els.video);
        els.video.play().catch(() => {});
      }
    } else if (!els.video.paused) {
      els.video.pause();
    }
  }

  function updateUI() {
    const els = getDOMElements();
    if (!els.dock) return;
    const isVisibleAndOpen = !state.isPlayerHidden && state.isWindowOpen;
    const isPlaying = libraryTrack ? libraryPlaying : state.isPlaying;
    const t = libraryTrack || state.currentTrack;
    els.container?.classList.toggle('is-window-open', isVisibleAndOpen);

    // Visibility management (Completely hidden vs Dock vs Window)
    if (state.isPlayerHidden) {
      els.dock.classList.add('is-hidden');
      els.dock.style.setProperty('display', 'none', 'important');
      if (els.window) {
        els.window.classList.add('is-hidden');
        els.window.style.setProperty('display', 'none', 'important');
      }
    } else {
      els.dock.classList.remove('is-hidden');
      els.dock.style.setProperty('display', 'flex', 'important');
      if (els.window) {
        if (state.isWindowOpen) {
          els.window.classList.remove('is-hidden');
          els.window.style.setProperty('display', 'flex', 'important');
        } else {
          els.window.classList.add('is-hidden');
          els.window.style.setProperty('display', 'none', 'important');
        }
      }
    }

    // Sync Domino sidebar buttons (Play/Pause & Media Player)
    const dominoPlayerBtn = document.getElementById('i3-domino-player');
    if (dominoPlayerBtn) {
      dominoPlayerBtn.classList.toggle('active', isVisibleAndOpen);
      dominoPlayerBtn.setAttribute('aria-expanded', String(isVisibleAndOpen));
    }

    syncDominoPlay(isPlaying, t);

    // Play/Pause Icons inside Mini Player
    const playSymbol = isPlaying ? '⏸' : '▶';
    if (els.dockPlayIcon) els.dockPlayIcon.textContent = playSymbol;
    if (els.playIcon) els.playIcon.textContent = playSymbol;

    syncMiniVisual(els);
    if (libraryTrack) {
      updateTimeline(els, window.MCLibraryPlayer.getCurrentTime(), window.MCLibraryPlayer.getDuration());
    } else {
      updateTimeline(els, audioEl?.currentTime || 0, audioEl?.duration || 0);
    }

    // Track metadata
    if (t) {
      const trackTitle = t.title || t.trackname || `Track #${t.id}`;
      const artistName = t.artist || t.artistname || 'MusicChain';

      if (els.dockCover) setCover(els.dockCover, t.image_url);
      if (els.dockTitle) els.dockTitle.textContent = trackTitle;
      if (els.dockArtist) els.dockArtist.textContent = artistName;
      if (els.title) els.title.textContent = trackTitle;
      if (els.artist) els.artist.textContent = artistName;

      const indicator = document.getElementById('mc-mini-playback-indicator');
      if (indicator) {
        indicator.classList.toggle('is-playing', !!isPlaying);
        indicator.textContent = isPlaying ? 'LIVE' : 'PAUSED';
      }

      if (els.bpmPill) {
        if (t.bpm) {
          els.bpmPill.textContent = `${t.bpm} BPM`;
          els.bpmPill.style.display = 'inline-block';
        } else {
          els.bpmPill.style.display = 'none';
        }
      }

      if (els.moodPill) {
        if (t.mood_tag) {
          els.moodPill.textContent = t.mood_tag;
          els.moodPill.style.display = 'inline-block';
        } else {
          els.moodPill.style.display = 'none';
        }
      }

      if (els.openLink && t.id) {
        const encTitle = encodeURIComponent((trackTitle || 'track').replace(/ /g, '+'));
        els.openLink.href = `/track/${t.id}/${encTitle}`;
        els.openLink.style.display = 'flex';
      }
    } else {
      if (els.dockTitle) els.dockTitle.textContent = 'MusicChain Player';
      if (els.dockArtist) els.dockArtist.textContent = 'Click to loop favourites';
      if (els.title) els.title.textContent = 'Ready to play';
      if (els.artist) els.artist.textContent = 'Select track or loop favourites';
      if (els.openLink) els.openLink.style.display = 'none';
    }

    // Favourites loop button state
    if (els.dockLoopBtn) {
      els.dockLoopBtn.classList.toggle('active', state.isLoopFavourites);
    }
    if (els.loopBtn) {
      els.loopBtn.classList.toggle('active', state.isLoopFavourites);
    }

    // Badge status
    if (els.badge) {
      if (state.isLoopFavourites) {
        els.badge.textContent = '🔁 Loop Favs';
        els.badge.className = 'mc-mini-badge looping';
      } else if (isPlaying) {
        els.badge.textContent = 'Playing';
        els.badge.className = 'mc-mini-badge';
      } else {
        els.badge.textContent = 'Paused';
        els.badge.className = 'mc-mini-badge';
      }
    }

    // Queue text
    if (els.queueText && state.queue.length > 0) {
      els.queueText.textContent = `${state.queueIndex + 1} / ${state.queue.length}`;
    }

    const shownTime = libraryTrack
      ? (window.MCLibraryPlayer?.getCurrentTime?.() || 0)
      : (audioEl?.currentTime || 0);
    const shownDuration = libraryTrack
      ? (window.MCLibraryPlayer?.getDuration?.() || 0)
      : (audioEl?.duration || 0);
    syncDisplayStage(t, isPlaying, shownTime, shownDuration);

    try {
      document.dispatchEvent(new CustomEvent('mc:global-player-state', {
        detail: {
          track: t || null,
          isPlaying: !!isPlaying,
          playlistId: state.currentPlaylistId,
          queue: state.queue,
          queueIndex: state.queueIndex,
          currentTime: libraryTrack ? (window.MCLibraryPlayer?.getCurrentTime?.() || 0) : (audioEl?.currentTime || 0),
          duration: libraryTrack ? (window.MCLibraryPlayer?.getDuration?.() || 0) : (audioEl?.duration || 0)
        }
      }));
    } catch (e) {}
  }

  function playTrack(track, autoStart = true, playlistId) {
    const normalized = normalizeQueueTrack(track) || track;
    if (!normalized || !normalized.audio_url) return;
    track = normalized;

    // Flush the track that was actually playing, then lock commits while the
    // element position is reset so those seconds cannot land on the next track.
    swapLock = true;
    try {
      if (state.currentTrack?.id) flushPreviousTrack(state.currentTrack);
      commitGeneration += 1;
      libraryTrack = null;
      libraryPlaying = false;
      activeTrackIdForCommit = track.id;
      lastCommittedPlaytime = 0;

    if (playlistId !== undefined) {
      const parsedPlaylistId = parseInt(playlistId, 10);
      state.currentPlaylistId = Number.isFinite(parsedPlaylistId) ? parsedPlaylistId : null;
    }

    state.currentTrack = track;
    miniVizState = null; // re-attach analyser to the new media element
    if (state.isWindowOpen && !state.isPlayerHidden) refreshMiniVideo(track);

    if (!audioEl) {
      audioEl = document.getElementById('mc-global-audio');
    }
    if (!videoEl) {
      videoEl = document.getElementById('mc-mini-video');
    }
    if (audioEl) {
      if (track.id) {
        audioEl.dataset.trackId = track.id;
      }
      audioEl.src = track.audio_url;
      audioEl.currentTime = 0;
      playbackClock?.reset();
    }
    } finally {
      swapLock = false;
    }
    if (!audioEl) return;

    if (autoStart) {
      claimPlaybackLock();
      // Guarantee exclusivity: pause library player and playlist audio
      pauseLibraryPlayback();
      if (window.playlistManager && window.playlistManager.audio) {
        try {
          window.playlistManager.audio.pause();
          window.playlistManager.isPlaying = false;
          window.playlistManager.updatePlayPauseButton?.();
        } catch (e) {}
      }

      // Resume AudioContext if suspended (especially needed in Firefox/Safari)
      if (window.MCVisualizer?.audioCtx && window.MCVisualizer.audioCtx.state === 'suspended') {
        window.MCVisualizer.audioCtx.resume().catch(() => {});
      }

      // Explicit load to reset state for Firefox / WebKit
      try { audioEl.load(); } catch (e) {}

      const playPromise = audioEl.play();
      if (playPromise !== undefined) {
        playPromise
          .then(() => {
            if (audioEl.paused || state.currentTrack !== track) return;
            state.isPlaying = true;
            syncDominoPlay(true, track);
            // Auto open / unhide media player when track starts playing
            state.isPlayerHidden = false;
            updateUI();
            saveState();
          })
          .catch(err => {
            if (err?.name === 'AbortError') return;
            console.warn('[MCGlobalPlayer] Play blocked or failed:', err);
            state.isPlaying = false;
            syncDominoPlay(false, track);
            updateUI();
          });
      }
    } else {
      state.isPlaying = false;
      syncDominoPlay(false, track);
      updateUI();
    }
  }

  function loadAndPlayFavourites(autoStart = true) {
    state.isLoopFavourites = true;
    updateUI();
    return fetch('/api/user-favourites/playable')
      .then(res => res.json())
      .then(data => {
        if (data.success && data.tracks && data.tracks.length > 0) {
          state.queue = data.tracks;
          state.queueIndex = 0;
          playTrack(state.queue[0], autoStart, null);
        } else {
          state.isLoopFavourites = false;
          updateUI();
        }
      })
      .catch(err => {
        console.error('[MCGlobalPlayer] Error loading favourites:', err);
        state.isLoopFavourites = false;
        updateUI();
      });
  }

  function libraryOwnsPlayback() {
    if (audioEl && !audioEl.paused && !audioEl.ended) return false;
    const library = window.MCLibraryPlayer;
    if (!library) return false;
    if (typeof library.isLibraryPlaying === 'function') return library.isLibraryPlaying();
    return typeof library.isPlaying === 'function' && library.isPlaying();
  }

  function togglePlay() {
    if (!audioEl) {
      audioEl = document.getElementById('mc-global-audio');
    }
    if (!videoEl) {
      videoEl = document.getElementById('mc-mini-video');
    }
    if (!audioEl) return;

    if (libraryTrack || libraryOwnsPlayback()) {
      if (libraryOwnsPlayback()) pauseLibraryPlayback();
      else window.MCLibraryPlayer?.play(libraryTrack.id);
      return;
    }

    // 1. If no track is currently set
    if (!state.currentTrack) {
      if (state.queue.length > 0) {
        playTrack(state.queue[state.queueIndex || 0], true);
      } else {
        // Prime audio element & AudioContext synchronously within user click gesture for Firefox
        try {
          if (window.MCVisualizer?.audioCtx && window.MCVisualizer.audioCtx.state === 'suspended') {
            window.MCVisualizer.audioCtx.resume().catch(() => {});
          }
          audioEl.play().catch(() => {});
        } catch (e) {}

        // Automatically fetch favourites and start playing immediately on Play!
        loadAndPlayFavourites(true);
      }
      return;
    }

    // 2. If track is set but audio source is missing or not yet attached
    if (!audioEl.src || audioEl.src === '' || audioEl.src === window.location.href) {
      playTrack(state.currentTrack, true);
      return;
    }

    // 3. Normal play/pause toggle
    if (audioEl.paused) {
      // A finished track must restart. play() at the end fires "ended" and
      // would skip to the next queue item.
      if (audioEl.ended || (audioEl.duration && audioEl.currentTime >= audioEl.duration - 0.05)) {
        playbackClock?.seek(0);
      }
      claimPlaybackLock();
      // Guarantee exclusivity: pause library player and playlist audio
      pauseLibraryPlayback();
      if (window.playlistManager && window.playlistManager.audio) {
        try {
          window.playlistManager.audio.pause();
          window.playlistManager.isPlaying = false;
          window.playlistManager.updatePlayPauseButton?.();
        } catch (e) {}
      }

      // Resume AudioContext if suspended
      if (window.MCVisualizer?.audioCtx && window.MCVisualizer.audioCtx.state === 'suspended') {
        window.MCVisualizer.audioCtx.resume().catch(() => {});
      }

      const playPromise = audioEl.play();
      if (playPromise !== undefined) {
        playPromise
          .then(() => {
            if (audioEl.paused) return;
            state.isPlaying = true;
            syncDominoPlay(true, state.currentTrack);
            updateUI();
            saveState();
          })
          .catch(err => {
            if (err?.name === 'AbortError') return;
            console.warn('[MCGlobalPlayer] Resume failed:', err);
            state.isPlaying = false;
            updateUI();
          });
      }
    } else {
      audioEl.pause();
      if (videoEl) {
        videoEl.pause();
      }
      state.isPlaying = false;
      syncDominoPlay(false, state.currentTrack);
      updateUI();
      saveState();
    }
  }

  function nextTrack() {
    // Only let track-page suggestions take over when NOT playing an explicit playlist queue
    if (!state.currentPlaylistId && window.MCTrackPage) {
      const nextId = window.MCTrackPage.nextPickId();
      if (nextId) return window.MCTrackPage.activate(nextId, { history: 'replace' });
    }
    if (libraryTrack || (window.MCLibraryPlayer?.playNext && state.queue.length === 0)) {
      return window.MCLibraryPlayer?.playNext?.();
    }
    if (state.queue.length === 0) return;
    if (state.queue.length === 1) {
      if (state.isLoopFavourites) {
        playTrack(state.queue[0], true);
      }
      return;
    }
    state.queueIndex = (state.queueIndex + 1) % state.queue.length;
    playTrack(state.queue[state.queueIndex], true);
  }

  function prevTrack() {
    // Only let track-page catalog navigation take over when NOT playing an explicit playlist queue
    if (!state.currentPlaylistId && window.MCTrackPage) {
      if (window.MCLibraryPlayer?.getCurrentTime?.() > 3) {
        window.MCTrackPage.restartIfPast(3);
        return;
      }
      const prevId = window.MCTrackPage.previousTrackId();
      if (prevId) return window.MCTrackPage.activate(prevId, { history: 'replace' });
      window.MCTrackPage.restartIfPast(0);
      return;
    }
    if (libraryTrack) return window.MCLibraryPlayer.playPrevious();
    if (state.queue.length === 0) return;
    if (audioEl && audioEl.currentTime > 3) {
      playbackClock?.seek(0);
      return;
    }
    state.queueIndex = (state.queueIndex - 1 + state.queue.length) % state.queue.length;
    playTrack(state.queue[state.queueIndex], true);
  }

  function loopFavourites() {
    state.isLoopFavourites = !state.isLoopFavourites;
    updateUI();

    if (state.isLoopFavourites) {
      if (state.queue.length > 0) {
        if (!state.isPlaying) {
          playTrack(state.queue[state.queueIndex || 0], true);
        }
      } else {
        loadAndPlayFavourites(true);
      }
    }
    saveState();
  }

  function shuffleArray(items) {
    const arr = items.slice();
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  function setQueue(tracks, startIndex = 0, playlistId = null, autoStart = true, openWindow = true) {
    const queue = compactQueue(tracks);
    if (queue.length === 0) return false;
    const clampedIdx = Math.max(0, Math.min(parseInt(startIndex, 10) || 0, queue.length - 1));
    consecutiveQueueErrors = 0;
    state.queue = queue;
    state.queueIndex = clampedIdx;
    state.isLoopFavourites = false;
    if (openWindow !== false) {
      state.isWindowOpen = true;
    }
    state.isPlayerHidden = false;
    playTrack(state.queue[clampedIdx], autoStart, playlistId);
    return true;
  }

  function playPlaylist(playlistId, options = {}) {
    if (!playlistId) return Promise.resolve(false);
    const startWithTracks = (rawTracks) => {
      let queue = compactQueue(rawTracks);
      if (queue.length === 0) {
        if (!options.silent) alert('This playlist has no playable tracks.');
        return false;
      }
      if (options.shuffle) {
        queue = shuffleArray(queue);
      }
      let startIdx = 0;
      if (options.startTrackId !== undefined && options.startTrackId !== null) {
        const foundIdx = queue.findIndex(t => String(t.id) === String(options.startTrackId));
        if (foundIdx >= 0) startIdx = foundIdx;
      }
      return setQueue(queue, startIdx, playlistId, options.autoStart !== false, options.openWindow);
    };

    if (Array.isArray(options.tracks) && options.tracks.length > 0) {
      return Promise.resolve(startWithTracks(options.tracks));
    }

    return fetch(`/playlists/${playlistId}/tracks`, {
      headers: {
        'Accept': 'application/json',
        'X-Requested-With': 'XMLHttpRequest'
      }
    })
      .then(res => res.json())
      .then(data => {
        const tracks = data.tracks || (Array.isArray(data) ? data : []);
        return startWithTracks(tracks);
      })
      .catch(err => {
        console.error('[MCGlobalPlayer] Error loading playlist:', err);
        return false;
      });
  }

  function openVisualizer() {
    const viz = document.getElementById('mc-viz-overlay');
    const isOpen = viz && viz.classList.contains('is-open');
    if (isOpen) {
      if (window.MCVizOverlay && typeof window.MCVizOverlay.close === 'function') {
        window.MCVizOverlay.close();
      } else {
        viz.classList.remove('is-open');
        viz.setAttribute('aria-hidden', 'true');
      }
      return;
    }
    if (window.MCVizOverlay && typeof window.MCVizOverlay.open === 'function') {
      window.MCVizOverlay.open(audioEl || null);
    } else if (viz) {
      viz.classList.add('is-open');
      viz.setAttribute('aria-hidden', 'false');
    }
  }

  function openResourceTracker() {
    if (window.resourceTracker && typeof window.resourceTracker.toggleResourceSidebar === 'function') {
      const sidebar = document.getElementById('resource-tracker-sidebar');
      if (sidebar && !sidebar.classList.contains('show')) {
        window.resourceTracker.toggleResourceSidebar();
      } else if (!sidebar) {
        window.resourceTracker.toggleResourceSidebar();
      }
    } else {
      const sidebar = document.getElementById('resource-tracker-sidebar');
      if (sidebar) {
        sidebar.classList.add('show');
      }
    }
  }

  function hidePlayer() {
    state.isPlayerHidden = true;
    state.isWindowOpen = false;
    updateUI();
    saveState();
  }

  function minimizeWindow() {
    state.isPlayerHidden = false;
    state.isWindowOpen = false;
    updateUI();
    saveState();
  }

  function expandWindow() {
    state.isPlayerHidden = false;
    if (!state.isWindowOpen) miniVideoCheckedTrack = null;
    state.isWindowOpen = true;
    updateUI();
    refreshMiniVideo(libraryTrack || state.currentTrack);
    saveState();
  }

  function toggleWindow(forceState) {
    if (forceState !== undefined) {
      if (forceState) {
        expandWindow();
      } else {
        hidePlayer();
      }
      return;
    }

    // A minimized dock counts as a closed window for the Domino button.
    if (state.isPlayerHidden || !state.isWindowOpen) {
      expandWindow();
    } else {
      hidePlayer();
    }
  }

  function updateTimeline(els, position, duration) {
    const ready = Number.isFinite(duration) && duration > 0;
    if (els.currentTime) els.currentTime.textContent = formatTime(position);
    if (els.totalTime) els.totalTime.textContent = formatTime(ready ? duration : 0);
    const percent = ready ? Math.min(100, Math.max(0, position / duration * 100)) : 0;
    if (els.progressBar) els.progressBar.style.width = `${percent}%`;
    if (els.seekInput) {
      els.seekInput.disabled = !ready;
      els.seekInput.value = percent;
      els.seekInput.setAttribute('aria-valuetext', `${formatTime(position)} / ${formatTime(ready ? duration : 0)}`);
    }
    const now = Date.now();
    if (now - lastPositionPublish >= 1000) {
      lastPositionPublish = now;
      document.dispatchEvent(new CustomEvent('mc:playback-position', {
        detail: { currentTime: position || 0, duration: ready ? duration : 0 }
      }));
    }
  }

  function initListeners() {
    audioEl = document.getElementById('mc-global-audio');
    videoEl = document.getElementById('mc-mini-video');
    const els = getDOMElements();

    if (audioEl) {
      playbackClock = window.MCPlaybackClock(audioEl);
      if (window.MCAudioNormalizer) {
        state.volume = window.MCAudioNormalizer.getMasterVolume();
        state.isMuted = window.MCAudioNormalizer.isMuted();
        window.MCAudioNormalizer.registerMediaElement(audioEl);
        window.MCAudioNormalizer.applyVolume(audioEl, state.volume);
        window.MCAudioNormalizer.syncAllSliders();
      } else {
        audioEl.volume = state.volume;
        audioEl.muted = state.isMuted;
        if (els.volumeSlider) els.volumeSlider.value = String(Math.round(state.volume * 100));
      }
      if (els.muteBtn) els.muteBtn.textContent = state.isMuted ? '🔇' : '🔊';

      let ignoreAudioPause = false;
      audioEl.addEventListener('play', () => {
        if (audioEl.paused) return;
        if (libraryPlaying) {
          ignoreAudioPause = true;
          audioEl.pause();
          ignoreAudioPause = false;
          return;
        }
        pauseLibraryPlayback();
        libraryTrack = null;
        libraryPlaying = false;
        claimPlaybackLock();
        state.isPlaying = true;
        if (state.currentTrack?.id) {
          audioEl.dataset.trackId = state.currentTrack.id;
        }
        syncDominoPlay(true, state.currentTrack);
        updateUI();
        saveState();

        // Dispatch trackPlaying event so resource tracker and sidebar start live tracking immediately
        const meta = {
          id: state.currentTrack?.id,
          title: state.currentTrack?.title || state.currentTrack?.trackname || 'Unknown Track',
          artist: state.currentTrack?.artist || state.currentTrack?.artistname || 'MusicChain'
        };
        document.dispatchEvent(new CustomEvent('trackPlaying', { detail: meta }));

        // Connect audio element and show Now Playing cube on non-lib pages as well
        if (window.MCVisualizer) {
          try {
            window.MCVisualizer.showNowPlaying(meta.title, meta.artist);
            window.MCVisualizer.attachToMediaElement(audioEl);
            window.MCVisualizer.setPaused(false);
          } catch (e) {
            console.warn('[MCGlobalPlayer] MCVisualizer play integration:', e);
          }
        } else if (window.MCAudioNormalizer) {
          window.MCAudioNormalizer.attachStandalone(audioEl);
        }
      });

      audioEl.addEventListener('pause', () => {
        if (ignoreAudioPause || yieldAudioToLibrary) return;
        state.isPlaying = false;
        if (videoEl) videoEl.pause();
        syncDominoPlay(false, state.currentTrack);
        updateUI();
        saveState();

        // Commit playtime on pause; the ended handler commits with endTrack=true
        if (!audioEl.ended) {
          commitPlaytime(true);
        }

        document.dispatchEvent(new CustomEvent('trackPaused', { 
          detail: { id: state.currentTrack?.id, currentTime: audioEl.currentTime } 
        }));

        if (window.MCVisualizer) {
          try {
            window.MCVisualizer.setPaused(true);
          } catch (e) {}
        }
      });

      const updateAudioTimeline = () => {
        if (libraryTrack) return;
        state.currentTime = audioEl.currentTime;
        if (videoEl) syncMiniVideoTime(videoEl);
        updateTimeline(els, audioEl.currentTime, audioEl.duration);
      };
      for (const event of ['timeupdate', 'loadedmetadata', 'seeked', 'emptied']) {
        audioEl.addEventListener(event, updateAudioTimeline);
      }

      audioEl.addEventListener('playing', () => {
        consecutiveQueueErrors = 0;
      });

      audioEl.addEventListener('ended', () => {
        // Commit end of track playtime to complete transaction
        commitPlaytime(true);
        document.dispatchEvent(new CustomEvent('trackEnded', { 
          detail: { id: state.currentTrack?.id } 
        }));

        if (window.MCVisualizer) {
          try {
            window.MCVisualizer.setPaused(true);
            if (!state.queue || state.queue.length <= 1) {
              window.MCVisualizer.hideNowPlaying();
            }
          } catch (e) {}
        }

        if (state.queue.length > 1) {
          nextTrack();
        } else if (window.MCLibraryPlayer?.playNext && window.MCLibraryPlayer.playNext(state.currentTrack?.id)) {
          return;
        } else if (state.isLoopFavourites && state.queue.length >= 1) {
          playbackClock?.seek(0);
          audioEl.play().catch(() => {});
        } else {
          state.isPlaying = false;
          if (videoEl) videoEl.pause();
          syncDominoPlay(false, state.currentTrack);
          updateUI();
          saveState();
        }
      });

      audioEl.addEventListener('error', () => {
        const mediaErr = audioEl.error;
        console.warn('[MCGlobalPlayer] Audio element error:', mediaErr?.code, mediaErr?.message || '');
        if (state.queue.length > 1 && consecutiveQueueErrors < state.queue.length - 1) {
          consecutiveQueueErrors += 1;
          nextTrack();
          return;
        }
        state.isPlaying = false;
        if (videoEl) videoEl.pause();
        syncDominoPlay(false, state.currentTrack);
        updateUI();
        saveState();
      });

      if (state.currentTrack?.audio_url) {
        const track = state.currentTrack;
        const position = state.currentTime;
        const resume = resumeAfterNavigation;
        resumeAfterNavigation = false;
        let restored = false;
        const restorePosition = () => {
          if (restored || state.currentTrack !== track) return;
          restored = true;
          const dur = Number.isFinite(audioEl.duration) ? audioEl.duration : 0;
          if (resume && dur > 0 && position >= dur - 0.15 && state.queue.length > 1) {
            nextTrack();
            return;
          }
          playbackClock.seek(position);
          if (resume && !audioEl.ended) {
            audioEl.play().catch((err) => {
              if (err?.name === 'AbortError') return;
              state.isPlaying = false;
              syncDominoPlay(false, track);
              updateUI();
              saveState();
            });
          }
        };
        audioEl.addEventListener('loadedmetadata', restorePosition, { once: true });
        audioEl.src = track.audio_url;
        try { audioEl.load(); } catch (e) {}
        if (audioEl.readyState >= 1) {
          restorePosition();
        }
        validateRestoredTrack(track);
      } else {
        loadAndPlayFavourites(false);
      }
    }

  function clearStaleRestoredTrack() {
    const wasLoopFavs = state.isLoopFavourites;
    state.currentTrack = null;
    state.queue = [];
    state.queueIndex = 0;
    state.currentTime = 0;
    state.duration = 0;
    state.isPlaying = false;
    state.isLoopFavourites = false;
    state.currentPlaylistId = null;
    if (audioEl) {
      try { audioEl.pause(); } catch (e) {}
      audioEl.removeAttribute('src');
      try { audioEl.load(); } catch (e) {}
    }
    if (videoEl) {
      try { videoEl.pause(); } catch (e) {}
      videoEl.removeAttribute('src');
      try { videoEl.load(); } catch (e) {}
    }
    try { localStorage.removeItem(STORAGE_KEY); } catch (e) {}
    try { sessionStorage.removeItem(NAVIGATION_KEY); } catch (e) {}
    syncDominoPlay(false, null);
    updateUI();
    if (wasLoopFavs) {
      loadAndPlayFavourites(false);
    }
  }

  function validateRestoredTrack(track) {
    if (!track?.id) return;
    fetch(`/api/track/${encodeURIComponent(track.id)}/identity`, { credentials: 'same-origin' })
      .then((res) => {
        if (res.status === 404 && state.currentTrack?.id === track.id) {
          clearStaleRestoredTrack();
        }
      })
      .catch(() => {});
  }

    // Video Player synchronization and click events
    if (videoEl) {
      silenceMiniVideo(videoEl);
      videoEl.addEventListener('play', () => silenceMiniVideo(videoEl));
      videoEl.addEventListener('volumechange', () => silenceMiniVideo(videoEl));
      videoEl.addEventListener('loadedmetadata', () => {
        fitMiniVideoFrame(videoEl);
        if (libraryPlaying && isMiniFrameFullscreen()) {
          syncLibraryPicture(window.MCLibraryPlayer?.getCurrentTime?.());
        } else {
          syncMiniVideoTime(videoEl);
        }
      });
      videoEl.addEventListener('click', (e) => {
        e.stopPropagation();
        togglePlay();
      });

      // The reel is muted and visual. Playback and playtime follow the audio
      // element; letting the reel's play/pause events drive audio was stopping
      // the track within a fraction of a second and skipping the pentablock.
    }

    const miniFrame = document.getElementById('mc-mini-frame');
    if (miniFrame) {
      miniFrame.style.cursor = 'pointer';
      miniFrame.addEventListener('click', (e) => {
        if (e.target.tagName !== 'BUTTON' && e.target.tagName !== 'A') {
          e.stopPropagation();
          togglePlay();
        }
      });
    }

    document.getElementById('mc-mini-view')?.addEventListener('change', event => {
      state.miniView = event.target.value === 'cover' ? 'cover' : 'video';
      syncMiniVisual(els);
      saveState();
      window.resourceTracker?.updateAllResourceData?.();
    });
    document.getElementById('mc-mini-display')?.addEventListener('click', () => setDisplayOpen(true));
    document.getElementById('mc-dock-display-btn')?.addEventListener('click', event => {
      event.stopPropagation();
      setDisplayOpen(true);
    });
    document.getElementById('mc-display-close')?.addEventListener('click', () => setDisplayOpen(false));
    document.getElementById('mc-display-play')?.addEventListener('click', () => togglePlay());
    document.getElementById('mc-display-prev')?.addEventListener('click', () => prevTrack());
    document.getElementById('mc-display-next')?.addEventListener('click', () => nextTrack());
    document.getElementById('mc-cal-prev')?.addEventListener('click', () => {
      displayMonth = new Date(displayMonth.getFullYear(), displayMonth.getMonth() - 1, 1);
      const grid = document.getElementById('mc-cal-grid');
      if (grid) delete grid.dataset.key;
      updateUI();
    });
    document.getElementById('mc-cal-next')?.addEventListener('click', () => {
      displayMonth = new Date(displayMonth.getFullYear(), displayMonth.getMonth() + 1, 1);
      const grid = document.getElementById('mc-cal-grid');
      if (grid) delete grid.dataset.key;
      updateUI();
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && displayOpen) setDisplayOpen(false);
    });

    const fullscreenButton = document.getElementById('mc-mini-fullscreen');
    fullscreenButton?.addEventListener('click', async () => {
      try {
        if (document.fullscreenElement) {
          await document.exitFullscreen();
          return;
        }
        if (!miniFrame?.requestFullscreen) {
          if (state.miniView === 'video') videoEl?.webkitEnterFullscreen?.();
          return;
        }
        // The window's backdrop-filter keeps the frame from covering the page,
        // so the library block and this video paint on top of each other.
        parkMiniFrameForFullscreen(miniFrame);
        await miniFrame.requestFullscreen();
      } catch (error) {
        restoreMiniFrame(miniFrame);
        console.warn('[MCGlobalPlayer] Fullscreen unavailable:', error);
      }
    });

    // Fullscreen visualizer: start/stop drawing when the frame enters/exits fullscreen.
    document.addEventListener('fullscreenchange', () => {
      const frame = document.getElementById('mc-mini-frame');
      if (!frame || document.fullscreenElement !== frame) restoreMiniFrame(frame);
      syncMiniVizVisibility();
      syncMiniVisual();
    });

    // Viz toggle button inside the fullscreen frame overlay.
    const vizToggle = document.getElementById('mc-mini-viz-toggle');
    vizToggle?.addEventListener('click', (e) => {
      e.stopPropagation();
      miniVizEnabled = !miniVizEnabled;
      vizToggle.classList.toggle('is-off', !miniVizEnabled);
      vizToggle.textContent = miniVizEnabled ? '📊' : '📊̶';
      syncMiniVizVisibility();
    });

    // Dock Buttons
    if (els.dockPlayBtn) {
      els.dockPlayBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        togglePlay();
      });
    }

    if (els.dockLoopBtn) {
      els.dockLoopBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        loopFavourites();
      });
    }

    if (els.dockVizBtn) {
      els.dockVizBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openVisualizer();
      });
    }

    if (els.dockRtBtn) {
      els.dockRtBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openResourceTracker();
      });
    }

    if (els.dockExpandBtn) {
      els.dockExpandBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        expandWindow();
      });
    }

    if (els.dockCloseBtn) {
      els.dockCloseBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        hidePlayer();
      });
    }

    if (els.dockInfoToggle) {
      els.dockInfoToggle.addEventListener('click', () => {
        expandWindow();
      });
    }

    // Window Buttons
    if (els.vizBtn) {
      els.vizBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openVisualizer();
      });
    }

    if (els.rtBtn) {
      els.rtBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openResourceTracker();
      });
    }

    if (els.minimizeBtn) {
      els.minimizeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        minimizeWindow();
      });
    }

    if (els.closeBtn) {
      els.closeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        hidePlayer();
      });
    }

    if (els.playBtn) {
      els.playBtn.addEventListener('click', () => togglePlay());
    }

    if (els.nextBtn) {
      els.nextBtn.addEventListener('click', () => nextTrack());
    }

    if (els.prevBtn) {
      els.prevBtn.addEventListener('click', () => prevTrack());
    }

    if (els.loopBtn) {
      els.loopBtn.addEventListener('click', () => loopFavourites());
    }

    els.seekInput?.addEventListener('input', () => {
      const percent = Number(els.seekInput.value);
      if (libraryTrack) window.MCLibraryPlayer.seekPercent(percent);
      else playbackClock?.seek(audioEl.duration * percent / 100);
    });

    document.addEventListener('trackPlaying', ({ detail }) => {
      if (detail?.source !== 'library') return;
      const playlistTrack = window.appData?.playlist?.find(track => String(track.id) === String(detail.id));
      if (String(libraryTrack?.id) !== String(detail.id)) {
        libraryTrack = {
          ...detail,
          audio_url: playlistTrack?.audioSrc || detail.audio_url,
          image_url: playlistTrack?.artworkUrl,
          video_url: playlistTrack?.videoSrc && playlistTrack.videoSrc !== 'null' ? playlistTrack.videoSrc : null,
          bpm: playlistTrack?.bpm,
          mood_tag: playlistTrack?.moodTag,
        };
      }
      libraryPlaying = true;
      if (audioEl && !audioEl.paused) {
        yieldAudioToLibrary = true;
        try { audioEl.pause(); } finally { yieldAudioToLibrary = false; }
      }
      state.isPlaying = false;
      silenceMiniVideo(videoEl);
      if (state.isWindowOpen && !state.isPlayerHidden) refreshMiniVideo(libraryTrack);
      updateUI();
    });
    for (const event of ['trackPaused', 'trackEnded']) {
      document.addEventListener(event, ({ detail }) => {
        if (detail?.source !== 'library' || String(detail.id) !== String(libraryTrack?.id)) return;
        libraryPlaying = false;
        updateUI();
      });
    }
    document.addEventListener('mc:library-timeline', ({ detail }) => {
      if (String(detail.id) !== String(libraryTrack?.id)) return;
      updateTimeline(els, detail.position, detail.duration);
      syncLibraryPicture(detail.position);
    });

    // Volume Slider (unified normalized scale across Mini Media Player & Library blocks)
    if (els.volumeSlider) {
      els.volumeSlider.addEventListener('input', (e) => {
        const val = parseFloat(e.target.value) / 100;
        if (!Number.isFinite(val)) return;
        state.volume = Math.max(0, Math.min(1, val));
        if (window.MCAudioNormalizer) {
          window.MCAudioNormalizer.setMasterVolume(state.volume, {
            source: 'mini-player',
            excludeEl: els.volumeSlider
          });
          state.isMuted = window.MCAudioNormalizer.isMuted();
        } else {
          if (audioEl) audioEl.volume = state.volume;
          if (libraryPlaying && window.MCLibraryPlayer?.setVolume) {
            window.MCLibraryPlayer.setVolume(state.volume);
          }
        }
        saveState();
      });
    }

    if (els.muteBtn) {
      els.muteBtn.addEventListener('click', () => {
        if (!audioEl && !window.MCAudioNormalizer) return;
        state.isMuted = !state.isMuted;
        if (window.MCAudioNormalizer) {
          window.MCAudioNormalizer.setMuted(state.isMuted, { source: 'mini-player' });
        } else if (audioEl) {
          audioEl.muted = state.isMuted;
        }
        els.muteBtn.textContent = state.isMuted ? '🔇' : '🔊';
        saveState();
      });
    }

    document.addEventListener('mc:volume-changed', ({ detail }) => {
      if (!detail) return;
      state.volume = detail.volume;
      state.isMuted = !!detail.muted;
      if (els.volumeSlider && detail.source !== 'mini-player') {
        els.volumeSlider.value = String(Math.round(state.volume * 100));
      }
      if (els.muteBtn) {
        els.muteBtn.textContent = (state.isMuted || state.volume <= 0.001) ? '🔇' : '🔊';
      }
    });

    // Global custom event hooks
    window.addEventListener('mc:play-track', (e) => {
      if (e.detail) {
        const playlistId = e.detail.playlist_id ?? e.detail.playlistId ?? null;
        playTrack(e.detail, true, playlistId);
        toggleWindow(true);
      }
    });

    window.addEventListener('mc:play-playlist', (e) => {
      if (e.detail?.playlistId) {
        playPlaylist(e.detail.playlistId, e.detail);
      }
    });

    // Domino Sidebar Integration (Play/Pause & Media Player toggle button)
    const dominoPlayerBtn = document.getElementById('i3-domino-player');
    if (dominoPlayerBtn && !dominoPlayerBtn._mcBound) {
      dominoPlayerBtn._mcBound = true;
      dominoPlayerBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        toggleWindow();
      });
    }

    const dominoPlayBtn = document.getElementById('i3-domino-play');
    if (dominoPlayBtn && !dominoPlayBtn._mcBound) {
      dominoPlayBtn._mcBound = true;
      dominoPlayBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        togglePlay();
      });
    }

    // Save position and commit remaining playtime before page unload.
    // Token is read synchronously so keepalive is issued before the document dies.
    window.addEventListener('pagehide', () => {
      saveState(true);
      if (audioEl && state.currentTrack && !audioEl.paused) {
        commitPlaytime(true, true);
      }
    }, { capture: true });
  }

  console.info('[MCGlobalPlayer] listening commit on pause or track end');

  // Init
  loadState();

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      initListeners();
      updateUI();
    });
  } else {
    initListeners();
    updateUI();
  }

  // Public Interface
  window.MCGlobalPlayer = {
    get currentTrack() { return state.currentTrack; },
    get currentPlaylistId() { return state.currentPlaylistId; },
    get queue() { return state.queue; },
    get queueIndex() { return state.queueIndex; },
    get isPlaying() { return state.isPlaying; },
    get isWindowOpen() { return state.isWindowOpen; },
    get isPlayerHidden() { return state.isPlayerHidden; },
    getState() {
      const activeTrack = libraryTrack || state.currentTrack;
      return {
        currentTrack: activeTrack,
        currentPlaylistId: state.currentPlaylistId,
        activePlayback: resolveMiniActivePlayback(activeTrack),
        queue: state.queue,
        queueIndex: state.queueIndex,
        isPlaying: libraryTrack ? libraryPlaying : state.isPlaying,
        currentTime: libraryTrack ? (window.MCLibraryPlayer?.getCurrentTime?.() || 0) : (audioEl?.currentTime || 0),
        duration: libraryTrack ? (window.MCLibraryPlayer?.getDuration?.() || 0) : (audioEl?.duration || 0)
      };
    },
    seekTo(seconds) {
      const target = Math.max(0, Number(seconds) || 0);
      if (libraryTrack && window.MCLibraryPlayer?.seekPercent) {
        const dur = window.MCLibraryPlayer?.getDuration?.() || 0;
        if (dur > 0) window.MCLibraryPlayer.seekPercent((target / dur) * 100);
        return;
      }
      playbackClock?.seek(target);
    },
    playTrack,
    setQueue,
    togglePlay,
    pause() {
      if (audioEl && !audioEl.paused) audioEl.pause();
      if (videoEl && !videoEl.paused) videoEl.pause();
    },
    nextTrack,
    prevTrack,
    loopFavourites,
    playPlaylist,
    toggleWindow,
    hidePlayer,
    minimizeWindow,
    expandWindow,
    openVisualizer,
    openResourceTracker
  };
})();
