// Playlists JavaScript with Live Sidebar

// ==================== LIBRARY INTEGRATION ====================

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
const wavesurfers = {};
const videoPlayers = {};
const isTrackPlaying = {};
const lastPlayStart = {};
const listeningIncremented = {};
const lastCommittedPlaytime = {};
let lastPlayedTrackId = null;

const MIN_LISTEN_SECONDS = 90;

// -------------------- UTILS --------------------
function formatTime(seconds) {
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
}

function stopOtherTracks(excludeTrackId) {
    Object.entries({ ...wavesurfers, ...videoPlayers }).forEach(([id, player]) => {
        if (id !== String(excludeTrackId) && isTrackPlaying[id]) {
            handleTrackPause(id, player);
        }
    });
}

// -------------------- CORE PLAY LOGIC --------------------
function playTrack(trackId) {
    const player = wavesurfers[trackId] || videoPlayers[trackId];
    if (!player) return;

    stopOtherTracks(trackId);

    player.play?.();
    player.playVideo?.();

    isTrackPlaying[trackId] = true;
    lastPlayStart[trackId] = Date.now();
    console.info(`[PLAYER] ▶ Playing track ${trackId}`);
}

function handleTrackPause(trackId, player) {
    if (!trackId || !player) return;
    const currentTime = player.getCurrentTime?.() ?? player.currentTime ?? 0;
    commitPlaytime(trackId, currentTime);
    player.pause?.();
    isTrackPlaying[trackId] = false;
    listeningIncremented[trackId] = false;
    lastPlayStart[trackId] = null;
}

function handleTrackEnd(trackId) {
    const player = wavesurfers[trackId] || videoPlayers[trackId];
    if (!player) return;

    handleTrackPause(trackId, player);
    const totalTime = player.getCurrentTime?.() ?? player.currentTime ?? player.getDuration?.() ?? player.duration ?? 0;
    player.stop?.();
    player.pause?.();

    commitPlaytime(trackId, totalTime, true);
}

function switchTrack(trackId, player) {
    if (!trackId || !player || isTrackPlaying[trackId]) return;
    if (lastPlayedTrackId && lastPlayedTrackId !== trackId) handleTrackEnd(lastPlayedTrackId);
    lastPlayedTrackId = trackId;
    playTrack(trackId);

    if (!listeningIncremented[trackId]) {
        incrementListenCount(trackId, player);
        listeningIncremented[trackId] = true;
    }
}

// -------------------- PLAYTIME + REWARD COMMIT --------------------
function commitPlaytime(trackId, currentPlaytime, endTrack = false) {
    if (!trackId || isNaN(currentPlaytime)) return;
    if (!lastCommittedPlaytime[trackId]) lastCommittedPlaytime[trackId] = 0;

    const delta = currentPlaytime - lastCommittedPlaytime[trackId];
    if (delta <= 0) return; // no new playtime

    csrfFetch(`/track/${trackId}/playtime`, {
        method: "POST",
        body: JSON.stringify({
            current_playtime: delta,
            end_track: endTrack
        })
    })
    .then(data => {
        if (!data) return;
        if (data.error) return console.error(`[⛓️ ERROR] ${data.error}`);
        if (data.committed) {
            lastCommittedPlaytime[trackId] += delta;
            console.log(`[⛓️ COMMIT] +${delta.toFixed(2)}s for track ${trackId}`);
        }

        if (endTrack && data.message?.includes("Playtime and rewards updated")) {
            console.log("[🎯 Blockchain Commit Complete] Refreshing...");
            window.location.reload();
        }
    })
    .catch(err => console.error("Playtime commit error:", err));
}

function incrementListenCount(trackId, player) {
    if (!trackId || !player) return;
    const currentTime = player.getCurrentTime?.() ?? player.currentTime ?? 0;
    if (currentTime < MIN_LISTEN_SECONDS) return;
    csrfFetch(`/track/${trackId}/playtime`, {
        method: "POST",
        body: JSON.stringify({ current_playtime: currentTime })
    }).catch(e => console.error("Error updating listen count:", e));
}

// -------------------- INTERACTIONS --------------------
async function handleJsonResponse(res, fallbackMessage) {
    const raw = await res.text();
    let data = {};
    if (raw) {
        try {
            data = JSON.parse(raw);
        } catch (_) {
            data = { error: raw };
        }
    }

    if (!res.ok) {
        const message = data.error || data.message || fallbackMessage || res.statusText || 'Request failed.';
        const err = new Error(message);
        err.status = res.status;
        err.data = data;
        throw err;
    }

    return data;
}

function boostTrack(trackId, button) {
    csrfFetch(`/boost_track`, {
        method: 'POST',
        body: JSON.stringify({ track_id: trackId })
    })
    .then(data => {
        if (data.status === 'success') {
            updateBoostCount(trackId, data.boost_count);
            button.classList.add('active');
            const blinkEl = button.querySelector('.u-blink');
            if (blinkEl) blinkEl.classList.add('active');
        } else {
            const msg = data.message || data.error || 'Unable to boost this track.';
            alert(msg);
        }
    })
    .catch(err => {
        console.debug('Boost blocked:', err.message || err);
        if (err.message) alert(err.message);
    });
}

function likeTrack(trackId, button) {
    csrfFetch(`/like_track`, {
        method: 'POST',
        body: JSON.stringify({ track_id: trackId })
    })
    .then(data => {
        if (data.status === 'success' || data.status === 'Liked') {
            updateLikeCount(trackId, data.like_count);
            button.classList.add('active');
            const blinkEl = button.querySelector('.u-blink');
            if (blinkEl) blinkEl.classList.add('active');
        } else {
            const msg = data.message || data.error || 'Unable to like this track.';
            alert(msg);
        }
    })
    .catch(err => {
        console.debug('Like blocked:', err.message || err);
        if (err.message) alert(err.message);
    });
}

function updateBoostCount(trackId, count) {
    const el = document.querySelector(`#boost-count-${trackId}`);
    if (el) el.textContent = count;
}

function updateLikeCount(trackId, count) {
    const el = document.querySelector(`#likeCount_${trackId}`);
    if (el) el.textContent = count;
}

// -------------------- WAVESURFER AUDIO --------------------
function initializeWaveSurfers() {
    document.querySelectorAll(".waveform-container").forEach(container => {
        const trackId = container.dataset.trackId;
        const audioUrl = container.dataset.audioUrl;
        if (!trackId || !audioUrl) return;

        const ws = WaveSurfer.create({
            container: `#waveform-${trackId}`,
            waveColor: "rgb(0,255,0)",
            progressColor: "rgb(0,200,0)",
            cursorColor: "white",
            barWidth: Math.max(2, Math.floor(container.offsetWidth / 500)),
            height: 100,
            responsive: true,
            backend: "WebAudio",
            partialRender: true
        });

        ws.load(audioUrl);
        wavesurfers[trackId] = ws;

        ws.on("ready", () => {
            const durationEl = document.getElementById(`duration-${trackId}`);
            if (durationEl) durationEl.textContent = formatTime(ws.getDuration());
        });

        ws.on("audioprocess", () => {
            const timeEl = document.getElementById(`current-time-${trackId}`);
            if (timeEl) timeEl.textContent = formatTime(ws.getCurrentTime());
        });

        ws.on("finish", () => handleTrackEnd(trackId));
    });
}

// -------------------- VIDEO PLAYER --------------------
function initializeVideoPlayers() {
    document.querySelectorAll("video[data-track-id]").forEach(video => {
        const trackId = video.dataset.trackId;
        if (!trackId) return;

        videoPlayers[trackId] = video;

        video.addEventListener("loadedmetadata", () => {
            const durationEl = document.getElementById(`duration-${trackId}`);
            if (durationEl) durationEl.textContent = formatTime(video.duration);
        });

        video.addEventListener("timeupdate", () => {
            const currentEl = document.getElementById(`current-time-${trackId}`);
            if (currentEl) currentEl.textContent = formatTime(video.currentTime);
        });

        video.addEventListener("play", () => switchTrack(trackId, video));
        video.addEventListener("pause", () => handleTrackPause(trackId, video));
        video.addEventListener("ended", () => handleTrackEnd(trackId));
    });
}

// -------------------- INTERACTION BUTTONS --------------------
function initializeInteractionButtons() {
    // Boost buttons
    document.querySelectorAll('.boost-button').forEach(button => {
        button.addEventListener('click', function () {
            const trackId = this.dataset.trackId;
            boostTrack(trackId, this);
        });
    });

    // Like buttons
    document.querySelectorAll('.like-button').forEach(button => {
        button.addEventListener('click', function () {
            const trackId = this.dataset.trackId;
            likeTrack(trackId, this);
        });
    });

    // Play/Pause buttons
    document.querySelectorAll('.play-button').forEach(button => {
        button.addEventListener('click', function () {
            const trackId = this.dataset.trackId;
            const player = wavesurfers[trackId] || videoPlayers[trackId];
            if (player) switchTrack(trackId, player);
        });
    });

    document.querySelectorAll('.pause-button').forEach(button => {
        button.addEventListener('click', function () {
            const trackId = this.dataset.trackId;
            const player = wavesurfers[trackId] || videoPlayers[trackId];
            if (player) handleTrackPause(trackId, player);
        });
    });

    // Volume controls
    document.querySelectorAll('.volume-slider').forEach(slider => {
        slider.addEventListener('input', function () {
            const trackId = this.dataset.trackId;
            const player = wavesurfers[trackId];
            if (player) player.setVolume(parseFloat(this.value));
        });
    });
}

// -------------------- VISIBILITY / UNLOAD SAFEGUARDS --------------------
function initializeSafeguards() {
    window.addEventListener("beforeunload", () => {
        Object.entries({ ...wavesurfers, ...videoPlayers }).forEach(([trackId, player]) => {
            if (isTrackPlaying[trackId]) {
                const time = player.getCurrentTime?.() ?? player.currentTime ?? 0;
                commitPlaytime(trackId, time);
            }
        });
    });

    document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
            Object.entries({ ...wavesurfers, ...videoPlayers }).forEach(([trackId, player]) => {
                if (isTrackPlaying[trackId]) handleTrackPause(trackId, player);
            });
        }
    });
}

// ==================== INITIALIZATION ====================

// Initialize everything when DOM is loaded
document.addEventListener("DOMContentLoaded", () => {
    console.log("🎧 Playlists with Library Integration initialized");
    
    // Initialize library functionality
    initializeWaveSurfers();
    initializeVideoPlayers();
    initializeInteractionButtons();
    initializeSafeguards();
    
    // Initialize playlist manager
    window.playlistManager = new PlaylistManager();
    window.playlistManager.init();
});

// ==================== ORIGINAL PLAYLISTS CODE ====================

class PlaylistManager {
    constructor() {
        this.currentPlaylist = null;
        this.currentTrackIndex = 0;
        this.isPlaying = false;
        this.isShuffled = false;
        this.isRepeating = false;
        this.playMode = 'sequential'; // 'sequential' or 'shuffle'
        this.selectedTracks = new Set();
        
        // Live tracking variables
        this.sessionStartTime = Date.now();
        this.tracksPlayedCount = 0;
        this.totalMcccEarned = 0;
        this.totalMcccSpent = 0;
        this.currentTrackStartTime = null;
        this.sessionTimer = null;
        this.progressTimer = null;
        this.playtimeSessionId = null;
        this.currentPlaylistId = null;
        
        // MCCC rates (from your app.py constants)
        this.MCCC_PER_SEC_LISTENER = 0.0000003521316;
        this.MCCC_PER_SEC_CREATOR = 0.00000000361;
        this.MCCC_PER_SEC_CHAIN = 0.00000000301;
        
        this.init();
    }

    init() {
        this.loadPlaylists();
        this.setupEventListeners();
        this.startSessionTimer();
    }

    setupEventListeners() {
        // Handle all button clicks with data-action attributes
        document.addEventListener('click', (e) => {
            const element = e.target.closest('[data-action]');
            if (!element) return;

            const action = element.dataset.action;
            const playlistId = element.dataset.playlistId ? parseInt(element.dataset.playlistId) : null;
            const trackId = element.dataset.trackId ? parseInt(element.dataset.trackId) : null;
            const mode = element.dataset.mode || null;

            console.log(`🎯 Action clicked: ${action}, playlistId: ${playlistId}, trackId: ${trackId}, mode: ${mode}`);

            switch (action) {
                case 'create-playlist':
                    this.showModal('createPlaylistModal');
                    break;
                case 'play-playlist':
                    this.playPlaylist(playlistId, mode);
                    break;
                case 'edit-playlist':
                    this.editPlaylist(playlistId);
                    break;
                case 'play-track':
                    console.log('🎵 Play track clicked - checking if track has audio...');
                    console.log('🔍 Element dataset:', element.dataset);
                    console.log('🔍 Element attributes:', Array.from(element.attributes).map(attr => `${attr.name}="${attr.value}"`));
                    this.playTrack(trackId, playlistId, element);
                    break;
                case 'remove-from-playlist':
                    this.removeFromPlaylist(playlistId, trackId);
                    break;
                case 'toggle-play-pause':
                    this.togglePlayPause();
                    break;
                case 'previous-track':
                    this.previousTrack();
                    break;
                case 'next-track':
                    this.nextTrack();
                    break;
                case 'toggle-shuffle':
                    this.toggleShuffle();
                    break;
                case 'toggle-repeat':
                    this.toggleRepeat();
                    break;
                case 'close-modal':
                    this.closeModal('createPlaylistModal');
                    break;
                case 'close-add-tracks-modal':
                    this.closeAddTracksModal();
                    break;
                case 'close-edit-modal':
                    this.closeEditModal();
                    break;
                case 'search-tracks':
                    const searchInput = document.getElementById('trackSearch');
                    if (searchInput) {
                        this.searchTracks(searchInput.value);
                    }
                    break;
                case 'clear-search':
                    const clearInput = document.getElementById('trackSearch');
                    if (clearInput) {
                        clearInput.value = '';
                        this.searchTracks('');
                    }
                    break;
                case 'filter-all':
                    this.applyFilter('all');
                    break;
                case 'filter-recent':
                    this.applyFilter('recent');
                    break;
                case 'filter-popular':
                    this.applyFilter('popular');
                    break;
                case 'filter-mine':
                    this.applyFilter('mine');
                    break;
                case 'switch-tab':
                    this.switchTab(element.dataset.tab);
                    break;
                case 'apply-browse-filters':
                    this.applyBrowseFilters();
                    break;
                case 'clear-selection':
                    this.clearSelection();
                    break;
                case 'add-selected-tracks':
                    this.addSelectedTracks();
                    break;
                case 'add-tracks-to-playlist':
                    this.openAddTracksModal(playlistId);
                    break;
                case 'delete-playlist':
                    this.deletePlaylist(playlistId);
                    break;
                case 'like-playlist':
                    this.likePlaylist(playlistId);
                    break;
                case 'follow-playlist':
                    this.followPlaylist(playlistId);
                    break;
                case 'favourite-playlist':
                    this.favouritePlaylist(playlistId);
                    break;
                case 'boost-playlist':
                    this.boostPlaylist(playlistId);
                    break;
                case 'toggle-public':
                    this.togglePublic(playlistId);
                    break;
                case 'share-playlist':
                    this.sharePlaylist(playlistId, element.dataset.inviteKey);
                    break;
            }
        });

        // Handle checkbox changes for track selection
        document.addEventListener('change', (e) => {
            if (e.target.matches('[data-action="toggle-track-selection"]')) {
                this.toggleTrackSelection(e.target.dataset.trackId);
            }
        });

        // Handle form submission
        const form = document.getElementById('createPlaylistForm');
        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.createPlaylist();
            });
        }

        // Handle track search
        const trackSearch = document.getElementById('trackSearch');
        if (trackSearch) {
            trackSearch.addEventListener('input', (e) => {
                this.searchTracks(e.target.value);
            });
        }

        // Close modals on outside click
        window.addEventListener('click', (e) => {
            if (e.target.classList.contains('modal')) {
                e.target.classList.add('hidden');
            }
        });
    }

    async loadPlaylists() {
        try {
            const response = await fetch('/playlists/data');
            const playlists = await response.json();
            this.renderPlaylists(playlists);
        } catch (error) {
            console.error('Error loading playlists:', error);
        }
    }

    renderPlaylists(playlists) {
        const container = document.querySelector('.playlists-container');
        if (!container) return;

        if (playlists.length === 0) {
            container.innerHTML = `
                <div class="no-playlists">
                    <h3>No playlists found</h3>
                    <p>Create your first playlist to get started!</p>
                    <button class="create-playlist-btn" data-action="create-playlist">➕ Create Playlist</button>
                </div>
            `;
            return;
        }

        container.innerHTML = playlists.map(playlist => this.createPlaylistCard(playlist)).join('');
    }

    createPlaylistCard(playlist) {
        const totalDuration = this.formatDuration(playlist.total_duration || 0);
        
        return `
            <div class="playlist-card" data-playlist-id="${playlist.id}">
                <div class="playlist-header">
                    <h3>${playlist.name}</h3>
                    <span class="playlist-info">${playlist.tracks_count || 0} tracks • ${totalDuration}</span>
                </div>
                
                <div class="playlist-controls">
                    <button class="playlist-btn play-btn" data-action="play-playlist" data-playlist-id="${playlist.id}" data-mode="sequential">
                        ▶️ Play All
                    </button>
                    <button class="playlist-btn shuffle-btn" data-action="play-playlist" data-playlist-id="${playlist.id}" data-mode="shuffle">
                        🔀 Shuffle
                    </button>
                    <button class="playlist-btn edit-btn" data-action="edit-playlist" data-playlist-id="${playlist.id}">
                        ✏️ Edit
                    </button>
                    <button class="playlist-btn add-tracks-btn" data-action="add-tracks-to-playlist" data-playlist-id="${playlist.id}">
                        ➕ Add Tracks
                    </button>
                    <button class="playlist-btn delete-btn" data-action="delete-playlist" data-playlist-id="${playlist.id}">
                        🗑️ Delete
                    </button>
                </div>

                <div class="playlist-stats">
                    <span class="stat-item" title="Hits">
                        👁️ ${playlist.hit_count || 0}
                    </span>
                    <span class="stat-item" title="Likes">
                        ❤️ ${playlist.like_count || 0}
                    </span>
                    <span class="stat-item" title="Follows">
                        👥 ${playlist.follow_count || 0}
                    </span>
                    ${playlist.is_public ? `
                        <span class="stat-item public-badge" title="Public">
                            🌐 Public
                        </span>
                    ` : ''}
                    ${playlist.is_favourited ? `
                        <span class="stat-item favourite-badge" title="Favourited">
                            ⭐ Favourite
                        </span>
                    ` : ''}
                </div>

                <div class="playlist-actions">
                    <button class="action-btn" data-action="like-playlist" data-playlist-id="${playlist.id}" title="Like">
                        ❤️
                    </button>
                    <button class="action-btn" data-action="follow-playlist" data-playlist-id="${playlist.id}" title="Follow">
                        👥
                    </button>
                    <button class="action-btn" data-action="favourite-playlist" data-playlist-id="${playlist.id}" title="Favourite">
                        ⭐
                    </button>
                    <button class="action-btn" data-action="boost-playlist" data-playlist-id="${playlist.id}" title="Boost">
                        🚀
                    </button>
                    <button class="action-btn" data-action="toggle-public" data-playlist-id="${playlist.id}" title="Toggle Public/Private">
                        ${playlist.is_public ? '🌐' : '🔒'}
                    </button>
                    ${playlist.is_public && playlist.invite_key ? `
                        <button class="action-btn" data-action="share-playlist" data-playlist-id="${playlist.id}" data-invite-key="${playlist.invite_key}" title="Share">
                            📤
                        </button>
                    ` : ''}
                </div>

                <div class="playlist-tracks" id="playlist-tracks-${playlist.id}">
                    ${playlist.tracks ? playlist.tracks.map(track => this.createTrackItem(track, playlist.id)).join('') : ''}
                </div>
            </div>
        `;
    }

    createTrackItem(track, playlistId) {
        return `
            <div class="playlist-track" data-track-id="${track.id}">
                <div class="track-info">
                    <span class="track-title">${track.title}</span>
                    <span class="track-artist">${track.artistname}</span>
                    <span class="track-duration">${track.duration || '0:00'}</span>
                </div>
                <div class="track-actions">
                    <button class="track-play-btn" data-action="play-track" data-track-id="${track.id}">▶️</button>
                    <button class="track-remove-btn" data-action="remove-from-playlist" data-playlist-id="${playlistId}" data-track-id="${track.id}">❌</button>
                </div>
                ${track.audio_filename ? `
                <audio data-track-id="${track.id}" preload="none">
                    <source src="/static/audio/${track.audio_filename}" type="audio/mpeg">
                    Your browser does not support the audio element.
                </audio>
                ` : ''}
            </div>
        `;
    }

    async createPlaylist() {
        const nameInput = document.getElementById('playlistName');
        const descriptionInput = document.getElementById('playlistDescription');
        
        const name = nameInput.value.trim();
        const description = descriptionInput.value.trim();

        if (!name) {
            this.showNotification('Please enter a playlist name', 'error');
            return;
        }

        try {
            const response = await fetch('/playlists', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    name: name,
                    description: description
                })
            });

            if (response.ok) {
                const playlist = await response.json();
                this.closeModal();
                nameInput.value = '';
                descriptionInput.value = '';
                this.loadPlaylists();
                this.showNotification('Playlist created successfully!', 'success');
                
                // Show track selection modal to add tracks to the new playlist
                this.currentPlaylistId = playlist.id;
                this.showModal('addTracksModal');
                this.searchTracks(''); // Load available tracks
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to create playlist', 'error');
            }
        } catch (error) {
            console.error('Error creating playlist:', error);
            this.showNotification('Failed to create playlist', 'error');
        }
    }

    async playPlaylist(playlistId, mode = 'sequential') {
        try {
            const response = await fetch(`/playlists/${playlistId}/tracks`);
            const tracks = await response.json();
            
            if (tracks.length === 0) {
                this.showNotification('Playlist is empty', 'warning');
                return;
            }

            this.currentPlaylist = tracks;
            this.playMode = mode;
            this.currentTrackIndex = 0;

            if (mode === 'shuffle') {
                this.shuffleArray(tracks);
            }

            await this.playCurrentTrack();
            this.showNotification(`Playing playlist in ${mode} mode`, 'success');
        } catch (error) {
            console.error('Error playing playlist:', error);
            this.showNotification('Failed to play playlist', 'error');
        }
    }

    async playTrack(trackId, playlistId = null) {
        try {
            // Stop any currently playing track
            this.stopCurrentTrack();

            // Get audio element
            const audio = this.getAudioElement(trackId);
            if (!audio) {
                console.error('No audio element found for track', trackId);
                this.showNotification('Audio not available for this track', 'error');
                return;
            }

            // Get track info
            const trackElement = audio.closest('.track-item');
            const trackTitle = trackElement ? trackElement.querySelector('.track-title')?.textContent : 'Unknown Track';
            
            // Start playtime session if this is from a playlist
            let playtimeSessionId = null;
            if (playlistId) {
                const sessionResponse = await fetch(`/playlists/${playlistId}/play`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': this.getCSRFToken()
                    },
                    body: JSON.stringify({
                        track_id: trackId
                    })
                });
                
                if (sessionResponse.ok) {
                    const sessionData = await sessionResponse.json();
                    playtimeSessionId = sessionData.session_id;
                } else {
                    console.error('Failed to start playtime session');
                }
            }

            // Play the track
            audio.play();
            this.isPlaying = true;
            this.currentTrackId = trackId;
            this.currentTrackStartTime = Date.now();
            this.updateAllPlayButtons(true);
            this.startProgressTracking();

            // Update playtime tracking if applicable
            if (playtimeSessionId) {
                this.playtimeSessionId = playtimeSessionId;
                this.startPlaytimeTracking(trackId, playlistId);
            }
        } catch (error) {
            console.error('Error playing track:', error);
            this.showNotification('Failed to play track', 'error');
        }
    }

    async updatePlaytime(sessionId, currentTime, endTrack = false) {
        try {
            const response = await fetch(`/playlists/playtime/${sessionId}/update`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    current_playtime: currentTime,
                    end_track: endTrack
                })
            });
            
            if (response.ok) {
                const data = await response.json();
                if (data.committed) {
                    console.log('Playtime committed:', data.resources);
                }
            }
        } catch (error) {
            console.error('Error updating playtime:', error);
        }
    }

    async endPlaytimeSession(sessionId) {
        try {
            const response = await fetch(`/playlists/playtime/${sessionId}/end`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                console.log('Playtime session ended');
            }
        } catch (error) {
            console.error('Error ending playtime session:', error);
        }
    }
    }

    async claimLIA(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}/claim-lia`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                const result = await response.json();
                if (result.success) {
                    alert(`🎁 Successfully claimed LIA rewards!\nMCCC: ${result.claimed.mccc}\nFuel: ${result.claimed.fuel}\nGas: ${result.claimed.gas}`);
                    // Update user balance display if available
                    this.updateUserBalance();
                } else {
                    alert('❌ Error claiming LIA: ' + result.error);
                }
            } else {
                alert('❌ Failed to claim LIA. Please try again.');
            }
        } catch (error) {
            console.error('Error claiming LIA:', error);
            alert('❌ Network error while claiming LIA.');
        }
    }

    getCSRFToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    updateUserBalance() {
        // This would update the balance display if you have one
        // Implementation depends on your UI
        console.log('Updating user balance...');
    }

    handleTrackEnd() {
        console.log('🏁 Track ended - handling next track');
        
        // End playtime tracking for this track
        if (this.playtimeSessionId) {
            this.endPlaytimeTracking();
        }
        
        // Check if we're playing from a playlist
        if (this.currentPlaylist && this.currentPlaylistId) {
            // Move to next track in playlist
            this.currentTrackIndex++;
            if (this.currentTrackIndex < this.currentPlaylist.length) {
                console.log('➡️ Moving to next track in playlist');
                setTimeout(() => {
                    this.playCurrentTrack();
                }, 1000); // 1 second delay between tracks
            } else {
                console.log('🏁 End of playlist reached');
                this.stopCurrentTrack();
            }
        } else {
            // Individual track - just stop
            console.log('🏁 Individual track ended');
            this.stopCurrentTrack();
        }
    }

    async playCurrentTrack() {
        if (!this.currentPlaylist || this.currentTrackIndex >= this.currentPlaylist.length) {
            this.stopCurrentTrack();
            return;
        }

        const track = this.currentPlaylist[this.currentTrackIndex];
        await this.playTrack(track.id, this.currentPlaylistId);
    }

    stopCurrentTrack() {
        // End playtime tracking if active
        if (this.playtimeSessionId) {
            this.endPlaytimeTracking();
        }

        // Stop all audio elements
        document.querySelectorAll('audio').forEach(audio => {
            audio.pause();
            audio.currentTime = 0;
        });
        
        this.isPlaying = false;
        this.currentTrackId = null;
        this.currentTrackStartTime = null;
        this.updateAllPlayButtons(false);
        this.stopProgressTracking();
    }

    async startPlaytimeTracking(trackId, playlistId) {
        try {
            if (!playlistId) {
                // Silently skip resource tracking for individual tracks
                return;
            }

            const response = await fetch(`/playlists/${playlistId}/play`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    track_id: trackId
                })
            });

            if (response.ok) {
                const data = await response.json();
                this.playtimeSessionId = data.session_id;
                console.log('Playtime tracking started:', data.session_id);
            } else {
                console.error('Failed to start playtime tracking');
            }
        } catch (error) {
            console.error('Error starting playtime tracking:', error);
        }
    }

    async endPlaytimeTracking() {
        if (!this.playtimeSessionId) return;

        try {
            const response = await fetch(`/playlists/playtime/${this.playtimeSessionId}/end`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                const data = await response.json();
                console.log('Playtime tracking ended:', data);
                
                // Update resource display
                this.updateResourceDisplay(data.resources);
                this.tracksPlayedCount++;
                this.updateSessionDisplay();
                
                // Store last track rewards for display
                this.lastTrackRewards = data.resources;
                this.updateLastTrackRewards();
            } else {
                console.error('Failed to end playtime tracking');
            }
            
            this.playtimeSessionId = null;
        } catch (error) {
            console.error('Error ending playtime tracking:', error);
        }
    }

    updateResourceDisplay(resources) {
        // Check if resources and listener resources exist
        if (!resources || !resources.listener) {
            console.warn('Invalid resource data received:', resources);
            return;
        }
        
        // Update listener resources (what the current user earned)
        const listenerResources = resources.listener;
        
        // Update earned MCCC
        this.totalMcccEarned += listenerResources.mccc || 0;
        const mcccEarnedElement = document.getElementById('mcccEarned');
        if (mcccEarnedElement) {
            mcccEarnedElement.textContent = `+${(listenerResources.mccc || 0).toFixed(6)}`;
        }
        
        // Update fuel (negative means consumed)
        this.totalFuelUsed += Math.abs(listenerResources.fuel || 0);
        const fuelUsedElement = document.getElementById('fuelUsed');
        if (fuelUsedElement) {
            fuelUsedElement.textContent = this.totalFuelUsed.toFixed(3);
        }
        
        // Update net balance
        const netBalanceElement = document.getElementById('netBalance');
        if (netBalanceElement) {
            const netBalance = this.totalMcccEarned - this.totalMcccSpent;
            netBalanceElement.textContent = netBalance.toFixed(6);
        }
        
        // Show notification
        this.showNotification(
            `Earned ${(listenerResources.mccc || 0).toFixed(6)} MCCC from listening!`, 
            'success'
        );
    }

    updateLastTrackRewards() {
        if (!this.lastTrackRewards) return;

        const listenerRewards = this.lastTrackRewards.listener;
        const creatorRewards = this.lastTrackRewards.creator;
        const chainRewards = this.lastTrackRewards.chain;
        
        // Update reward breakdown display
        const listenerRewardElement = document.getElementById('listenerReward');
        if (listenerRewardElement && listenerRewards) {
            listenerRewardElement.textContent = `+${(listenerRewards.mccc || 0).toFixed(6)}`;
        }

        const creatorRewardElement = document.getElementById('creatorReward');
        if (creatorRewardElement && creatorRewards) {
            creatorRewardElement.textContent = `+${(creatorRewards.mccc || 0).toFixed(6)}`;
        }

        const chainRewardElement = document.getElementById('chainReward');
        if (chainRewardElement && chainRewards) {
            chainRewardElement.textContent = `+${(chainRewards.mccc || 0).toFixed(6)}`;
        }

        // Calculate interaction bonus (simplified)
        const interactionBonus = listenerRewards ? (listenerRewards.mccc || 0) * 0.1 : 0;
        const interactionBonusElement = document.getElementById('interactionBonus');
        if (interactionBonusElement) {
            interactionBonusElement.textContent = `+${interactionBonus.toFixed(6)}`;
        }
    }

    startProgressTracking() {
        this.stopProgressTracking(); // Clear any existing timer
        
        this.progressTimer = setInterval(() => {
            if (this.isPlaying && this.currentTrackId) {
                this.updateProgress();
            }
        }, 1000); // Update every second
    }

    stopProgressTracking() {
        if (this.progressTimer) {
            clearInterval(this.progressTimer);
            this.progressTimer = null;
        }
    }

    updateProgress() {
        const audioElement = this.getAudioElement(this.currentTrackId);
        if (!audioElement) return;

        const currentTime = audioElement.currentTime;
        const duration = audioElement.duration;
        
        if (duration) {
            const progressPercent = (currentTime / duration) * 100;
            const progressFill = document.getElementById('progressFill');
            if (progressFill) {
                progressFill.style.width = `${progressPercent}%`;
            }
            
            const currentTimeElement = document.getElementById('currentTime');
            if (currentTimeElement) {
                currentTimeElement.textContent = this.formatDuration(currentTime);
            }
            
            const totalTimeElement = document.getElementById('totalTime');
            if (totalTimeElement) {
                totalTimeElement.textContent = this.formatDuration(duration);
            }
        }
        
        // Update playlist progress
        this.updatePlaylistProgress();
    }

    updatePlaylistProgress() {
        if (!this.currentPlaylist || this.currentPlaylist.length === 0) return;
        
        const currentTrackNumber = this.currentTrackIndex + 1;
        const totalTracks = this.currentPlaylist.length;
        const progressPercent = (currentTrackNumber / totalTracks) * 100;
        
        const currentTrackNumberElement = document.getElementById('currentTrackNumber');
        if (currentTrackNumberElement) {
            currentTrackNumberElement.textContent = currentTrackNumber;
        }
        
        const totalTracksElement = document.getElementById('totalTracks');
        if (totalTracksElement) {
            totalTracksElement.textContent = totalTracks;
        }
        
        const playlistProgressFill = document.getElementById('playlistProgressFill');
        if (playlistProgressFill) {
            playlistProgressFill.style.width = `${progressPercent}%`;
        }
        
        // Update upcoming tracks
        this.updateUpcomingTracks();
    }

    updateUpcomingTracks() {
        if (!this.currentPlaylist || this.currentPlaylist.length === 0) return;
        
        const upcomingList = document.getElementById('upcomingList');
        if (!upcomingList) return;
        
        const upcomingTracks = this.currentPlaylist.slice(this.currentTrackIndex + 1, this.currentTrackIndex + 4);
        
        upcomingList.innerHTML = upcomingTracks.map((track, index) => `
            <div class="upcoming-track">
                <span class="track-number">${this.currentTrackIndex + index + 2}</span>
                <span class="track-title">${track.title}</span>
                <span class="track-artist">${track.artistname}</span>
            </div>
        `).join('');
    }

    updateNowPlaying(trackId) {
        // Find track data
        let trackData = null;
        
        // Search in current playlist first
        if (this.currentPlaylist) {
            trackData = this.currentPlaylist.find(track => track.id == trackId);
        }
        
        // If not found, search in all playlists (fallback)
        if (!trackData) {
            // This would require access to all playlists data
            // For now, use basic info
            const trackElement = document.querySelector(`[data-track-id="${trackId}"]`);
            if (trackElement) {
                trackData = {
                    title: trackElement.querySelector('.track-title')?.textContent || 'Unknown Track',
                    artistname: trackElement.querySelector('.track-artist')?.textContent || 'Unknown Artist'
                };
            }
        }
        
        if (trackData) {
            const currentTrackTitle = document.getElementById('currentTrackTitle');
            if (currentTrackTitle) {
                currentTrackTitle.textContent = trackData.title;
            }
            
            const currentTrackArtist = document.getElementById('currentTrackArtist');
            if (currentTrackArtist) {
                currentTrackArtist.textContent = trackData.artistname;
            }
        }
        
        // Update playlist name if playing from playlist
        const currentPlaylistName = document.getElementById('currentPlaylistName');
        if (currentPlaylistName && this.currentPlaylistId) {
            const playlistCard = document.querySelector(`[data-playlist-id="${this.currentPlaylistId}"]`);
            if (playlistCard) {
                const playlistName = playlistCard.querySelector('h3')?.textContent || 'Unknown Playlist';
                currentPlaylistName.textContent = playlistName;
            }
        }
    }

    async removeFromPlaylist(playlistId, trackId) {
        if (!confirm('Are you sure you want to remove this track from the playlist?')) {
            return;
        }

        try {
            const response = await fetch(`/playlists/${playlistId}/remove`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({ track_id: trackId })
            });

            if (response.ok) {
                this.loadPlaylists();
                this.showNotification('Track removed from playlist', 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to remove track', 'error');
            }
        } catch (error) {
            console.error('Error removing track:', error);
            this.showNotification('Failed to remove track', 'error');
        }
    }

    async editPlaylist(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}`);
            const playlist = await response.json();
            
            // Show edit modal (you'd need to create this modal)
            this.showEditModal(playlist);
        } catch (error) {
            console.error('Error loading playlist for edit:', error);
            this.showNotification('Failed to load playlist', 'error');
        }
    }

    async searchTracks(query) {
        try {
            const response = await fetch(`/tracks/search?q=${encodeURIComponent(query)}`);
            const tracks = await response.json();
            this.renderAvailableTracks(tracks);
        } catch (error) {
            console.error('Error searching tracks:', error);
        }
    }

    renderAvailableTracks(tracks) {
        const container = document.getElementById('availableTracks');
        if (!container) return;

        console.log('🎵 Rendering available tracks:', tracks);
        
        // Update results count
        this.updateResultsCount(tracks.length);
        
        if (tracks.length === 0) {
            container.innerHTML = `
                <div class="no-tracks-message">
                    <div class="no-tracks-icon">🎵</div>
                    <h4>No tracks found</h4>
                    <p>Try adjusting your search or filters</p>
                </div>
            `;
            return;
        }
        
        container.innerHTML = tracks.map(track => {
            console.log('🧾 Available track object:', track);
            console.log('🧾 audio fields check:', {
                audio_filename: track.audio_filename,
                audio: track.audio,
                filename: track.filename,
                audio_file: track.audio_file,
                audio_url: track.audio_url
            });

            // Tolerant audio filename mapping
            const audioFilename =
                track.audio_filename ||
                track.audioFilename ||
                track.audio ||
                track.filename ||
                track.audio_file ||
                null;

            // Handle full URLs vs filenames
            const audioSrc = (audioFilename && (audioFilename.startsWith('http') || audioFilename.startsWith('/')))
                ? audioFilename
                : `/static/uploads/${audioFilename}`;

            console.log(`🎵 Track ${track.id}: ${track.title}, audioFilename: ${audioFilename}, audioSrc: ${audioSrc}`);
            
            const isSelected = this.selectedTracks.has(track.id.toString());
            
            return `
            <div class="available-track" data-track-id="${track.id}">
                <div class="track-info">
                    <label>
                        <input type="checkbox" value="${track.id}" data-action="toggle-track-selection" data-track-id="${track.id}" ${isSelected ? 'checked' : ''}>
                        <div class="track-details">
                            <div class="track-title">${track.title}</div>
                            <div class="track-meta">
                                <span class="track-artist">${track.artistname}</span>
                                <span class="track-duration">${track.duration}</span>
                            </div>
                            <!-- Debug: Show audio_filename -->
                            <span class="track-debug" style="font-size: 8px; color: blue;">Audio: ${audioFilename || 'NULL'}</span>
                        </div>
                    </label>
                </div>
                <div class="track-actions">
                    <button class="track-play-btn" data-action="play-track" data-track-id="${track.id}" title="Play track">▶️</button>
                    <button class="track-info-btn" data-action="track-info" data-track-id="${track.id}" title="Track info">ℹ️</button>
                </div>
                ${audioFilename ? `
                <audio data-track-id="${track.id}" preload="metadata">
                    <source src="${audioSrc}" type="audio/mpeg">
                    Your browser does not support the audio element.
                </audio>
                ` : '<div class="no-audio">NO AUDIO FILE</div>'}
            </div>
        `;
        }).join('');

        // Update selection UI after rendering
        this.updateSelectionUI();

        // DOM AUDIT - immediately after rendering
        const allAudios = document.querySelectorAll('audio[data-track-id]');
        console.log('🧪 DOM AUDIT: total audio[data-track-id] on page:', allAudios.length);

        const modalAudios = document.querySelectorAll('#availableTracks audio[data-track-id]');
        console.log('🧪 DOM AUDIT: audio in modal container:', modalAudios.length);

        const t2 = document.querySelector('audio[data-track-id="2"]');
        console.log('🧪 DOM AUDIT: audio for track 2 exists?', !!t2, t2);
    }

    clearSelection() {
        this.selectedTracks.clear();
        this.updateSelectionUI();
        this.showNotification('Selection cleared', 'info');
    }

    updateSelectionUI() {
        // Update checkboxes
        document.querySelectorAll('#availableTracks input[type="checkbox"]').forEach(checkbox => {
            checkbox.checked = this.selectedTracks.has(checkbox.value);
        });

        // Update selected count
        const selectedCountElement = document.getElementById('selectedCount');
        if (selectedCountElement) {
            selectedCountElement.textContent = `${this.selectedTracks.size} tracks selected`;
        }

        // Update add button state
        const addBtn = document.querySelector('.add-selected-btn');
        if (addBtn) {
            addBtn.disabled = this.selectedTracks.size === 0;
        }
    }

    applyFilter(filterType) {
        // Remove active class from all filter buttons
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.classList.remove('active');
        });

        // Add active class to clicked button
        const activeBtn = document.querySelector(`[data-action="filter-${filterType}"]`);
        if (activeBtn) {
            activeBtn.classList.add('active');
        }

        // Apply filter logic
        let searchQuery = '';
        switch (filterType) {
            case 'all':
                searchQuery = '';
                break;
            case 'recent':
                searchQuery = '*'; // Will be handled by backend
                break;
            case 'popular':
                searchQuery = '*'; // Will be handled by backend
                break;
            case 'mine':
                searchQuery = '*'; // Will be handled by backend
                break;
        }

        this.searchTracks(searchQuery);
        this.showNotification(`Filter applied: ${filterType}`, 'info');
    }

    switchTab(tabName) {
        // Hide all tabs
        document.querySelectorAll('.tab-content').forEach(tab => {
            tab.classList.remove('active');
        });
        
        // Remove active class from all tab buttons
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        
        // Show selected tab
        const selectedTab = document.getElementById(`${tabName}-tab`);
        if (selectedTab) {
            selectedTab.classList.add('active');
        }
        
        // Add active class to selected tab button
        const selectedBtn = document.querySelector(`[data-tab="${tabName}"]`);
        if (selectedBtn) {
            selectedBtn.classList.add('active');
        }
        
        // Load appropriate content based on tab
        if (tabName === 'browse') {
            this.loadBrowseContent();
        } else if (tabName === 'search') {
            // Load default search results
            this.searchTracks('');
        }
        
        console.log(`🔄 Switched to ${tabName} tab`);
    }

    async loadLibraryContent() {
        // Library content is now rendered server-side using tracks_data
        // Just initialize the library tracks manager
        if (window.libraryTracksManager) {
            console.log('🎵 Library content loaded, initializing library tracks manager');
        } else {
            console.log('⚠️ Library tracks manager not available');
        }
    }

    async loadSimplifiedLibrary(container) {
        try {
            // Use the existing search API to get all tracks
            const response = await fetch('/tracks/search?q=');
            const tracks = await response.json();
            
            if (tracks.length === 0) {
                container.innerHTML = `
                    <div class="library-loading">
                        <p>📭 No tracks found in library</p>
                        <button class="btn-primary" data-action="switch-tab" data-tab="search">Search for Tracks</button>
                    </div>
                `;
                return;
            }
            
            // Render simplified library view
            container.innerHTML = tracks.map(track => `
                <div class="library-track-simple" data-track-id="${track.id}">
                    <div class="track-info">
                        <h4>${track.title}</h4>
                        <p>by ${track.artistname}</p>
                        <p class="track-meta">Genre: ${track.genre || 'Unknown'} | Duration: ${track.duration || 'Unknown'}</p>
                    </div>
                    <div class="track-actions">
                        <button class="track-play-btn" data-action="play-track" data-track-id="${track.id}">▶️ Play</button>
                        <button class="track-select-btn" data-action="toggle-track-selection" data-track-id="${track.id}">➕ Add</button>
                    </div>
                    ${track.audio_filename ? `
                    <audio data-track-id="${track.id}" preload="metadata">
                        <source src="/static/uploads/${track.audio_filename}" type="audio/mpeg">
                    </audio>
                    ` : '<div class="no-audio">No audio file</div>'}
                </div>
            `).join('');
            
            // Update selection UI
            this.updateSelectionUI();
            
            console.log(`🎵 Loaded ${tracks.length} tracks in simplified library view`);
            
        } catch (error) {
            console.error('Error loading simplified library:', error);
            container.innerHTML = `
                <div class="library-loading">
                    <p>❌ Failed to load library</p>
                    <button class="btn-primary" data-action="switch-tab" data-tab="search">Try Search Instead</button>
                </div>
            `;
        }
    }

    async loadBrowseContent() {
        // Load browse content with filters
        const genreFilter = document.getElementById('genreFilter');
        const sortBy = document.getElementById('sortBy');
        
        if (genreFilter || sortBy) {
            this.applyBrowseFilters();
        } else {
            // Load default browse content
            this.searchTracks('');
        }
    }

    async applyBrowseFilters() {
        const genreFilter = document.getElementById('genreFilter');
        const sortBy = document.getElementById('sortBy');
        
        let query = '';
        if (genreFilter && genreFilter.value) {
            query += ` genre:${genreFilter.value}`;
        }
        
        // For now, use the search API with genre filter
        await this.searchTracks(query.trim());
        
        // Apply sorting client-side for now
        if (sortBy && sortBy.value) {
            this.sortResults(sortBy.value);
        }
        
        this.showNotification('Filters applied', 'success');
    }

    sortResults(sortBy) {
        const container = document.getElementById('availableTracks');
        if (!container) return;
        
        const tracks = Array.from(container.querySelectorAll('.available-track'));
        
        tracks.sort((a, b) => {
            const trackA = this.getTrackData(a);
            const trackB = this.getTrackData(b);
            
            switch (sortBy) {
                case 'title':
                    return trackA.title.localeCompare(trackB.title);
                case 'artist':
                    return trackA.artist.localeCompare(trackB.artist);
                case 'popular':
                    return (trackB.popularity || 0) - (trackA.popularity || 0);
                case 'recent':
                default:
                    return new Date(trackB.uploaded_at || 0) - new Date(trackA.uploaded_at || 0);
            }
        });
        
        // Re-append sorted tracks
        tracks.forEach(track => container.appendChild(track));
    }

    getTrackData(trackElement) {
        const titleElement = trackElement.querySelector('.track-title');
        const artistElement = trackElement.querySelector('.track-artist');
        
        return {
            title: titleElement ? titleElement.textContent : '',
            artist: artistElement ? artistElement.textContent : '',
            popularity: 0, // Would need to be added to the data
            uploaded_at: trackElement.dataset.uploadedAt || Date.now()
        };
    }

    async addSelectedTracks() {
        if (this.selectedTracks.size === 0) {
            this.showNotification('Please select at least one track', 'warning');
            return;
        }

        if (!this.currentPlaylistId) {
            this.showNotification('No playlist selected', 'error');
            return;
        }

        try {
            const trackIds = Array.from(this.selectedTracks);
            
            const response = await fetch(`/playlists/${this.currentPlaylistId}/tracks`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    track_ids: trackIds
                })
            });

            if (response.ok) {
                this.showNotification('Tracks added successfully!', 'success');
                this.selectedTracks.clear();
                this.closeAddTracksModal();
                this.loadPlaylists(); // Refresh playlists to show new tracks
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to add tracks', 'error');
            }
        } catch (error) {
            console.error('Error adding tracks:', error);
            this.showNotification('Failed to add tracks', 'error');
        }
    }

    openAddTracksModal(playlistId) {
        this.currentPlaylistId = playlistId;
        this.showModal('addTracksModal');
        this.searchTracks(''); // Load available tracks
    }

    // Utility functions
    formatDuration(seconds) {
        if (!seconds) return '0:00';
        
        const minutes = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${minutes}:${secs.toString().padStart(2, '0')}`;
    }

    shuffleArray(array) {
        for (let i = array.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [array[i], array[j]] = [array[j], array[i]];
        }
    }

    getAudioElement(trackId, clickedEl = null) {
        if (!trackId) return null;

        console.log(`🔍 Searching for audio element with trackId: ${trackId}`);

        // 1) Prefer local search near the clicked element (modal or playlist)
        if (clickedEl) {
            const row = clickedEl.closest(
                '.playlist-track, .available-track, .track-row, li, tr, .track-item'
            );

            if (row) {
                const localAudio = row.querySelector(`audio[data-track-id="${trackId}"]`);
                if (localAudio) {
                    console.log('✅ Found audio element in local row:', localAudio);
                    return localAudio;
                }
            }

            // Also try direct sibling/parent search as a backup
            const parentAudio = clickedEl.parentElement?.querySelector?.(
                `audio[data-track-id="${trackId}"]` 
            );
            if (parentAudio) {
                console.log('✅ Found audio element in parent:', parentAudio);
                return parentAudio;
            }
        }

        // 2) Fallback: global search (works if IDs are unique per page)
        const globalAudio = document.querySelector(`audio[data-track-id="${trackId}"]`);
        if (globalAudio) {
            console.log('✅ Found audio element globally:', globalAudio);
            return globalAudio;
        }

        console.log('❌ No audio element found anywhere for track:', trackId);
        return null;
    }

    updatePlayButton(trackId, isPlaying) {
        const button = document.querySelector(`.track-play-btn[data-track-id="${trackId}"]`);
        if (button) {
            button.textContent = isPlaying ? '⏸️' : '▶️';
        }
    }

    updateAllPlayButtons(isPlaying) {
        document.querySelectorAll('.track-play-btn').forEach(button => {
            button.textContent = isPlaying ? '⏸️' : '▶️';
        });
    }

    getCSRFToken() {
        const token = document.querySelector('meta[name="csrf-token"]');
        return token ? token.getAttribute('content') : '';
    }

    showModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.remove('hidden');
        }
    }

    closeModal() {
        document.querySelectorAll('.modal').forEach(modal => {
            modal.classList.add('hidden');
        });
    }

    closeAddTracksModal() {
        const modal = document.getElementById('addTracksModal');
        if (modal) {
            modal.classList.add('hidden');
        }
        this.selectedTracks.clear();
    }

    closeEditModal() {
        const modals = document.querySelectorAll('.modal');
        modals.forEach(modal => {
            if (modal.querySelector('#editPlaylistForm')) {
                modal.remove();
            }
        });
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;

        document.body.appendChild(notification);

        // Animate in
        setTimeout(() => {
            notification.classList.add('show');
        }, 100);

        // Remove after 3 seconds
        setTimeout(() => {
            notification.classList.remove('show');
            setTimeout(() => {
                if (notification.parentNode) {
                    document.body.removeChild(notification);
                }
            }, 300);
        }, 3000);
    }

    // Live sidebar functions
    togglePlayPause() {
        const btn = document.getElementById('playPauseBtn');
        if (this.isPlaying) {
            this.stopCurrentTrack();
            btn.textContent = '▶️';
        } else {
            if (this.currentPlaylist && this.currentTrackIndex < this.currentPlaylist.length) {
                this.playCurrentTrack();
                btn.textContent = '⏸️';
            }
        }
    }

    previousTrack() {
        if (this.currentPlaylist && this.currentTrackIndex > 0) {
            this.currentTrackIndex--;
            this.playCurrentTrack();
        }
    }

    nextTrack() {
        if (this.currentPlaylist && this.currentTrackIndex < this.currentPlaylist.length - 1) {
            this.currentTrackIndex++;
            this.playCurrentTrack();
        }
    }

    toggleShuffle() {
        this.isShuffled = !this.isShuffled;
        const btn = document.getElementById('shuffleBtn');
        btn.classList.toggle('active', this.isShuffled);
        
        if (this.isShuffled && this.currentPlaylist) {
            this.shuffleArray([...this.currentPlaylist]);
        }
    }

    toggleRepeat() {
        this.isRepeating = !this.isRepeating;
        const btn = document.getElementById('repeatBtn');
        btn.classList.toggle('active', this.isRepeating);
    }

    showEditModal(playlist) {
        // Create edit modal dynamically
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.classList.remove('hidden');
        modal.innerHTML = `
            <div class="modal-content">
                <span class="close" data-action="close-edit-modal">&times;</span>
                <h2>Edit Playlist</h2>
                <form id="editPlaylistForm">
                    <input type="hidden" id="editPlaylistId" value="${playlist.id}">
                    <input type="text" id="editPlaylistName" value="${playlist.name}" placeholder="Playlist Name" required>
                    <textarea id="editPlaylistDescription" placeholder="Description (optional)">${playlist.description || ''}</textarea>
                    <button type="submit">Save Changes</button>
                </form>
            </div>
        `;
        
        document.body.appendChild(modal);
        
        // Handle form submission
        const form = modal.querySelector('#editPlaylistForm');
        form.addEventListener('submit', (e) => {
            e.preventDefault();
            this.updatePlaylist(playlist.id, {
                name: document.getElementById('editPlaylistName').value,
                description: document.getElementById('editPlaylistDescription').value
            });
            modal.remove();
        });
    }

    async updatePlaylist(playlistId, updates) {
        try {
            const response = await fetch(`/playlists/${playlistId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify(updates)
            });

            if (response.ok) {
                this.loadPlaylists();
                this.showNotification('Playlist updated successfully!', 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to update playlist', 'error');
            }
        } catch (error) {
            console.error('Error updating playlist:', error);
            this.showNotification('Failed to update playlist', 'error');
        }
    }

    startSessionTimer() {
        this.sessionTimer = setInterval(() => {
            this.updateSessionDisplay();
        }, 1000); // Update every second
    }

    updateSessionDisplay() {
        // Update session time
        const sessionTimeElement = document.getElementById('sessionTime');
        if (sessionTimeElement) {
            const sessionSeconds = Math.floor((Date.now() - this.sessionStartTime) / 1000);
            const minutes = Math.floor(sessionSeconds / 60);
            const seconds = sessionSeconds % 60;
            sessionTimeElement.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
        }
        
        // Update tracks played
        const tracksPlayedElement = document.getElementById('tracksPlayed');
        if (tracksPlayedElement) {
            tracksPlayedElement.textContent = this.tracksPlayedCount;
        }
        
        // Update MCCC earned
        const mcccEarnedElement = document.getElementById('mcccEarned');
        if (mcccEarnedElement) {
            const earned = this.totalMcccEarned || 0;
            mcccEarnedElement.textContent = `+${earned.toFixed(6)}`;
        }
        
        // Update MCCC spent (for now, just show 0)
        const mcccSpentElement = document.getElementById('mcccSpent');
        if (mcccSpentElement) {
            const spent = this.totalMcccSpent || 0;
            mcccSpentElement.textContent = `-${spent.toFixed(6)}`;
        }
        
        // Update net balance
        const netBalanceElement = document.getElementById('netBalance');
        if (netBalanceElement) {
            const earned = this.totalMcccEarned || 0;
            const spent = this.totalMcccSpent || 0;
            const netBalance = earned - spent;
            netBalanceElement.textContent = netBalance.toFixed(6);
        }
        
        // Update fuel used
        const fuelUsedElement = document.getElementById('fuelUsed');
        if (fuelUsedElement) {
            const fuel = this.totalFuelUsed || 0;
            fuelUsedElement.textContent = fuel.toFixed(3);
        }
    }

    // Advanced playlist features
    async deletePlaylist(playlistId) {
        if (!confirm('Are you sure you want to delete this playlist? This action cannot be undone.')) {
            return;
        }

        try {
            const response = await fetch(`/playlists/${playlistId}/delete`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                this.showNotification('Playlist deleted successfully!', 'success');
                this.loadPlaylists();
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to delete playlist', 'error');
            }
        } catch (error) {
            console.error('Error deleting playlist:', error);
            this.showNotification('Failed to delete playlist', 'error');
        }
    }

    async likePlaylist(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}/like`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                const data = await response.json();
                this.updatePlaylistStats(playlistId, {
                    like_count: data.like_count,
                    liked: data.liked
                });
                this.showNotification(data.liked ? 'Playlist liked!' : 'Playlist unliked!', 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to like playlist', 'error');
            }
        } catch (error) {
            console.error('Error liking playlist:', error);
            this.showNotification('Failed to like playlist', 'error');
        }
    }

    async followPlaylist(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}/follow`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                const data = await response.json();
                this.updatePlaylistStats(playlistId, {
                    follow_count: data.follow_count,
                    following: data.following
                });
                this.showNotification(data.following ? 'Playlist followed!' : 'Playlist unfollowed!', 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to follow playlist', 'error');
            }
        } catch (error) {
            console.error('Error following playlist:', error);
            this.showNotification('Failed to follow playlist', 'error');
        }
    }

    async favouritePlaylist(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}/favourite`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                const data = await response.json();
                this.updatePlaylistStats(playlistId, {
                    favourited: data.favourited
                });
                this.showNotification(data.favourited ? 'Playlist favourited!' : 'Playlist unfavourited!', 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to favourite playlist', 'error');
            }
        } catch (error) {
            console.error('Error favouriting playlist:', error);
            this.showNotification('Failed to favourite playlist', 'error');
        }
    }

    async boostPlaylist(playlistId) {
        const amount = prompt('Enter MCCC amount to boost this playlist:');
        if (!amount || isNaN(amount) || parseFloat(amount) <= 0) {
            return;
        }

        try {
            const response = await fetch(`/playlists/${playlistId}/boost`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({ amount: parseFloat(amount) })
            });

            if (response.ok) {
                const data = await response.json();
                this.showNotification(data.message, 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to boost playlist', 'error');
            }
        } catch (error) {
            console.error('Error boosting playlist:', error);
            this.showNotification('Failed to boost playlist', 'error');
        }
    }

    async togglePublic(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}/toggle-public`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                const data = await response.json();
                this.updatePlaylistStats(playlistId, {
                    is_public: data.is_public,
                    invite_key: data.invite_key
                });
                this.showNotification(data.is_public ? 'Playlist is now public!' : 'Playlist is now private!', 'success');
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to update playlist', 'error');
            }
        } catch (error) {
            console.error('Error toggling playlist public status:', error);
            this.showNotification('Failed to update playlist', 'error');
        }
    }

    sharePlaylist(playlistId, inviteKey) {
        const shareUrl = `${window.location.origin}/playlists/invite/${inviteKey}`;
        
        // Copy to clipboard
        navigator.clipboard.writeText(shareUrl).then(() => {
            this.showNotification('Invite link copied to clipboard!', 'success');
        }).catch(() => {
            // Fallback for older browsers
            const textArea = document.createElement('textarea');
            textArea.value = shareUrl;
            document.body.appendChild(textArea);
            textArea.select();
            document.execCommand('copy');
            document.body.removeChild(textArea);
            this.showNotification('Invite link copied to clipboard!', 'success');
        });
    }

    updatePlaylistStats(playlistId, stats) {
        const playlistCard = document.querySelector(`[data-playlist-id="${playlistId}"]`);
        if (!playlistCard) return;

        // Update stats display
        if (stats.like_count !== undefined) {
            const likeElement = playlistCard.querySelector('.stat-item[title="Likes"]');
            if (likeElement) {
                likeElement.textContent = `❤️ ${stats.like_count}`;
            }
        }

        if (stats.follow_count !== undefined) {
            const followElement = playlistCard.querySelector('.stat-item[title="Follows"]');
            if (followElement) {
                followElement.textContent = `👥 ${stats.follow_count}`;
            }
        }

        // Update badges
        if (stats.is_public !== undefined) {
            const publicBadge = playlistCard.querySelector('.public-badge');
            const toggleBtn = playlistCard.querySelector('[data-action="toggle-public"]');
            
            if (stats.is_public) {
                if (!publicBadge) {
                    const statsContainer = playlistCard.querySelector('.playlist-stats');
                    const badge = document.createElement('span');
                    badge.className = 'stat-item public-badge';
                    badge.title = 'Public';
                    badge.textContent = '🌐 Public';
                    statsContainer.appendChild(badge);
                }
                if (toggleBtn) toggleBtn.textContent = '🌐';
            } else {
                if (publicBadge) publicBadge.remove();
                if (toggleBtn) toggleBtn.textContent = '🔒';
            }
        }

        if (stats.favourited !== undefined) {
            const favouriteBadge = playlistCard.querySelector('.favourite-badge');
            
            if (stats.favourited) {
                if (!favouriteBadge) {
                    const statsContainer = playlistCard.querySelector('.playlist-stats');
                    const badge = document.createElement('span');
                    badge.className = 'stat-item favourite-badge';
                    badge.title = 'Favourited';
                    badge.textContent = '⭐ Favourite';
                    statsContainer.appendChild(badge);
                }
            } else {
                if (favouriteBadge) favouriteBadge.remove();
            }
        }

        // Add share button if playlist became public and has invite key
        if (stats.is_public && stats.invite_key) {
            const actionsContainer = playlistCard.querySelector('.playlist-actions');
            const existingShareBtn = actionsContainer.querySelector('[data-action="share-playlist"]');
            
            if (!existingShareBtn) {
                const shareBtn = document.createElement('button');
                shareBtn.className = 'action-btn';
                shareBtn.setAttribute('data-action', 'share-playlist');
                shareBtn.setAttribute('data-playlist-id', playlistId);
                shareBtn.setAttribute('data-invite-key', stats.invite_key);
                shareBtn.title = 'Share';
                shareBtn.textContent = '📤';
                actionsContainer.appendChild(shareBtn);
            }
        }
    }
}
