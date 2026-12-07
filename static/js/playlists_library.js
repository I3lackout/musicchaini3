/**
 * playlists_library.js - MusicChain Luxury Playlist Studio Controller (v20261107lux)
 * Connects the Library PMC Player Engine with Playlist management, Live Queue Auto-Advance,
 * Inline Filtering, Playback Mode Switching, LIA earnings, and Track operations.
 */

(function () {
    'use strict';

    // CSRF helper
    async function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        if (meta?.content) return meta.content;
        const input = document.getElementById('csrf_token');
        if (input?.value) return input.value;
        try {
            const res = await fetch('/get-csrf-token');
            const data = await res.json();
            return data.csrf_token;
        } catch (e) {
            console.warn('Could not fetch csrf token:', e);
            return '';
        }
    }

    async function postJson(url, data = {}) {
        const token = await getCsrfToken();
        const res = await fetch(url, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': token,
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify(data)
        });
        return await res.json();
    }

    async function putJson(url, data = {}) {
        const token = await getCsrfToken();
        const res = await fetch(url, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': token,
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify(data)
        });
        return await res.json();
    }

    async function deleteJson(url) {
        const token = await getCsrfToken();
        const res = await fetch(url, {
            method: 'DELETE',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': token,
                'X-Requested-With': 'XMLHttpRequest'
            }
        });
        return await res.json();
    }

    // Toast notification
    function showToast(message, type = 'info') {
        let container = document.getElementById('playlist-toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'playlist-toast-container';
            container.style.cssText = 'position:fixed;bottom:24px;right:24px;z-index:99999;display:flex;flex-direction:column;gap:12px;pointer-events:none;';
            document.body.appendChild(container);
        }
        const toast = document.createElement('div');
        let borderColor = '#00f5ff';
        let icon = 'ℹ️';
        let bg = 'rgba(11, 19, 34, 0.95)';
        let textColor = '#ffffff';

        if (type === 'success') {
            borderColor = '#00f5ff';
            icon = '✨';
        } else if (type === 'error') {
            borderColor = '#ef4444';
            icon = '⚠️';
        } else if (type === 'warning' || type === 'fuel') {
            borderColor = '#ff8800';
            icon = '⛽';
        }
        toast.style.cssText = `background:${bg};color:${textColor};padding:12px 20px;border-radius:14px;font-weight:700;font-size:13.5px;box-shadow:0 14px 34px rgba(0,0,0,0.65), 0 0 18px ${borderColor}44;border:1.5px solid ${borderColor};display:flex;align-items:center;gap:10px;transform:translateY(20px);opacity:0;transition:all 0.3s cubic-bezier(0.16,1,0.3,1);backdrop-filter:blur(12px);pointer-events:auto;`;
        toast.innerHTML = `<span style="font-size:18px;">${icon}</span><span>${message}</span>`;
        container.appendChild(toast);
        requestAnimationFrame(() => {
            toast.style.transform = 'translateY(0)';
            toast.style.opacity = '1';
        });
        setTimeout(() => {
            toast.style.transform = 'translateY(15px)';
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 350);
        }, 3600);
    }

    // Modal helpers
    function openModal(id) {
        const m = document.getElementById(id);
        if (m) {
            m.style.display = 'flex';
            document.body.classList.add('modal-open');
        }
    }

    function closeModal(id) {
        const m = document.getElementById(id);
        if (m) {
            m.style.display = 'none';
            document.body.classList.remove('modal-open');
        }
    }

    // DOM Ready Initialization
    document.addEventListener('DOMContentLoaded', () => {
        console.log('🎵 Initializing MusicChain Luxury Playlists Studio');

        // Close modals on background click or close-button click
        document.querySelectorAll('.mc-modal, .mc-modal-close, [data-close-modal]').forEach(el => {
            el.addEventListener('click', (e) => {
                if (e.target === el || el.hasAttribute('data-close-modal') || el.classList.contains('mc-modal-close')) {
                    const modal = el.closest('.mc-modal') || document.getElementById(el.getAttribute('data-close-modal'));
                    if (modal) {
                        modal.style.display = 'none';
                        document.body.classList.remove('modal-open');
                    }
                }
            });
        });

        // 1. Create Playlist Modal
        const btnOpenCreate = document.getElementById('btn-open-create-playlist');
        if (btnOpenCreate) {
            btnOpenCreate.addEventListener('click', () => openModal('modal-create-playlist'));
        }

        const formCreate = document.getElementById('form-create-playlist');
        if (formCreate) {
            formCreate.addEventListener('submit', async (e) => {
                e.preventDefault();
                const name = document.getElementById('create-playlist-name')?.value.trim();
                const desc = document.getElementById('create-playlist-description')?.value.trim();
                const isPub = document.getElementById('create-playlist-public')?.checked || false;

                if (!name) {
                    showToast('Please enter a playlist name', 'error');
                    return;
                }

                try {
                    const submitBtn = formCreate.querySelector('button[type="submit"]');
                    if (submitBtn) submitBtn.disabled = true;

                    const res = await postJson('/playlists', {
                        name: name,
                        description: desc,
                        is_public: isPub
                    });

                    if (res && res.id) {
                        showToast(`Playlist "${res.name}" created!`, 'success');
                        setTimeout(() => {
                            window.location.href = `/library/playlist/${res.id}`;
                        }, 600);
                    } else if (res && res.error) {
                        showToast(res.error, 'error');
                    }
                } catch (err) {
                    console.error('Error creating playlist:', err);
                    showToast('Failed to create playlist', 'error');
                } finally {
                    const submitBtn = formCreate.querySelector('button[type="submit"]');
                    if (submitBtn) submitBtn.disabled = false;
                }
            });
        }

        // 2. Edit Playlist Modal
        const btnOpenEdit = document.getElementById('btn-open-edit-playlist');
        if (btnOpenEdit) {
            btnOpenEdit.addEventListener('click', () => openModal('modal-edit-playlist'));
        }

        const formEdit = document.getElementById('form-edit-playlist');
        if (formEdit) {
            formEdit.addEventListener('submit', async (e) => {
                e.preventDefault();
                const playlistId = formEdit.getAttribute('data-playlist-id');
                const name = document.getElementById('edit-playlist-name')?.value.trim();
                const desc = document.getElementById('edit-playlist-description')?.value.trim();
                const isPub = document.getElementById('edit-playlist-public')?.checked || false;

                if (!name) {
                    showToast('Please enter a playlist name', 'error');
                    return;
                }

                try {
                    const res = await putJson(`/playlists/${playlistId}`, {
                        name: name,
                        description: desc,
                        is_public: isPub
                    });

                    if (res && res.success) {
                        showToast('Playlist updated successfully!', 'success');
                        setTimeout(() => window.location.reload(), 600);
                    } else {
                        showToast(res?.error || 'Failed to update playlist', 'error');
                    }
                } catch (err) {
                    console.error('Error updating playlist:', err);
                    showToast('Failed to update playlist', 'error');
                }
            });
        }

        // 3. Delete Playlist
        const btnDelete = document.getElementById('btn-delete-playlist');
        if (btnDelete) {
            btnDelete.addEventListener('click', async () => {
                const playlistId = btnDelete.getAttribute('data-playlist-id');
                const playlistName = btnDelete.getAttribute('data-playlist-name') || 'this playlist';

                if (!confirm(`Are you sure you want to delete "${playlistName}"? This cannot be undone.`)) {
                    return;
                }

                try {
                    const res = await deleteJson(`/playlists/${playlistId}`);
                    if (res && res.success) {
                        showToast('Playlist deleted', 'success');
                        setTimeout(() => {
                            window.location.href = '/playlists';
                        }, 600);
                    } else {
                        showToast(res?.error || 'Failed to delete playlist', 'error');
                    }
                } catch (err) {
                    console.error('Error deleting playlist:', err);
                    showToast('Failed to delete playlist', 'error');
                }
            });
        }

        // 4. Toggle Public / Private
        const btnTogglePublic = document.getElementById('btn-toggle-public');
        if (btnTogglePublic) {
            btnTogglePublic.addEventListener('click', async () => {
                const playlistId = btnTogglePublic.getAttribute('data-playlist-id');
                try {
                    const res = await postJson(`/playlists/${playlistId}/toggle-public`);
                    if (res && res.success) {
                        const isPub = res.is_public;
                        showToast(isPub ? 'Playlist is now Public 🌐' : 'Playlist is now Private 🔒', 'success');
                        setTimeout(() => window.location.reload(), 500);
                    } else {
                        showToast(res?.error || 'Could not toggle visibility', 'error');
                    }
                } catch (err) {
                    console.error('Error toggling public:', err);
                    showToast('Error updating playlist', 'error');
                }
            });
        }

        // 4b. Share Playlist Link
        const btnShare = document.getElementById('btn-share-playlist');
        if (btnShare) {
            btnShare.addEventListener('click', async () => {
                const playlistId = btnShare.getAttribute('data-playlist-id');
                const shareUrl = `${window.location.origin}/library/playlist/${playlistId}`;
                try {
                    await navigator.clipboard.writeText(shareUrl);
                    showToast('🔗 Playlist link copied to clipboard!', 'success');
                } catch (_) {
                    showToast(`Share URL: ${shareUrl}`, 'info');
                }
            });
        }

        // 4c. Playlist Ribbon Quick Filter
        const ribbonFilter = document.getElementById('playlist-ribbon-filter');
        if (ribbonFilter) {
            ribbonFilter.addEventListener('input', () => {
                const q = ribbonFilter.value.toLowerCase().trim();
                document.querySelectorAll('.playlist-ribbon-card').forEach(card => {
                    const name = (card.getAttribute('data-playlist-name') || '').toLowerCase();
                    card.style.display = (!q || name.includes(q)) ? 'flex' : 'none';
                });
            });
        }

        // 4d. Inline Track Filter inside Active Playlist
        const tracksFilter = document.getElementById('playlist-tracks-filter');
        if (tracksFilter) {
            tracksFilter.addEventListener('input', () => {
                const q = tracksFilter.value.toLowerCase().trim();
                document.querySelectorAll('#library-container .track').forEach(card => {
                    const title = (card.getAttribute('data-title') || '').toLowerCase();
                    const artist = (card.getAttribute('data-artist') || '').toLowerCase();
                    const genre = (card.getAttribute('data-genre') || '').toLowerCase();
                    const match = !q || title.includes(q) || artist.includes(q) || genre.includes(q);
                    card.style.display = match ? '' : 'none';
                });
            });
        }

        // 5. Add Tracks Modal & Live Search Filter
        const btnOpenAddTracks = document.getElementById('btn-open-add-tracks');
        if (btnOpenAddTracks) {
            btnOpenAddTracks.addEventListener('click', () => openModal('modal-add-tracks'));
        }

        const trackSearchInput = document.getElementById('add-tracks-search');
        const genreFilterSelect = document.getElementById('add-tracks-genre');
        const searchCounter = document.getElementById('search-results-counter');

        function filterAvailableTracks() {
            const query = (trackSearchInput?.value || '').toLowerCase().trim();
            const genre = (genreFilterSelect?.value || '').toLowerCase().trim();
            let matchCount = 0;

            document.querySelectorAll('.available-track-row').forEach(row => {
                const title = (row.getAttribute('data-title') || '').toLowerCase();
                const artist = (row.getAttribute('data-artist') || '').toLowerCase();
                const rowGenre = (row.getAttribute('data-genre') || '').toLowerCase();

                const matchesQuery = !query || title.includes(query) || artist.includes(query);
                const matchesGenre = !genre || rowGenre === genre;

                if (matchesQuery && matchesGenre) {
                    row.style.display = 'flex';
                    matchCount++;
                } else {
                    row.style.display = 'none';
                }
            });

            if (searchCounter) {
                searchCounter.textContent = `Showing ${matchCount} available track${matchCount === 1 ? '' : 's'}`;
            }
        }

        if (trackSearchInput) {
            trackSearchInput.addEventListener('input', filterAvailableTracks);
        }
        if (genreFilterSelect) {
            genreFilterSelect.addEventListener('change', filterAvailableTracks);
        }

        // 6. Add Track button clicks in modal
        let sessionAddedCount = 0;
        document.querySelectorAll('.btn-add-track-to-pl').forEach(btn => {
            btn.addEventListener('click', async () => {
                const trackId = parseInt(btn.getAttribute('data-track-id'));
                const playlistId = parseInt(btn.getAttribute('data-playlist-id'));

                if (!trackId || !playlistId) return;

                btn.disabled = true;
                const originalText = btn.textContent;
                btn.innerHTML = '⏳ Adding...';

                try {
                    const res = await postJson(`/playlists/${playlistId}/tracks`, {
                        track_ids: [trackId]
                    });

                    if (res && res.success) {
                        sessionAddedCount++;
                        btn.innerHTML = '✓ Added';
                        btn.classList.add('added');
                        btn.disabled = true;
                        showToast(`🎵 Added to playlist! (${sessionAddedCount} new)`, 'success');

                        const btnDone = document.getElementById('btn-done-adding');
                        if (btnDone) {
                            btnDone.textContent = `✓ Done (${sessionAddedCount} added) — Refresh Mix`;
                            btnDone.classList.add('fuel');
                        }
                    } else {
                        btn.disabled = false;
                        btn.textContent = originalText;
                        showToast(res?.error || 'Could not add track', 'error');
                    }
                } catch (err) {
                    console.error('Error adding track:', err);
                    btn.disabled = false;
                    btn.textContent = originalText;
                    showToast('Failed to add track', 'error');
                }
            });
        });

        const modalAddTracks = document.getElementById('modal-add-tracks');
        if (modalAddTracks) {
            modalAddTracks.querySelectorAll('[data-close-modal], .mc-modal-close').forEach(closeEl => {
                closeEl.addEventListener('click', () => {
                    if (sessionAddedCount > 0) {
                        showToast('Updating your playlist player...', 'info');
                        setTimeout(() => window.location.reload(), 400);
                    }
                });
            });
        }

        // 7. Remove Track from Active Playlist
        document.querySelectorAll('.remove-playlist-track-btn').forEach(btn => {
            btn.addEventListener('click', async (e) => {
                e.preventDefault();
                e.stopPropagation();

                const trackId = parseInt(btn.getAttribute('data-track-id'));
                const playlistId = parseInt(btn.getAttribute('data-playlist-id'));

                if (!trackId || !playlistId) return;

                if (!confirm('Remove this track from the playlist?')) return;

                btn.disabled = true;
                try {
                    const res = await postJson(`/playlists/${playlistId}/remove`, {
                        track_id: trackId
                    });

                    if (res && res.success) {
                        showToast('Track removed from playlist', 'info');
                        const trackCard = btn.closest('.track');
                        if (trackCard) {
                            trackCard.style.transition = 'all 0.35s ease';
                            trackCard.style.opacity = '0';
                            trackCard.style.transform = 'scale(0.96)';
                            setTimeout(() => {
                                trackCard.remove();
                                if (!document.querySelector('#library-container .track')) {
                                    window.location.reload();
                                }
                            }, 360);
                        }
                    } else {
                        btn.disabled = false;
                        showToast(res?.error || 'Could not remove track', 'error');
                    }
                } catch (err) {
                    console.error('Error removing track:', err);
                    btn.disabled = false;
                    showToast('Failed to remove track', 'error');
                }
            });
        });

        // 8. Playback Mode Switcher (Audio / Video / Both)
        document.querySelectorAll('.playback-switch-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const mode = btn.getAttribute('data-playback');
                const trackCard = btn.closest('.track');
                if (!trackCard) return;

                trackCard.querySelectorAll('.playback-switch-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');

                const videoContainer = trackCard.querySelector('.video-container');
                const waveformContainer = trackCard.querySelector('.waveform-container');

                if (mode === 'audio') {
                    if (videoContainer) videoContainer.style.display = 'none';
                    if (waveformContainer) waveformContainer.style.display = 'block';
                } else if (mode === 'video') {
                    if (videoContainer) videoContainer.style.display = 'block';
                    if (waveformContainer) waveformContainer.style.display = 'none';
                } else {
                    if (videoContainer) videoContainer.style.display = 'block';
                    if (waveformContainer) waveformContainer.style.display = 'block';
                }
            });
        });

        // 9. Playlist Queue & Auto-Advance Controller
        const trackCards = Array.from(document.querySelectorAll('#library-container .track'));
        let activeQueueIndex = 0;
        let isShuffleActive = false;
        let isLoopActive = true;

        const nowPlayingBar = document.getElementById('playlist-now-playing-bar');
        const statusBadge = document.getElementById('pnp-status-badge');
        const trackDisplay = document.getElementById('pnp-track-display');
        const btnPnpPrev = document.getElementById('btn-pnp-prev');
        const btnPnpToggle = document.getElementById('btn-pnp-toggle');
        const btnPnpNext = document.getElementById('btn-pnp-next');
        const btnPnpLoop = document.getElementById('btn-pnp-loop');

        function updateQueueUI(index, isPlaying) {
            trackCards.forEach((c, idx) => {
                c.classList.toggle('is-currently-playing', idx === index && isPlaying);
            });
            const card = trackCards[index];
            if (!card) return;
            const titleEl = card.querySelector('.pl-track-main-title');
            const artistEl = card.querySelector('.pl-track-artist-link');
            const title = titleEl ? titleEl.textContent.trim() : `Track #${index + 1}`;
            const artist = artistEl ? artistEl.textContent.replace('👤', '').trim() : '';

            if (nowPlayingBar) {
                nowPlayingBar.classList.toggle('is-playing', !!isPlaying);
            }
            if (statusBadge) {
                statusBadge.textContent = isPlaying ? (isShuffleActive ? 'SHUFFLING' : 'PLAYING') : 'PAUSED';
            }
            if (trackDisplay) {
                trackDisplay.textContent = `#${String(index + 1).padStart(2, '0')} ${title}${artist ? ' — ' + artist : ''}`;
            }
            if (btnPnpToggle) {
                btnPnpToggle.innerHTML = isPlaying ? '⏸️ Pause' : '▶️ Play';
            }
        }

        function triggerTrackByIndex(index) {
            if (!trackCards.length) return;
            if (index < 0) index = trackCards.length - 1;
            if (index >= trackCards.length) {
                if (isLoopActive) {
                    index = 0;
                } else {
                    updateQueueUI(activeQueueIndex, false);
                    return;
                }
            }
            activeQueueIndex = index;
            const targetCard = trackCards[activeQueueIndex];
            const playBtn = targetCard?.querySelector('.play-button');
            if (playBtn) {
                playBtn.click();
                targetCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                updateQueueUI(activeQueueIndex, true);
            }
        }

        // Hook into play/pause buttons and media elements for live queue status & auto-advance
        trackCards.forEach((card, idx) => {
            const playBtn = card.querySelector('.play-button');
            const pauseBtn = card.querySelector('.pause-button');
            const audioEl = card.querySelector('audio');
            const videoEl = card.querySelector('video');

            if (playBtn) {
                playBtn.addEventListener('click', () => {
                    activeQueueIndex = idx;
                    updateQueueUI(idx, true);
                });
            }
            if (pauseBtn) {
                pauseBtn.addEventListener('click', () => {
                    updateQueueUI(idx, false);
                });
            }
            [audioEl, videoEl].forEach(media => {
                if (!media) return;
                media.addEventListener('play', () => {
                    activeQueueIndex = idx;
                    updateQueueUI(idx, true);
                });
                media.addEventListener('ended', () => {
                    if (isShuffleActive && trackCards.length > 1) {
                        let nextIdx = Math.floor(Math.random() * trackCards.length);
                        if (nextIdx === activeQueueIndex) nextIdx = (nextIdx + 1) % trackCards.length;
                        triggerTrackByIndex(nextIdx);
                    } else {
                        triggerTrackByIndex(activeQueueIndex + 1);
                    }
                });
            });
        });

        if (btnPnpPrev) {
            btnPnpPrev.addEventListener('click', () => triggerTrackByIndex(activeQueueIndex - 1));
        }
        if (btnPnpNext) {
            btnPnpNext.addEventListener('click', () => {
                if (isShuffleActive && trackCards.length > 1) {
                    const nextIdx = Math.floor(Math.random() * trackCards.length);
                    triggerTrackByIndex(nextIdx);
                } else {
                    triggerTrackByIndex(activeQueueIndex + 1);
                }
            });
        }
        if (btnPnpToggle) {
            btnPnpToggle.addEventListener('click', () => {
                const currentCard = trackCards[activeQueueIndex];
                if (!currentCard) return;
                const isPlaying = nowPlayingBar?.classList.contains('is-playing');
                if (isPlaying) {
                    currentCard.querySelector('.pause-button')?.click();
                } else {
                    currentCard.querySelector('.play-button')?.click();
                }
            });
        }
        if (btnPnpLoop) {
            btnPnpLoop.classList.add('is-active');
            btnPnpLoop.addEventListener('click', () => {
                isLoopActive = !isLoopActive;
                btnPnpLoop.classList.toggle('is-active', isLoopActive);
                btnPnpLoop.innerHTML = isLoopActive ? '🔁 Loop: ON' : '🔁 Loop: OFF';
            });
        }

        const btnPlayAll = document.getElementById('btn-playlist-play-all');
        if (btnPlayAll) {
            btnPlayAll.addEventListener('click', () => {
                isShuffleActive = false;
                if (trackCards.length > 0) {
                    triggerTrackByIndex(0);
                    showToast('Playing playlist from Track #01! 🎶', 'success');
                } else {
                    showToast('No playable tracks in this playlist', 'info');
                }
            });
        }

        const btnShuffle = document.getElementById('btn-playlist-shuffle');
        if (btnShuffle) {
            btnShuffle.addEventListener('click', () => {
                if (trackCards.length > 0) {
                    isShuffleActive = true;
                    const randomIdx = Math.floor(Math.random() * trackCards.length);
                    triggerTrackByIndex(randomIdx);
                    showToast('Shuffle mode activated! 🔀', 'success');
                } else {
                    showToast('No playable tracks in this playlist', 'info');
                }
            });
        }

        // 10. Claim LIA Rewards
        const btnClaimLia = document.getElementById('btn-claim-lia');
        if (btnClaimLia) {
            btnClaimLia.addEventListener('click', async () => {
                const playlistId = btnClaimLia.getAttribute('data-playlist-id');
                btnClaimLia.disabled = true;
                btnClaimLia.textContent = '⏳ Claiming...';

                try {
                    const res = await postJson(`/playlists/${playlistId}/claim-lia`);
                    if (res && res.success) {
                        showToast(`🎁 Claimed ${res.claimed_mccc || 0} MCCC rewards!`, 'success');
                        setTimeout(() => window.location.reload(), 1000);
                    } else {
                        btnClaimLia.disabled = false;
                        btnClaimLia.textContent = '🎁 Claim LIA';
                        showToast(res?.error || res?.message || 'No LIA rewards ready to claim yet', 'info');
                    }
                } catch (err) {
                    console.error('Error claiming LIA:', err);
                    btnClaimLia.disabled = false;
                    btnClaimLia.textContent = '🎁 Claim LIA';
                    showToast('Failed to claim LIA rewards', 'error');
                }
            });
        }

        // 11. Collapsible Floating Live Thermodynamic Resource Dock
        const resourceDock = document.getElementById('live-resource-dock');
        const btnToggleDock = document.getElementById('btn-toggle-resource-dock');
        if (resourceDock && btnToggleDock) {
            const savedCollapsed = localStorage.getItem('mc_playlist_dock_collapsed') === '1';
            if (savedCollapsed) {
                resourceDock.classList.add('is-collapsed');
                btnToggleDock.textContent = '+';
            }
            btnToggleDock.addEventListener('click', () => {
                const collapsed = resourceDock.classList.toggle('is-collapsed');
                btnToggleDock.textContent = collapsed ? '+' : '−';
                localStorage.setItem('mc_playlist_dock_collapsed', collapsed ? '1' : '0');
            });
        }
    });

    // Global exports
    window.PlaylistLibrary = {
        openModal,
        closeModal,
        showToast
    };
})();
