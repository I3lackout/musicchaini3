// Playlists JavaScript - Modern Clean Design

// Stable per-browser playback client id (same key as the global player) so
// playlist playtime commits participate in the cross-device playback lease.
function playlistBrowserId() {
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

class PlaylistManager {
    constructor() {
        this.currentPlaylist = null;
        this.currentTrackIndex = 0;
        this.isPlaying = false;
        this.isShuffled = false;
        this.playMode = 'sequential';
        this.selectedTracks = new Set();
        
        // Live tracking variables
        this.sessionStartTime = Date.now();
        this.tracksPlayedCount = 0;
        this.currentTrackStartTime = null;
        this.currentTrackId = null;
        
        // Session interaction tracking
        this.sessionInteractions = {
            fuel: { delta: 0, interactions: [] },
            gas: { delta: 0, interactions: [] },
            mcc: { delta: 0, interactions: [] }
        };
        this.currentPlaylistSession = null;
        this.lastCommittedPlaytime = 0;
        this.playlistMetaById = new Map();
        window.playlistManager = this;
        
        this.init();
    }

    init() {
        this.hydratePlaylistMetaFromDom();
        this.setupAudioEngine();
        this.setupEventListeners();
        const hasServerCards = Boolean(document.querySelector('.playlists-grid .playlist-card'));
        this.loadPlaylists({ refreshGrid: !hasServerCards });
        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.getState === 'function') {
            this.syncFromGlobalPlayer(window.MCGlobalPlayer.getState());
        }
        window.addEventListener('beforeunload', () => {
            if (window.MCGlobalPlayer) return;
            if (this.currentTrackId && this.audio) {
                const cur = this.audio.currentTime || 0;
                const last = this.lastCommittedPlaytime || 0;
                const delta = cur - last;
                if (delta > 0) {
                    try {
                        const blob = new Blob([JSON.stringify({
                            current_playtime: delta,
                            playlist_id: this.currentPlaylistId,
                            end_track: true,
                            browser_id: playlistBrowserId()
                        })], { type: 'application/json' });
                        navigator.sendBeacon(`/track/${this.currentTrackId}/playtime`, blob);
                    } catch (e) {}
                }
            }
        });
        console.log('🎵 Playlist Manager initialized with Global + Domino Audio Engine');
    }

    hydratePlaylistMetaFromDom() {
        document.querySelectorAll('.playlist-card[data-playlist-id], .single-playlist-hero[data-playlist-id]').forEach(card => {
            const id = parseInt(card.dataset.playlistId, 10);
            if (!Number.isFinite(id)) return;
            const isOwnerAttr = card.dataset.isOwner;
            if (isOwnerAttr !== undefined) {
                this.playlistMetaById.set(id, {
                    id,
                    is_owner: isOwnerAttr === 'true'
                });
            }
        });
    }

    setPlaylistMeta(playlist) {
        if (!playlist || playlist.id === undefined || playlist.id === null) return;
        const id = parseInt(playlist.id, 10);
        if (!Number.isFinite(id)) return;
        const prev = this.playlistMetaById.get(id) || {};
        this.playlistMetaById.set(id, { ...prev, ...playlist, id });
    }

    isPlaylistOwner(playlistId) {
        const id = parseInt(playlistId, 10);
        if (!Number.isFinite(id)) return false;
        const cached = this.playlistMetaById.get(id);
        if (cached && cached.is_owner !== undefined) {
            return Boolean(cached.is_owner);
        }
        const card = document.querySelector(`.playlist-card[data-playlist-id="${id}"], .single-playlist-hero[data-playlist-id="${id}"]`);
        if (card && card.dataset.isOwner !== undefined) {
            return card.dataset.isOwner === 'true';
        }
        return false;
    }

    setupAudioEngine() {
        this.audio = document.getElementById('mc-playlist-audio') || new Audio();
        this.audio.id = 'mc-playlist-audio';

        const updateProgressUI = (cur, dur) => {
            const curEl = document.getElementById('trackCurrentTime');
            const durEl = document.getElementById('trackTotalTime');
            const fillEl = document.getElementById('playlistProgressFill');
            if (curEl) curEl.textContent = this.formatDuration(cur || 0);
            if (durEl && dur > 0) durEl.textContent = this.formatDuration(dur);
            if (fillEl && dur > 0) {
                fillEl.style.width = `${Math.min(100, (cur / dur) * 100)}%`;
            }
        };

        const globalAudio = document.getElementById('mc-global-audio');
        if (globalAudio) {
            globalAudio.addEventListener('timeupdate', () => {
                if (window.MCGlobalPlayer?.currentPlaylistId || this.currentPlaylistId) {
                    updateProgressUI(globalAudio.currentTime || 0, globalAudio.duration || 0);
                }
            });
        }

        document.addEventListener('mc:global-player-state', (e) => {
            if (e?.detail) {
                this.syncFromGlobalPlayer(e.detail);
            }
        });

        this.audio.addEventListener('timeupdate', () => {
            if (window.MCGlobalPlayer && !this.audio.paused === false) return;
            const cur = this.audio.currentTime || 0;
            const dur = this.audio.duration || 0;
            updateProgressUI(cur, dur);

            // Periodic playtime commit every 15s during fallback playback
            if (!window.MCGlobalPlayer && this.currentTrackId && this.audio && !this.audio.paused) {
                const delta = cur - (this.lastCommittedPlaytime || 0);
                if (delta >= 15) {
                    this.commitPlaylistPlaytime(false);
                }
            }
        });

        this.audio.addEventListener('ended', () => {
            if (window.MCGlobalPlayer) return;
            this.commitPlaylistPlaytime(true);
            this.playNextTrack();
        });

        const progressBar = document.getElementById('playlistProgressBar');
        if (progressBar) {
            progressBar.addEventListener('click', (e) => {
                const rect = progressBar.getBoundingClientRect();
                const clickX = e.clientX - rect.left;
                const pct = Math.max(0, Math.min(1, clickX / rect.width));
                if (window.MCGlobalPlayer && globalAudio && globalAudio.duration) {
                    window.MCGlobalPlayer.seekTo(pct * globalAudio.duration);
                } else if (this.audio && this.audio.duration) {
                    this.audio.currentTime = pct * this.audio.duration;
                }
            });
        }

        const filterInput = document.getElementById('playlist-quick-filter');
        if (filterInput) {
            filterInput.addEventListener('input', (e) => {
                const q = e.target.value.toLowerCase().trim();
                document.querySelectorAll('.playlist-card').forEach(card => {
                    const name = card.getAttribute('data-playlist-name') || '';
                    if (!q || name.includes(q)) {
                        card.style.display = '';
                    } else {
                        card.style.display = 'none';
                    }
                });
            });
        }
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

            console.log(`🎯 Action: ${action}, playlistId: ${playlistId}${trackId ? `, trackId: ${trackId}` : ''}${mode ? `, mode: ${mode}` : ''}`);

            switch (action) {
                case 'play-playlist':
                    this.playPlaylist(playlistId, mode, element);
                    break;
                case 'edit-playlist':
                    this.editPlaylist(playlistId);
                    break;
                case 'delete-playlist':
                    this.deletePlaylist(playlistId, element);
                    break;
                case 'add-tracks-to-playlist':
                    this.openAddTracksModal(playlistId);
                    break;
                case 'close-modal':
                    const modalId = element.dataset.modal;
                    this.closeModal(modalId);
                    break;
                case 'close-add-tracks-modal':
                    this.closeAddTracksModal();
                    break;
                case 'create-playlist':
                    this.showModal('createPlaylistModal');
                    break;
                case 'open-buy-slot-modal':
                    this.openBuySlotModal();
                    break;
                case 'confirm-buy-playlist-slot':
                case 'buy-playlist-pass-direct':
                    this.buyPlaylistPass();
                    break;
                case 'show-lia-status':
                    this.showLIAStatus(playlistId);
                    break;
                case 'close-lia-status-modal':
                    this.hideLIAStatusModal();
                    break;
                case 'search-tracks':
                    this.searchTracks();
                    break;
                case 'add-selected-tracks':
                    this.addSelectedTracks();
                    break;
                case 'toggle-track-selection':
                    this.toggleTrackSelection(trackId);
                    break;
                case 'claim-lia':
                    this.claimLIA(playlistId, element.dataset.windowStart);
                    break;
                case 'view-tracks':
                    this.viewPlaylistTracks(playlistId);
                    break;
                case 'remove-track-from-playlist':
                    this.removeTrackFromPlaylist(playlistId, trackId);
                    break;
                case 'close-view-tracks-modal':
                    this.closeViewTracksModal();
                    break;
                case 'play-track':
                    this.playTrack(trackId);
                    break;
                case 'toggle-playback':
                    this.togglePlayback();
                    break;
                case 'previous-track':
                    this.playPreviousTrack();
                    break;
                case 'next-track':
                    this.playNextTrack();
                    break;
                case 'select-sidebar-track':
                    this.selectSidebarTrack(trackId);
                    break;
                case 'load-selected-playlist':
                    this.loadSelectedPlaylist();
                    break;
                case 'like-playlist':
                    this.likePlaylist(playlistId, element);
                    break;
                case 'favourite-playlist':
                    this.favouritePlaylist(playlistId, element);
                    break;
                case 'share-playlist':
                    this.sharePlaylist(playlistId, element);
                    break;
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

        // Handle edit playlist form submission
        const editForm = document.getElementById('editPlaylistForm');
        if (editForm) {
            editForm.addEventListener('submit', (e) => {
                e.preventDefault();
                this.updatePlaylist();
            });
        }

        // Real-time search
        const searchInput = document.getElementById('trackSearch');
        if (searchInput) {
            let searchTimeout;
            searchInput.addEventListener('input', (e) => {
                clearTimeout(searchTimeout);
                searchTimeout = setTimeout(() => {
                    if (e.target.value.trim().length >= 2) {
                        this.searchTracks();
                    }
                }, 300);
            });
        }

        // Close modals on outside click
        window.addEventListener('click', (e) => {
            if (e.target.classList.contains('mc-modal')) {
                e.target.classList.remove('is-open');
                e.target.style.display = 'none';
            }
        });
    }

    escapeHtml(value) {
        return String(value ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    extractTracksArray(payload) {
        if (Array.isArray(payload)) return payload;
        if (payload && Array.isArray(payload.tracks)) return payload.tracks;
        return [];
    }

    async loadPlaylists({ refreshGrid = false } = {}) {
        try {
            const response = await fetch('/playlists/data');
            const playlists = await response.json();
            if (!response.ok || !Array.isArray(playlists)) {
                throw new Error('Invalid playlists response');
            }
            playlists.forEach(pl => this.setPlaylistMeta(pl));
            if (refreshGrid) {
                this.renderPlaylists(playlists);
            }
            this.updateSidebarPlaylistSelector(playlists);
        } catch (error) {
            console.error('Error loading playlists:', error);
            this.showNotification('Failed to load playlists', 'error');
        }
    }

    renderPlaylists(playlists) {
        const container = document.querySelector('.playlists-grid');
        if (!container) {
            if (playlists.length > 0) {
                window.location.reload();
            }
            return;
        }

        if (playlists.length === 0) {
            window.location.reload();
            return;
        }

        container.innerHTML = playlists.map(playlist => this.createPlaylistCard(playlist)).join('');
    }

    createPlaylistCard(playlist) {
        this.setPlaylistMeta(playlist);
        const nameEsc = this.escapeHtml(playlist.name || 'Untitled Playlist');
        const nameLowerEsc = this.escapeHtml((playlist.name || '').toLowerCase());
        const descEsc = this.escapeHtml(playlist.description || 'Curated on-chain playlist • Ready for streaming and LIA rewards.');
        const tracksCount = Number(playlist.tracks_count || 0);
        const totalDuration = Number(playlist.total_duration || 0);
        const runtime = playlist.duration_formatted || this.formatDuration(totalDuration);
        const isActive = Number(this.currentPlaylistId || window.currentPlaylistId) === Number(playlist.id);
        const isOwner = Boolean(playlist.is_owner);
        const ownerEsc = this.escapeHtml(playlist.creator_name || playlist.owner_username || 'Creator');
        const ownerId = playlist.creator_id || playlist.user_id || '';
        const favCount = playlist.favourite_count ?? playlist.follow_count ?? 0;
        const userLiked = Boolean(playlist.user_liked);
        const userFavourited = Boolean(playlist.user_favourited || playlist.is_favourited);
        const coverHtml = playlist.cover_art
            ? `<img src="${this.escapeHtml(playlist.cover_art)}" class="playlist-artwork-img" alt="${nameEsc}">`
            : `<div class="playlist-artwork-placeholder">🎵</div>`;

        return `
            <article class="playlist-card${isActive ? ' active' : ''}" data-playlist-id="${playlist.id}" data-playlist-name="${nameLowerEsc}" data-is-owner="${isOwner ? 'true' : 'false'}">
                <a href="/playlists/${playlist.id}" class="playlist-cover-link" title="Open ${nameEsc}">
                    <div class="playlist-cover">
                        ${coverHtml}
                        <div class="playlist-badge-cluster">
                            ${playlist.is_public ? '<span class="public-indicator">🌐 Public</span>' : '<span class="private-indicator">🔒 Private</span>'}
                            <span class="track-count-pill">${tracksCount} tracks</span>
                        </div>
                    </div>
                </a>

                <div class="playlist-info">
                    <div class="playlist-header-meta">
                        <h3 class="playlist-name"><a href="/playlists/${playlist.id}" class="playlist-title-link">${nameEsc}</a></h3>
                        <span class="playlist-runtime">${this.escapeHtml(runtime)}</span>
                    </div>
                    <div class="playlist-owner-tag">Curated by <a href="/user/${encodeURIComponent(ownerEsc)}?user_id=${ownerId}" class="playlist-creator-link"><strong>@${ownerEsc}</strong></a></div>

                    <p class="playlist-description">${descEsc}</p>

                    <div class="playlist-stats">
                        <span class="stat-item" title="Playlist Views">👁️ <span data-playlist-views="${playlist.id}">${playlist.hit_count || 0}</span></span>
                        <button type="button" class="stat-item stat-btn-like${userLiked ? ' is-liked' : ''}" data-action="like-playlist" data-playlist-id="${playlist.id}" title="Like Playlist">
                            <span class="like-icon">${userLiked ? '❤️' : '🤍'}</span>
                            <span data-playlist-likes="${playlist.id}">${playlist.like_count || 0}</span>
                        </button>
                        <button type="button" class="stat-item stat-btn-fav${userFavourited ? ' is-favourited' : ''}" data-action="favourite-playlist" data-playlist-id="${playlist.id}" title="Favourite Playlist">
                            <span class="fav-icon">${userFavourited ? '🌟' : '⭐'}</span>
                            <span data-playlist-favourites="${playlist.id}">${favCount}</span>
                        </button>
                    </div>

                    <div class="playlist-actions${isOwner ? '' : ' readonly-actions'}" role="group" aria-label="Actions for ${nameEsc}">
                        <button type="button" class="btn-action btn-play" data-action="play-playlist" data-playlist-id="${playlist.id}" data-mode="normal" title="Play Playlist">
                            <span class="btn-icon" aria-hidden="true">▶️</span>
                            <span class="btn-label">Play</span>
                        </button>
                        <button type="button" class="btn-action btn-shuffle" data-action="play-playlist" data-playlist-id="${playlist.id}" data-mode="shuffle" title="Shuffle Playback">
                            <span class="btn-icon" aria-hidden="true">🔀</span>
                            <span class="btn-label">Shuffle</span>
                        </button>
                        <a href="/playlists/${playlist.id}" class="btn-action btn-view" title="Open Single Playlist Page">
                            <span class="btn-icon" aria-hidden="true">↗</span>
                            <span class="btn-label">Open</span>
                        </a>
                        <button type="button" class="btn-action btn-view" data-action="view-tracks" data-playlist-id="${playlist.id}" title="View Tracks">
                            <span class="btn-icon" aria-hidden="true">👁️</span>
                            <span class="btn-label">Tracks</span>
                        </button>
                        ${isOwner ? `
                        <button type="button" class="btn-action btn-add" data-action="add-tracks-to-playlist" data-playlist-id="${playlist.id}" title="Add Tracks">
                            <span class="btn-icon" aria-hidden="true">➕</span>
                            <span class="btn-label">Add</span>
                        </button>
                        <button type="button" class="btn-action btn-lia" id="lia-btn-${playlist.id}" data-action="show-lia-status" data-playlist-id="${playlist.id}" title="LIA Rewards">
                            <span class="btn-icon" aria-hidden="true">🎁</span>
                            <span class="btn-label">LIA</span>
                        </button>
                        <button type="button" class="btn-action btn-edit" data-action="edit-playlist" data-playlist-id="${playlist.id}" title="Edit Playlist">
                            <span class="btn-icon" aria-hidden="true">✏️</span>
                            <span class="btn-label">Edit</span>
                        </button>
                        <button type="button" class="btn-action btn-delete" data-action="delete-playlist" data-playlist-id="${playlist.id}" data-playlist-name="${nameEsc}" title="Delete Playlist" aria-label="Delete Playlist ${nameEsc}">
                            <span class="btn-icon" aria-hidden="true">🗑️</span>
                        </button>` : ''}
                    </div>
                </div>
            </article>
        `;
    }

    async likePlaylist(playlistId, triggerBtn = null) {
        if (!playlistId) return;
        if (triggerBtn) triggerBtn.disabled = true;
        try {
            const response = await fetch(`/playlists/${playlistId}/like`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            const data = await response.json();
            if (response.ok && data.success) {
                const liked = Boolean(data.liked);
                const count = Number(data.like_count ?? 0);
                document.querySelectorAll(`[data-playlist-likes="${playlistId}"]`).forEach(el => {
                    el.textContent = count;
                });
                document.querySelectorAll(`[data-action="like-playlist"][data-playlist-id="${playlistId}"]`).forEach(btn => {
                    btn.classList.toggle('is-liked', liked);
                    btn.setAttribute('aria-pressed', liked ? 'true' : 'false');
                    const iconEl = btn.querySelector('.like-icon');
                    const labelEl = btn.querySelector('.like-label');
                    if (iconEl) iconEl.textContent = liked ? '❤️' : '🤍';
                    if (labelEl) labelEl.textContent = liked ? 'Liked' : 'Like';
                });
                this.showNotification(liked ? '❤️ Playlist liked!' : 'Removed like from playlist', 'success');
            } else {
                this.showNotification(data.error || 'Failed to like playlist', 'error');
            }
        } catch (err) {
            console.error('Error liking playlist:', err);
            this.showNotification('Failed to like playlist', 'error');
        } finally {
            if (triggerBtn) triggerBtn.disabled = false;
        }
    }

    async favouritePlaylist(playlistId, triggerBtn = null) {
        if (!playlistId) return;
        if (triggerBtn) triggerBtn.disabled = true;
        try {
            const response = await fetch(`/playlists/${playlistId}/favourite`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            const data = await response.json();
            if (response.ok && data.success) {
                const favourited = Boolean(data.favourited);
                const count = Number(data.favourite_count ?? 0);
                document.querySelectorAll(`[data-playlist-favourites="${playlistId}"]`).forEach(el => {
                    el.textContent = count;
                });
                document.querySelectorAll(`[data-action="favourite-playlist"][data-playlist-id="${playlistId}"]`).forEach(btn => {
                    btn.classList.toggle('is-favourited', favourited);
                    btn.setAttribute('aria-pressed', favourited ? 'true' : 'false');
                    const iconEl = btn.querySelector('.fav-icon');
                    const labelEl = btn.querySelector('.fav-label');
                    if (iconEl) iconEl.textContent = favourited ? '🌟' : '⭐';
                    if (labelEl) labelEl.textContent = favourited ? 'Favourited' : 'Favourite';
                });
                this.showNotification(favourited ? '⭐ Added playlist to Favourites!' : 'Removed playlist from Favourites', 'success');
            } else {
                this.showNotification(data.error || 'Failed to favourite playlist', 'error');
            }
        } catch (err) {
            console.error('Error favouriting playlist:', err);
            this.showNotification('Failed to favourite playlist', 'error');
        } finally {
            if (triggerBtn) triggerBtn.disabled = false;
        }
    }

    sharePlaylist(playlistId, triggerBtn = null) {
        if (!playlistId) return;
        const url = `${window.location.origin}/playlists/${playlistId}`;
        const name = triggerBtn?.dataset?.playlistName || 'Playlist';
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(url).then(() => {
                this.showNotification(`🔗 Share link for "${name}" copied to clipboard!`, 'success');
            }).catch(() => {
                prompt('Copy playlist link:', url);
            });
        } else {
            prompt('Copy playlist link:', url);
        }
    }

    async createPlaylist() {
        const nameInput = document.getElementById('playlistName');
        const descriptionInput = document.getElementById('playlistDescription');
        const publicCheckbox = document.getElementById('playlistPublic');
        
        const name = nameInput.value.trim();
        const description = descriptionInput.value.trim();
        const isPublic = publicCheckbox.checked;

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
                    description: description,
                    is_public: isPublic
                })
            });

            if (response.ok) {
                this.closeModal('createPlaylistModal');
                nameInput.value = '';
                descriptionInput.value = '';
                publicCheckbox.checked = false;
                const limitWarning = document.getElementById('playlistLimitWarning');
                if (limitWarning) limitWarning.style.display = 'none';
                this.loadPlaylists({ refreshGrid: true });
                this.showNotification('Playlist created successfully!', 'success');
            } else {
                const error = await response.json();
                if (error.limit_reached || response.status === 403) {
                    const limitWarning = document.getElementById('playlistLimitWarning');
                    if (limitWarning) {
                        limitWarning.style.display = 'flex';
                    }
                }
                this.showNotification(error.error || 'Failed to create playlist', 'error');
            }
        } catch (error) {
            console.error('Error creating playlist:', error);
            this.showNotification('Failed to create playlist', 'error');
        }
    }

    openBuySlotModal() {
        const errBox = document.getElementById('buySlotErrorBox');
        if (errBox) {
            errBox.style.display = 'none';
            errBox.textContent = '';
        }
        this.showModal('buyPlaylistSlotModal');
    }

    async buyPlaylistPass() {
        const confirmBtn = document.getElementById('btnConfirmBuySlot');
        const errBox = document.getElementById('buySlotErrorBox');
        if (errBox) {
            errBox.style.display = 'none';
            errBox.textContent = '';
        }

        if (confirmBtn) {
            confirmBtn.disabled = true;
            confirmBtn.innerHTML = '<span>⏳ Processing Payment (0.2967 McCC)...</span>';
        }

        try {
            const response = await fetch('/api/economics/orders/pay-resource', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    sku: 'playlist-pass-1',
                    resource: 'mccc',
                    quantity: 1
                })
            });

            const data = await response.json();

            if (response.ok && data.success) {
                this.closeModal('buyPlaylistSlotModal');
                this.showNotification('💎 +1 Curator Playlist Slot unlocked for 0.2967 McCC!', 'success');

                // Update UI balances & limits dynamically
                if (data.spent && typeof data.spent.balance_after === 'number') {
                    const mcccDisplay = document.getElementById('userMcccBalanceDisplay');
                    if (mcccDisplay) {
                        mcccDisplay.textContent = data.spent.balance_after.toFixed(4) + ' McCC';
                    }
                }

                // Hide limit warning if active
                const limitWarning = document.getElementById('playlistLimitWarning');
                if (limitWarning) {
                    limitWarning.style.display = 'none';
                }

                // Refresh page so server re-computes all counters and limits
                setTimeout(() => {
                    window.location.reload();
                }, 900);
            } else {
                const errMsg = data.error || (data.message || 'Failed to purchase playlist slot');
                if (errBox) {
                    errBox.textContent = '⚠️ ' + errMsg;
                    errBox.style.display = 'block';
                }
                this.showNotification(errMsg, 'error');
            }
        } catch (err) {
            console.error('Error purchasing playlist pass:', err);
            if (errBox) {
                errBox.textContent = '⚠️ Network error during payment processing.';
                errBox.style.display = 'block';
            }
            this.showNotification('Failed to process payment.', 'error');
        } finally {
            if (confirmBtn) {
                confirmBtn.disabled = false;
                confirmBtn.innerHTML = '<span>✓ Confirm &amp; Unlock for 0.2967 McCC</span>';
            }
        }
    }

    setActivePlaylistUI(playlistId, mode = 'normal') {
        document.querySelectorAll('.playlist-card').forEach(card => {
            const isTarget = Number(card.dataset.playlistId) === Number(playlistId);
            card.classList.toggle('active', isTarget);
        });
        document.querySelectorAll('.btn-action.btn-play, .btn-action.btn-shuffle').forEach(btn => {
            const isTarget = Number(btn.dataset.playlistId) === Number(playlistId) && (btn.dataset.mode || 'normal') === mode;
            btn.classList.toggle('is-playing', isTarget);
            btn.setAttribute('aria-pressed', isTarget ? 'true' : 'false');
        });
        const selectEl = document.getElementById('sidebarPlaylistSelect');
        if (selectEl && playlistId) {
            selectEl.value = String(playlistId);
        }
    }

    syncFromGlobalPlayer(detail) {
        if (!detail) return;
        const { track, isPlaying, playlistId, queue, currentTime, duration } = detail;
        if (playlistId && Number(this.currentPlaylistId) !== Number(playlistId)) {
            this.currentPlaylistId = Number(playlistId);
        }
        if (playlistId && Array.isArray(queue) && queue.length > 0 && (!this.currentPlaylist || this.currentPlaylist.length === 0)) {
            this.currentPlaylist = queue;
            this.updateSidebarTrackList();
        }
        this.isPlaying = Boolean(isPlaying);
        this.currentTrackId = track?.id || this.currentTrackId;
        if (track && (playlistId || this.currentPlaylistId)) {
            this.updateNowPlaying(track);
            this.setActivePlaylistUI(this.currentPlaylistId || playlistId, this.playMode === 'shuffle' ? 'shuffle' : 'normal');
            document.querySelectorAll('.sidebar-track-item').forEach(el => {
                el.classList.toggle('active', String(el.getAttribute('data-track-id')) === String(track.id));
            });
        }
        if (!this.isPlaying) {
            document.querySelectorAll('.playlist-actions .is-playing').forEach(btn => btn.classList.remove('is-playing'));
        }
        const nowPlayingCard = document.querySelector('.now-playing');
        if (nowPlayingCard) nowPlayingCard.classList.toggle('is-playing', this.isPlaying);
        this.updatePlayPauseButton();

        const curEl = document.getElementById('trackCurrentTime');
        const durEl = document.getElementById('trackTotalTime');
        const fillEl = document.getElementById('playlistProgressFill');
        if (curEl && Number.isFinite(currentTime)) curEl.textContent = this.formatDuration(currentTime);
        if (durEl && Number.isFinite(duration) && duration > 0) durEl.textContent = this.formatDuration(duration);
        if (fillEl && Number.isFinite(duration) && duration > 0) {
            fillEl.style.width = `${Math.min(100, ((currentTime || 0) / duration) * 100)}%`;
        }
    }

    async playPlaylist(playlistId, mode = 'normal', triggerBtn = null) {
        if (!playlistId) return;
        if (triggerBtn) {
            triggerBtn.classList.add('is-busy');
            triggerBtn.disabled = true;
        }
        try {
            const response = await fetch(`/playlists/${playlistId}/tracks`, {
                headers: {
                    'Accept': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
            const data = await response.json();
            if (data && data.id) {
                this.setPlaylistMeta(data);
                if (typeof data.hit_count === 'number') {
                    document.querySelectorAll(`[data-playlist-views="${playlistId}"]`).forEach(el => {
                        el.textContent = el.classList.contains('pl-kpi-value') ? `${data.hit_count} Views` : data.hit_count;
                    });
                }
            }
            const tracks = this.extractTracksArray(data);

            if (response.ok && tracks.length > 0) {
                this.currentPlaylist = tracks;
                this.currentPlaylistId = playlistId;
                this.playMode = mode;
                this.resetSessionInteractions();

                if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.playPlaylist === 'function') {
                    if (this.audio && !this.audio.paused) {
                        try { this.audio.pause(); } catch (e) {}
                    }
                    await window.MCGlobalPlayer.playPlaylist(playlistId, {
                        shuffle: mode === 'shuffle',
                        tracks: tracks,
                        openWindow: true
                    });
                    const gpState = window.MCGlobalPlayer.getState?.();
                    if (gpState?.queue?.length) {
                        this.currentPlaylist = gpState.queue;
                        this.currentTrackIndex = gpState.queueIndex || 0;
                        this.currentTrackId = gpState.currentTrack?.id || tracks[0].id;
                    }
                    this.updateSidebarTrackList();
                    this.setActivePlaylistUI(playlistId, mode);
                    this.showNotification(`Playing ${data?.name ? `"${data.name}"` : 'playlist'} in ${mode} mode`, 'success');
                } else {
                    if (mode === 'shuffle') {
                        this.shufflePlaylist();
                    } else {
                        this.currentTrackIndex = 0;
                    }
                    this.setActivePlaylistUI(playlistId, mode);
                    await this.playCurrentTrack();
                    this.showNotification(`Playing ${data?.name ? `"${data.name}"` : 'playlist'} in ${mode} mode`, 'success');
                }
            } else {
                this.showNotification('Playlist is empty — add tracks to start playing', 'warning');
            }
        } catch (error) {
            console.error('Error playing playlist:', error);
            this.showNotification('Failed to play playlist', 'error');
        } finally {
            if (triggerBtn) {
                triggerBtn.classList.remove('is-busy');
                triggerBtn.disabled = false;
            }
        }
    }

    async playCurrentTrack() {
        if (!this.currentPlaylist || this.currentPlaylist.length === 0) return;
        const track = this.currentPlaylist[this.currentTrackIndex];

        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.setQueue === 'function') {
            if (this.audio && !this.audio.paused) {
                try { this.audio.pause(); } catch (e) {}
            }
            window.MCGlobalPlayer.setQueue(this.currentPlaylist, this.currentTrackIndex, this.currentPlaylistId, true, true);
            this.isPlaying = true;
            this.currentTrackId = track.id;
            this.updateNowPlaying(track);
            this.updateSidebarTrackList();
            this.updatePlayPauseButton();
            return;
        }
        
        // Commit remaining time of previous track before starting new one
        if (this.currentTrackId && this.audio) {
            await this.commitPlaylistPlaytime(true);
        }
        this.lastCommittedPlaytime = 0;

        this.updateNowPlaying(track);
        this.updateSidebarTrackList();
        this.updatePlayPauseButton();
        
        this.isPlaying = true;
        this.currentTrackId = track.id;
        this.currentTrackStartTime = Date.now();

        // Fallback audio playback integration
        if (this.audio) {
            if (window.MCLibraryPlayer && typeof window.MCLibraryPlayer.pause === 'function') {
                try { window.MCLibraryPlayer.pause(); } catch (e) {}
            }

            const src = track.audio_url || (track.audio_filename ? `/static/uploads/${track.audio_filename}` : (track.audioSrc || ''));
            if (src) {
                const fullSrc = src.startsWith('http') || src.startsWith('/') ? src : `/static/uploads/${src}`;
                if (this.audio.src !== fullSrc && this.audio.src !== window.location.origin + fullSrc) {
                    this.audio.src = fullSrc;
                }
                this.audio.play().catch(e => console.warn('Audio play prevented:', e));
            }
        }
        const nowPlayingCard = document.querySelector('.now-playing');
        if (nowPlayingCard) nowPlayingCard.classList.add('is-playing');
    }

    updateNowPlaying(track) {
        const titleElement = document.getElementById('currentTrackTitle');
        const artistElement = document.getElementById('currentTrackArtist');
        const imageElement = document.getElementById('currentTrackImage');

        if (titleElement) titleElement.textContent = track.title || 'Unknown Track';
        if (artistElement) artistElement.textContent = track.artistname || 'Unknown Artist';
        
        // Update artwork if track has image_url or cover_art
        if (imageElement) {
            if (track.image_url) {
                imageElement.src = track.image_url;
            } else if (track.cover_art) {
                imageElement.src = track.cover_art;
            }
        }
        
        // Track interactions for this track
        this.trackTrackInteractions(track.id);
    }

    trackTrackInteractions(trackId) {
        // Only track interactions if we have a current playlist session
        if (!this.currentPlaylistId) {
            console.log('No current playlist session, skipping interaction tracking');
            return;
        }
        
        // Start a new playlist session if not already tracking
        if (!this.currentPlaylistSession) {
            this.currentPlaylistSession = {
                playlistId: this.currentPlaylistId,
                startTime: Date.now(),
                tracks: []
            };
        }
        
        // Add track to current session if not already added
        if (!this.currentPlaylistSession.tracks.find(t => t.id === trackId)) {
            this.currentPlaylistSession.tracks.push({
                id: trackId,
                startTime: Date.now()
            });
        }
        
        // Fetch track interactions from server
        this.fetchTrackInteractions(trackId);
    }

    async fetchTrackInteractions(trackId) {
        try {
            const response = await fetch(`/tracks/${trackId}/interactions`);
            
            if (response.ok) {
                const interactions = await response.json();
                if (interactions) {
                    this.updateSessionInteractions(interactions);
                }
            } else if (response.status === 404) {
                // Endpoint doesn't exist yet, create mock data
                console.log('Track interactions endpoint not found, using mock data');
                const mockInteractions = {
                    trackId: trackId,
                    fuel: { delta: Math.random() * 2 - 1 }, // Random between -1 and 1
                    gas: { delta: Math.random() * 2 - 1 },
                    mcc: { delta: Math.random() * 2 - 1 }
                };
                this.updateSessionInteractions(mockInteractions);
            } else {
                console.error('Error fetching track interactions:', response.status);
            }
        } catch (error) {
            console.error('Error fetching track interactions:', error);
        }
    }

    updateSessionInteractions(interactions) {
        // Update session interaction tracking
        if (interactions.fuel) {
            this.sessionInteractions.fuel.delta += interactions.fuel.delta || 0;
            this.sessionInteractions.fuel.interactions.push({
                trackId: interactions.trackId,
                delta: interactions.fuel.delta,
                timestamp: Date.now()
            });
        }
        
        if (interactions.gas) {
            this.sessionInteractions.gas.delta += interactions.gas.delta || 0;
            this.sessionInteractions.gas.interactions.push({
                trackId: interactions.trackId,
                delta: interactions.gas.delta,
                timestamp: Date.now()
            });
        }
        
        if (interactions.mcc) {
            this.sessionInteractions.mcc.delta += interactions.mcc.delta || 0;
            this.sessionInteractions.mcc.interactions.push({
                trackId: interactions.trackId,
                delta: interactions.mcc.delta,
                timestamp: Date.now()
            });
        }
        
        // Update UI
        this.updateInteractionDisplay();
    }

    updateInteractionDisplay() {
        // Update FUEL display
        const fuelDelta = document.getElementById('fuelDelta');
        const fuelStatus = document.getElementById('fuelStatus');
        if (fuelDelta) fuelDelta.textContent = this.sessionInteractions.fuel.delta.toFixed(2);
        if (fuelStatus) {
            fuelStatus.textContent = this.getStatusText(this.sessionInteractions.fuel.delta);
            fuelStatus.className = `stat-status ${this.getStatusClass(this.sessionInteractions.fuel.delta)}`;
        }
        
        // Update GAS display
        const gasDelta = document.getElementById('gasDelta');
        const gasStatus = document.getElementById('gasStatus');
        if (gasDelta) gasDelta.textContent = this.sessionInteractions.gas.delta.toFixed(2);
        if (gasStatus) {
            gasStatus.textContent = this.getStatusText(this.sessionInteractions.gas.delta);
            gasStatus.className = `stat-status ${this.getStatusClass(this.sessionInteractions.gas.delta)}`;
        }
        
        // Update McCC display
        const mccDelta = document.getElementById('mccDelta');
        const mccStatus = document.getElementById('mccStatus');
        if (mccDelta) mccDelta.textContent = this.sessionInteractions.mcc.delta.toFixed(2);
        if (mccStatus) {
            mccStatus.textContent = this.getStatusText(this.sessionInteractions.mcc.delta);
            mccStatus.className = `stat-status ${this.getStatusClass(this.sessionInteractions.mcc.delta)}`;
        }
    }

    getStatusText(delta) {
        if (delta > 0) return 'positive';
        if (delta < 0) return 'negative';
        return 'neutral';
    }

    getStatusClass(delta) {
        if (delta > 0) return 'positive';
        if (delta < 0) return 'negative';
        return 'neutral';
    }

    resetSessionInteractions() {
        this.sessionInteractions = {
            fuel: { delta: 0, interactions: [] },
            gas: { delta: 0, interactions: [] },
            mcc: { delta: 0, interactions: [] }
        };
        this.currentPlaylistSession = null;
        this.updateInteractionDisplay();
    }

    // Playback Control Functions
    togglePlayback() {
        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.togglePlay === 'function') {
            window.MCGlobalPlayer.togglePlay();
            return;
        }
        if (this.isPlaying) {
            this.pausePlayback();
        } else {
            this.resumePlayback();
        }
    }

    pausePlayback() {
        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.pause === 'function') {
            window.MCGlobalPlayer.pause();
        }
        this.isPlaying = false;
        if (this.audio && !this.audio.paused) {
            this.audio.pause();
            this.commitPlaylistPlaytime(false);
        }
        const nowPlayingCard = document.querySelector('.now-playing');
        if (nowPlayingCard) nowPlayingCard.classList.remove('is-playing');
        this.updatePlayPauseButton();
        this.showNotification('Playback paused', 'info');
    }

    async commitPlaylistPlaytime(endTrack = false) {
        if (!this.currentTrackId || !this.audio) return;
        const cur = this.audio.currentTime || 0;
        const last = this.lastCommittedPlaytime || 0;
        const delta = cur - last;
        if (delta <= 0) return;

        this.lastCommittedPlaytime = cur;
        try {
            const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
            const res = await fetch(`/track/${this.currentTrackId}/playtime`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken
                },
                body: JSON.stringify({
                    current_playtime: delta,
                    playlist_id: this.currentPlaylistId,
                    end_track: endTrack,
                    browser_id: playlistBrowserId()
                })
            });
            if (res.ok) {
                const data = await res.json();
                if (data && data.lease_rejected) {
                    // Another identified device holds the playback lease; do not
                    // advance past this chunk, retry it next tick instead.
                    this.lastCommittedPlaytime = last;
                    return;
                }
                if (data && data.rewards && data.rewards.playlist_owner) {
                    const po = data.rewards.playlist_owner;
                    console.log(`📻 Playlist curator fee (3%): shared with ${po.username}`);
                    if (endTrack && window.showToast) {
                        window.showToast(`📻 3% curator fee shared with ${po.username}`, 'info');
                    }
                }
            }
        } catch (e) {
            // Roll back so the unsent chunk is retried rather than silently lost.
            this.lastCommittedPlaytime = last;
            console.warn('Failed to commit playlist playtime:', e);
        }
    }

    resumePlayback() {
        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.togglePlay === 'function') {
            if (!window.MCGlobalPlayer.isPlaying) {
                window.MCGlobalPlayer.togglePlay();
            }
            return;
        }
        if (!this.currentTrackId) {
            const firstItem = document.querySelector('.sidebar-track-item');
            if (firstItem) {
                const tid = parseInt(firstItem.getAttribute('data-track-id'));
                if (tid) {
                    this.selectSidebarTrack(tid);
                    return;
                }
            }
            this.showNotification('No track selected', 'warning');
            return;
        }
        
        this.isPlaying = true;
        if (this.audio) this.audio.play().catch(e => console.warn('Play prevented:', e));
        const nowPlayingCard = document.querySelector('.now-playing');
        if (nowPlayingCard) nowPlayingCard.classList.add('is-playing');
        this.updatePlayPauseButton();
        this.showNotification('Playback resumed', 'info');
    }

    updatePlayPauseButton() {
        const playPauseBtn = document.getElementById('playPauseBtn');
        if (playPauseBtn) {
            if (this.isPlaying) {
                playPauseBtn.textContent = '⏸️';
                playPauseBtn.classList.add('playing');
            } else {
                playPauseBtn.textContent = '▶️';
                playPauseBtn.classList.remove('playing');
            }
        }
    }

    playPreviousTrack() {
        if (window.MCGlobalPlayer && window.MCGlobalPlayer.queue?.length > 0 && typeof window.MCGlobalPlayer.prevTrack === 'function') {
            window.MCGlobalPlayer.prevTrack();
            return;
        }
        if (!this.currentPlaylist || this.currentPlaylist.length === 0) {
            this.showNotification('No playlist loaded', 'warning');
            return;
        }

        if (this.currentTrackIndex > 0) {
            this.currentTrackIndex--;
        } else {
            // Loop to last track
            this.currentTrackIndex = this.currentPlaylist.length - 1;
        }

        this.playCurrentTrack();
    }

    playNextTrack() {
        if (window.MCGlobalPlayer && window.MCGlobalPlayer.queue?.length > 0 && typeof window.MCGlobalPlayer.nextTrack === 'function') {
            window.MCGlobalPlayer.nextTrack();
            return;
        }
        if (!this.currentPlaylist || this.currentPlaylist.length === 0) {
            this.showNotification('No playlist loaded', 'warning');
            return;
        }

        if (this.currentTrackIndex < this.currentPlaylist.length - 1) {
            this.currentTrackIndex++;
        } else {
            // Loop to first track
            this.currentTrackIndex = 0;
        }

        this.playCurrentTrack();
    }

    selectSidebarTrack(trackId) {
        if (!this.currentPlaylist || this.currentPlaylist.length === 0) {
            const item = document.querySelector(`.sidebar-track-item[data-track-id="${trackId}"]`);
            if (item) {
                const title = item.getAttribute('data-title');
                const artist = item.getAttribute('data-artist');
                const src = item.getAttribute('data-audio-src');
                const artwork = item.getAttribute('data-artwork');
                const sidebarTrack = { id: trackId, title, artistname: artist, audio_filename: null, audio_url: src, cover_art: artwork };
                if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.playTrack === 'function' && src) {
                    const activeId = this.currentPlaylistId || Number(document.getElementById('sidebarPlaylistSelect')?.value) || null;
                    window.MCGlobalPlayer.playTrack(sidebarTrack, true, activeId);
                    this.isPlaying = true;
                    this.currentTrackId = trackId;
                    this.updateNowPlaying(sidebarTrack);
                } else if (this.audio && src) {
                    this.updateNowPlaying(sidebarTrack);
                    this.audio.src = src;
                    this.audio.play().catch(e => console.warn('Play prevented:', e));
                    this.isPlaying = true;
                    this.updatePlayPauseButton();
                    const nowPlayingCard = document.querySelector('.now-playing');
                    if (nowPlayingCard) nowPlayingCard.classList.add('is-playing');
                }
                document.querySelectorAll('.sidebar-track-item').forEach(el => el.classList.remove('active'));
                item.classList.add('active');
                return;
            }
            this.showNotification('No playlist loaded', 'warning');
            return;
        }

        // Find track index in playlist
        const trackIndex = this.currentPlaylist.findIndex(track => Number(track.id) === Number(trackId));
        if (trackIndex !== -1) {
            this.currentTrackIndex = trackIndex;
            this.playCurrentTrack();
        } else {
            this.showNotification('Track not found in current playlist', 'error');
        }
    }

    updateSidebarTrackList() {
        const trackList = document.getElementById('sidebarTrackList');
        const queueCount = document.getElementById('sidebarQueueCount');
        if (!trackList || !this.currentPlaylist) {
            if (trackList) {
                trackList.innerHTML = '<div class="no-tracks">No playlist selected</div>';
            }
            return;
        }

        if (queueCount) {
            queueCount.textContent = `${this.currentPlaylist.length} tracks`;
        }

        const tracksHTML = this.currentPlaylist.map((track, index) => `
            <div class="sidebar-track-item ${track.id === this.currentTrackId ? 'active' : ''}" 
                 data-action="select-sidebar-track" 
                 data-track-id="${track.id}">
                <span class="st-num">#${String(index + 1).padStart(2, '0')}</span>
                <div class="st-info">
                    <div class="st-title">${track.title || 'Untitled'}</div>
                    <div class="st-artist">${track.artistname || 'Unknown'}</div>
                </div>
                <span class="st-dur">${track.duration || '0:00'}</span>
            </div>
        `).join('');

        trackList.innerHTML = tracksHTML;
        trackList.querySelectorAll('.st-info').forEach((info, index) => {
            const { genre, classification } = this.currentPlaylist[index];
            if (!genre) return;
            const label = document.createElement('div');
            label.className = 'st-genre';
            label.textContent = [genre, classification?.subgenre, classification?.third_subgenre]
                .filter(Boolean).join(' - ');
            info.appendChild(label);
        });
    }

    // Playlist Selector Functions
    async loadSelectedPlaylist() {
        const selectElement = document.getElementById('sidebarPlaylistSelect');
        const playlistId = selectElement ? selectElement.value : '';

        if (!playlistId) {
            this.showNotification('Please select a playlist', 'warning');
            return;
        }

        // Load playlist tracks into sidebar (but don't auto-play)
        try {
            const response = await fetch(`/playlists/${playlistId}/tracks`, {
                headers: {
                    'Accept': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
            const data = await response.json();
            const tracks = this.extractTracksArray(data);

            if (response.ok && tracks.length > 0) {
                this.currentPlaylist = tracks;
                this.currentPlaylistId = parseInt(playlistId, 10);
                this.currentTrackIndex = 0;
                this.updateSidebarTrackList();
                this.showNotification(`Loaded ${tracks.length} tracks from playlist`, 'success');

                // Reset session interactions for new playlist
                this.resetSessionInteractions();
            } else {
                this.showNotification('Playlist is empty — add tracks first', 'warning');
            }
        } catch (error) {
            console.error('Error loading playlist:', error);
            this.showNotification('Failed to load playlist', 'error');
        }
    }

    updateSidebarPlaylistSelector(playlists) {
        const selectElement = document.getElementById('sidebarPlaylistSelect');
        if (!selectElement) return;

        const selectedId = String(this.currentPlaylistId || window.currentPlaylistId || selectElement.value || '');

        // Clear existing options except the first one
        selectElement.innerHTML = '<option value="">Select a playlist...</option>';

        // Add playlist options
        playlists.forEach(playlist => {
            const option = document.createElement('option');
            option.value = playlist.id;
            const count = Number(playlist.tracks_count || 0);
            option.textContent = `${playlist.name} (${count} tracks)`;
            if (selectedId && String(playlist.id) === selectedId) {
                option.selected = true;
            }
            selectElement.appendChild(option);
        });
    }

    async editPlaylist(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}`, {
                headers: {
                    'Accept': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
            const playlist = await response.json();

            if (response.ok) {
                this.setPlaylistMeta(playlist);
                if (playlist.is_owner === false || !this.isPlaylistOwner(playlistId)) {
                    this.showNotification('Only the playlist owner can edit this playlist', 'error');
                    return;
                }
                // Populate edit modal with playlist data
                const nameInput = document.getElementById('editPlaylistName');
                const descriptionInput = document.getElementById('editPlaylistDescription');
                const publicCheckbox = document.getElementById('editPlaylistPublic');

                if (nameInput) nameInput.value = playlist.name || '';
                if (descriptionInput) descriptionInput.value = playlist.description || '';
                if (publicCheckbox) publicCheckbox.checked = playlist.is_public || false;

                this.currentEditPlaylistId = playlistId;
                this.showModal('editPlaylistModal');
            } else {
                this.showNotification('Failed to load playlist data', 'error');
            }
        } catch (error) {
            console.error('Error loading playlist for edit:', error);
            this.showNotification('Failed to load playlist data', 'error');
        }
    }

    async updatePlaylist() {
        const nameInput = document.getElementById('editPlaylistName');
        const descriptionInput = document.getElementById('editPlaylistDescription');
        const publicCheckbox = document.getElementById('editPlaylistPublic');
        
        const name = nameInput.value.trim();
        const description = descriptionInput.value.trim();
        const isPublic = publicCheckbox.checked;

        if (!name) {
            this.showNotification('Please enter a playlist name', 'error');
            return;
        }

        try {
            const response = await fetch(`/playlists/${this.currentEditPlaylistId}`, {
                method: 'PUT',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    name: name,
                    description: description,
                    is_public: isPublic
                })
            });

            if (response.ok) {
                this.closeModal('editPlaylistModal');
                const singleTitle = document.getElementById('singlePlaylistName');
                const singleDesc = document.getElementById('singlePlaylistDesc');
                if (singleTitle) singleTitle.textContent = name;
                if (singleDesc) singleDesc.textContent = description || 'Curated on-chain playlist • Stream tracks to generate LIA and curator rewards.';
                const card = document.querySelector(`.playlist-card[data-playlist-id="${this.currentEditPlaylistId}"]`);
                if (card) {
                    const titleEl = card.querySelector('.playlist-name a') || card.querySelector('.playlist-name');
                    const descEl = card.querySelector('.playlist-description');
                    const delBtn = card.querySelector('.btn-delete');
                    if (titleEl) titleEl.textContent = name;
                    if (descEl) descEl.textContent = description || 'Curated on-chain playlist • Ready for streaming and LIA rewards.';
                    if (delBtn) {
                        delBtn.dataset.playlistName = name;
                        delBtn.setAttribute('aria-label', `Delete Playlist ${name}`);
                    }
                    card.setAttribute('data-playlist-name', name.toLowerCase());
                }
                if (document.querySelector('.playlists-grid')) {
                    this.loadPlaylists({ refreshGrid: !card });
                }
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

    async viewPlaylistTracks(playlistId) {
        try {
            const response = await fetch(`/playlists/${playlistId}/tracks`, {
                headers: {
                    'Accept': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
            const data = await response.json();
            if (data && data.id) {
                this.setPlaylistMeta(data);
                if (typeof data.hit_count === 'number') {
                    document.querySelectorAll(`[data-playlist-views="${playlistId}"]`).forEach(el => {
                        el.textContent = el.classList.contains('pl-kpi-value') ? `${data.hit_count} Views` : data.hit_count;
                    });
                }
            }
            const tracks = this.extractTracksArray(data);
            const canEdit = data?.is_owner !== undefined ? Boolean(data.is_owner) : this.isPlaylistOwner(playlistId);

            if (response.ok) {
                this.showTracksModal(playlistId, tracks, canEdit);
            } else {
                this.showNotification('Failed to load playlist tracks', 'error');
            }
        } catch (error) {
            console.error('Error loading playlist tracks:', error);
            this.showNotification('Failed to load playlist tracks', 'error');
        }
    }

    showTracksModal(playlistId, tracks, isOwner = undefined) {
        const modal = document.getElementById('viewTracksModal');
        const content = document.getElementById('viewTracksContent');

        if (!modal || !content) return;

        this.modalPlaylistId = playlistId;
        this.modalTracks = tracks;
        const canEdit = isOwner !== undefined ? Boolean(isOwner) : this.isPlaylistOwner(playlistId);

        const tracksHTML = tracks.length > 0 ? tracks.map(track => `
            <div class="track-item">
                <div class="track-info">
                    <div class="track-title">${this.escapeHtml(track.title)}</div>
                    <div class="track-artist">${this.escapeHtml(track.artistname || '')}</div>
                    <div class="track-duration">${this.escapeHtml(track.duration || '0:00')}</div>
                </div>
                <div class="track-actions">
                    <button type="button" class="play-track-btn" data-action="play-track" data-track-id="${track.id}">
                        ▶️ Play
                    </button>
                    ${canEdit ? `<button type="button" class="remove-track-btn" data-action="remove-track-from-playlist" data-playlist-id="${playlistId}" data-track-id="${track.id}">
                        🗑️ Remove
                    </button>` : ''}
                </div>
            </div>
        `).join('') : '<div class="no-tracks">No tracks in this playlist</div>';

        content.innerHTML = tracksHTML;
        this.showModal('viewTracksModal');
    }

    async removeTrackFromPlaylist(playlistId, trackId) {
        if (!this.isPlaylistOwner(playlistId)) {
            this.showNotification('Only the playlist owner can remove tracks', 'error');
            return;
        }
        if (!confirm('Are you sure you want to remove this track from the playlist?')) return;

        try {
            const response = await fetch(`/playlists/${playlistId}/tracks/${trackId}`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                this.showNotification('Track removed from playlist', 'success');
                const singleRow = document.querySelector(`.single-pl-track-row[data-track-id="${trackId}"]`);
                if (singleRow) {
                    singleRow.remove();
                    const remainingSingle = document.querySelectorAll('.single-pl-track-row').length;
                    document.querySelectorAll('.single-playlist-hero .track-count-pill, .single-playlist-shell .deck-count-pill').forEach(el => {
                        el.textContent = `${remainingSingle} tracks`;
                    });
                }
                const remainingCount = Array.isArray(this.modalTracks)
                    ? Math.max(0, this.modalTracks.length - 1)
                    : null;
                if (remainingCount !== null) {
                    const countPill = document.querySelector(`.playlist-card[data-playlist-id="${playlistId}"] .track-count-pill`);
                    if (countPill) {
                        countPill.textContent = `${remainingCount} tracks`;
                    }
                }
                if (document.getElementById('viewTracksModal')?.classList.contains('is-open')) {
                    this.viewPlaylistTracks(playlistId); // Refresh the tracks list
                }
            } else {
                const error = await response.json();
                this.showNotification(error.error || 'Failed to remove track', 'error');
            }
        } catch (error) {
            console.error('Error removing track:', error);
            this.showNotification('Failed to remove track', 'error');
        }
    }

    closeViewTracksModal() {
        this.closeModal('viewTracksModal');
    }

    async playTrack(trackId) {
        if (Array.isArray(this.modalTracks) && this.modalTracks.length > 0) {
            const idx = this.modalTracks.findIndex(t => Number(t.id) === Number(trackId));
            if (idx !== -1) {
                this.currentPlaylist = this.modalTracks;
                this.currentPlaylistId = this.modalPlaylistId;
                this.currentTrackIndex = idx;
                this.resetSessionInteractions();
                this.setActivePlaylistUI(this.modalPlaylistId, 'normal');
                await this.playCurrentTrack();
                this.showNotification(`Now playing: ${this.modalTracks[idx].title}`, 'success');
                return;
            }
        }
        this.selectSidebarTrack(trackId);
    }

    async deletePlaylist(playlistId, triggerBtn = null) {
        if (!playlistId) return;
        if (!this.isPlaylistOwner(playlistId)) {
            this.showNotification('Only the playlist owner can delete this playlist', 'error');
            return;
        }
        const card = document.querySelector(`.playlist-card[data-playlist-id="${playlistId}"]`);
        const playlistName = triggerBtn?.dataset?.playlistName
            || card?.querySelector('.playlist-name')?.textContent?.trim()
            || 'this playlist';
        if (!confirm(`Are you sure you want to delete "${playlistName}"?`)) return;

        if (triggerBtn) {
            triggerBtn.classList.add('is-busy');
            triggerBtn.disabled = true;
        }

        try {
            const response = await fetch(`/playlists/${playlistId}`, {
                method: 'DELETE',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            if (response.ok) {
                if (Number(this.currentPlaylistId) === Number(playlistId)) {
                    if (window.MCGlobalPlayer && Number(window.MCGlobalPlayer.currentPlaylistId) === Number(playlistId)) {
                        window.MCGlobalPlayer.pause?.();
                    }
                    if (this.audio) this.audio.pause();
                    this.isPlaying = false;
                    this.currentPlaylist = null;
                    this.currentPlaylistId = null;
                    this.updatePlayPauseButton();
                }
                if (card) card.remove();
                if (document.querySelector('.single-playlist-shell')) {
                    this.showNotification(`Deleted "${playlistName}"`, 'success');
                    setTimeout(() => {
                        window.location.href = '/playlists';
                    }, 800);
                    return;
                }
                const remainingCards = document.querySelectorAll('.playlists-grid .playlist-card').length;
                if (remainingCards === 0) {
                    window.location.reload();
                    return;
                }
                this.loadPlaylists({ refreshGrid: false });
                this.showNotification(`Deleted "${playlistName}"`, 'success');
            } else {
                let error;
                try {
                    error = await response.json();
                } catch (e) {
                    error = { error: 'Failed to delete playlist' };
                }
                this.showNotification(error.error || 'Failed to delete playlist', 'error');
            }
        } catch (error) {
            console.error('Error deleting playlist:', error);
            this.showNotification('Failed to delete playlist', 'error');
        } finally {
            if (triggerBtn) {
                triggerBtn.classList.remove('is-busy');
                triggerBtn.disabled = false;
            }
        }
    }

    // Utility functions
    getCSRFToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    shuffleArray(array) {
        for (let i = array.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [array[i], array[j]] = [array[j], array[i]];
        }
    }

    // Toast notification system
    showToast(message, type = 'info') {
        const toastContainer = document.getElementById('toastContainer');
        if (!toastContainer) return;

        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;

        toastContainer.appendChild(toast);

        // Auto remove after 4 seconds
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 4000);
    }

    // Track search functionality
    async searchTracks() {
        const searchInput = document.getElementById('trackSearch');
        const searchResults = document.getElementById('searchResults');
        const query = searchInput.value.trim();

        if (!query) {
            searchResults.innerHTML = '<div class="loading">Please enter a search term...</div>';
            return;
        }

        searchResults.innerHTML = '<div class="loading">🔍 Searching tracks...</div>';

        try {
            const response = await fetch(`/tracks/search?q=${encodeURIComponent(query)}`);
            const tracks = await response.json();

            if (response.ok && tracks.length > 0) {
                this.renderSearchResults(tracks);
            } else {
                searchResults.innerHTML = '<div class="no-results">No tracks found. Try different keywords!</div>';
            }
        } catch (error) {
            console.error('Error searching tracks:', error);
            searchResults.innerHTML = '<div class="error">❌ Error searching tracks</div>';
        }
    }

    renderSearchResults(tracks) {
        const searchResults = document.getElementById('searchResults');
        const selectedTracks = this.selectedTracks || new Set();
        this.currentSearchResults = tracks;

        const resultsHTML = tracks.map(track => `
            <div class="track-result ${selectedTracks.has(track.id) ? 'selected' : ''}" data-track-id="${track.id}">
                <div class="track-info">
                    <div class="track-title">${track.title}</div>
                    <div class="track-artist">${track.artistname}</div>
                    <div class="track-duration">${track.duration}</div>
                </div>
                <button class="select-track-btn" data-action="toggle-track-selection" data-track-id="${track.id}" data-playlist-id="${this.currentPlaylistId}">
                    ${selectedTracks.has(track.id) ? '✅ Selected' : '➕ Add'}
                </button>
            </div>
        `).join('');

        searchResults.innerHTML = resultsHTML;
    }

    toggleTrackSelection(trackId) {
        if (!this.selectedTracks) {
            this.selectedTracks = new Set();
        }

        if (this.selectedTracks.has(trackId)) {
            this.selectedTracks.delete(trackId);
            this.showToast('Track removed from selection', 'info');
        } else {
            this.selectedTracks.add(trackId);
            this.showToast('Track added to selection', 'success');
        }

        this.updateSelectedTracksDisplay();
        this.renderSearchResults(this.currentSearchResults || []);
    }

    updateSelectedTracksDisplay() {
        const selectedCount = document.getElementById('selectedCount');
        const selectedTracksList = document.getElementById('selectedTracksList');

        if (selectedCount) {
            selectedCount.textContent = this.selectedTracks ? this.selectedTracks.size : 0;
        }

        if (selectedTracksList && this.selectedTracks && this.selectedTracks.size > 0) {
            // Get track info from current search results
            const tracksHTML = Array.from(this.selectedTracks).map(trackId => {
                const track = this.currentSearchResults?.find(t => t.id == trackId);
                if (track) {
                    return `
                        <div class="selected-track-item">
                            <span>${track.title} - ${track.artistname}</span>
                            <button class="remove-track-btn" data-action="toggle-track-selection" data-track-id="${trackId}" data-playlist-id="${this.currentPlaylistId}">❌</button>
                        </div>
                    `;
                }
                return '';
            }).filter(html => html).join('');

            selectedTracksList.innerHTML = tracksHTML;
        } else if (selectedTracksList) {
            selectedTracksList.innerHTML = '<div class="no-selected">No tracks selected</div>';
        }
    }

    async addSelectedTracks() {
        if (!this.selectedTracks || this.selectedTracks.size === 0) {
            this.showToast('Please select at least one track', 'error');
            return;
        }

        const playlistId = this.currentPlaylistId;
        if (!playlistId) {
            this.showToast('No playlist selected', 'error');
            return;
        }

        try {
            const response = await fetch(`/playlists/${playlistId}/tracks`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    track_ids: Array.from(this.selectedTracks)
                })
            });

            if (response.ok) {
                const result = await response.json();
                this.showToast(`Successfully added ${this.selectedTracks.size} tracks to playlist!`, 'success');
                
                // Reset selection
                this.selectedTracks.clear();
                this.updateSelectedTracksDisplay();
                
                // Close modal and refresh
                this.hideAddTracksModal();
                setTimeout(() => {
                    window.location.reload();
                }, 1500);
                
            } else {
                const error = await response.json();
                this.showToast(error.error || 'Failed to add tracks', 'error');
            }
        } catch (error) {
            console.error('Error adding tracks:', error);
            this.showToast('Failed to add tracks to playlist', 'error');
        }
    }

    openAddTracksModal(playlistId) {
        if (!this.isPlaylistOwner(playlistId)) {
            this.showNotification('Only the playlist owner can add tracks', 'error');
            return;
        }
        this.currentPlaylistId = playlistId;
        this.selectedTracks = new Set();
        this.currentSearchResults = [];
        
        const modal = document.getElementById('addTracksModal');
        if (modal) {
            this.showModal('addTracksModal');
            // Clear search
            const searchInput = document.getElementById('trackSearch');
            if (searchInput) searchInput.value = '';
            const searchResults = document.getElementById('searchResults');
            if (searchResults) searchResults.innerHTML = '<div class="loading">🔍 Search for tracks to add...</div>';
            this.updateSelectedTracksDisplay();
        }
    }

    hideAddTracksModal() {
        this.closeAddTracksModal();
    }

    // Override showNotification to use toast system
    showNotification(message, type = 'info') {
        this.showToast(message, type);
    }

    // Modal functions
    showModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.add('is-open');
            modal.style.display = 'flex';
        }
    }

    closeModal(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.remove('is-open');
            modal.style.display = 'none';
        }
    }

    closeAddTracksModal() {
        this.closeModal('addTracksModal');
        this.selectedTracks = null;
        this.currentSearchResults = null;
    }

    closeEditModal() {
        this.closeModal('editPlaylistModal');
    }

    hideLIAStatusModal() {
        this.closeModal('liaStatusModal');
    }

    // LIA Functions
    async showLIAStatus(playlistId) {
        const modal = document.getElementById('liaStatusModal');
        const content = document.getElementById('liaStatusContent');
        
        if (!modal || !content) return;
        
        // Show loading state
        content.innerHTML = `
            <div class="lia-loading">
                <div class="lia-loading-spinner"></div>
                <div>Loading LIA earnings status...</div>
            </div>
        `;
        
        this.showModal('liaStatusModal');
        
        try {
            const response = await fetch(`/playlists/${playlistId}/lia-status`);
            const data = await response.json();
            
            if (response.ok) {
                this.renderLIAStatus(data);
            } else {
                content.innerHTML = `
                    <div class="lia-no-earnings">
                        <div class="lia-no-earnings-icon">❌</div>
                        <h3>Error Loading LIA Status</h3>
                        <p>${data.error || 'Failed to load LIA status'}</p>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Error loading LIA status:', error);
            content.innerHTML = `
                <div class="lia-no-earnings">
                    <div class="lia-no-earnings-icon">⚠️</div>
                    <h3>Connection Error</h3>
                    <p>Failed to connect to server</p>
                </div>
            `;
        }
    }

    renderLIAStatus(data) {
        const content = document.getElementById('liaStatusContent');
        
        let html = '';
        
        // Current Window
        if (data.current_window) {
            const window = data.current_window;
            html += `
                <div class="lia-status-section">
                    <div class="lia-status-header">
                        <h3 class="lia-status-title">🎵 Current 13-Day Window</h3>
                        <span class="lia-status-period">
                            ${new Date(window.window_start).toLocaleDateString()} - 
                            ${new Date(window.window_end).toLocaleDateString()}
                        </span>
                    </div>
                    
                    <div class="lia-earnings-breakdown">
                        <div class="lia-earning-item">
                            <div class="lia-earning-label">MCCC</div>
                            <div class="lia-earning-value">${window.lia_accrued_mccc.toFixed(8)}</div>
                        </div>
                        <div class="lia-earning-item">
                            <div class="lia-earning-label">Fuel</div>
                            <div class="lia-earning-value">${window.lia_accrued_fuel.toFixed(4)}</div>
                        </div>
                        <div class="lia-earning-item">
                            <div class="lia-earning-label">Gas</div>
                            <div class="lia-earning-value">${window.lia_accrued_gas.toFixed(4)}</div>
                        </div>
                        <div class="lia-earning-item">
                            <div class="lia-earning-label">Points</div>
                            <div class="lia-earning-value">${window.lia_points.toFixed(0)}</div>
                        </div>
                    </div>
                    
                    <div class="lia-stats-grid">
                        <div class="lia-stat-item">
                            <span class="lia-stat-label">Interactions</span>
                            <span class="lia-stat-value">${window.interaction_count}</span>
                        </div>
                        <div class="lia-stat-item">
                            <span class="lia-stat-label">Tracks Played</span>
                            <span class="lia-stat-value">${window.tracks_played}</span>
                        </div>
                        <div class="lia-stat-item">
                            <span class="lia-stat-label">Total Seconds</span>
                            <span class="lia-stat-value">${window.total_playlist_seconds.toFixed(0)}</span>
                        </div>
                        <div class="lia-stat-item">
                            <span class="lia-stat-label">Status</span>
                            <span class="lia-stat-value">${window.is_claimed ? '✅ Claimed' : '⏳ Active'}</span>
                        </div>
                    </div>
                </div>
            `;
        }
        
        // Available to Claim
        if (data.available_to_claim && data.available_to_claim.length > 0) {
            html += '<div class="lia-claim-section">';
            data.available_to_claim.forEach(window => {
                const totalEarnings = parseFloat(window.lia_accrued_mccc || 0) + 
                                   parseFloat(window.lia_accrued_fuel || 0) + 
                                   parseFloat(window.lia_accrued_gas || 0);
                
                html += `
                    <div class="lia-status-section">
                        <div class="lia-status-header">
                            <h3 class="lia-status-title">🎁 Ready to Claim</h3>
                            <span class="lia-status-period">
                                ${new Date(window.window_start).toLocaleDateString()} - 
                                ${new Date(window.window_end).toLocaleDateString()}
                            </span>
                        </div>
                        
                        <div class="lia-earnings-breakdown">
                            <div class="lia-earning-item">
                                <div class="lia-earning-label">MCCC</div>
                                <div class="lia-earning-value">${window.lia_accrued_mccc.toFixed(8)}</div>
                            </div>
                            <div class="lia-earning-item">
                                <div class="lia-earning-label">Fuel</div>
                                <div class="lia-earning-value">${window.lia_accrued_fuel.toFixed(4)}</div>
                            </div>
                            <div class="lia-earning-item">
                                <div class="lia-earning-label">Gas</div>
                                <div class="lia-earning-value">${window.lia_accrued_gas.toFixed(4)}</div>
                            </div>
                            <div class="lia-earning-item">
                                <div class="lia-earning-label">Points</div>
                                <div class="lia-earning-value">${window.lia_points.toFixed(0)}</div>
                            </div>
                        </div>
                        
                        <button class="lia-claim-button" data-action="claim-lia" data-playlist-id="${data.playlist_id}" data-window-start="${window.window_start}">
                            🎁 Claim These Earnings
                        </button>
                    </div>
                `;
            });
            html += '</div>';
        }
        
        // Previous Windows
        if (data.previous_windows && data.previous_windows.length > 0) {
            html += `
                <div class="lia-status-section">
                    <h3 class="lia-status-title">📊 Previous Windows</h3>
                    ${data.previous_windows.map(window => `
                        <div class="lia-stat-item" style="margin-bottom: 10px;">
                            <span class="lia-stat-label">
                                ${new Date(window.window_start).toLocaleDateString()} - 
                                ${new Date(window.window_end).toLocaleDateString()}
                            </span>
                            <span class="lia-stat-value">
                                ${window.is_claimed ? '✅ Claimed' : '⏳ No Earnings'}
                            </span>
                        </div>
                    `).join('')}
                </div>
            `;
        }
        
        // Recent Claimed
        if (data.recent_claimed && data.recent_claimed.length > 0) {
            html += `
                <div class="lia-status-section">
                    <h3 class="lia-status-title">🏆 Recently Claimed</h3>
                    ${data.recent_claimed.map(window => `
                        <div class="lia-stat-item" style="margin-bottom: 10px;">
                            <span class="lia-stat-label">
                                ${new Date(window.window_start).toLocaleDateString()} - 
                                ${new Date(window.window_end).toLocaleDateString()}
                            </span>
                            <span class="lia-stat-value">
                                ${window.lia_accrued_mccc.toFixed(8)} MCCC
                            </span>
                        </div>
                    `).join('')}
                </div>
            `;
        }
        
        // No earnings
        if (!html) {
            html = `
                <div class="lia-no-earnings">
                    <div class="lia-no-earnings-icon">🎵</div>
                    <h3>No LIA Earnings Yet</h3>
                    <p>Start playing tracks from this playlist to earn LIA rewards!</p>
                    <p style="font-size: 0.9rem; margin-top: 10px;">
                        💡 LIA earnings accumulate over 13-day windows with a 25% bonus for playlist engagement.
                    </p>
                </div>
            `;
        }
        
        content.innerHTML = html;
    }

    async claimLIA(playlistId, windowStart) {
        try {
            this.showNotification('Claiming LIA earnings...', 'info');
            
            const response = await fetch(`/playlists/${playlistId}/claim-lia`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            const data = await response.json();
            
            if (response.ok) {
                this.showNotification(
                    `🎁 Successfully claimed ${data.claimed.mccc.toFixed(8)} MCCC!`, 
                    'success'
                );
                
                // Refresh the LIA status
                this.showLIAStatus(playlistId);
                
                // Update the button state
                this.updateLIAButton(playlistId, false);
                
                // Refresh page data after a delay
                setTimeout(() => {
                    window.location.reload();
                }, 2000);
                
            } else {
                this.showNotification(data.error || 'Failed to claim LIA', 'error');
            }
        } catch (error) {
            console.error('Error claiming LIA:', error);
            this.showNotification('Failed to claim LIA earnings', 'error');
        }
    }

    updateLIAButton(playlistId, hasEarnings) {
        const button = document.getElementById(`lia-btn-${playlistId}`);
        if (!button) return;
        
        if (hasEarnings) {
            button.innerHTML = '🎁 Claim LIA';
            button.classList.add('has-earnings');
        } else {
            button.innerHTML = '🎵 LIA Status';
            button.classList.remove('has-earnings');
        }
    }
}

// Global functions for HTML onclick handlers
function showCreatePlaylistModal() {
    const manager = window.playlistManager;
    if (manager) {
        manager.showModal('createPlaylistModal');
    }
}

function hideCreatePlaylistModal() {
    const manager = window.playlistManager;
    if (manager) {
        manager.closeModal('createPlaylistModal');
    }
}

// LIA Global Functions
function showLIAStatus(playlistId) {
    const manager = window.playlistManager;
    if (manager) {
        manager.showLIAStatus(playlistId);
    }
}

function claimLIA(playlistId) {
    const manager = window.playlistManager;
    if (manager) {
        manager.claimLIA(playlistId);
    }
}

// Track search functions
function searchTracks() {
    const manager = window.playlistManager;
    if (manager) {
        manager.searchTracks();
    }
}

function addSelectedTracks() {
    const manager = window.playlistManager;
    if (manager) {
        manager.addSelectedTracks();
    }
}

function hideAddTracksModal() {
    const manager = window.playlistManager;
    if (manager) {
        manager.closeAddTracksModal();
    }
}

function hideLIAStatusModal() {
    const manager = window.playlistManager;
    if (manager) {
        manager.closeModal('liaStatusModal');
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    console.log('🎧 Playlists page loaded');
    window.playlistManager = new PlaylistManager();
});
