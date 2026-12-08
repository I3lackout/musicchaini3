document.addEventListener("DOMContentLoaded", () => {
    console.log("🎧 library.js initialized");

    // ===== MusicChain Visualizer: Load appData =====
    const appDataScript = document.getElementById('appdata-json');
    if (appDataScript) {
        try {
            window.appData = JSON.parse(appDataScript.textContent);
            console.log("📊 App data loaded:", window.appData);
        } catch (e) {
            console.error("❌ Failed to parse appdata:", e);
            window.appData = { playlist: [] };
        }
    } else {
        console.warn("⚠️ No appdata script found");
        window.appData = { playlist: [] };
    }

    // -------------------- CSRF HELPERS --------------------
    async function fetchCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        if (meta?.content) return meta.content;

        const res = await fetch('/get-csrf-token');
        const data = await res.json();
        return data.csrf_token;
    }

    async function csrfFetch(url, options = {}) {
        const token = await fetchCsrfToken();
        options.headers = {
            ...options.headers,
            "Content-Type": "application/json",
            "X-CSRFToken": token
        };
        const res = await fetch(url, options);
        try {
            return await res.json();
        } catch {
            console.error("Non-JSON response from", url);
            throw new Error("Expected JSON");
        }
    }

    // -------------------- PLAYER STATE --------------------
    let wavesurfers = {};
    let videoPlayers = {};
    const playbackModes = new Map();
    const pendingPlayback = new Map();
    const playbackClocks = new WeakMap();

    function activeTrackPlayer(trackId) {
        const id = String(trackId);
        const mode = playbackModes.get(id);
        if (mode === 'video') return videoPlayers[id];
        if (mode === 'audio' || mode === 'both') return wavesurfers[id];
        return wavesurfers[id] || videoPlayers[id];
    }

    function libraryTrackIds() {
        return Object.keys({ ...wavesurfers, ...videoPlayers });
    }

    function isTrackActive(trackId) {
        const player = activeTrackPlayer(trackId);
        const media = player?.getMediaElement?.() || player;
        const video = videoPlayers[trackId];
        return pendingPlayback.has(String(trackId))
            || Boolean(media && !media.paused && !media.ended)
            || Boolean(video && !video.paused && !video.ended);
    }

    function pauseLibraryTracks(excludeTrackId) {
        for (const id of libraryTrackIds()) {
            if (id !== String(excludeTrackId) && (isTrackPlaying[id] || isTrackActive(id))) {
                handleTrackPause(id, activeTrackPlayer(id));
            }
        }
    }

    function syncLibraryLoudness(trackId) {
        const id = String(trackId);
        const mode = playbackModes.get(id) || 'audio';
        const normalizer = window.MCAudioNormalizer;
        const ws = wavesurfers[id];
        const audio = ws?.getMediaElement?.();
        const video = videoPlayers[id];
        if (ws) {
            try { ws.setVolume(1); } catch (_) {}
        }
        if (audio) {
            delete audio.dataset.mcLoudness;
            if (normalizer) normalizer.attachStandalone(audio);
        }
        if (!video) return;
        if (mode === 'video') {
            delete video.dataset.mcLoudness;
            if (normalizer) normalizer.attachStandalone(video);
        } else {
            video.dataset.mcLoudness = 'skip';
            if (mode === 'both') video.muted = true;
        }
    }

    function syncCombinedVideo(trackId, audio) {
        if (playbackModes.get(String(trackId)) !== 'both') return;
        const video = videoPlayers[trackId];
        if (!video || !audio) return;
        if (Number.isFinite(video.duration) && video.duration > 0) {
            const target = audio.currentTime % video.duration;
            if (Math.abs(video.currentTime - target) > 0.35) video.currentTime = target;
        }
        if (audio.paused || audio.ended) video.pause();
        else if (video.paused) video.play().catch(() => {});
    }

    function publishTrackTimeline(trackId, player) {
        document.dispatchEvent(new CustomEvent('mc:library-timeline', {
            detail: {
                id: trackId,
                position: player.getCurrentTime?.() ?? player.currentTime ?? 0,
                duration: player.getDuration?.() ?? player.duration ?? 0,
            },
        }));
    }

    function playbackCounterKey(trackId, player) {
        return player === videoPlayers[trackId]
            ? `${trackId}:video` : trackId;
    }
    let isTrackPlaying = {};
    let lastPlayStart = {};
    let listeningIncremented = {};
    let lastCommittedPlaytime = {};
    let lastPlayedTrackId = null;

    // Stable per-browser client id so playtime commits participate in the
    // cross-device playback lease (same key as mc_global_player.js). Legacy
    // clients without an id are grandfathered server-side as ephemeral listeners.
    function playtimeBrowserId() {
        try {
            let id = localStorage.getItem('mc_browser_id_v1');
            if (!id) {
                id = 'mc_' + Math.random().toString(36).slice(2) + '_' + Date.now();
                localStorage.setItem('mc_browser_id_v1', id);
            }
            return id;
        } catch (e) {
            return '';
        }
    }

    let nextUpState = {
        overlayEl: null,
        countdownEl: null,
        listEl: null,
        channelRowEl: null,
        channelSelectEl: null,
        bpmRowEl: null,
        energyRowEl: null,
        moodRowEl: null,
        artistRowEl: null,
        modeRowEl: null,
        modeButtons: {},
        bpmButtons: {},
        energyButtons: {},
        moodSelectEl: null,
        artistToggleEl: null,
        timerId: null,
        countdown: 0,
        candidates: [],
        preloads: [],
        activeForTrackId: null,
        activeChannel: 'All',
        bpmPreset: 'any',
        energyPreset: 'any',
        moodTag: 'any',
        artistLane: false,
        autoplayMode: 'algorithm',
        userClosed: false
    };

    const AUTOPLAY_MODE_STORAGE_KEY = 'mc_autoplay_mode';
    const recentPlayedIds = [];

    function recordPlayedTrack(trackId) {
        const id = String(trackId ?? '').trim();
        if (!id) return;
        const existing = recentPlayedIds.indexOf(id);
        if (existing !== -1) recentPlayedIds.splice(existing, 1);
        recentPlayedIds.push(id);
        if (recentPlayedIds.length > 8) recentPlayedIds.shift();
    }

    const KDJ_CHANNEL_STORAGE_KEY = 'kdj_active_channel';
    const KDJ_BPM_STORAGE_KEY = 'kdj_bpm_preset';
    const KDJ_ENERGY_STORAGE_KEY = 'kdj_energy_preset';
    const KDJ_MOOD_STORAGE_KEY = 'kdj_mood_tag';
    const KDJ_ARTIST_LANE_STORAGE_KEY = 'kdj_artist_lane';

    // Track caching for instant rendering
    const trackCache = new Map();
    const WAVEFORM_CACHE_KEY = 'musicchain_waveform_cache';

    const MIN_LISTEN_SECONDS = 90;

    // -------------------- UTILS --------------------
    function formatTime(seconds) {
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s < 10 ? '0' : ''}${s}`;
    }

    function stopOtherTracks(excludeTrackId) {
        pauseLibraryTracks(excludeTrackId);

        // Mutex: Pause global mini player and any other playing audio/video
        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.pause === 'function') {
            try { window.MCGlobalPlayer.pause(); } catch (e) {}
        }
        const gAudio = document.getElementById('mc-global-audio');
        if (gAudio && !gAudio.paused) { try { gAudio.pause(); } catch (e) {} }
        const gVideo = document.getElementById('mc-global-video');
        if (gVideo && !gVideo.paused) { try { gVideo.pause(); } catch (e) {} }

        // Mutex: Pause playlist manager audio
        if (window.playlistManager && window.playlistManager.audio) {
            try {
                window.playlistManager.audio.pause();
                window.playlistManager.isPlaying = false;
                window.playlistManager.updatePlayPauseButton?.();
            } catch (e) {}
        }
        const plAudio = document.getElementById('mc-playlist-audio');
        if (plAudio && !plAudio.paused) { try { plAudio.pause(); } catch (e) {} }
    }

    function getPlaylist() {
        const playlist = window.appData?.playlist;
        if (!Array.isArray(playlist)) return [];
        return playlist;
    }

    function getTrackBpm(track) {
        const v = track?.bpm;
        if (v === null || v === undefined) return null;
        const n = Number(v);
        return Number.isFinite(n) ? n : null;
    }

    function getTrackEnergy(track) {
        const v = track?.energy;
        if (v === null || v === undefined) return null;
        const n = Number(v);
        return Number.isFinite(n) ? n : null;
    }

    function getTrackMoodTag(track) {
        const v = String(track?.moodTag ?? '').trim();
        return v ? v : '';
    }

    function loadPref(key, fallback) {
        try {
            const stored = localStorage.getItem(key);
            if (stored === null || stored === undefined || stored === '') return fallback;
            return stored;
        } catch (e) {
            return fallback;
        }
    }

    function persistPref(key, value) {
        try {
            localStorage.setItem(key, String(value));
        } catch (e) {
            return;
        }
    }

    function normalizeChannelName(name) {
        const n = String(name ?? '').trim();
        if (!n) return '';
        return n;
    }

    function getTrackChannel(track) {
        return normalizeChannelName(track?.genre);
    }

    function getAvailableChannels() {
        const channels = new Set();
        getPlaylist().forEach(t => {
            const ch = getTrackChannel(t);
            if (ch) channels.add(ch);
        });
        return ['All', ...Array.from(channels).sort((a, b) => a.localeCompare(b))];
    }

    function loadActiveChannel() {
        return loadPref(KDJ_CHANNEL_STORAGE_KEY, 'All');
    }

    function persistActiveChannel(channel) {
        persistPref(KDJ_CHANNEL_STORAGE_KEY, channel);
    }

    function loadBpmPreset() {
        return loadPref(KDJ_BPM_STORAGE_KEY, 'any');
    }

    function loadEnergyPreset() {
        return loadPref(KDJ_ENERGY_STORAGE_KEY, 'any');
    }

    function loadMoodTag() {
        return loadPref(KDJ_MOOD_STORAGE_KEY, 'any');
    }

    function loadArtistLaneEnabled() {
        const raw = loadPref(KDJ_ARTIST_LANE_STORAGE_KEY, 'false');
        return raw === 'true';
    }

    function loadAutoplayMode() {
        const raw = loadPref(AUTOPLAY_MODE_STORAGE_KEY, 'algorithm');
        return raw === 'queue' ? 'queue' : 'algorithm';
    }

    function persistAutoplayMode(mode) {
        const normalized = mode === 'queue' ? 'queue' : 'algorithm';
        persistPref(AUTOPLAY_MODE_STORAGE_KEY, normalized);
        return normalized;
    }

    function persistBpmPreset(preset) {
        persistPref(KDJ_BPM_STORAGE_KEY, preset);
    }

    function persistEnergyPreset(preset) {
        persistPref(KDJ_ENERGY_STORAGE_KEY, preset);
    }

    function persistMoodTag(tag) {
        persistPref(KDJ_MOOD_STORAGE_KEY, tag);
    }

    function persistArtistLaneEnabled(enabled) {
        persistPref(KDJ_ARTIST_LANE_STORAGE_KEY, enabled ? 'true' : 'false');
    }

    function getAvailableMoodTags() {
        const tags = new Set();
        getPlaylist().forEach(t => {
            const m = getTrackMoodTag(t);
            if (m) tags.add(m);
        });
        return ['any', ...Array.from(tags).sort((a, b) => a.localeCompare(b))];
    }

    function bpmPresetToRange(preset) {
        switch (preset) {
            case 'slow':
                return [0, 99.99];
            case 'mid':
                return [100, 125];
            case 'fast':
                return [125.01, Infinity];
            case '90-120':
                return [90, 120];
            case '120-140':
                return [120, 140];
            case '140-160':
                return [140, 160];
            case '160-180':
                return [160, 180];
            default:
                return null;
        }
    }

    function energyPresetToRange(preset) {
        switch (preset) {
            case 'low':
            case 'chill':
                return [0, 35];
            case 'mid':
            case 'drive':
                return [35, 70];
            case 'high':
            case 'hype':
                return [70, 100];
            default:
                return null;
        }
    }

    function withinRange(value, range) {
        if (!range) return true;
        if (value === null || value === undefined) return false;
        const [min, max] = range;
        return value >= min && value <= max;
    }

    function matchesMood(track, moodTag) {
        if (!moodTag || moodTag === 'any') return true;
        return getTrackMoodTag(track) === moodTag;
    }

    function matchesArtistLane(track, artistName) {
        if (!artistName) return true;
        return String(track?.artist ?? '').trim() === artistName;
    }

    function filterByKdj(track, kdj) {
        const bpmRange = bpmPresetToRange(kdj.bpmPreset);
        const energyRange = energyPresetToRange(kdj.energyPreset);

        if (!withinRange(getTrackBpm(track), bpmRange)) return false;
        if (!withinRange(getTrackEnergy(track), energyRange)) return false;
        if (!matchesMood(track, kdj.moodTag)) return false;
        if (!matchesArtistLane(track, kdj.artistLaneArtist)) return false;
        return true;
    }

    function shuffleArray(items) {
        const arr = [...items];
        for (let i = arr.length - 1; i > 0; i -= 1) {
            const j = Math.floor(Math.random() * (i + 1));
            [arr[i], arr[j]] = [arr[j], arr[i]];
        }
        return arr;
    }

    function chooseQueueCandidates(currentTrackId) {
        const playlist = getPlaylist();
        if (playlist.length <= 1) return [];

        const curIdStr = currentTrackId !== undefined && currentTrackId !== null ? String(currentTrackId) : '';
        const idx = curIdStr ? playlist.findIndex(t => String(t.id) === curIdStr) : -1;
        const start = idx >= 0 ? (idx + 1) % playlist.length : 0;

        const ordered = [];
        const maxCount = Math.min(6, playlist.length);
        for (let offset = 0; offset < playlist.length && ordered.length < maxCount; offset += 1) {
            const candidate = playlist[(start + offset) % playlist.length];
            if (!candidate || (curIdStr && String(candidate.id) === curIdStr)) continue;
            ordered.push(candidate);
        }
        return ordered;
    }

    function chooseAlgorithmCandidates(currentTrackId) {
        const playlist = getPlaylist();
        if (!playlist.length) return [];

        const curIdStr = currentTrackId !== undefined && currentTrackId !== null ? String(currentTrackId) : '';
        const current = curIdStr ? playlist.find(t => String(t.id) === curIdStr) : null;
        const others = curIdStr ? playlist.filter(t => String(t.id) !== curIdStr) : [...playlist];
        if (!others.length) return [];

        const currentChannel = getTrackChannel(current);
        const activeChannel = normalizeChannelName(nextUpState.activeChannel || loadActiveChannel());

        const kdj = {
            bpmPreset: nextUpState.bpmPreset || loadBpmPreset(),
            energyPreset: nextUpState.energyPreset || loadEnergyPreset(),
            moodTag: nextUpState.moodTag || loadMoodTag(),
            artistLaneArtist: null,
        };

        if (nextUpState.artistLane === true) {
            const a = String(current?.artist ?? '').trim();
            if (a) kdj.artistLaneArtist = a;
        }

        const inChannelBase = (activeChannel && activeChannel !== 'All')
            ? others.filter(t => getTrackChannel(t) === activeChannel)
            : others;

        const channelPool = inChannelBase.length ? inChannelBase : others;
        const filteredPool = channelPool.filter(t => filterByKdj(t, kdj));
        const pool = filteredPool.length ? filteredPool : channelPool;

        const curBpm = getTrackBpm(current);
        const curEnergy = getTrackEnergy(current);
        const curMood = getTrackMoodTag(current);

        const scored = pool.map(track => {
            const tid = String(track.id);
            let score = Math.random() * 1.5;

            if (currentChannel && getTrackChannel(track) === currentChannel) {
                score += 3;
            }
            const tBpm = getTrackBpm(track);
            if (curBpm !== null && tBpm !== null && Math.abs(curBpm - tBpm) <= 15) {
                score += 2;
            }
            const tEnergy = getTrackEnergy(track);
            if (curEnergy !== null && tEnergy !== null && Math.abs(curEnergy - tEnergy) <= 20) {
                score += 1.5;
            }
            if (curMood && getTrackMoodTag(track) === curMood) {
                score += 2;
            }
            const recentPos = recentPlayedIds.indexOf(tid);
            if (recentPos === -1) {
                score += 4;
            } else {
                // Penalize more recently played tracks stronger so it doesn't bounce between 2 tracks
                score -= (recentPos + 1) * 0.8;
            }
            return { track, score };
        });

        scored.sort((a, b) => b.score - a.score);
        return scored.slice(0, 6).map(item => item.track);
    }

    function chooseNextUpCandidates(currentTrackId) {
        const mode = nextUpState.autoplayMode || loadAutoplayMode();
        if (mode === 'queue') {
            return chooseQueueCandidates(currentTrackId);
        }
        return chooseAlgorithmCandidates(currentTrackId);
    }

    function ensureNextUpOverlay() {
        if (nextUpState.overlayEl) return nextUpState.overlayEl;

        const overlay = document.createElement('div');
        overlay.id = 'mc-nextup-overlay';
        overlay.className = 'mc-kdj-overlay-root';
        overlay.style.position = 'fixed';
        overlay.style.top = '0';
        overlay.style.left = '0';
        overlay.style.width = '100vw';
        overlay.style.height = '100vh';
        overlay.style.background = 'rgba(0, 0, 0, 0.78)';
        overlay.style.zIndex = '999999';
        overlay.hidden = true;
        overlay.style.alignItems = 'center';
        overlay.style.justifyContent = 'center';
        overlay.style.padding = '20px';
        overlay.style.boxSizing = 'border-box';
        overlay.style.overflowY = 'auto';

        const panel = document.createElement('div');
        panel.className = 'mc-kdj-panel-box';
        panel.style.width = 'min(780px, 94vw)';
        panel.style.maxHeight = '88vh';
        panel.style.overflowY = 'auto';
        panel.style.background = 'rgba(10, 15, 22, 0.96)';
        panel.style.border = '1px solid rgba(0, 240, 255, 0.4)';
        panel.style.borderRadius = '14px';
        panel.style.boxShadow = '0 12px 60px rgba(0,0,0,0.85), 0 0 25px rgba(0,240,255,0.2)';
        panel.style.padding = '20px';
        panel.style.color = '#fff';
        panel.style.margin = 'auto';
        panel.style.boxSizing = 'border-box';
        panel.style.position = 'relative';

        const header = document.createElement('div');
        header.style.display = 'flex';
        header.style.alignItems = 'center';
        header.style.justifyContent = 'space-between';
        header.style.gap = '12px';

        const title = document.createElement('div');
        title.textContent = 'Next up';
        title.style.fontSize = '18px';
        title.style.fontWeight = '700';

        const countdown = document.createElement('div');
        countdown.id = 'mc-nextup-countdown';
        countdown.style.fontSize = '14px';
        countdown.style.color = '#00ffff';
        countdown.style.fontWeight = '700';

        const close = document.createElement('button');
        close.type = 'button';
        close.className = 'mc-nextup-close';
        close.textContent = 'X';
        close.setAttribute('aria-label', 'Close next up');
        close.style.background = 'transparent';
        close.style.border = '1px solid rgba(255,255,255,0.25)';
        close.style.borderRadius = '8px';
        close.style.color = '#fff';
        close.style.padding = '6px 10px';
        close.style.cursor = 'pointer';
        close.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            hideNextUpOverlay(true);
        });

        header.appendChild(title);
        header.appendChild(countdown);
        header.appendChild(close);

        const sub = document.createElement('div');
        sub.textContent = 'Auto-picking in 13s (click to choose)';
        sub.style.marginTop = '6px';
        sub.style.color = 'rgba(255,255,255,0.75)';
        sub.style.fontSize = '13px';

        const modeRow = document.createElement('div');
        modeRow.style.display = 'flex';
        modeRow.style.alignItems = 'center';
        modeRow.style.gap = '10px';
        modeRow.style.marginTop = '12px';

        const modeLabel = document.createElement('div');
        modeLabel.textContent = 'Autoplay:';
        modeLabel.style.fontSize = '13px';
        modeLabel.style.color = 'rgba(255,255,255,0.85)';
        modeLabel.style.fontWeight = '700';
        modeLabel.style.minWidth = '60px';

        const modeButtonsWrap = document.createElement('div');
        modeButtonsWrap.style.display = 'flex';
        modeButtonsWrap.style.flexWrap = 'wrap';
        modeButtonsWrap.style.gap = '8px';

        [
            { key: 'algorithm', label: 'Algorithm' },
            { key: 'queue', label: 'Normal Queue' },
        ].forEach(m => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = m.label;
            b.dataset.autoplayMode = m.key;
            b.style.padding = '7px 12px';
            b.style.borderRadius = '10px';
            b.style.border = '1px solid rgba(255,255,255,0.18)';
            b.style.background = 'rgba(255,255,255,0.06)';
            b.style.color = '#fff';
            b.style.cursor = 'pointer';
            b.style.fontSize = '12px';
            b.style.fontWeight = '700';
            b.addEventListener('click', () => {
                window.MCLibraryPlayer?.setAutoplayMode(m.key);
                if (nextUpState.activeForTrackId) {
                    showNextUpOverlayForTrack(nextUpState.activeForTrackId);
                }
            });
            modeButtonsWrap.appendChild(b);
            nextUpState.modeButtons[m.key] = b;
        });

        modeRow.appendChild(modeLabel);
        modeRow.appendChild(modeButtonsWrap);

        const channelRow = document.createElement('div');
        channelRow.style.display = 'flex';
        channelRow.style.alignItems = 'center';
        channelRow.style.gap = '10px';
        channelRow.style.marginTop = '12px';

        const channelLabel = document.createElement('div');
        channelLabel.textContent = 'K-DJ Channel:';
        channelLabel.style.fontSize = '13px';
        channelLabel.style.color = 'rgba(255,255,255,0.85)';
        channelLabel.style.fontWeight = '700';

        const channelSelect = document.createElement('select');
        channelSelect.id = 'mc-kdj-channel';
        channelSelect.style.flex = '1';
        channelSelect.style.padding = '8px 10px';
        channelSelect.style.borderRadius = '10px';
        channelSelect.style.border = '1px solid rgba(255,255,255,0.18)';
        channelSelect.style.background = 'rgba(255,255,255,0.06)';
        channelSelect.style.color = '#fff';

        channelSelect.addEventListener('change', () => {
            const value = channelSelect.value || 'All';
            nextUpState.activeChannel = value;
            persistActiveChannel(value);
            if (nextUpState.activeForTrackId) {
                showNextUpOverlayForTrack(nextUpState.activeForTrackId);
            }
        });

        channelRow.appendChild(channelLabel);
        channelRow.appendChild(channelSelect);

        const bpmRow = document.createElement('div');
        bpmRow.style.display = 'flex';
        bpmRow.style.alignItems = 'center';
        bpmRow.style.gap = '10px';
        bpmRow.style.marginTop = '10px';

        const bpmLabel = document.createElement('div');
        bpmLabel.textContent = 'BPM:';
        bpmLabel.style.fontSize = '13px';
        bpmLabel.style.color = 'rgba(255,255,255,0.85)';
        bpmLabel.style.fontWeight = '700';
        bpmLabel.style.minWidth = '60px';

        const bpmButtonsWrap = document.createElement('div');
        bpmButtonsWrap.style.display = 'flex';
        bpmButtonsWrap.style.flexWrap = 'wrap';
        bpmButtonsWrap.style.gap = '8px';

        const bpmPresets = [
            { key: 'any', label: 'Any' },
            { key: '90-120', label: '90-120' },
            { key: '120-140', label: '120-140' },
            { key: '140-160', label: '140-160' },
            { key: '160-180', label: '160-180' },
        ];

        bpmPresets.forEach(p => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = p.label;
            b.dataset.preset = p.key;
            b.style.padding = '6px 10px';
            b.style.borderRadius = '999px';
            b.style.border = '1px solid rgba(255,255,255,0.18)';
            b.style.background = 'rgba(255,255,255,0.06)';
            b.style.color = '#fff';
            b.style.cursor = 'pointer';
            b.addEventListener('click', () => {
                nextUpState.bpmPreset = p.key;
                persistBpmPreset(p.key);
                updateKdjUiState();
                if (nextUpState.activeForTrackId) showNextUpOverlayForTrack(nextUpState.activeForTrackId);
            });
            nextUpState.bpmButtons[p.key] = b;
            bpmButtonsWrap.appendChild(b);
        });

        bpmRow.appendChild(bpmLabel);
        bpmRow.appendChild(bpmButtonsWrap);

        const energyRow = document.createElement('div');
        energyRow.style.display = 'flex';
        energyRow.style.alignItems = 'center';
        energyRow.style.gap = '10px';
        energyRow.style.marginTop = '10px';

        const energyLabel = document.createElement('div');
        energyLabel.textContent = 'Energy:';
        energyLabel.style.fontSize = '13px';
        energyLabel.style.color = 'rgba(255,255,255,0.85)';
        energyLabel.style.fontWeight = '700';
        energyLabel.style.minWidth = '60px';

        const energyButtonsWrap = document.createElement('div');
        energyButtonsWrap.style.display = 'flex';
        energyButtonsWrap.style.flexWrap = 'wrap';
        energyButtonsWrap.style.gap = '8px';

        const energyPresets = [
            { key: 'any', label: 'Any' },
            { key: 'chill', label: 'Chill' },
            { key: 'drive', label: 'Drive' },
            { key: 'hype', label: 'Hype' },
        ];

        energyPresets.forEach(p => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = p.label;
            b.dataset.preset = p.key;
            b.style.padding = '6px 10px';
            b.style.borderRadius = '999px';
            b.style.border = '1px solid rgba(255,255,255,0.18)';
            b.style.background = 'rgba(255,255,255,0.06)';
            b.style.color = '#fff';
            b.style.cursor = 'pointer';
            b.addEventListener('click', () => {
                nextUpState.energyPreset = p.key;
                persistEnergyPreset(p.key);
                updateKdjUiState();
                if (nextUpState.activeForTrackId) showNextUpOverlayForTrack(nextUpState.activeForTrackId);
            });
            nextUpState.energyButtons[p.key] = b;
            energyButtonsWrap.appendChild(b);
        });

        energyRow.appendChild(energyLabel);
        energyRow.appendChild(energyButtonsWrap);

        const moodRow = document.createElement('div');
        moodRow.style.display = 'flex';
        moodRow.style.alignItems = 'center';
        moodRow.style.gap = '10px';
        moodRow.style.marginTop = '10px';

        const moodLabel = document.createElement('div');
        moodLabel.textContent = 'Mood:';
        moodLabel.style.fontSize = '13px';
        moodLabel.style.color = 'rgba(255,255,255,0.85)';
        moodLabel.style.fontWeight = '700';
        moodLabel.style.minWidth = '60px';

        const moodSelect = document.createElement('select');
        moodSelect.id = 'mc-kdj-mood';
        moodSelect.style.flex = '1';
        moodSelect.style.padding = '8px 10px';
        moodSelect.style.borderRadius = '10px';
        moodSelect.style.border = '1px solid rgba(255,255,255,0.18)';
        moodSelect.style.background = 'rgba(255,255,255,0.06)';
        moodSelect.style.color = '#fff';
        moodSelect.addEventListener('change', () => {
            const value = moodSelect.value || 'any';
            nextUpState.moodTag = value;
            persistMoodTag(value);
            if (nextUpState.activeForTrackId) showNextUpOverlayForTrack(nextUpState.activeForTrackId);
        });

        moodRow.appendChild(moodLabel);
        moodRow.appendChild(moodSelect);

        const artistRow = document.createElement('div');
        artistRow.style.display = 'flex';
        artistRow.style.alignItems = 'center';
        artistRow.style.gap = '10px';
        artistRow.style.marginTop = '10px';

        const artistLabel = document.createElement('div');
        artistLabel.textContent = 'Artist lane:';
        artistLabel.style.fontSize = '13px';
        artistLabel.style.color = 'rgba(255,255,255,0.85)';
        artistLabel.style.fontWeight = '700';
        artistLabel.style.minWidth = '60px';

        const artistToggle = document.createElement('button');
        artistToggle.type = 'button';
        artistToggle.id = 'mc-kdj-artist-lane';
        artistToggle.style.padding = '6px 10px';
        artistToggle.style.borderRadius = '999px';
        artistToggle.style.border = '1px solid rgba(255,255,255,0.18)';
        artistToggle.style.background = 'rgba(255,255,255,0.06)';
        artistToggle.style.color = '#fff';
        artistToggle.style.cursor = 'pointer';
        artistToggle.addEventListener('click', () => {
            nextUpState.artistLane = !nextUpState.artistLane;
            persistArtistLaneEnabled(nextUpState.artistLane);
            updateKdjUiState();
            if (nextUpState.activeForTrackId) showNextUpOverlayForTrack(nextUpState.activeForTrackId);
        });

        artistRow.appendChild(artistLabel);
        artistRow.appendChild(artistToggle);

        const list = document.createElement('div');
        list.id = 'mc-nextup-list';
        list.style.display = 'grid';
        list.style.gridTemplateColumns = '1fr';
        list.style.gap = '10px';
        list.style.marginTop = '14px';

        panel.appendChild(header);
        panel.appendChild(sub);
        panel.appendChild(modeRow);
        panel.appendChild(channelRow);
        panel.appendChild(bpmRow);
        panel.appendChild(energyRow);
        panel.appendChild(moodRow);
        panel.appendChild(artistRow);
        panel.appendChild(list);
        overlay.appendChild(panel);
        overlay.addEventListener('click', (event) => {
            if (event.target === overlay) hideNextUpOverlay(true);
        });
        panel.addEventListener('click', (event) => {
            event.stopPropagation();
            if (event.target.closest('button, select, input, a, label')) return;
            hideNextUpOverlay(true);
        });
        document.addEventListener('keydown', (event) => {
            if (event.key !== 'Escape') return;
            if (!nextUpState.activeForTrackId) return;
            hideNextUpOverlay(true);
        });
        document.addEventListener('fullscreenchange', () => {
            if (nextUpState.activeForTrackId) {
                (document.fullscreenElement || document.body).appendChild(overlay);
            }
        });
        document.body.appendChild(overlay);

        nextUpState.overlayEl = overlay;
        nextUpState.countdownEl = countdown;
        nextUpState.listEl = list;
        nextUpState.modeRowEl = modeRow;
        nextUpState.channelRowEl = channelRow;
        nextUpState.channelSelectEl = channelSelect;
        nextUpState.bpmRowEl = bpmRow;
        nextUpState.energyRowEl = energyRow;
        nextUpState.moodRowEl = moodRow;
        nextUpState.artistRowEl = artistRow;
        nextUpState.moodSelectEl = moodSelect;
        nextUpState.artistToggleEl = artistToggle;

        nextUpState.autoplayMode = loadAutoplayMode();
        nextUpState.bpmPreset = loadBpmPreset();
        nextUpState.energyPreset = loadEnergyPreset();
        nextUpState.moodTag = loadMoodTag();
        nextUpState.artistLane = loadArtistLaneEnabled();
        updateKdjUiState();

        return overlay;
    }

    function updateKdjUiState() {
        const activeMode = nextUpState.autoplayMode || loadAutoplayMode();
        Object.entries(nextUpState.modeButtons || {}).forEach(([key, btn]) => {
            const isActive = key === activeMode;
            btn.style.border = isActive ? '1px solid rgba(0, 255, 255, 0.65)' : '1px solid rgba(255,255,255,0.18)';
            btn.style.background = isActive ? 'rgba(0, 255, 255, 0.14)' : 'rgba(255,255,255,0.06)';
        });

        const filterOpacity = activeMode === 'queue' ? '0.45' : '1';
        [nextUpState.channelRowEl, nextUpState.bpmRowEl, nextUpState.energyRowEl, nextUpState.moodRowEl, nextUpState.artistRowEl].forEach(row => {
            if (row) row.style.opacity = filterOpacity;
        });

        const activeBpm = nextUpState.bpmPreset || 'any';
        Object.entries(nextUpState.bpmButtons).forEach(([key, btn]) => {
            const isActive = key === activeBpm;
            btn.style.border = isActive ? '1px solid rgba(0, 255, 255, 0.65)' : '1px solid rgba(255,255,255,0.18)';
            btn.style.background = isActive ? 'rgba(0, 255, 255, 0.10)' : 'rgba(255,255,255,0.06)';
        });

        const activeEnergy = nextUpState.energyPreset || 'any';
        Object.entries(nextUpState.energyButtons).forEach(([key, btn]) => {
            const isActive = key === activeEnergy;
            btn.style.border = isActive ? '1px solid rgba(0, 255, 255, 0.65)' : '1px solid rgba(255,255,255,0.18)';
            btn.style.background = isActive ? 'rgba(0, 255, 255, 0.10)' : 'rgba(255,255,255,0.06)';
        });

        if (nextUpState.artistToggleEl) {
            nextUpState.artistToggleEl.textContent = nextUpState.artistLane ? 'Lane: Current Artist' : 'Off';
            nextUpState.artistToggleEl.style.border = nextUpState.artistLane
                ? '1px solid rgba(0, 255, 255, 0.65)'
                : '1px solid rgba(255,255,255,0.18)';
            nextUpState.artistToggleEl.style.background = nextUpState.artistLane
                ? 'rgba(0, 255, 255, 0.10)'
                : 'rgba(255,255,255,0.06)';
        }
    }

    function clearNextUpTimer() {
        if (nextUpState.timerId) {
            clearInterval(nextUpState.timerId);
            nextUpState.timerId = null;
        }
    }

    function clearNextUpPreloads() {
        nextUpState.preloads.forEach(a => {
            try {
                a.src = '';
            } catch (e) {
                return;
            }
        });
        nextUpState.preloads = [];
    }

    function hideNextUpOverlay(userClosed = false) {
        clearNextUpTimer();
        clearNextUpPreloads();
        nextUpState.candidates = [];
        nextUpState.activeForTrackId = null;
        if (userClosed) nextUpState.userClosed = true;
        const overlay = nextUpState.overlayEl;
        if (overlay && !overlay.hidden) {
            overlay.classList.remove('is-open');
            overlay.inert = true;
            clearTimeout(nextUpState.hideTimeout);
            nextUpState.hideTimeout = setTimeout(() => { overlay.hidden = true; }, 180);
            document.body.style.overflow = nextUpState.previousOverflow ?? '';
        }
    }

    function preloadCandidates(candidates) {
        clearNextUpPreloads();
        candidates.forEach(c => {
            if (!c?.audioSrc) return;
            const a = new Audio();
            a.preload = 'auto';
            a.src = c.audioSrc;
            try {
                a.load();
            } catch (e) {
                return;
            }
            nextUpState.preloads.push(a);
        });
    }

    function startNextUpCountdown(onDone) {
        clearNextUpTimer();
        nextUpState.countdown = 13;
        if (nextUpState.countdownEl) nextUpState.countdownEl.textContent = `Auto in ${nextUpState.countdown}s`;
        nextUpState.timerId = setInterval(() => {
            nextUpState.countdown -= 1;
            if (nextUpState.countdownEl) nextUpState.countdownEl.textContent = `Auto in ${Math.max(0, nextUpState.countdown)}s`;
            if (nextUpState.countdown <= 0) {
                clearNextUpTimer();
                onDone?.();
            }
        }, 1000);
    }

    function playSuggestedTrack(track) {
        if (!track?.id) return;
        hideNextUpOverlay();
        const player = activeTrackPlayer(track.id);
        if (player) {
            switchTrack(String(track.id), player);
            return;
        }
        const button = document.querySelector(`.play-button[data-track-id="${track.id}"]`);
        if (button) {
            button.click();
        }
    }

    function syncKdjFeedbackToDistrict(trackId, prefs) {
        if (!trackId) return;
        try {
            const payload = {
                track_id: trackId,
                bpm: prefs.bpmPreset && prefs.bpmPreset !== 'any' ? parseInt(prefs.bpmPreset.split('-')[0], 10) + 10 : null,
                energy: prefs.energyPreset === 'hype' ? 85 : (prefs.energyPreset === 'drive' ? 55 : (prefs.energyPreset === 'chill' ? 25 : null)),
                mood_tag: prefs.moodTag && prefs.moodTag !== 'any' ? prefs.moodTag : null,
                genre: prefs.activeChannel && prefs.activeChannel !== 'All' ? prefs.activeChannel : null
            };
            fetch('/ki-musicchain-district/api/track-feedback', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(payload)
            }).catch(() => {});
        } catch (e) {}
    }

    function showNextUpOverlayForTrack(endedTrackId) {
        if (nextUpState.userClosed) return;
        ensureNextUpOverlay();
        nextUpState.autoplayMode = loadAutoplayMode();
        nextUpState.bpmPreset = loadBpmPreset();
        nextUpState.energyPreset = loadEnergyPreset();
        nextUpState.moodTag = loadMoodTag();
        nextUpState.artistLane = loadArtistLaneEnabled();
        updateKdjUiState();

        // Sync community listening feedback to KI-District
        syncKdjFeedbackToDistrict(endedTrackId, nextUpState);

        if (!nextUpState.activeChannel) nextUpState.activeChannel = loadActiveChannel();

        if (nextUpState.channelSelectEl) {
            const channels = getAvailableChannels();
            nextUpState.channelSelectEl.innerHTML = '';
            channels.forEach(ch => {
                const opt = document.createElement('option');
                opt.value = ch;
                opt.textContent = ch;
                nextUpState.channelSelectEl.appendChild(opt);
            });

            const stored = loadActiveChannel();
            const preferred = nextUpState.activeChannel || stored || 'All';
            const available = channels.includes(preferred) ? preferred : 'All';
            nextUpState.activeChannel = available;
            nextUpState.channelSelectEl.value = available;
        }

        const candidates = chooseNextUpCandidates(endedTrackId);
        if (!candidates.length) {
            hideNextUpOverlay();
            return;
        }

        nextUpState.activeForTrackId = String(endedTrackId);
        nextUpState.candidates = candidates;

        preloadCandidates(candidates);

        if (nextUpState.listEl) {
            nextUpState.listEl.innerHTML = '';
            candidates.forEach((c, i) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.style.display = 'flex';
                btn.style.flexDirection = 'column';
                btn.style.alignItems = 'flex-start';
                btn.style.gap = '4px';
                btn.style.padding = '12px';
                btn.style.borderRadius = '10px';
                btn.style.border = i === 0 ? '1px solid rgba(0, 255, 255, 0.65)' : '1px solid rgba(255, 255, 255, 0.18)';
                btn.style.background = i === 0 ? 'rgba(0, 255, 255, 0.10)' : 'rgba(255,255,255,0.06)';
                btn.style.color = '#fff';
                btn.style.cursor = 'pointer';
                btn.style.textAlign = 'left';

                const line1 = document.createElement('div');
                line1.textContent = `${i === 0 ? '1' : (i + 1)}. ${c.title || 'Unknown Track'}`;
                line1.style.fontWeight = '800';
                line1.style.fontSize = '15px';

                const line2 = document.createElement('div');
                line2.textContent = c.artist || 'Unknown Artist';
                line2.style.fontSize = '13px';
                line2.style.opacity = '0.85';

                btn.appendChild(line1);
                btn.appendChild(line2);
                btn.addEventListener('click', () => playSuggestedTrack(c));

                nextUpState.listEl.appendChild(btn);
            });
        }

        const overlay = nextUpState.overlayEl;
        const host = document.fullscreenElement || document.body;
        if (overlay.parentElement !== host) host.appendChild(overlay);
        clearTimeout(nextUpState.hideTimeout);
        if (!overlay.classList.contains('is-open')) {
            nextUpState.previousOverflow = document.body.style.overflow;
        }
        overlay.hidden = false;
        overlay.inert = false;
        overlay.scrollTop = 0;
        void overlay.offsetWidth;
        overlay.classList.add('is-open');
        document.body.style.overflow = 'hidden';

        startNextUpCountdown(() => {
            if (nextUpState.activeForTrackId !== String(endedTrackId)) return;
            playSuggestedTrack(candidates[0]);
        });
    }

    // -------------------- CLEANUP & CACHING --------------------
    function cleanupAllTracks() {
        console.log("🧹 Cleaning up all tracks before page unload");
        Object.keys({ ...wavesurfers, ...videoPlayers }).forEach(trackId => {
            const player = activeTrackPlayer(trackId);
            if (isTrackPlaying[trackId]) {
                forceCommitPlaytimeSync(trackId, player);
                handleTrackPause(trackId, player);
            }
        });
    }

    function forceCommitPlaytimeSync(trackId, player) {
        if (!trackId || !player) return;
        const currentTime = playbackClocks.get(player)?.read() ?? 0;
        const counterKey = playbackCounterKey(trackId, player);
        if (!lastCommittedPlaytime[counterKey]) lastCommittedPlaytime[counterKey] = 0;
        
        const delta = currentTime - lastCommittedPlaytime[counterKey];
        if (delta <= 0) return; // no new playtime
        
        console.log(`🔥 FORCE COMMIT: ${delta.toFixed(2)}s for track ${trackId} (page unload)`);
        
        // Use synchronous request for page unload to ensure it completes
        const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
        if (!csrfToken) {
            console.error('❌ No CSRF token found for force commit');
            return;
        }
        
        try {
            const activePlaylistId = (window.playlistManager && window.playlistManager.currentPlaylistId) ||
                window.currentPlaylistId ||
                new URLSearchParams(window.location.search).get('playlist_id') ||
                new URLSearchParams(window.location.search).get('id') ||
                document.querySelector('[data-active-playlist-id]')?.getAttribute('data-active-playlist-id') ||
                (window.location.pathname.match(/\/playlist\/(\d+)/)?.[1]) ||
                null;

            const forcePayload = {
                current_playtime: delta,
                end_track: true,
                browser_id: playtimeBrowserId(),
                active_playback: playbackModes.get(String(trackId)) || (player === videoPlayers[trackId] ? "video" : "audio")
            };
            if (activePlaylistId) {
                forcePayload.playlist_id = parseInt(activePlaylistId, 10);
            }

            // Modern browsers deprecate synchronous XHR during unload/pagehide.
            // Use fetch with keepalive: true, and fallback to synchronous XHR if needed.
            const commitJson = JSON.stringify(forcePayload);
            if (typeof fetch === 'function') {
                fetch(`/track/${trackId}/playtime`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken
                    },
                    body: commitJson,
                    keepalive: true
                }).catch(() => {});
                lastCommittedPlaytime[counterKey] += delta;
                console.log(`✅ KEEPALIVE COMMIT DISPATCHED: +${delta.toFixed(2)}s for track ${trackId}`);
            } else {
                const xhr = new XMLHttpRequest();
                xhr.open('POST', `/track/${trackId}/playtime`, false); // synchronous request fallback
                xhr.setRequestHeader('Content-Type', 'application/json');
                xhr.setRequestHeader('X-CSRFToken', csrfToken);
                xhr.send(commitJson);
                
                if (xhr.status === 200) {
                    lastCommittedPlaytime[counterKey] += delta;
                    console.log(`✅ SYNC COMMIT SUCCESS: +${delta.toFixed(2)}s for track ${trackId}`);
                } else {
                    console.error(`❌ SYNC COMMIT FAILED: ${xhr.status}`);
                }
            }
        } catch (error) {
            console.error('❌ Sync commit error:', error);
        }
        saveWaveformCache();
    }

    function saveWaveformCache() {
        try {
            const cacheData = {
                tracks: Array.from(trackCache.entries()),
                timestamp: Date.now()
            };
            localStorage.setItem(WAVEFORM_CACHE_KEY, JSON.stringify(cacheData));
            console.log("💾 Saved waveform cache to localStorage");
        } catch (e) {
            console.warn("⚠️ Could not save waveform cache:", e);
        }
    }

    function loadWaveformCache() {
        try {
            const cached = localStorage.getItem(WAVEFORM_CACHE_KEY);
            if (cached) {
                const cacheData = JSON.parse(cached);
                // Clear cache if older than 1 hour
                if (Date.now() - cacheData.timestamp > 3600000) {
                    localStorage.removeItem(WAVEFORM_CACHE_KEY);
                    return;
                }
                
                cacheData.tracks.forEach(([trackId, data]) => {
                    trackCache.set(trackId, data);
                });
                console.log("📂 Loaded waveform cache from localStorage");
            }
        } catch (e) {
            console.warn("⚠️ Could not load waveform cache:", e);
        }
    }

    function cacheTrackData(trackId, audioUrl, waveform) {
        trackCache.set(trackId, {
            audioUrl,
            waveform,
            cachedAt: Date.now()
        });
    }

    function getCachedTrack(trackId) {
        const cached = trackCache.get(trackId);
        if (cached && Date.now() - cached.cachedAt < 3600000) { // 1 hour cache
            return cached;
        }
        return null;
    }

    // -------------------- CORE PLAY LOGIC --------------------
    function playTrack(trackId) {
        nextUpState.userClosed = false;
        console.log("🎵 playTrack function called with trackId:", trackId);
        const player = activeTrackPlayer(trackId);
        console.log("🎵 Found player:", player);
        if (!player) {
            console.log("❌ No player found for trackId:", trackId);
            return;
        }

        stopOtherTracks(trackId);

        // Check if WaveSurfer media is ready before playing
        // In WaveSurfer 7.x, we access the media element differently
        const mediaElement = player.getMediaElement && typeof player.getMediaElement === 'function' ? player.getMediaElement() : null;
        console.log("🎵 Media element readyState before play:", mediaElement?.readyState);
        
        if (mediaElement) {
            // Add event listeners for debugging
            mediaElement.addEventListener('play', () => console.log(`🎵 WaveSurfer ${trackId} playing`));
            mediaElement.addEventListener('pause', () => console.log(`🎵 WaveSurfer ${trackId} paused`));
            mediaElement.addEventListener('ended', () => console.log(`🎵 WaveSurfer ${trackId} ended`));
            mediaElement.addEventListener('error', (e) => console.error(`🎵 WaveSurfer ${trackId} error:`, e));
            mediaElement.addEventListener('stalled', () => console.warn(`🎵 WaveSurfer ${trackId} stalled`));
            
            // Wait for media to be ready if needed
            if (mediaElement.readyState < 2) { // HAVE_CURRENT_DATA
                console.log("🎵 Waiting for media to load before playing...");
                const id = String(trackId);
                pendingPlayback.get(id)?.abort();
                const pending = new AbortController();
                pendingPlayback.set(id, pending);
                const playWhenReady = () => {
                    pending.abort();
                    pendingPlayback.delete(id);
                    console.log("🎵 Media loaded, now playing...");
                    player.play?.();
                    player.playVideo?.();
                };
                
                if (mediaElement.readyState >= 2) {
                    playWhenReady();
                } else {
                    mediaElement.addEventListener('loadeddata', playWhenReady, { signal: pending.signal });
                    mediaElement.addEventListener('canplay', playWhenReady, { signal: pending.signal });
                }
            } else {
                console.log("🎵 About to call player.play() for trackId:", trackId);
                try {
                    player.play?.();
                    player.playVideo?.();
                    console.log("🎵 player.play() called successfully");
                } catch (error) {
                    console.error("🎵 Error calling player.play():", error);
                }
            }
        } else if (player.tagName === 'VIDEO') {
            if (player.paused) player.play().catch(error => {
                isTrackPlaying[trackId] = false;
                console.error("Video playback failed", error);
            });
        } else {
            console.warn(`🎵 WaveSurfer ${trackId} media element not available`);
        }

        isTrackPlaying[trackId] = true;
        lastPlayStart[trackId] = Date.now();
        console.info(`[PLAYER] Playing track ${trackId}`);

        const trackData = window.appData?.playlist?.find(track => String(track.id) === String(trackId));
        const playingMedia = mediaElement || (player.tagName === 'VIDEO' ? player : null);
        if (playingMedia) {
            playingMedia.dataset.trackId = trackId;
            if (window.MCAudioNormalizer) {
                window.MCAudioNormalizer.registerMediaElement(playingMedia);
            }
            const connectVisualizer = () => {
                if (window.MCVisualizer) {
                    window.MCVisualizer.attachToMediaElement(playingMedia);
                    window.MCVisualizer.setPaused(false);
                } else if (window.MCAudioNormalizer) {
                    window.MCAudioNormalizer.attachStandalone(playingMedia);
                }
            };
            if (playingMedia.paused) playingMedia.addEventListener('play', connectVisualizer, {once: true});
            else connectVisualizer();
        }

        lastPlayedTrackId = trackId;

        // ===== Resource Tracker Integration =====
        // Dispatch track playing event for resource tracker & universal sidebar playback
        let metaTitle = trackData?.title;
        let metaArtist = trackData?.artistname || trackData?.artist;
        if (!metaTitle || metaTitle === 'Unknown Track') {
            const trackEl = document.querySelector(`.PMC-Body[data-track-id="${trackId}"]`)?.closest('.track') ||
                            document.querySelector(`[data-track-id="${trackId}"]`)?.closest('.track');
            if (trackEl) {
                const tA = trackEl.querySelector('a[href*="/track/"]');
                const uA = trackEl.querySelector('a[href*="/user/"]');
                if (tA) metaTitle = tA.textContent.trim();
                if (uA) metaArtist = uA.textContent.trim().replace(/~$/, '').trim();
            }
        }
        const trackMetadata = {
            id: trackId,
            title: metaTitle || 'Unknown Track',
            artist: metaArtist || 'Unknown Artist'
        };
        window.MCVisualizer?.showNowPlaying(trackMetadata.title, trackMetadata.artist);
        document.dispatchEvent(new CustomEvent('trackPlaying', {
            detail: { ...trackMetadata, audio_url: trackData?.audioSrc || playingMedia?.currentSrc, source: 'library' },
        }));
        publishTrackTimeline(trackId, player);
    }

    function handleTrackPause(trackId, player) {
        if (!trackId || !player) return;
        pendingPlayback.get(String(trackId))?.abort();
        pendingPlayback.delete(String(trackId));
        const currentTime = player.getCurrentTime?.() ?? player.currentTime ?? 0;
        
        // DEBUG: Log every pause attempt
        console.log(`🔍 DEBUG: handleTrackPause called for track ${trackId}, currentTime: ${currentTime}s`);
        console.trace('🔍 DEBUG: handleTrackPause call stack');
        
        // Re-enable main commit - resource tracker commits disabled
        commitPlaytime(trackId, false, player);
        
        player.pause?.();
        const media = player.getMediaElement?.();
        if (media && !media.paused) media.pause();
        const pairedVideo = videoPlayers[trackId];
        if (pairedVideo && pairedVideo !== player && !pairedVideo.paused) pairedVideo.pause();
        isTrackPlaying[trackId] = false;
        listeningIncremented[trackId] = false;
        lastPlayStart[trackId] = null;

        // ===== Resource Tracker Integration =====
        document.dispatchEvent(new CustomEvent('trackPaused', { detail: { id: trackId, currentTime, source: 'library' } }));

        // ===== MusicChain Visualizer Integration =====
        if (window.MCVisualizer) {
            window.MCVisualizer.setPaused(true);
        }
    }

    function handleTrackEnd(trackId, options = {}) {
        const player = activeTrackPlayer(trackId);
        if (!player) return;

        const totalTime = player.getCurrentTime?.() ?? player.currentTime ?? player.getDuration?.() ?? player.duration ?? 0;
        
        // Fix: Don't call handleTrackPause here - it causes double commits
        // handleTrackPause already commits playtime, and we need to commit with endTrack=true
        // handleTrackPause(trackId, player);
        
        // Commit final playtime with endTrack=true
        commitPlaytime(trackId, true, player);
        
        player.stop?.();
        player.pause?.();
        isTrackPlaying[trackId] = false;
        listeningIncremented[trackId] = false;
        lastPlayStart[trackId] = null;

        // ===== Resource Tracker Integration =====
        document.dispatchEvent(new CustomEvent('trackEnded', { detail: { id: trackId, totalTime, source: 'library' } }));

        // ===== MusicChain Visualizer Integration =====
        if (window.MCVisualizer) {
            window.MCVisualizer.hideNowPlaying();
        }

        if (options.showNextUp === true) {
            const mode = nextUpState.autoplayMode || loadAutoplayMode();
            if (mode === 'queue') {
                const buttons = trackPlayButtons();
                const isLastOnPage = buttons.length > 0 && buttons[buttons.length - 1]?.dataset.trackId === String(trackId);
                if (totalPages > 1 && isLastOnPage) {
                    const pbMode = playbackModes.get(String(trackId)) || (videoPlayers[trackId] ? 'video' : 'audio');
                    goToLibraryPage(currentPage < totalPages ? currentPage + 1 : 1, pbMode, false);
                    return;
                }
                const candidates = chooseQueueCandidates(trackId);
                if (candidates.length > 0) {
                    playSuggestedTrack(candidates[0]);
                }
            } else {
                showNextUpOverlayForTrack(trackId);
            }
        }
    }

    function switchTrack(trackId, player) {
        if (!trackId || !player || isTrackPlaying[trackId]) return;
        trackId = String(trackId);
        nextUpState.userClosed = false;
        recordPlayedTrack(trackId);
        hideNextUpOverlay();
        if (lastPlayedTrackId && lastPlayedTrackId !== trackId) handleTrackEnd(lastPlayedTrackId, { showNextUp: false });
        lastPlayedTrackId = trackId;
        
        // Fix 2: Ensure AudioContext is resumed on user interaction
        try {
            window.MCVisualizer?.audioCtx?.resume?.();
        } catch (e) {
            console.warn("🎵 Could not resume audio context:", e);
        }
        
        playTrack(trackId);

        if (!listeningIncremented[trackId]) {
            // DISABLED: incrementListenCount to prevent any potential issues
            // incrementListenCount(trackId, player);
            // listeningIncremented[trackId] = true;
            console.log(`📊 Track ${trackId} started - listen count tracking disabled`);
        }
    }

    // -------------------- PLAYTIME + REWARD COMMIT --------------------
    function commitPlaytime(trackId, endTrack, player) {
        if (!trackId || !player) return;
        const counterKey = playbackCounterKey(trackId, player);
        if (!lastCommittedPlaytime[counterKey]) lastCommittedPlaytime[counterKey] = 0;
        
        const delta = (playbackClocks.get(player)?.read() ?? 0) - lastCommittedPlaytime[counterKey];
        if (delta <= 0) return; // no new playtime
        
        // DEBUG: Log every commit attempt
        console.log(`🔍 DEBUG: commitPlaytime called for track ${trackId}, delta: ${delta}s, endTrack: ${endTrack}`);
        console.trace('🔍 DEBUG: commitPlaytime call stack');

        const activePlaylistId = (window.playlistManager && window.playlistManager.currentPlaylistId) ||
            window.currentPlaylistId ||
            (window.currentPlaylist && window.currentPlaylist.id) ||
            new URLSearchParams(window.location.search).get('playlist_id') ||
            new URLSearchParams(window.location.search).get('id') ||
            document.querySelector('[data-active-playlist-id]')?.getAttribute('data-active-playlist-id') ||
            (window.location.pathname.match(/\/playlist\/(\d+)/)?.[1]) ||
            null;

        const commitBody = {
            current_playtime: delta,
            end_track: endTrack,
            browser_id: playtimeBrowserId(),
            active_playback: playbackModes.get(String(trackId)) || (player === videoPlayers[trackId] ? "video" : "audio")
        };
        if (activePlaylistId) {
            commitBody.playlist_id = parseInt(activePlaylistId, 10);
        }

        lastCommittedPlaytime[counterKey] += delta;
        csrfFetch(`/track/${trackId}/playtime`, {
            method: "POST",
            body: JSON.stringify(commitBody)
        })
        .then(data => {
            if (!data || data.error) {
                lastCommittedPlaytime[counterKey] -= delta;
                if (data?.error) console.error(`[⛓️ ERROR] ${data.error}`);
                return;
            }
            if (data.lease_rejected) {
                // Another identified device holds the playback lease; roll back the
                // optimistic advance so this chunk is retried, not silently lost.
                lastCommittedPlaytime[counterKey] -= delta;
                return;
            }
            if (data.committed) {
                console.log(`[⛓️ COMMIT] +${delta.toFixed(2)}s for track ${trackId}`);
            }

            if (endTrack && data.message?.includes("Playtime and rewards updated")) {
                console.log("[🎯 Blockchain Commit Complete] Updating UI dynamically...");
                // Update resource tracker if available
                if (window.resourceTracker) {
                    window.resourceTracker.extractResourcesFromPage();
                }
                // Dispatch event for other components to handle the update
                window.dispatchEvent(new CustomEvent('trackRewardsUpdated', { 
                    detail: { trackId, rewards: data.rewards } 
                }));
            }
        })
        .catch(err => {
            lastCommittedPlaytime[counterKey] -= delta;
            console.error("Playtime commit error:", err);
        });
    }

    function incrementListenCount(trackId, player) {
        if (!trackId || !player) return;
        const currentTime = player.getCurrentTime?.() ?? player.currentTime ?? 0;
        if (currentTime < MIN_LISTEN_SECONDS) return;
        
        // Remove duplicate playtime API call - commitPlaytime handles it
        // csrfFetch(`/track/${trackId}/playtime`, {
        //     method: "POST",
        //     body: JSON.stringify({ current_playtime: currentTime })
        // }).catch(e => console.error("Error updating listen count:", e));
        
        console.log(`📊 Listen count incremented for track ${trackId} at ${currentTime}s`);
    }

    // -------------------- WAVESURFER AUDIO --------------------
    function initWaveSurferWhenReady(containerEl, trackId, audioUrl) {
    const mountSelector = `#waveform-${trackId}`;

    // Check cache first for instant rendering
    const cachedTrack = getCachedTrack(trackId);
    if (cachedTrack && cachedTrack.audioUrl === audioUrl) {
        console.log(`⚡ Using cached waveform for track ${trackId}`);
        // We could implement instant rendering here if needed
    }

    const build = () => {
        const mountEl = document.querySelector(mountSelector);
        const w = mountEl?.clientWidth || 0;
        if (!mountEl || w < 10) return false;

        console.log(`🎵 Creating WaveSurfer for track ${trackId} with URL:`, audioUrl);

        const ws = WaveSurfer.create({
        container: mountSelector,
        waveColor: "rgba(255, 174, 0, 0.8)",
        progressColor: "rgba(0, 255, 255, 0.9)",
        cursorColor: "#ffffffff",
        cursorWidth: 31,
        barWidth: Math.max(2, Math.floor(w / 152)),
        height: 88.5,
        interact: true,
        dragToSeek: true,
        // Removed in v7: backend, partialRender, mediaControls, autoplay, normalize, hideScrollbar, autoCenter
        // New v7 uses HTML5 audio by default
        url: audioUrl,
        });

        // Add loading event listeners
        ws.on("loadstart", () => console.log(`🎵 WaveSurfer ${trackId} loadstart`));
        ws.on("loading", () => console.log(`🎵 WaveSurfer ${trackId} loading`));
        ws.on("error", (error) => console.error(`🎵 WaveSurfer ${trackId} error:`, error));
        ws.on("interaction", () => console.log(`🎵 WaveSurfer ${trackId} interaction`));

        wavesurfers[trackId] = ws;
        playbackClocks.set(ws, window.MCPlaybackClock(ws.getMediaElement()));
        ws.getMediaElement().addEventListener('seeked', () => syncCombinedVideo(trackId, ws.getMediaElement()));
        const syncTimeline = () => {
            if (activeTrackPlayer(trackId) !== ws) return;
            const timeEl = document.getElementById(`current-time-${trackId}`);
            if (timeEl) timeEl.textContent = formatTime(ws.getCurrentTime());
            publishTrackTimeline(trackId, ws);
        };
        ws.on("timeupdate", syncTimeline);
        ws.on("ready", () => {
            containerEl.classList.remove("no-pointer");
            syncTimeline();
        });

        ws.on("ready", () => {
        const durationEl = document.getElementById(`duration-${trackId}`);
        if (durationEl && activeTrackPlayer(trackId) === ws) durationEl.textContent = formatTime(ws.getDuration());
        
        // Debug: Check media element state
        const mediaElement = ws.getMediaElement();
        console.log(`🎵 WaveSurfer ${trackId} media element:`, mediaElement);
        console.log(`🎵 WaveSurfer ${trackId} media src:`, mediaElement?.src);
        console.log(`🎵 WaveSurfer ${trackId} readyState:`, mediaElement?.readyState);
        
        // REMOVED: Duplicate media element event listeners 
        // These are already added in playTrack() function and were causing double commits in WaveSurfer 7
        // if (mediaElement) {
        //     mediaElement.addEventListener('play', () => console.log(`🎵 WaveSurfer ${trackId} playing`));
        //     mediaElement.addEventListener('pause', () => console.log(`🎵 WaveSurfer ${trackId} paused`));
        //     mediaElement.addEventListener('ended', () => console.log(`🎵 WaveSurfer ${trackId} ended`));
        //     mediaElement.addEventListener('error', (e) => console.error(`🎵 WaveSurfer ${trackId} error:`, e));
        //     mediaElement.addEventListener('stalled', () => console.warn(`🎵 WaveSurfer ${trackId} stalled`));
        // } else {
        //     console.warn(`🎵 WaveSurfer ${trackId} media element is null`);
        // }
        
        // Debug: Log WaveSurfer parameters
        console.log(`🎵 WaveSurfer ${trackId} params:`, {
            waveColor: ws.options?.waveColor,
            progressColor: ws.options?.progressColor,
            cursorColor: ws.options?.cursorColor,
            cursorWidth: ws.options?.cursorWidth,
            height: ws.options?.height
        });
        
        // Try to manually set colors if parameters aren't working
        try {
            console.log(`🎵 Attempting to set colors for track ${trackId}`);
            if (ws.options?.progressColor !== rgba(255, 170, 0, 0.9)) {
                console.log(`🎵 Setting progress color from ${ws.options?.progressColor} to #ff6b35`);
                ws.setOptions({ progressColor: rgba(255, 170, 0, 0.9) });
            }
            if (ws.options?.cursorColor !== rgba(255, 102, 0, 0.9)) {
                console.log(`🎵 Setting cursor color from ${ws.options?.cursorColor} to #f7931e`);
                ws.setOptions({ cursorColor: rgba(255, 102, 0, 0.9) });
            }
            if (ws.options?.cursorWidth !== 2) {
                console.log(`🎵 Setting cursor width from ${ws.options?.cursorWidth} to 2`);
                ws.setOptions({ cursorWidth: 2 });
            }
        } catch (e) {
            console.warn("🎵 Could not set WaveSurfer colors:", e);
        }
        
        // WaveSurfer 6.x compatible styling approach
        setTimeout(() => {
            const waveformEl = document.querySelector(mountSelector);
            if (!waveformEl) return;
            
            // Create and inject a style tag specifically for this waveform
            const styleId = `waveform-style-${trackId}`;
            let existingStyle = document.getElementById(styleId);
            if (existingStyle) {
                existingStyle.remove();
            }
            
            const style = document.createElement('style');
            style.id = styleId;
            style.textContent = `
                ${mountSelector} wave {
                    cursor: pointer !important;
                }
                ${mountSelector} .wave {
                    cursor: pointer !important;
                }
                ${mountSelector} div[style*="position: absolute"][style*="background"] {
                    z-index: 2 !important;
                    color: #ff6b35 !important;
                }
                ${mountSelector} div[style*="position: absolute"][style*="width: 2px"],
                ${mountSelector} div[style*="position: absolute"][style*="width: 1px"] {
                    color: #f7931e !important;
                    width: 2px !important;
                    z-index: 10 !important;
                    opacity: 1 !important;
                }
            `;
            document.head.appendChild(style);
            
            // Log for debugging
            console.log(`🎵 Applied WaveSurfer styles for track ${trackId}`);
        }, 200);
        });

        ws.on("play", () => syncCombinedVideo(trackId, ws.getMediaElement()));
        ws.on("pause", () => syncCombinedVideo(trackId, ws.getMediaElement()));
        ws.on("audioprocess", () => syncCombinedVideo(trackId, ws.getMediaElement()));

        ws.on("finish", () => handleTrackEnd(trackId, { showNextUp: true }));

        document
        .querySelector(`.play-button[data-track-id="${trackId}"]`)
        ?.addEventListener("click", () => { if (activeTrackPlayer(trackId) === ws) switchTrack(trackId, ws); });

        document
        .querySelector(`.pause-button[data-track-id="${trackId}"]`)
        ?.addEventListener("click", () => handleTrackPause(trackId, activeTrackPlayer(trackId) || ws));

        const volumeSlider = document.querySelector(`#volume-${trackId}`);
        const normalizer = window.MCAudioNormalizer;
        const wsMedia = ws.getMediaElement?.();
        if (volumeSlider && volumeSlider.max && parseFloat(volumeSlider.max) < 1) {
            volumeSlider.max = "1";
        }
        const initialVolume = normalizer
            ? normalizer.getMasterVolume()
            : (volumeSlider ? parseFloat(volumeSlider.value) : 0.75);
        if (volumeSlider && Number.isFinite(initialVolume)) {
            volumeSlider.value = Math.max(0, Math.min(1, initialVolume)).toFixed(2);
        }
        if (normalizer && wsMedia) {
            syncLibraryLoudness(trackId);
        } else if (Number.isFinite(initialVolume)) {
            ws.setVolume(Math.max(0, Math.min(1, initialVolume)));
        }
        volumeSlider?.addEventListener("input", (e) => {
            const val = parseFloat(e.target.value);
            if (!Number.isFinite(val)) return;
            if (normalizer) {
                normalizer.setMasterVolume(val, { source: "library-slider", excludeEl: volumeSlider });
                try { ws.setVolume(1); } catch (_) {}
            } else {
                ws.setVolume(Math.max(0, Math.min(1, val)));
            }
        });

        return true;
    };

    // 1) try immediately
    if (build()) return;

    // 2) observe container until layout is ready
    const ro = new ResizeObserver(() => {
        if (build()) ro.disconnect();
    });
    ro.observe(containerEl);
    }

    // find waveform containers and init
    document.querySelectorAll(".waveform-container[data-track-id]").forEach((containerEl) => {
    const trackId = containerEl.dataset.trackId;
    const audioUrl = containerEl.dataset.audioUrl; // <-- ensure you set this in HTML
    if (!trackId || !audioUrl) return;

    initWaveSurferWhenReady(containerEl, trackId, audioUrl);
    });

    // -------------------- VIDEO PLAYER --------------------
    document.querySelectorAll("video[data-track-id]").forEach(video => {
        const trackId = video.dataset.trackId;
        if (!trackId) return;

        videoPlayers[trackId] = video;
        playbackClocks.set(video, window.MCPlaybackClock(video));

        const videoFrame = video.closest('.video-container');
        const seek = document.createElement('input');
        seek.type = 'range';
        seek.className = 'track-video-seek';
        seek.min = '0';
        seek.step = '0.1';
        seek.value = '0';
        seek.disabled = true;
        seek.setAttribute('aria-label', 'Seek video');
        seek.addEventListener('input', () => playbackClocks.get(video)?.seek(Number(seek.value)));
        videoFrame?.appendChild(seek);

        video.setAttribute('controlsList', 'nodownload noremoteplayback noplaybackrate nofullscreen');
        video.addEventListener('click', () => {
            if (!videoFrame || document.fullscreenElement !== videoFrame) return;
            if (video.paused) video.play().catch(console.error);
            else video.pause();
        });
        video.addEventListener('dblclick', (event) => {
            if (playbackModes.get(String(trackId)) !== 'both') return;
            event.preventDefault();
            event.stopPropagation();
        });

        // Initialize volume using unified normalized volume scale (0..1)
        const videoVolumeSlider = document.querySelector(`#volume-${trackId}`);
        const videoNormalizer = window.MCAudioNormalizer;
        if (videoVolumeSlider && videoVolumeSlider.max && parseFloat(videoVolumeSlider.max) < 1) {
            videoVolumeSlider.max = "1";
        }
        const initialVideoVolume = videoNormalizer
            ? videoNormalizer.getMasterVolume()
            : (videoVolumeSlider ? parseFloat(videoVolumeSlider.value) : 0.75);
        if (videoVolumeSlider && Number.isFinite(initialVideoVolume)) {
            videoVolumeSlider.value = Math.max(0, Math.min(1, initialVideoVolume)).toFixed(2);
        }
        if (videoNormalizer) {
            syncLibraryLoudness(trackId);
        } else {
            video.volume = Number.isFinite(initialVideoVolume) ? Math.max(0, Math.min(1, initialVideoVolume)) : 0.75;
        }

        const updateVideoDuration = () => {
            seek.disabled = !Number.isFinite(video.duration) || video.duration <= 0;
            if (!seek.disabled) seek.max = video.duration;
            if (activeTrackPlayer(trackId) !== video) return;
            const durationEl = document.getElementById(`duration-${trackId}`);
            if (durationEl) durationEl.textContent = formatTime(video.duration);
            publishTrackTimeline(trackId, video);
        };
        video.addEventListener("loadedmetadata", updateVideoDuration);
        if (video.readyState >= HTMLMediaElement.HAVE_METADATA) updateVideoDuration();

        video.addEventListener("timeupdate", () => {
            seek.value = video.currentTime;
            if (activeTrackPlayer(trackId) !== video) return;
            const currentEl = document.getElementById(`current-time-${trackId}`);
            if (currentEl) currentEl.textContent = formatTime(video.currentTime);
            publishTrackTimeline(trackId, video);
        });

        video.addEventListener("play", () => { if (activeTrackPlayer(trackId) === video) switchTrack(trackId, video); });
        video.addEventListener("pause", () => {
            if (activeTrackPlayer(trackId) === video) handleTrackPause(trackId, video);
        });
        video.addEventListener("ended", () => { if (activeTrackPlayer(trackId) === video) handleTrackEnd(trackId, { showNextUp: true }); });

        document.querySelector(`.play-button[data-track-id="${trackId}"]`)
            ?.addEventListener("click", () => {
                console.log("🎬 Video play button clicked for track:", trackId);
                if (activeTrackPlayer(trackId) === video) video.play().catch(console.error);
            });

        document.querySelector(`.pause-button[data-track-id="${trackId}"]`)
            ?.addEventListener("click", () => {
                const player = activeTrackPlayer(trackId) || video;
                if (player === video) video.pause();
                else handleTrackPause(trackId, player);
            });

        // Volume control for video players (unified normalized scale with audio & mini player)
        document.querySelector(`#volume-${trackId}`)?.addEventListener("input", e => {
            const val = parseFloat(e.target.value);
            if (!Number.isFinite(val)) return;
            if (window.MCAudioNormalizer) {
                window.MCAudioNormalizer.setMasterVolume(val, { source: "library-video-slider", excludeEl: e.target });
                syncLibraryLoudness(trackId);
            } else {
                video.volume = Math.max(0, Math.min(1, val));
            }
        });
    });

    document.querySelectorAll('.playback-switcher[data-track-id]').forEach(group => {
        const trackId = group.dataset.trackId;
        const video = videoPlayers[trackId];
        const waveform = document.getElementById(`waveform-${trackId}`);
        if (!video || !waveform) return;
        const videoContainer = video.closest('.video-container');
        const buttons = group.querySelectorAll('button[data-playback]');

        function choose(mode) {
            videoContainer.classList.toggle('both-mode-video', mode === 'both');
            const previous = activeTrackPlayer(trackId);
            if (previous && isTrackPlaying[trackId] && playbackModes.get(trackId) !== mode) {
                handleTrackPause(trackId, previous);
            }
            video.pause();
            playbackModes.set(trackId, mode);
            videoContainer.hidden = mode === 'audio';
            waveform.hidden = mode === 'video';
            const bgImage = videoContainer.closest('.PMC-Body')?.querySelector('.track-background-image');
            if (bgImage) bgImage.hidden = mode !== 'audio';
            video.muted = mode === 'both';
            video.loop = mode === 'both';
            video.controls = mode === 'video' && !(
                document.fullscreenElement === videoContainer ||
                document.fullscreenElement === videoContainer.closest('.PMC-Body')
            );
            buttons.forEach(button => {
                button.setAttribute('aria-pressed', String(button.dataset.playback === mode));
            });
            syncLibraryLoudness(trackId);
            syncFullscreenButtons();
            const player = activeTrackPlayer(trackId);
            const current = document.getElementById(`current-time-${trackId}`);
            const duration = document.getElementById(`duration-${trackId}`);
            if (current) current.textContent = formatTime(player?.getCurrentTime?.() || player?.currentTime || 0);
            if (duration) duration.textContent = formatTime(player?.getDuration?.() || player?.duration || 0);
        }

        choose('audio');
        buttons.forEach(button => button.addEventListener('click', event => {
            event.preventDefault();
            event.stopPropagation();
            if (playbackModes.get(trackId) !== button.dataset.playback) choose(button.dataset.playback);
        }));
    });

    // -------------------- TRACK FULL-SCREEN --------------------
    function fullscreenFrames(trackId) {
        const video = videoPlayers[String(trackId)];
        const videoFrame = video?.closest('.video-container') || null;
        const trackFrame = videoFrame?.closest('.PMC-Body') || null;
        return { video, videoFrame, trackFrame };
    }

    function syncFullscreenButtons() {
        const active = document.fullscreenElement;
        document.querySelectorAll('.track-fullscreen-btn[data-track-id]').forEach(button => {
            const trackId = String(button.dataset.trackId);
            const { videoFrame, trackFrame } = fullscreenFrames(trackId);
            const mode = playbackModes.get(trackId);
            const inFullscreen = active !== null && (active === videoFrame || active === trackFrame);
            button.disabled = !videoFrame || mode === 'audio';
            button.dataset.active = String(inFullscreen);
            const label = inFullscreen ? 'Exit Full-Screen' : 'Full-Screen';
            button.setAttribute('aria-label', label);
            button.title = label;
            button.setAttribute('aria-pressed', String(inFullscreen));
        });
    }

    document.querySelectorAll('.track-fullscreen-btn[data-track-id]').forEach(button => {
        let fullscreenPending = false;
        button.addEventListener('click', async event => {
            event.preventDefault();
            event.stopPropagation();
            if (fullscreenPending || button.disabled) return;
            fullscreenPending = true;
            try {
                const trackId = String(button.dataset.trackId);
                const { video, videoFrame, trackFrame } = fullscreenFrames(trackId);
                const active = document.fullscreenElement;
                if (active && (active === videoFrame || active === trackFrame)) {
                    await document.exitFullscreen();
                    return;
                }
                const isBoth = playbackModes.get(trackId) === 'both'
                    || videoFrame?.classList.contains('both-mode-video');
                const target = isBoth
                    ? (trackFrame || videoFrame)
                    : videoFrame;
                if (target?.requestFullscreen && document.fullscreenEnabled) await target.requestFullscreen();
                else video?.webkitEnterFullscreen?.();
            } catch (error) {
                console.warn('Track fullscreen unavailable:', error);
            } finally {
                fullscreenPending = false;
            }
        });
    });

    document.addEventListener('fullscreenchange', () => {
        const fs = document.fullscreenElement;
        console.log('[FS-DEBUG] fullscreenElement:', fs ? fs.className : null);
        document.querySelectorAll('.video-container.both-mode-video').forEach(vc => {
            const r = vc.getBoundingClientRect();
            const cs = getComputedStyle(vc);
            const v = vc.querySelector('video');
            const vr = v ? v.getBoundingClientRect() : null;
            const vcs = v ? getComputedStyle(v) : null;
            console.log('[FS-DEBUG] vc rect', { x: r.x, y: r.y, w: r.width, h: r.height },
                'pos', cs.position, 'w', cs.width, 'h', cs.height, 'disp', cs.display,
                'video rect', vr ? { x: vr.x, y: vr.y, w: vr.width, h: vr.height } : null,
                'video pos', vcs ? vcs.position : null, 'video w', vcs ? vcs.width : null, 'video h', vcs ? vcs.height : null,
                'video objfit', vcs ? vcs.objectFit : null);
        });
        syncFullscreenButtons();
        syncTrackFsOverlay(fs);
    });
    syncFullscreenButtons();

    // Track-page video-only fullscreen: visualizer + RT resource tracker overlay at the top.
    function syncTrackFsOverlay(fsEl) {
        const isVideoOnlyFs = fsEl && fsEl.classList && fsEl.classList.contains('video-container')
            && !fsEl.classList.contains('both-mode-video');
        document.querySelectorAll('.track-fs-overlay').forEach(overlay => {
            const videoFrame = overlay.closest('.video-container');
            const shouldShow = isVideoOnlyFs && videoFrame === fsEl;
            if (shouldShow && !overlay.classList.contains('is-active')) {
                startTrackFsOverlay(overlay, videoFrame);
            } else if (!shouldShow && overlay.classList.contains('is-active')) {
                stopTrackFsOverlay(overlay);
            }
        });
    }

    function startTrackFsOverlay(overlay, videoFrame) {
        overlay.classList.add('is-active');
        const trackId = videoFrame?.dataset.trackId;
        const video = (trackId && videoPlayers[trackId]) || videoFrame?.querySelector('video');
        const canvas = overlay.querySelector('.track-fs-viz');
        let analyser = null, freq = null, raf = null;
        if (video && window.MCVisualizer?.attachToMediaElement) {
            try {
                const state = window.MCVisualizer.attachToMediaElement(video);
                if (state) { analyser = state.analyser; freq = state.freq; }
            } catch (e) { /* analyser unavailable */ }
        }
        function draw() {
            if (!overlay.classList.contains('is-active') || !canvas) return;
            const ctx2d = canvas.getContext('2d');
            const w = canvas.width, h = canvas.height;
            ctx2d.clearRect(0, 0, w, h);
            if (analyser && freq) {
                analyser.getByteFrequencyData(freq);
                const bars = 48, bw = w / bars;
                for (let i = 0; i < bars; i++) {
                    const v = freq[Math.floor(i * freq.length / bars)] / 255;
                    const bh = Math.max(2, v * h);
                    const x = i * bw;
                    const g = ctx2d.createLinearGradient(0, h, 0, h - bh);
                    g.addColorStop(0, 'rgba(56,189,248,0.9)');
                    g.addColorStop(1, 'rgba(168,85,247,0.9)');
                    ctx2d.fillStyle = g;
                    ctx2d.fillRect(x + 1, h - bh, bw - 2, bh);
                }
            } else {
                ctx2d.fillStyle = 'rgba(255,255,255,0.18)';
                ctx2d.fillRect(0, h / 2 - 1, w, 2);
            }
            raf = requestAnimationFrame(draw);
        }
        draw();
        const rtEls = {
            fuel: overlay.querySelector('.rt-fuel b'),
            gas: overlay.querySelector('.rt-gas b'),
            mccc: overlay.querySelector('.rt-mccc b'),
            session: overlay.querySelector('.rt-session b'),
        };
        let rtTimer = null;
        async function pollRt() {
            if (!overlay.classList.contains('is-active')) return;
            try {
                const [bal, sess] = await Promise.all([
                    fetch('/user_current_balances').then(r => r.json()).catch(() => null),
                    fetch('/user_session_stats').then(r => r.json()).catch(() => null),
                ]);
                if (bal) {
                    if (rtEls.fuel) rtEls.fuel.textContent = Number(bal.fuel || 0).toFixed(2);
                    if (rtEls.gas) rtEls.gas.textContent = Number(bal.gas || 0).toFixed(2);
                    if (rtEls.mccc) rtEls.mccc.textContent = Number(bal.mccc || 0).toFixed(2);
                }
                if (sess && rtEls.session) {
                    rtEls.session.textContent = Math.round(Number(sess.session_duration || 0)) + 's';
                }
            } catch (e) { /* RT unavailable */ }
            rtTimer = setTimeout(pollRt, 5000);
        }
        pollRt();
        overlay._fsCleanup = () => {
            if (raf) cancelAnimationFrame(raf);
            if (rtTimer) clearTimeout(rtTimer);
        };
    }

    function stopTrackFsOverlay(overlay) {
        overlay.classList.remove('is-active');
        overlay._fsCleanup?.();
        overlay._fsCleanup = null;
    }

    const libraryContainer = document.getElementById('library-container');
    const pageKeyboards = [...document.querySelectorAll('.inline-keyboard-nav[data-total-pages]')];
    const currentPage = Number(pageKeyboards[0]?.dataset.currentPage) || 1;
    const totalPages = Number(pageKeyboards[0]?.dataset.totalPages) || 1;

    function goToLibraryPage(page, playbackMode, previous = false) {
        if (page < 1 || page > totalPages || page === currentPage) return;
        const url = new URL(window.location.href);
        url.searchParams.set('page', page);
        url.searchParams.delete('play_next');
        url.searchParams.delete('play_previous');
        if (playbackMode) url.searchParams.set(previous ? 'play_previous' : 'play_next', playbackMode);
        url.hash = 'library-container';
        window.location.assign(url);
    }

    function trackPlayButtons() {
        return [...(libraryContainer?.querySelectorAll('.play-button[data-track-id]:not(:disabled)') || [])];
    }

    function revealTrack(button) {
        button.closest('.track')?.scrollIntoView({ block: 'center' });
        button.focus({ preventScroll: true });
    }

    function prepareNextPlayer(button, mode) {
        const id = button.dataset.trackId;
        const track = button.closest('.PMC-Body');
        track?.querySelector(`.playback-switcher [data-playback="${mode}"]`)?.click();
        return activeTrackPlayer(id);
    }

    const playButtons = trackPlayButtons();
    const trackSkipSelector = '.library-previous-track, .library-next-track';
    const isOnlyTrack = playButtons.length < 2 && totalPages <= 1;
    for (const button of libraryContainer?.querySelectorAll(trackSkipSelector) || []) {
        const index = playButtons.findIndex(play => play.dataset.trackId === button.dataset.trackId);
        button.disabled = index < 0 || isOnlyTrack;
    }

    libraryContainer?.addEventListener('click', event => {
        const button = event.target.closest(trackSkipSelector);
        if (!button || button.disabled) return;
        const id = button.dataset.trackId;
        const buttons = trackPlayButtons();
        const index = buttons.findIndex(play => play.dataset.trackId === id);
        if (index < 0) return;
        const mode = playbackModes.get(id) || (videoPlayers[id] ? 'video' : 'audio');
        const previous = button.matches('.library-previous-track');
        const direction = previous ? -1 : 1;
        let target = buttons[index + direction];
        if (!target) {
            const atStart = previous && index === 0 && currentPage <= 1;
            const atEnd = !previous && index === buttons.length - 1 && currentPage >= totalPages;
            const canWrap = buttons.length > 1 || totalPages > 1;
            if (!canWrap) return;
            if (atStart) {
                if (totalPages > 1) {
                    goToLibraryPage(totalPages, mode, true);
                    return;
                }
                target = buttons[buttons.length - 1];
            } else if (atEnd) {
                if (totalPages > 1) {
                    goToLibraryPage(1, mode, false);
                    return;
                }
                target = buttons[0];
            } else {
                goToLibraryPage(currentPage + direction, mode, previous);
                return;
            }
        }

        const player = prepareNextPlayer(target, mode);
        if (player) switchTrack(target.dataset.trackId, player);
        if (document.fullscreenElement) {
            const reveal = () => revealTrack(target);
            document.exitFullscreen().then(reveal, reveal);
        } else {
            revealTrack(target);
        }
    });

    if (pageKeyboards.length) {
        const keys = pageKeyboards.flatMap(keyboard => [...keyboard.querySelectorAll('[data-digit]')]);
        let combo = '';
        let comboTimer;

        function enterDigit(digit) {
            combo += digit;
            keys.forEach(key => key.classList.toggle('active', key.dataset.digit === digit));
            clearTimeout(comboTimer);
            comboTimer = setTimeout(() => {
                const page = Number(combo);
                combo = '';
                keys.forEach(key => key.classList.remove('active'));
                goToLibraryPage(page);
            }, 1200);
        }

        keys.forEach(key => key.addEventListener('click', () => enterDigit(key.dataset.digit)));
        document.addEventListener('keydown', event => {
            if (event.defaultPrevented || event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
            if (event.target.closest?.('input, textarea, select, [contenteditable]:not([contenteditable="false"])')) return;
            if (/^[0-9]$/.test(event.key)) enterDigit(event.key);
        });
    }

    const initialUrl = new URL(window.location.href);
    const previousMode = initialUrl.searchParams.get('play_previous');
    const requestedMode = previousMode || initialUrl.searchParams.get('play_next');
    if (['audio', 'video', 'both'].includes(requestedMode)) {
        initialUrl.searchParams.delete('play_next');
        initialUrl.searchParams.delete('play_previous');
        window.history.replaceState(window.history.state, '', initialUrl);
        const target = previousMode ? playButtons.at(-1) : playButtons[0];
        if (target) {
            const player = prepareNextPlayer(target, requestedMode);
            const media = player?.getMediaElement?.() || player;
            revealTrack(target);
            // Browsers can require a fresh click after navigating to the next page.
            const start = () => {
                if (lastPlayedTrackId || window.MCGlobalPlayer?.isPlaying) return;
                media.play().then(() => switchTrack(target.dataset.trackId, player)).catch(() => {});
            };
            if (media?.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) start();
            else media?.addEventListener('canplay', start, { once: true });
        }
    }

    // Let the mini player capture the current position before tearing down Library playback.
    window.addEventListener("pagehide", cleanupAllTracks);

    // Initialize cache on page load
    loadWaveformCache();

    // ===== RESOURCE TRACKER =====
    const resourceTracker = {
        element: null,
        isVisible: false,
        updateInterval: null,
        playtimeInterval: null,
        resources: {
            fuel: 0,
            gas: 0,
            mccc: 0
        },
        lastResources: {
            fuel: 0,
            gas: 0,
            mccc: 0
        },
        currentPlaytime: 0,
        activeTrackId: null,
        playtimeStartTime: null,

        init() {
            this.element = document.getElementById('rt-btn');
            if (!this.element) return;

            this.bindEvents();
            this.extractResourcesFromPage();
            this.startAutoUpdate();
            this.startPlaytimeTracking();
        },

        bindEvents() {
            // Only bind click event if this is resource tracker button
            if (this.element && this.element.id === 'rt-btn') {
                this.element.addEventListener('click', (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    this.toggleResourceSidebar();
                });
            }

            this.element?.addEventListener('mouseenter', () => {
                this.showTooltip();
            });

            this.element?.addEventListener('mouseleave', () => {
                this.hideTooltip();
            });

            // Close button for sidebar
            const closeBtn = document.getElementById('resource-tracker-close');
            if (closeBtn) {
                closeBtn.addEventListener('click', (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    this.hideResourceSidebar();
                });
            }

            // Listen for track playing events to track playtime
            document.addEventListener('trackPlaying', (e) => {
                this.onTrackStart(e.detail);
            });

            document.addEventListener('trackPaused', (e) => {
                this.onTrackPause(e.detail);
            });

            document.addEventListener('trackEnded', (e) => {
                this.onTrackEnd(e.detail);
            });
        },

        toggleResourceSidebar() {
            const sidebar = document.getElementById('resource-tracker-sidebar');
            
            if (sidebar) {
                const isVisible = sidebar.classList.contains('show');
                
                if (isVisible) {
                    sidebar.classList.remove('show');
                } else {
                    sidebar.classList.add('show');
                }
            }
        },

        hideResourceSidebar() {
            const sidebar = document.getElementById('resource-tracker-sidebar');
            
            if (sidebar) {
                sidebar.classList.remove('show');
            }
        },

        onTrackStart(trackData) {
            this.activeTrackId = trackData.id;
            this.playtimeStartTime = Date.now();
            this.currentPlaytime = 0;
            console.log('🛢️ Started tracking playtime for track:', trackData.id);
        },

        onTrackPause(trackData) {
            if (this.activeTrackId === trackData.id) {
                // Disable resource tracker commits - use main system only
                // this.commitPlaytime();
                this.playtimeStartTime = null;
            }
        },

        onTrackEnd(trackData) {
            if (this.activeTrackId === trackData.id) {
                // Disable resource tracker commits - use main system only
                // this.commitPlaytime();
                this.activeTrackId = null;
                this.playtimeStartTime = null;
                this.currentPlaytime = 0;
            }
        },

        async commitPlaytime() {
            // DISABLED: Use main library.js commitPlaytime function only
            return;
            
            /* Original disabled code:
            if (!this.activeTrackId || this.currentPlaytime < 5) return; // Min 5 seconds

            try {
                const response = await fetch(`/track/${this.activeTrackId}/playtime`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                    },
                    body: JSON.stringify({
                        current_playtime: this.currentPlaytime,
                        end_track: false
                    })
                });

                if (response.ok) {
                    const data = await response.json();
                    if (data.committed) {
                        console.log('🛢️ Playtime committed:', data.delta_seconds);
                        // Refresh resources after successful commit
                        setTimeout(() => this.extractResourcesFromPage(),);
                    }
                }
            } catch (error) {
                console.error('🛢️ Failed to commit playtime:', error);
            }
            */
        },

        startPlaytimeTracking() {
            // Only start tracking if we're on a page that supports it
            if (!document.querySelector('.fuel-button') || !document.querySelector('.gas-button')) {
                console.log('🛢️ Resource tracker elements not found, skipping playtime tracking');
                return;
            }

            this.playtimeInterval = setInterval(() => {
                try {
                    if (this.playtimeStartTime && this.activeTrackId) {
                        this.currentPlaytime = (Date.now() - this.playtimeStartTime) / 1000;
                        
                        // Update playtime display if element exists
                        const playtimeElement = document.getElementById(`current-time-${this.activeTrackId}`);
                        if (playtimeElement) {
                            playtimeElement.textContent = this.formatTime(this.currentPlaytime);
                        }
                    }
                } catch (error) {
                    console.warn('🛢️ Error in playtime tracking:', error);
                }
            }, 1000);
        },

        formatTime(seconds) {
            const minutes = Math.floor(seconds / 60);
            const secs = Math.floor(seconds % 60);
            return `${minutes}:${secs.toString().padStart(2, '0')}`;
        },

        extractResourcesFromPage() {
            try {
                const fuelElement = document.querySelector('.fuel-button .button-text');
                const gasElement = document.querySelector('.gas-button .button-text');
                const mcccElement = document.querySelector('.mccc-button .button-text');
                
                // Store last values for change detection
                this.lastResources = { ...this.resources };
                
                if (fuelElement) {
                    const fuelText = fuelElement.textContent.trim();
                    this.resources.fuel = parseFloat(fuelText) || 0;
                }
                
                if (gasElement) {
                    const gasText = gasElement.textContent.trim();
                    this.resources.gas = parseFloat(gasText) || 0;
                }
                
                if (mcccElement) {
                    const mcccText = mcccElement.textContent.trim();
                    this.resources.mccc = parseFloat(mcccText) || 0;
                }
                
                console.log('🛢️ Resources extracted:', {
                    fuel: this.resources.fuel,
                    gas: this.resources.gas,
                    mccc: this.resources.mccc,
                    elements: { fuel: !!fuelElement, gas: !!gasElement, mccc: !!mcccElement }
                });
                
                this.updateDisplay();
                this.checkResourceChanges();
            } catch (error) {
                console.warn('🛢️ Error extracting resources:', error);
            }
        },

        checkResourceChanges() {
            const changes = [];
            
            if (Math.abs(this.resources.fuel - this.lastResources.fuel) > 0.000001) {
                const change = this.resources.fuel - this.lastResources.fuel;
                changes.push(`⛽ FUEL ${change >= 0 ? '+' : ''}${change.toFixed(6)}`);
            }
            
            if (Math.abs(this.resources.gas - this.lastResources.gas) > 0.000001) {
                const change = this.resources.gas - this.lastResources.gas;
                changes.push(`🛢️ GAS ${change >= 0 ? '+' : ''}${change.toFixed(6)}`);
            }
            
            if (Math.abs(this.resources.mccc - this.lastResources.mccc) > 0.00000001) {
                const change = this.resources.mccc - this.lastResources.mccc;
                changes.push(`💎 MCCC ${change >= 0 ? '+' : ''}${change.toFixed(10)}`);
            }
            
            if (changes.length > 0) {
                this.showResourceChangeNotification(changes.join(' | '));
            }
        },

        showResourceChangeNotification(message) {
            // Create a subtle notification for resource changes
            const notification = document.createElement('div');
            notification.className = 'resource-change-notification';
            notification.textContent = message;
            notification.style.cssText = `
                position: fixed;
                top: 100px;
                right: 20px;
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 12px;
                font-family: 'Courier New', monospace;
                z-index: 10002;
                animation: slideInRight 0.3s ease-out;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
            `;
            
            document.body.appendChild(notification);
            
            setTimeout(() => {
                notification.style.animation = 'slideOutRight 0.3s ease-out';
                setTimeout(() => {
                    if (notification.parentNode) {
                        notification.parentNode.removeChild(notification);
                    }
                }, 300);
            }, 3000);
        },

        updateDisplay() {
            if (!this.element) return;

            const resourceLevel = this.getResourceLevel();
            const trackerImg = this.element.querySelector('.R-Tracker');
            if (trackerImg) {
                trackerImg.style.filter = this.getResourceFilter(resourceLevel);
            }

            // Update floating resource tracker button state
            const rtBtn = document.getElementById('rt-btn');
            if (rtBtn) {
                rtBtn.dataset.state = resourceLevel;
            }

            // Update left sidebar resource tracker
            this.updateSidebarDisplay();

            // Add playtime indicator to title if actively tracking
            let title = `Resource Tracker\n⛽ FUEL: ${this.resources.fuel.toFixed(6)}\n🛢️ GAS: ${this.resources.gas.toFixed(6)}\n💎 MCCC: ${this.resources.mccc.toFixed(10)}`;
            
            if (this.activeTrackId && this.currentPlaytime > 0) {
                title += `\n\n🎵 Currently Playing: Track ${this.activeTrackId}\n⏱️ Playtime: ${this.formatTime(this.currentPlaytime)}`;
            }
            
            this.element.title = title;
        },

        updateSidebarDisplay() {
            try {
                // Update left sidebar resource values
                const fuelElement = document.getElementById('resource-fuel');
                const gasElement = document.getElementById('resource-gas');
                const mcccElement = document.getElementById('resource-mccc');
                const statusElement = document.getElementById('resource-status-text');
                const statusIndicator = document.getElementById('resource-status-indicator');
                const playtimeStatus = document.getElementById('playtime-status');
                
                if (fuelElement) {
                    fuelElement.textContent = this.resources.fuel.toFixed(6);
                }
                
                if (gasElement) {
                    gasElement.textContent = this.resources.gas.toFixed(6);
                }
                
                if (mcccElement) {
                    mcccElement.textContent = this.resources.mccc.toFixed(10);
                }
                
                if (statusElement) {
                    statusElement.textContent = this.getResourceLevel().toUpperCase();
                }
                
                if (statusIndicator) {
                    statusIndicator.className = `status-indicator ${this.getResourceLevel()}`;
                }
                
                if (playtimeStatus) {
                    playtimeStatus.textContent = this.activeTrackId ? 'Active' : 'Inactive';
                }

                // Update resource item colors based on levels
                const resourceItems = document.querySelectorAll('.resource-item');
                const resourceLevel = this.getResourceLevel();
                resourceItems.forEach(item => {
                    if (item) {
                        item.className = `resource-item ${resourceLevel}`;
                    }
                });
            } catch (error) {
                console.warn('🛢️ Error updating sidebar display:', error);
            }
        },

        getResourceLevel() {
            const total = this.resources.fuel + this.resources.gas;
            if (total < 0.01) return 'critical';
            if (total < 0.05) return 'low';
            if (total < 0.1) return 'medium';
            return 'high';
        },

        getResourceFilter(level) {
            const filters = {
                critical: 'hue-rotate(0deg) brightness(0.5) saturate(0.5)',
                low: 'hue-rotate(30deg) brightness(0.7) saturate(0.7)',
                medium: 'hue-rotate(60deg) brightness(0.9) saturate(0.9)',
                high: 'hue-rotate(120deg) brightness(1.2) saturate(1.2)'
            };
            return filters[level] || filters.medium;
        },

        toggleResourceDetails() {
            if (this.isVisible) {
                this.hideResourceDetails();
            } else {
                this.showResourceDetails();
            }
        },

        showResourceDetails() {
            let detailsPopup = document.getElementById('resource-details-popup');
            
            if (!detailsPopup) {
                detailsPopup = this.createResourceDetailsPopup();
            }
            
            const resourceChanges = this.calculateResourceChanges();
            
            detailsPopup.innerHTML = `
                <div class="resource-details-content">
                    <h3>🛢️ Resource Tracker</h3>
                    
                    ${this.activeTrackId ? `
                    <div class="now-playing">
                        <div class="playing-indicator">🎵 NOW PLAYING</div>
                        <div class="track-info">Track ${this.activeTrackId}</div>
                        <div class="playtime-info">⏱️ ${this.formatTime(this.currentPlaytime)}</div>
                    </div>
                    ` : ''}
                    
                    <div class="resource-item">
                        <span class="resource-icon">⛽</span>
                        <span class="resource-label">FUEL:</span>
                        <span class="resource-value fuel-value">${this.resources.fuel.toFixed(6)}</span>
                        ${resourceChanges.fuel ? `<span class="resource-change ${resourceChanges.fuel >= 0 ? 'positive' : 'negative'}">${resourceChanges.fuel >= 0 ? '+' : ''}${resourceChanges.fuel.toFixed(6)}</span>` : ''}
                    </div>
                    <div class="resource-item">
                        <span class="resource-icon">🛢️</span>
                        <span class="resource-label">GAS:</span>
                        <span class="resource-value gas-value">${this.resources.gas.toFixed(6)}</span>
                        ${resourceChanges.gas ? `<span class="resource-change ${resourceChanges.gas >= 0 ? 'positive' : 'negative'}">${resourceChanges.gas >= 0 ? '+' : ''}${resourceChanges.gas.toFixed(6)}</span>` : ''}
                    </div>
                    <div class="resource-item">
                        <span class="resource-icon">💎</span>
                        <span class="resource-label">MCCC:</span>
                        <span class="resource-value mccc-value">${this.resources.mccc.toFixed(10)}</span>
                    </div>
                    
                    <div class="resource-actions">
                        <button onclick="window.location.href='/cash'" class="resource-btn fuel-btn">
                            <span>⛽ Get FUEL</span>
                        </button>
                        <button onclick="window.location.href='/stream'" class="resource-btn gas-btn">
                            <span>🛢️ Get GAS</span>
                        </button>
                        <button onclick="window.location.href='/musicchain'" class="resource-btn mccc-btn">
                            <span>💎 Get MCCC</span>
                        </button>
                    </div>
                    
                    <div class="resource-status">
                        <div class="status-indicator ${this.getResourceLevel()}"></div>
                        <span class="status-text">Status: ${this.getResourceLevel().toUpperCase()}</span>
                    </div>
                    
                    <div class="resource-stats">
                        <div class="stat-item">
                            <span class="stat-label">Generation Rate:</span>
                            <span class="stat-value">Every 30 min</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Playtime Tracking:</span>
                            <span class="stat-value">${this.activeTrackId ? 'Active' : 'Inactive'}</span>
                        </div>
                    </div>
                    
                    <button class="close-btn" onclick="document.getElementById('resource-details-popup').style.display='none'">×</button>
                </div>
            `;
            
            detailsPopup.style.display = 'block';
            this.isVisible = true;
        },

        calculateResourceChanges() {
            return {
                fuel: this.resources.fuel - this.lastResources.fuel,
                gas: this.resources.gas - this.lastResources.gas,
                mccc: this.resources.mccc - this.lastResources.mccc
            };
        },

        hideResourceDetails() {
            const detailsPopup = document.getElementById('resource-details-popup');
            if (detailsPopup) {
                detailsPopup.style.display = 'none';
            }
            this.isVisible = false;
        },

        createResourceDetailsPopup() {
            const popup = document.createElement('div');
            popup.id = 'resource-details-popup';
            popup.className = 'resource-details-popup';
            
            popup.style.cssText = `
                position: fixed;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
                border: 2px solid #667eea;
                border-radius: 12px;
                padding: 20px;
                z-index: 10000;
                min-width: 380px;
                max-width: 450px;
                box-shadow: 0 10px 30px rgba(0, 0, 0, 0.8);
                color: white;
                font-family: 'Courier New', monospace;
                backdrop-filter: blur(10px);
            `;
            
            // Add styles for resource changes
            const style = document.createElement('style');
            style.textContent = `
                .resource-change { 
                    font-size: 11px; 
                    margin-left: 8px;
                    padding: 2px 6px;
                    border-radius: 10px;
                    font-weight: bold;
                }
                .resource-change.positive { 
                    background: rgba(16, 185, 129, 0.3); 
                    color: #10b981;
                }
                .resource-change.negative { 
                    background: rgba(239, 68, 68, 0.3); 
                    color: #ef4444;
                }
                .now-playing {
                    background: linear-gradient(135deg, #667eea, #764ba2);
                    padding: 12px;
                    border-radius: 8px;
                    margin-bottom: 16px;
                    text-align: center;
                }
                .playing-indicator {
                    font-size: 10px;
                    opacity: 0.8;
                    margin-bottom: 4px;
                }
                .track-info {
                    font-weight: bold;
                    margin-bottom: 4px;
                }
                .playtime-info {
                    font-size: 14px;
                }
                .resource-stats {
                    margin-top: 16px;
                    padding-top: 16px;
                    border-top: 1px solid rgba(255, 255, 255, 0.1);
                }
                .stat-item {
                    display: flex;
                    justify-content: space-between;
                    margin-bottom: 8px;
                    font-size: 12px;
                    opacity: 0.8;
                }
            `;
            document.head.appendChild(style);
            
            document.body.appendChild(popup);
            return popup;
        },

        showTooltip() {
            let tooltip = document.getElementById('resource-tooltip');
            
            if (!tooltip) {
                tooltip = document.createElement('div');
                tooltip.id = 'resource-tooltip';
                tooltip.className = 'resource-tooltip';
                
                tooltip.style.cssText = `
                    position: fixed;
                    background: rgba(0, 0, 0, 0.95);
                    color: white;
                    padding: 10px 14px;
                    border-radius: 8px;
                    font-size: 11px;
                    z-index: 10001;
                    pointer-events: none;
                    border: 1px solid #667eea;
                    backdrop-filter: blur(8px);
                    font-family: 'Courier New', monospace;
                    line-height: 1.4;
                `;
                
                document.body.appendChild(tooltip);
            }
            
            let tooltipContent = `
                <div>⛽ FUEL: ${this.resources.fuel.toFixed(6)}</div>
                <div>🛢️ GAS: ${this.resources.gas.toFixed(6)}</div>
                <div>💎 MCCC: ${this.resources.mccc.toFixed(10)}</div>
            `;
            
            if (this.activeTrackId && this.currentPlaytime > 0) {
                tooltipContent += `
                    <div style="margin-top: 6px; padding-top: 6px; border-top: 1px solid rgba(255,255,255,0.2);">
                        <div style="color: #667eea;">🎵 Track ${this.activeTrackId}</div>
                        <div>⏱️ ${this.formatTime(this.currentPlaytime)}</div>
                    </div>
                `;
            }
            
            tooltipContent += `<div style="margin-top: 4px; font-size: 10px; opacity: 0.7;">Click for details</div>`;
            
            tooltip.innerHTML = tooltipContent;
            
            const rect = this.element.getBoundingClientRect();
            tooltip.style.left = rect.right + 10 + 'px';
            tooltip.style.top = rect.top + 'px';
            
            tooltip.style.display = 'block';
        },

        hideTooltip() {
            const tooltip = document.getElementById('resource-tooltip');
            if (tooltip) {
                tooltip.style.display = 'none';
            }
        },

        startAutoUpdate() {
            console.log('🛢️ Starting auto-update every 30 seconds');
            this.updateInterval = setInterval(() => {
                console.log('🛢️ Auto-update tick - extracting resources');
                this.extractResourcesFromPage();
            }, 30000);
        },

        cleanup() {
            if (this.updateInterval) {
                clearInterval(this.updateInterval);
            }
            if (this.playtimeInterval) {
                clearInterval(this.playtimeInterval);
            }
            this.hideResourceDetails();
            this.hideTooltip();
        }
    };

    // Initialize resource tracker
    resourceTracker.init();
    
    // Expose playTrack function to global scope for library.html
    window.playTrack = playTrack;
    console.log("🎵 Exposed playTrack function to global scope");

    // ===== Universal Library Player Controller for Left Sidebar & Global Controls =====
    window.MCLibraryPlayer = {
        pauseAll: pauseLibraryTracks,

        isPlaybackCompanion(first, second) {
            const id = first.dataset?.trackId;
            if (!id || playbackModes.get(id) !== 'both') return false;
            const audio = wavesurfers[id]?.getMediaElement();
            const video = videoPlayers[id];
            return (first === audio && second === video) || (first === video && second === audio);
        },

        getPlayingMedia() {
            const player = activeTrackPlayer(lastPlayedTrackId);
            const media = player?.getMediaElement?.() || player;
            return media && !media.paused && !media.ended ? media : null;
        },

        play: function(trackId) {
            const tid = trackId || lastPlayedTrackId || 
                document.querySelector('.PMC-Body[data-track-id]')?.dataset.trackId ||
                document.querySelector('.play-button[data-track-id]')?.dataset.trackId;
            if (!tid) return false;
            const player = activeTrackPlayer(tid);
            if (player) {
                switchTrack(tid, player);
                return true;
            } else if (typeof playTrack === 'function') {
                playTrack(tid);
                return true;
            } else {
                const btn = document.querySelector(`.play-button[data-track-id="${tid}"]`);
                if (btn) {
                    btn.click();
                    return true;
                }
            }
            return false;
        },

        pause: function(trackId) {
            const tid = trackId || Object.keys(isTrackPlaying).find(id => isTrackPlaying[id]) || lastPlayedTrackId;
            if (!tid) {
                const playingEls = Array.from(document.querySelectorAll('audio, video')).filter(el => !el.paused && !el.ended && el.currentTime > 0);
                if (playingEls.length > 0) {
                    playingEls.forEach(el => el.pause());
                    return true;
                }
                return false;
            }
            const player = activeTrackPlayer(tid);
            if (player) {
                handleTrackPause(tid, player);
                return true;
            }
            const mediaEl = document.querySelector(`video[data-track-id="${tid}"], audio[data-track-id="${tid}"]`);
            if (mediaEl && !mediaEl.paused) {
                mediaEl.pause();
                return true;
            }
            return false;
        },

        togglePlayPause: function() {
            const playingId = Object.keys(isTrackPlaying).find(id => isTrackPlaying[id]);
            if (playingId) {
                this.pause(playingId);
                return { action: 'paused', trackId: playingId };
            }

            // Also check if any native audio/video element is currently playing
            const playingEl = Array.from(document.querySelectorAll('audio, video')).find(el => !el.paused && !el.ended && el.currentTime > 0);
            if (playingEl) {
                const tid = playingEl.dataset?.trackId || lastPlayedTrackId;
                if (tid) {
                    this.pause(tid);
                } else {
                    playingEl.pause();
                }
                return { action: 'paused', trackId: tid };
            }

            // Otherwise resume/play target track
            const targetId = lastPlayedTrackId || 
                document.querySelector('.PMC-Body[data-track-id]')?.dataset.trackId ||
                document.querySelector('.play-button[data-track-id]')?.dataset.trackId;
            if (targetId) {
                this.play(targetId);
                return { action: 'playing', trackId: targetId };
            }
            return { action: 'none' };
        },

        isLibraryPlaying: function() {
            return libraryTrackIds().some(isTrackActive);
        },

        isPlaying: function() {
            if (this.isLibraryPlaying()) return true;
            return Array.from(document.querySelectorAll('audio, video')).some(el => {
                if (el.id === 'mc-global-audio' || el.id === 'mc-mini-video') return false;
                return !el.paused && !el.ended && el.currentTime > 0;
            });
        },

        getActiveTrackId: function() {
            return Object.keys(isTrackPlaying).find(id => isTrackPlaying[id]) || lastPlayedTrackId;
        },

        locateTrack: function(trackId) {
            const tid = trackId || this.getActiveTrackId();
            if (!tid) return false;
            const trackEl = document.querySelector(`.PMC-Body[data-track-id="${tid}"]`)?.closest('.track') ||
                            document.querySelector(`[data-track-id="${tid}"]`)?.closest('.track') ||
                            document.getElementById(`waveform-${tid}`)?.closest('.track') ||
                            document.getElementById(`data-${tid}`)?.closest('.track');
            if (trackEl) {
                trackEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
                trackEl.classList.remove('track-highlight-pulse');
                void trackEl.offsetWidth; // trigger reflow
                trackEl.classList.add('track-highlight-pulse');
                setTimeout(() => trackEl.classList.remove('track-highlight-pulse'), 3000);
                return true;
            }
            return false;
        },

        getTrackInfo: function(trackId) {
            const tid = trackId || this.getActiveTrackId();
            if (!tid) return null;
            const trackData = window.appData?.playlist?.find(t => String(t.id) === String(tid));
            let title = trackData?.title;
            let artist = trackData?.artist || trackData?.artistname;
            if (!title) {
                const trackEl = document.querySelector(`[data-track-id="${tid}"]`)?.closest('.track');
                if (trackEl) {
                    title = trackEl.querySelector('a[href*="/track/"]')?.textContent.trim();
                    artist = trackEl.querySelector('a[href*="/user/"]')?.textContent.trim().replace(/~$/, '').trim();
                }
            }
            return {
                id: tid,
                title: title || 'Track',
                artist: artist || 'Artist'
            };
        },

        getCurrentTime: function() {
            const tid = this.getActiveTrackId();
            if (!tid) return 0;
            const player = activeTrackPlayer(tid);
            return player?.getCurrentTime?.() ?? player?.currentTime ?? 0;
        },

        getDuration: function() {
            const tid = this.getActiveTrackId();
            if (!tid) return 0;
            const player = activeTrackPlayer(tid);
            return player?.getDuration?.() ?? player?.duration ?? 0;
        },

        seek: function(seconds) {
            const tid = this.getActiveTrackId();
            if (!tid) return;
            const player = activeTrackPlayer(tid);
            playbackClocks.get(player)?.seek(seconds, player?.setTime?.bind(player));
        },

        seekPercent: function(pct) {
            const dur = this.getDuration();
            if (dur > 0) {
                this.seek((Math.max(0, Math.min(100, pct)) / 100) * dur);
            }
        },

        setVolume: function(volume) {
            const val = Math.max(0, Math.min(1, volume));
            if (window.MCAudioNormalizer) {
                window.MCAudioNormalizer.setMasterVolume(val, { source: 'library-api' });
                return;
            }
            const tid = this.getActiveTrackId();
            if (tid) {
                const player = activeTrackPlayer(tid);
                if (player?.setVolume) player.setVolume(val);
                else if (player && player.volume !== undefined) player.volume = val;
            }
            // Also sync volume slider for track
            const volSlider = document.getElementById(`volume-${tid}`);
            if (volSlider) volSlider.value = val;
        },

        getChannels: function() {
            const playlist = getPlaylist();
            const channels = new Set();
            playlist.forEach(t => {
                const c = getTrackChannel(t);
                if (c && c !== 'All') channels.add(c);
            });
            return Array.from(channels).sort();
        },

        getAutoplayMode: function() {
            return nextUpState.autoplayMode || loadAutoplayMode();
        },

        setAutoplayMode: function(mode) {
            const normalized = persistAutoplayMode(mode);
            nextUpState.autoplayMode = normalized;
            updateKdjUiState();
            document.dispatchEvent(new CustomEvent('mc:autoplay-mode-changed', {
                detail: { mode: normalized }
            }));
            return normalized;
        },

        getNextCandidates: function(referenceId) {
            const ref = referenceId !== undefined && referenceId !== null ? referenceId : this.getActiveTrackId();
            return chooseNextUpCandidates(ref);
        },

        setNextFilter: function(key, val) {
            if (key === 'activeChannel') {
                nextUpState.activeChannel = val;
                persistActiveChannel(val);
            } else if (key === 'bpmPreset') {
                nextUpState.bpmPreset = val;
                persistBpmPreset(val);
            } else if (key === 'energyPreset') {
                nextUpState.energyPreset = val;
                persistEnergyPreset(val);
            } else if (key === 'moodTag') {
                nextUpState.moodTag = val;
                persistMoodTag(val);
            } else if (key === 'artistLane') {
                nextUpState.artistLane = Boolean(val);
                persistArtistLaneEnabled(nextUpState.artistLane);
            }
            return this.getNextCandidates();
        },

        getNextFilters: function() {
            return {
                activeChannel: nextUpState.activeChannel || loadActiveChannel(),
                bpmPreset: nextUpState.bpmPreset || loadBpmPreset(),
                energyPreset: nextUpState.energyPreset || loadEnergyPreset(),
                moodTag: nextUpState.moodTag || loadMoodTag(),
                artistLane: nextUpState.artistLane !== undefined ? nextUpState.artistLane : loadArtistLaneEnabled()
            };
        },

        playNext: function(referenceId) {
            const ref = referenceId !== undefined && referenceId !== null ? referenceId : this.getActiveTrackId();
            const candidates = this.getNextCandidates(ref);
            const next = candidates.find(c => !ref || String(c.id) !== String(ref));
            if (next) {
                this.play(next.id);
                return next;
            }
            return null;
        },

        playPrevious: function(referenceId) {
            const curTime = this.getCurrentTime();
            if (curTime > 3) {
                this.seek(0);
                return true;
            }
            // Pick previous in playlist, wrapping from the first to the last track
            const playlist = getPlaylist();
            const curId = referenceId !== undefined && referenceId !== null ? referenceId : this.getActiveTrackId();
            const idx = playlist.findIndex(t => String(t.id) === String(curId));
            if (idx > 0) {
                this.play(playlist[idx - 1].id);
                return playlist[idx - 1];
            }
            if (playlist.length > 1) {
                const last = playlist[playlist.length - 1];
                if (String(last.id) !== String(curId)) {
                    this.play(last.id);
                    return last;
                }
            }
            this.seek(0);
            return true;
        }
    };
});
