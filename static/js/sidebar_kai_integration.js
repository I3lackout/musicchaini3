// 🎵 MusicChain Sidebar Magic Cube + KAI Chat Integration

class SidebarKAIIntegration {
    constructor() {
        this.dominoSidebar = document.getElementById('i3-domino-sidebar');
        this.dominoSidebarToggle = document.getElementById('i3-domino-sidebar-toggle');
        this.dominoKI = document.getElementById('i3-domino-ki');
        this.dominoKAI = document.getElementById('i3-domino-kai');
        this.dominoLoader = document.getElementById('i3-domino-loader');
        this.dominoRT = document.getElementById('i3-domino-rt');
        this.dominoPlay = document.getElementById('i3-domino-play');
        this.dominoPlayIcon = this.dominoPlay?.querySelector('.i3-domino-play-icon');
        this.dominoPlayerBtn = document.getElementById('i3-domino-player');
        this.dominoPlayerPanel = document.getElementById('i3-domino-player-panel');
        this.dominoNextBtn = document.getElementById('i3-domino-next-query');
        this.dominoNextPanel = document.getElementById('i3-domino-next-panel');
        this.progressTickerId = null;

        this.currentPlayingTrack = null;
        this.isPlayingState = false;

        this.sidebarLoader = document.getElementById('sidebar-loader');
        this.sidebarCube = document.getElementById('sidebar-cube');
        this.sidebarText = document.getElementById('sidebar-loading-text');
        this.kaiChat = document.getElementById('kai-chat');
        this.kaiQuickAsk = document.getElementById('kai-quick-ask');
        this.kaiAssistant = document.getElementById('kai-assistant');
        this.kaiDomino = document.getElementById('i3-domino-kai');
        this.kaiChatInput = document.getElementById('kai-chat-input');
        this.kaiChatSend = document.getElementById('kai-chat-send');
        this.kaiChatMessages = document.getElementById('kai-chat-messages');
        this.kaiHideBtn = document.querySelector('.kai-hide-btn');
        this.kaiOpenBtn = document.querySelector('.kai-open-btn');

        // Big KAI quick prompt panel (existing UI)
        this.bigKaiToggle = document.getElementById('kai-toggle');
        this.bigKaiPanel = document.getElementById('kai-panel');
        this.bigKaiInput = document.getElementById('kai-input');
        
        // Add first magic cube (visualizer) elements
        this.firstMagicCube = null;
        this.isFirstCubeVisible = false;
        
        this.currentTrack = null;
        this.isChatVisible = false;
        this.isLoaderVisible = false;
        this.isKAIHidden = false;
        
        this.init();
    }

    init() {
        this.bindEvents();
        this.setupDominoSidebar();
        this.setupTextAnimation();
        this.initializeKAIChat();
        console.log('🎵 Sidebar KAI Integration initialized');
    }

    setupDominoSidebar() {
        if (!this.dominoSidebar) return;

        const stored = window.localStorage.getItem('i3_domino_sidebar_open');
        const isOpen = stored === '1';

        this.dominoSidebar.classList.toggle('is-collapsed', !isOpen);
        if (this.dominoSidebarToggle) {
            this.dominoSidebarToggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
        }

        // Enable KI domino only on selected pages
        const allowed = new Set([
            '/musicchain',
            '/stream',
            '/library',
            '/live_session',
            '/advertising',
            '/feed',
            '/trading-market',
            '/I3lockchain',
            '/I3lockchain_view'
        ]);
        const path = window.location.pathname;
        const isAllowedPage = [...allowed].some((p) => path === p || path.startsWith(p + '/'));

        if (this.dominoKI) {
            this.dominoKI.hidden = !isAllowedPage;
            this.dominoKI.disabled = !isAllowedPage;
        }
    }

    bindEvents() {
        // Domino sidebar open/close
        this.dominoSidebarToggle?.addEventListener('click', (e) => {
            e.preventDefault();
            if (!this.dominoSidebar) return;
            const isCollapsed = this.dominoSidebar.classList.contains('is-collapsed');
            const nextOpen = isCollapsed;
            this.dominoSidebar.classList.toggle('is-collapsed', !nextOpen);
            this.dominoSidebarToggle?.setAttribute('aria-expanded', nextOpen ? 'true' : 'false');
            window.localStorage.setItem('i3_domino_sidebar_open', nextOpen ? '1' : '0');
        });

        // Domino actions
        // Universal Play/Pause button (1-click play/pause, double-click or right-click to locate song)
        this.dominoPlay?.addEventListener('click', (e) => {
            e.preventDefault();
            if (window.MCGlobalPlayer) {
                // Handled directly by MCGlobalPlayer
                return;
            }
            this.handleUniversalPlayPause();
        });

        this.dominoPlay?.addEventListener('dblclick', (e) => {
            e.preventDefault();
            this.locateCurrentTrack();
        });

        this.dominoPlay?.addEventListener('contextmenu', (e) => {
            e.preventDefault();
            this.locateCurrentTrack();
        });

        // Domino Player Panel toggle (Default Hidden, appears on click)
        this.dominoPlayerBtn?.addEventListener('click', (e) => {
            e.preventDefault();
            if (window.MCGlobalPlayer) {
                // Handled directly by MCGlobalPlayer
                return;
            }
            this.togglePlayerPanel();
        });

        // Domino Next Track(s) Query Panel toggle (Default Hidden, appears on click)
        this.dominoNextBtn?.addEventListener('click', (e) => {
            e.preventDefault();
            this.toggleNextPanel();
        });

        // Close buttons on flyout panels
        document.getElementById('dp-player-close')?.addEventListener('click', () => {
            this.closeFlyouts();
        });

        document.getElementById('dp-next-close')?.addEventListener('click', () => {
            this.closeFlyouts();
        });

        // Switch from player panel to next track query
        document.getElementById('dp-open-next-query-btn')?.addEventListener('click', () => {
            if (this.dominoPlayerPanel) {
                this.dominoPlayerPanel.classList.add('is-hidden');
                this.dominoPlayerPanel.setAttribute('aria-hidden', 'true');
            }
            this.openNextPanel();
        });

        // Open/Close Visualizer from Domino Player Panel (toggle)
        document.getElementById('dp-open-visualizer-btn')?.addEventListener('click', () => {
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
                window.MCVizOverlay.open();
            } else if (viz) {
                viz.classList.add('is-open');
                viz.setAttribute('aria-hidden', 'false');
            }
        });

        // Open Resource Tracker from Domino Player Panel
        document.getElementById('dp-open-rt-btn')?.addEventListener('click', () => {
            if (window.resourceTracker && typeof window.resourceTracker.toggleResourceSidebar === 'function') {
                window.resourceTracker.toggleResourceSidebar();
            } else {
                const sidebar = document.getElementById('resource-tracker-sidebar');
                if (sidebar) {
                    sidebar.classList.toggle('show');
                }
            }
        });

        // Player panel controls
        document.getElementById('dp-play-btn')?.addEventListener('click', () => {
            this.handleUniversalPlayPause();
            this.updatePlayerPanelUI();
        });

        document.getElementById('dp-next-btn')?.addEventListener('click', () => {
            if (window.MCGlobalPlayer?.nextTrack) {
                window.MCGlobalPlayer.nextTrack();
                this.updatePlayerPanelUI();
            } else if (window.MCTrackPage) {
                const nextId = window.MCTrackPage.nextPickId();
                if (nextId) window.MCTrackPage.activate(nextId, { history: 'replace' });
                this.updatePlayerPanelUI();
            } else if (window.MCLibraryPlayer?.playNext) {
                const nextTrack = window.MCLibraryPlayer.playNext();
                if (nextTrack) this.updatePlayerPanelUI();
            }
        });

        document.getElementById('dp-prev-btn')?.addEventListener('click', () => {
            if (window.MCGlobalPlayer?.prevTrack) {
                window.MCGlobalPlayer.prevTrack();
                this.updatePlayerPanelUI();
            } else if (window.MCTrackPage) {
                if (window.MCLibraryPlayer?.getCurrentTime?.() > 3) {
                    window.MCTrackPage.restartIfPast(3);
                } else {
                    const prevId = window.MCTrackPage.previousTrackId();
                    if (prevId) window.MCTrackPage.activate(prevId, { history: 'replace' });
                    else window.MCTrackPage.restartIfPast(0);
                }
                this.updatePlayerPanelUI();
            } else if (window.MCLibraryPlayer?.playPrevious) {
                window.MCLibraryPlayer.playPrevious();
                this.updatePlayerPanelUI();
            }
        });

        document.getElementById('dp-locate-btn')?.addEventListener('click', () => {
            this.locateCurrentTrack();
        });

        const progressSlider = document.getElementById('dp-progress-slider');
        if (progressSlider) {
            progressSlider.addEventListener('input', (e) => {
                if (window.MCLibraryPlayer?.seekPercent) {
                    window.MCLibraryPlayer.seekPercent(parseFloat(e.target.value));
                }
            });
        }

        const volSlider = document.getElementById('dp-vol-slider');
        const volPct = document.getElementById('dp-vol-pct');
        if (volSlider) {
            if (window.MCAudioNormalizer) {
                const initVol = window.MCAudioNormalizer.getMasterVolume();
                volSlider.value = initVol.toFixed(2);
                if (volPct) volPct.textContent = `${Math.round(initVol * 100)}%`;
            }
            volSlider.addEventListener('input', (e) => {
                const v = parseFloat(e.target.value);
                if (!Number.isFinite(v)) return;
                if (window.MCAudioNormalizer) {
                    window.MCAudioNormalizer.setMasterVolume(v, { source: 'domino-slider', excludeEl: volSlider });
                } else if (window.MCLibraryPlayer?.setVolume) {
                    window.MCLibraryPlayer.setVolume(v);
                }
                if (volPct) volPct.textContent = `${Math.round(v * 100)}%`;
            });
            document.addEventListener('mc:volume-changed', ({ detail }) => {
                if (!detail || detail.source === 'domino-slider') return;
                volSlider.value = detail.volume.toFixed(2);
                if (volPct) volPct.textContent = `${Math.round(detail.volume * 100)}%`;
            });
        }

        // Next Query Panel filter controls
        const modePills = document.querySelectorAll('#dp-query-mode-pills .dp-pill');
        modePills.forEach(btn => {
            btn.addEventListener('click', () => {
                const mode = btn.dataset.autoplayMode === 'queue' ? 'queue' : 'algorithm';
                if (window.MCLibraryPlayer?.setAutoplayMode) {
                    window.MCLibraryPlayer.setAutoplayMode(mode);
                } else {
                    try { localStorage.setItem('mc_autoplay_mode', mode); } catch (e) {}
                }
                this.syncAutoplayModeUI(mode);
                this.refreshNextCandidates();
            });
        });

        document.addEventListener('mc:autoplay-mode-changed', (e) => {
            const mode = e.detail?.mode === 'queue' ? 'queue' : 'algorithm';
            this.syncAutoplayModeUI(mode);
            this.refreshNextCandidates();
        });

        const channelSelect = document.getElementById('dp-query-channel');
        channelSelect?.addEventListener('change', () => {
            if (window.MCLibraryPlayer?.setNextFilter) {
                window.MCLibraryPlayer.setNextFilter('activeChannel', channelSelect.value);
            }
            this.refreshNextCandidates();
        });

        const bpmPills = document.querySelectorAll('#dp-query-bpm-pills .dp-pill');
        bpmPills.forEach(btn => {
            btn.addEventListener('click', () => {
                bpmPills.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                if (window.MCLibraryPlayer?.setNextFilter) {
                    window.MCLibraryPlayer.setNextFilter('bpmPreset', btn.dataset.bpm);
                }
                this.refreshNextCandidates();
            });
        });

        const energyPills = document.querySelectorAll('#dp-query-energy-pills .dp-pill');
        energyPills.forEach(btn => {
            btn.addEventListener('click', () => {
                energyPills.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                if (window.MCLibraryPlayer?.setNextFilter) {
                    window.MCLibraryPlayer.setNextFilter('energyPreset', btn.dataset.energy);
                }
                this.refreshNextCandidates();
            });
        });

        const moodSelect = document.getElementById('dp-query-mood');
        moodSelect?.addEventListener('change', () => {
            if (window.MCLibraryPlayer?.setNextFilter) {
                window.MCLibraryPlayer.setNextFilter('moodTag', moodSelect.value);
            }
            this.refreshNextCandidates();
        });

        const artistLaneBtn = document.getElementById('dp-query-artist-lane');
        artistLaneBtn?.addEventListener('click', () => {
            const current = artistLaneBtn.classList.contains('active');
            const next = !current;
            artistLaneBtn.classList.toggle('active', next);
            artistLaneBtn.textContent = next ? 'On (Only Current Artist)' : 'Off (All Artists)';
            if (window.MCLibraryPlayer?.setNextFilter) {
                window.MCLibraryPlayer.setNextFilter('artistLane', next);
            }
            this.refreshNextCandidates();
        });

        document.getElementById('dp-candidates-refresh')?.addEventListener('click', () => {
            this.refreshNextCandidates();
        });

        // Close on escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.closeFlyouts();
            }
        });

        // Close on click outside flyout panels & domino
        document.addEventListener('click', (e) => {
            const clickedInsideSidebar = this.dominoSidebar?.contains(e.target);
            const clickedInsidePlayerPanel = this.dominoPlayerPanel?.contains(e.target);
            const clickedInsideNextPanel = this.dominoNextPanel?.contains(e.target);
            if (!clickedInsideSidebar && !clickedInsidePlayerPanel && !clickedInsideNextPanel) {
                this.closeFlyouts();
            }
        });

        this.dominoKI?.addEventListener('click', (e) => {
            e.preventDefault();
            if (this.dominoKI?.disabled) return;

            const tryOpen = () => {
                if (window.kiSearch && typeof window.kiSearch.toggle === 'function') {
                    window.kiSearch.toggle();
                    if (window.kiSearch.searchInput && typeof window.kiSearch.searchInput.focus === 'function') {
                        setTimeout(() => window.kiSearch.searchInput.focus(), 0);
                    }
                    return true;
                }
                return false;
            };

            // Try immediately, then retry a few times (script may still be loading)
            if (tryOpen()) return;

            let attempts = 0;
            const maxAttempts = 10;
            const t = setInterval(() => {
                attempts += 1;
                if (tryOpen() || attempts >= maxAttempts) {
                    clearInterval(t);
                }
            }, 150);

            // Also fire the keyboard shortcut as a fallback
            document.dispatchEvent(new KeyboardEvent('keydown', { code: 'Space', ctrlKey: true }));
        });

        this.dominoKAI?.addEventListener('click', (e) => {
            // If this page has an in-page KAI panel, treat it as a toggle.
            // Otherwise, let the anchor navigate to its href (district home).
            if (this.bigKaiPanel) {
                e.preventDefault();

                const nextHidden = !this.bigKaiPanel.hidden;
                this.bigKaiPanel.hidden = nextHidden;
                if (!this.bigKaiPanel.hidden && this.bigKaiInput) {
                    setTimeout(() => this.bigKaiInput.focus(), 0);
                }
                return;
            }

            // Only intercept the click if we actually have a KAI assistant UI to toggle.
            if (this.kaiAssistant || this.kaiChat || this.kaiQuickAsk) {
                e.preventDefault();
                if (this.isKAIHidden) {
                    this.showKAIAssistant();
                } else {
                    this.hideKAIAssistant();
                }
            }
        });

        this.dominoLoader?.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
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
            const audio = document.getElementById('mc-global-audio');
            if (window.MCVizOverlay && typeof window.MCVizOverlay.open === 'function') {
                window.MCVizOverlay.open(audio || null);
            } else if (viz) {
                viz.classList.add('is-open');
                viz.setAttribute('aria-hidden', 'false');
            }
        });

        this.dominoRT?.addEventListener('click', (e) => {
            e.preventDefault();
            // Toggle the Resource Tracker sidebar (shared across track-related pages)
            const rtPanel = document.getElementById('resource-tracker-sidebar');
            if (!rtPanel) {
                alert('Resource Tracker not found on this page.');
                return;
            }

            const willOpen = !rtPanel.classList.contains('show');
            rtPanel.classList.toggle('show', willOpen);

            // If available, ask the real tracker to refresh data when opened
            if (willOpen && window.resourceTracker && typeof window.resourceTracker.updateAllResourceData === 'function') {
                window.resourceTracker.updateAllResourceData();
            }
        });

        // KAI Quick Ask button
        const quickAskBtn = this.kaiQuickAsk?.querySelector('.kai-quick-btn');
        quickAskBtn?.addEventListener('click', () => {
            this.showKAIChat();
        });

        // KAI Chat controls
        const minimizeBtn = this.kaiChat?.querySelector('.kai-chat-minimize');
        const closeBtn = this.kaiChat?.querySelector('.kai-chat-close');

        minimizeBtn?.addEventListener('click', () => {
            this.minimizeKAIChat();
        });

        closeBtn?.addEventListener('click', () => {
            this.hideKAIChat();
        });

        // KAI Chat input
        this.kaiChatSend?.addEventListener('click', () => {
            this.sendKAIMessage();
        });

        this.kaiChatInput?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendKAIMessage();
            }
        });

        // KAI Domino toggle
        this.kaiDomino?.addEventListener('click', () => {
            this.showKAIAssistant();
        });

        // Listen for page navigation events
        window.addEventListener('beforeunload', () => {
            this.cleanup();
        });

        // Listen for custom events
        document.addEventListener('showSidebarLoader', (e) => {
            this.showLoader(e.detail?.text || '..Loading..');
        });

        document.addEventListener('hideSidebarLoader', () => {
            this.hideLoader();
        });

        document.addEventListener('updateSidebarText', (e) => {
            this.updateLoaderText(e.detail?.text || '..Loading..');
        });

        document.addEventListener('trackPlaying', (e) => {
            this.onTrackPlaying(e.detail);
        });

        document.addEventListener('trackPaused', (e) => {
            this.onTrackPaused(e.detail);
        });

        document.addEventListener('trackEnded', (e) => {
            this.onTrackEnded(e.detail);
        });

        // Global native audio/video capture listeners
        document.addEventListener('play', (e) => {
            if (e.target && (e.target.tagName === 'AUDIO' || e.target.tagName === 'VIDEO')) {
                const trackId = e.target.dataset?.trackId;
                const info = window.MCLibraryPlayer?.getTrackInfo?.(trackId);
                this.setPlayPauseState(true, info || { id: trackId });
            }
        }, true);

        document.addEventListener('pause', (e) => {
            if (e.target && (e.target.tagName === 'AUDIO' || e.target.tagName === 'VIDEO')) {
                setTimeout(() => {
                    const anyPlaying = Boolean(
                        window.MCGlobalPlayer?.isPlaying ||
                        (window.MCLibraryPlayer?.isPlaying ? window.MCLibraryPlayer.isPlaying() :
                            Array.from(document.querySelectorAll('audio, video')).some(el => !el.paused && !el.ended && el.currentTime > 0))
                    );
                    if (!anyPlaying) {
                        this.setPlayPauseState(false);
                    }
                }, 80);
            }
        }, true);
    }

    setupTextAnimation() {
        if (!this.sidebarText) return;

        const text = this.sidebarText.textContent;
        const chars = text.split('');
        
        this.sidebarText.innerHTML = '';
        chars.forEach((char, index) => {
            const span = document.createElement('span');
            span.textContent = char;
            span.style.opacity = '0';
            span.style.transform = 'translateY(5px)';
            span.style.transition = `all 100ms ease ${index * 50}ms`;
            span.style.color = char === '.' ? 'rgba(255,255,255,0.4)' : 'rgba(255,255,255,0.8)';
            
            // Accent colors
            if (index <= 2) {
                span.style.color = 'rgba(0,229,255,0.9)'; // MCCC cyan
            } else if (index >= chars.length - 3) {
                span.style.color = 'rgba(255,122,24,0.9)'; // ITC orange
            }
            
            this.sidebarText.appendChild(span);
        });

        // Trigger animation
        setTimeout(() => {
            this.sidebarText.querySelectorAll('span').forEach(span => {
                span.style.opacity = '1';
                span.style.transform = 'translateY(0)';
            });
        }, 100);
    }

    showLoader(text = '..Loading..') {
        if (!this.sidebarLoader) return;

        this.isLoaderVisible = true;
        this.sidebarLoader.style.display = 'block';
        this.updateLoaderText(text);
        
        // Trigger entrance animation
        setTimeout(() => {
            this.sidebarLoader.classList.add('active');
        }, 10);

        // Restart text animation
        this.setupTextAnimation();
    }

    hideLoader() {
        if (!this.sidebarLoader) return;

        this.isLoaderVisible = false;
        this.sidebarLoader.classList.remove('active');
        
        setTimeout(() => {
            this.sidebarLoader.style.display = 'none';
        }, 300);
    }

    updateLoaderText(text) {
        if (!this.sidebarText) return;
        this.sidebarText.textContent = text;
        this.setupTextAnimation();
    }

    // ===== Universal Play/Pause & Track Location Controls =====
    handleUniversalPlayPause() {
        if (window.MCGlobalPlayer && typeof window.MCGlobalPlayer.togglePlay === 'function') {
            window.MCGlobalPlayer.togglePlay();
            return;
        }

        if (window.MCLibraryPlayer && typeof window.MCLibraryPlayer.togglePlayPause === 'function') {
            const result = window.MCLibraryPlayer.togglePlayPause();
            if (result && result.action === 'playing') {
                const info = window.MCLibraryPlayer.getTrackInfo(result.trackId);
                this.setPlayPauseState(true, info);
            } else if (result && result.action === 'paused') {
                this.setPlayPauseState(false);
            }
            return;
        }

        // Generic fallback for any page with media players
        const playingMedia = Array.from(document.querySelectorAll('audio, video')).filter(el => !el.paused && !el.ended && el.currentTime > 0);
        if (playingMedia.length > 0) {
            playingMedia.forEach(el => el.pause());
            this.setPlayPauseState(false);
            return;
        }

        const anyMedia = document.querySelector('audio, video');
        if (anyMedia) {
            anyMedia.play().then(() => this.setPlayPauseState(true)).catch(() => {});
            return;
        }

        const firstPlayBtn = document.querySelector('.play-button');
        if (firstPlayBtn) {
            firstPlayBtn.click();
        }
    }

    locateCurrentTrack() {
        if (window.MCLibraryPlayer && typeof window.MCLibraryPlayer.locateTrack === 'function') {
            if (window.MCLibraryPlayer.locateTrack()) return;
        }

        const targetEl = document.querySelector('.track.track-highlight-pulse') ||
                         document.querySelector('.track:has(audio:not([paused]))') ||
                         document.querySelector('.track:has(video:not([paused]))') ||
                         document.querySelector('.PMC-Body[data-track-id]')?.closest('.track') ||
                         document.querySelector('.track');
        if (targetEl) {
            targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
            targetEl.classList.remove('track-highlight-pulse');
            void targetEl.offsetWidth; // trigger reflow
            targetEl.classList.add('track-highlight-pulse');
            setTimeout(() => targetEl.classList.remove('track-highlight-pulse'), 3000);
        }
    }

    setPlayPauseState(isPlaying, trackData) {
        this.isPlayingState = isPlaying;
        if (trackData) {
            this.currentPlayingTrack = trackData;
        }

        this.updatePlayerPanelUI();

        if (!this.dominoPlay) return;

        if (isPlaying) {
            this.dominoPlay.classList.add('is-playing');
            this.dominoPlay.setAttribute('data-state', 'playing');
            this.dominoPlay.setAttribute('aria-label', 'Pause playing track');
            if (this.dominoPlayIcon) {
                this.dominoPlayIcon.textContent = '⏸';
            }
            const title = this.currentPlayingTrack?.title;
            const artist = this.currentPlayingTrack?.artist || this.currentPlayingTrack?.artistname;
            const label = title ? (artist ? `"${title}" ~ ${artist}` : `"${title}"`) : 'song';
            this.dominoPlay.title = `Pause ${label} (Click to pause, double-click to locate song)`;
        } else {
            this.dominoPlay.classList.remove('is-playing');
            this.dominoPlay.setAttribute('data-state', 'paused');
            this.dominoPlay.setAttribute('aria-label', 'Play track');
            if (this.dominoPlayIcon) {
                this.dominoPlayIcon.textContent = '▶';
            }
            const title = this.currentPlayingTrack?.title;
            const artist = this.currentPlayingTrack?.artist || this.currentPlayingTrack?.artistname;
            const label = title ? (artist ? `"${title}" ~ ${artist}` : `"${title}"`) : '';
            this.dominoPlay.title = label ? `Resume ${label} (Click to play, double-click to locate)` : 'Universal Play / Pause (Click to play/pause, double-click to locate)';
        }
    }

    onTrackPlaying(trackData) {
        this.currentTrack = trackData;
        this.setPlayPauseState(true, trackData);

        // Add track playing animation to loader
        if (this.isLoaderVisible && this.sidebarLoader) {
            this.sidebarLoader.classList.add('track-playing');
        }
    }

    onTrackPaused(detail) {
        this.setPlayPauseState(false);
    }

    onTrackEnded(detail) {
        this.setPlayPauseState(false);
    }

    // ===== Domino Flyout Panels Management (Player & Next Track Query) =====
    togglePlayerPanel() {
        if (!this.dominoPlayerPanel) return;
        const isHidden = this.dominoPlayerPanel.classList.contains('is-hidden');
        this.closeFlyouts();
        if (isHidden) {
            this.openPlayerPanel();
        }
    }

    openPlayerPanel() {
        if (!this.dominoPlayerPanel) return;
        this.dominoPlayerPanel.classList.remove('is-hidden');
        this.dominoPlayerPanel.setAttribute('aria-hidden', 'false');
        this.dominoPlayerBtn?.classList.add('active');
        this.updatePlayerPanelUI();
        this.startProgressTicker();
    }

    toggleNextPanel() {
        if (!this.dominoNextPanel) return;
        const isHidden = this.dominoNextPanel.classList.contains('is-hidden');
        this.closeFlyouts();
        if (isHidden) {
            this.openNextPanel();
        }
    }

    openNextPanel() {
        if (!this.dominoNextPanel) return;
        this.dominoNextPanel.classList.remove('is-hidden');
        this.dominoNextPanel.setAttribute('aria-hidden', 'false');
        this.dominoNextBtn?.classList.add('active');
        this.dominoNextBtn?.setAttribute('aria-expanded', 'true');
        this.populateNextQueryFilters();
        this.refreshNextCandidates();
    }

    closeFlyouts() {
        if (this.dominoPlayerPanel) {
            this.dominoPlayerPanel.classList.add('is-hidden');
            this.dominoPlayerPanel.setAttribute('aria-hidden', 'true');
        }
        if (this.dominoNextPanel) {
            this.dominoNextPanel.classList.add('is-hidden');
            this.dominoNextPanel.setAttribute('aria-hidden', 'true');
        }
        this.dominoPlayerBtn?.classList.remove('active');
        this.dominoNextBtn?.classList.remove('active');
        this.dominoNextBtn?.setAttribute('aria-expanded', 'false');
        this.stopProgressTicker();
    }

    formatSec(sec) {
        if (!sec || isNaN(sec) || sec < 0) return '0:00';
        const m = Math.floor(sec / 60);
        const s = Math.floor(sec % 60);
        return `${m}:${s < 10 ? '0' : ''}${s}`;
    }

    updatePlayerPanelUI() {
        const info = this.currentPlayingTrack || window.MCLibraryPlayer?.getTrackInfo?.();
        const titleEl = document.getElementById('dp-track-title');
        const artistEl = document.getElementById('dp-track-artist');
        const playBtn = document.getElementById('dp-play-btn');

        if (titleEl) titleEl.textContent = info?.title || 'No track playing';
        if (artistEl) artistEl.textContent = info?.artist || (this.isPlayingState ? 'Playing' : 'Select a track to start listening');
        if (playBtn) playBtn.textContent = this.isPlayingState ? '⏸' : '▶';

        const curTime = window.MCLibraryPlayer?.getCurrentTime?.() ?? 0;
        const duration = window.MCLibraryPlayer?.getDuration?.() ?? 0;
        const curEl = document.getElementById('dp-current-time');
        const durEl = document.getElementById('dp-total-time');
        const slider = document.getElementById('dp-progress-slider');

        if (curEl) curEl.textContent = this.formatSec(curTime);
        if (durEl) durEl.textContent = this.formatSec(duration);
        if (slider && duration > 0) {
            slider.value = (curTime / duration) * 100;
        }
    }

    startProgressTicker() {
        this.stopProgressTicker();
        this.progressTickerId = setInterval(() => {
            if (this.dominoPlayerPanel && !this.dominoPlayerPanel.classList.contains('is-hidden')) {
                const curTime = window.MCLibraryPlayer?.getCurrentTime?.() ?? 0;
                const duration = window.MCLibraryPlayer?.getDuration?.() ?? 0;
                const curEl = document.getElementById('dp-current-time');
                const durEl = document.getElementById('dp-total-time');
                const slider = document.getElementById('dp-progress-slider');

                if (curEl) curEl.textContent = this.formatSec(curTime);
                if (durEl) durEl.textContent = this.formatSec(duration);
                if (slider && duration > 0 && !slider.matches(':active')) {
                    slider.value = (curTime / duration) * 100;
                }
            }
        }, 400);
    }

    stopProgressTicker() {
        if (this.progressTickerId) {
            clearInterval(this.progressTickerId);
            this.progressTickerId = null;
        }
    }

    syncAutoplayModeUI(modeOverride) {
        let mode = modeOverride;
        if (!mode) {
            mode = window.MCLibraryPlayer?.getAutoplayMode?.()
                || (() => { try { return localStorage.getItem('mc_autoplay_mode'); } catch (e) { return null; } })()
                || 'algorithm';
        }
        mode = mode === 'queue' ? 'queue' : 'algorithm';

        document.querySelectorAll('#dp-query-mode-pills .dp-pill').forEach(b => {
            b.classList.toggle('active', b.dataset.autoplayMode === mode);
        });

        const autoText = document.getElementById('dp-auto-text');
        if (autoText) {
            autoText.textContent = mode === 'queue'
                ? 'Plays library tracks sequentially in queue order'
                : 'Auto-picks next matching track when song ends';
        }
    }

    populateNextQueryFilters() {
        this.syncAutoplayModeUI();
        const channelSelect = document.getElementById('dp-query-channel');
        if (channelSelect && channelSelect.options.length <= 1) {
            const channels = window.MCLibraryPlayer?.getChannels?.() || [];
            channels.forEach(ch => {
                const opt = document.createElement('option');
                opt.value = ch;
                opt.textContent = ch;
                channelSelect.appendChild(opt);
            });
        }
        const filters = window.MCLibraryPlayer?.getNextFilters?.();
        if (filters) {
            if (channelSelect && filters.activeChannel) channelSelect.value = filters.activeChannel;
            if (filters.bpmPreset) {
                document.querySelectorAll('#dp-query-bpm-pills .dp-pill').forEach(b => {
                    b.classList.toggle('active', b.dataset.bpm === filters.bpmPreset);
                });
            }
            if (filters.energyPreset) {
                document.querySelectorAll('#dp-query-energy-pills .dp-pill').forEach(b => {
                    b.classList.toggle('active', b.dataset.energy === filters.energyPreset);
                });
            }
            const moodSelect = document.getElementById('dp-query-mood');
            if (moodSelect && filters.moodTag) moodSelect.value = filters.moodTag;
            const artistLaneBtn = document.getElementById('dp-query-artist-lane');
            if (artistLaneBtn) {
                artistLaneBtn.classList.toggle('active', Boolean(filters.artistLane));
                artistLaneBtn.textContent = filters.artistLane ? 'On (Only Current Artist)' : 'Off (All Artists)';
            }
        }
    }

    refreshNextCandidates() {
        const listEl = document.getElementById('dp-candidates-list');
        if (!listEl) return;

        let candidates = window.MCLibraryPlayer?.getNextCandidates?.() || [];
        if (!candidates.length && window.appData?.playlist?.length) {
            const activeId = window.MCLibraryPlayer?.getActiveTrackId?.();
            candidates = window.appData.playlist
                .filter(t => !activeId || String(t.id) !== String(activeId))
                .slice(0, 5);
        }

        listEl.innerHTML = '';
        if (!candidates.length) {
            listEl.innerHTML = '<div class="dp-candidate-empty">No upcoming tracks match current filters.</div>';
            return;
        }

        candidates.slice(0, 6).forEach((track, i) => {
            const item = document.createElement('div');
            item.className = 'dp-candidate-item';

            const info = document.createElement('div');
            info.className = 'dp-candidate-info';

            const title = document.createElement('div');
            title.className = 'dp-candidate-title';
            title.textContent = `${i + 1}. ${track.title || 'Untitled Track'}`;

            const meta = document.createElement('div');
            meta.className = 'dp-candidate-meta';
            const metaParts = [];
            if (track.artist || track.artistname) metaParts.push(track.artist || track.artistname);
            if (track.bpm) metaParts.push(`${track.bpm} BPM`);
            if (track.genre) metaParts.push(track.genre);
            meta.textContent = metaParts.join(' • ');

            info.appendChild(title);
            info.appendChild(meta);

            const playBtn = document.createElement('button');
            playBtn.type = 'button';
            playBtn.className = 'dp-candidate-play';
            playBtn.textContent = '▶ Play';
            playBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                if (window.MCLibraryPlayer?.play) {
                    window.MCLibraryPlayer.play(track.id);
                } else if (typeof window.playTrack === 'function') {
                    window.playTrack(track.id);
                }
                this.updatePlayerPanelUI();
                this.refreshNextCandidates();
            });

            item.appendChild(info);
            item.appendChild(playBtn);
            listEl.appendChild(item);
        });
    }

    // ===== KAI Chat Functions =====
    openHiddenElements() {
        // Make hidden elements visible with a magic effect
        const hiddenElements = document.querySelectorAll('[style*="display: none"]');
        const temporarilyHidden = document.querySelectorAll('.temporarily-hidden');
        
        // Show sidebar loader if it exists
        if (this.sidebarLoader) {
            this.showLoader('..Magic..');
            setTimeout(() => {
                this.hideLoader();
            }, 2000);
        }
        
        // Show other hidden elements with animation
        hiddenElements.forEach((element, index) => {
            setTimeout(() => {
                element.style.display = 'block';
                element.style.opacity = '0';
                element.style.transform = 'scale(0.8)';
                element.style.transition = 'all 0.5s cubic-bezier(.2,.9,.2,1)';
                
                setTimeout(() => {
                    element.style.opacity = '1';
                    element.style.transform = 'scale(1)';
                }, 50);
            }, index * 100);
        });
        
        // Show temporarily hidden elements
        temporarilyHidden.forEach((element, index) => {
            setTimeout(() => {
                element.classList.remove('temporarily-hidden');
                element.style.opacity = '0';
                element.style.transform = 'translateY(20px)';
                element.style.transition = 'all 0.6s cubic-bezier(.2,.9,.2,1)';
                
                setTimeout(() => {
                    element.style.opacity = '1';
                    element.style.transform = 'translateY(0)';
                }, 50);
            }, index * 150);
        });
        
        // Show a notification
        this.showNotification('🔮 Hidden elements revealed!', 'success');
        
        console.log('🎵 Open button clicked - hidden elements made visible');
    }

    hideKAIAssistant() {
        if (this.kaiAssistant) {
            this.kaiAssistant.style.display = 'none';
        }
        if (this.kaiQuickAsk) {
            this.kaiQuickAsk.style.display = 'block';
        }
        if (this.kaiDomino) {
            this.kaiDomino.style.display = 'block';
        }
        this.isKAIHidden = true;
    }

    showKAIAssistant() {
        if (this.kaiAssistant) {
            this.kaiAssistant.style.display = 'block';
        }
        if (this.kaiQuickAsk) {
            this.kaiQuickAsk.style.display = 'none';
        }
        if (this.kaiDomino) {
            this.kaiDomino.style.display = 'none';
        }
        this.isKAIHidden = false;
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `sidebar-notification notification-${type}`;
        notification.textContent = message;
        
        // Style the notification
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 12px 20px;
            border-radius: 8px;
            color: white;
            font-weight: 500;
            z-index: 10001;
            animation: slideInRight 0.3s ease-out;
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.2);
            max-width: 300px;
            font-size: 14px;
        `;
        
        // Set background based on type
        const backgrounds = {
            success: 'linear-gradient(135deg, #10b981, #059669)',
            error: 'linear-gradient(135deg, #ef4444, #dc2626)',
            warning: 'linear-gradient(135deg, #f59e0b, #d97706)',
            info: 'linear-gradient(135deg, #3b82f6, #1e40af)',
            magic: 'linear-gradient(135deg, #ff7a18, #00e5ff)'
        };
        
        notification.style.background = backgrounds[type] || backgrounds.info;
        
        // Add to page
        document.body.appendChild(notification);
        
        // Auto remove after 3 seconds
        setTimeout(() => {
            notification.style.animation = 'slideOutRight 0.3s ease-out';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }, 3000);
        
        console.log(`🎵 Notification: ${message}`);
    }

    showKAIChat() {
        if (!this.kaiChat) return;

        this.isChatVisible = true;
        this.kaiChat.style.display = 'flex';
        
        // Trigger entrance animation
        setTimeout(() => {
            this.kaiChat.classList.add('visible');
        }, 10);

        // Focus input
        setTimeout(() => {
            if (this.kaiChatInput) {
                this.kaiChatInput.focus();
            }
        }, 300);
    }

    hideKAIChat() {
        if (!this.kaiChat) return;

        this.isChatVisible = false;
        this.kaiChat.classList.remove('visible');
        
        setTimeout(() => {
            this.kaiChat.style.display = 'none';
        }, 300);
    }

    minimizeKAIChat() {
        this.hideKAIChat();
        // Could add minimized state here if needed
    }

    initializeKAIChat() {
        // Add welcome message if not already present
        const welcomeExists = this.kaiChatMessages?.querySelector('.kai-welcome-message');
        if (!welcomeExists && this.kaiChatMessages) {
            const welcomeDiv = document.createElement('div');
            welcomeDiv.className = 'kai-welcome-message';
            welcomeDiv.innerHTML = `
                <strong><img src="/static/img/KIQAI3.png" alt="KAI" width="20" height="20" style="vertical-align: middle; border-radius: 50%; margin-right: 4px;">KAI:</strong> Hello! I'm here to help you with MusicChain! Ask me about:
                <ul>
                    <li>🎵 Current track playing</li>
                    <li>👥 Artists online in this channel</li>
                    <li>🎤 Live session information</li>
                    <li>🔍 Song recognition (like Shazam!)</li>
                    <li>💬 Any questions about MusicChain!</li>
                </ul>
            `;
            this.kaiChatMessages.appendChild(welcomeDiv);
        }
    }

    sendKAIMessage() {
        if (!this.kaiChatInput || !this.kaiChatMessages) return;

        const message = this.kaiChatInput.value.trim();
        if (!message) return;

        // Add user message
        this.addChatMessage(message, 'user');
        
        // Clear input
        this.kaiChatInput.value = '';

        // Process message and generate response
        this.processKAIMessage(message);
    }

    addChatMessage(message, sender = 'user') {
        if (!this.kaiChatMessages) return;

        const messageDiv = document.createElement('div');
        messageDiv.className = `kai-message ${sender}`;
        
        const contentDiv = document.createElement('div');
        contentDiv.className = 'kai-message-content';
        const labelStrong = document.createElement('strong');
        if (sender === 'user') {
            labelStrong.textContent = 'You:';
        } else {
            const img = document.createElement('img');
            img.src = '/static/img/KIQAI3.png';
            img.alt = 'KAI';
            img.width = 20;
            img.height = 20;
            img.style.verticalAlign = 'middle';
            img.style.borderRadius = '50%';
            img.style.marginRight = '4px';
            labelStrong.appendChild(img);
            labelStrong.appendChild(document.createTextNode('KAI:'));
        }
        contentDiv.appendChild(labelStrong);
        contentDiv.appendChild(document.createTextNode(' ' + String(message ?? '')));
        
        const timeDiv = document.createElement('div');
        timeDiv.className = 'kai-message-time';
        timeDiv.textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        
        messageDiv.appendChild(contentDiv);
        messageDiv.appendChild(timeDiv);
        
        this.kaiChatMessages.appendChild(messageDiv);
        
        // Scroll to bottom
        this.kaiChatMessages.scrollTop = this.kaiChatMessages.scrollHeight;
    }

    async processKAIMessage(message) {
        // Show typing indicator
        this.showKAITyping();

        // Simulate AI processing delay
        await new Promise(resolve => setTimeout(resolve, 1000 + Math.random() * 1000));

        // Generate response based on message content
        const response = this.generateKAIResponse(message);
        
        // Hide typing indicator
        this.hideKAITyping();
        
        // Add AI response
        this.addChatMessage(response, 'kai');
    }

    generateKAIResponse(message) {
        const lowerMessage = message.toLowerCase();

        // Track-related questions
        if (lowerMessage.includes('track') || lowerMessage.includes('song') || lowerMessage.includes('playing')) {
            if (this.currentTrack) {
                return `🎵 Currently playing: "${this.currentTrack.title}" by ${this.currentTrack.artist}. This track has ${this.currentTrack.listens || 0} plays!`;
            } else {
                return '🎵 No track is currently playing. Start playing some music to see track information!';
            }
        }

        // Artist-related questions
        if (lowerMessage.includes('artist') || lowerMessage.includes('online') || lowerMessage.includes('channel')) {
            return '👥 I can see several artists are currently online! The most active artists in this channel are creating amazing music. Would you like me to help you discover new artists?';
        }

        // Live session questions
        if (lowerMessage.includes('live') || lowerMessage.includes('session')) {
            return '🎤 There are live sessions happening right now! You can join them from the Live Sessions page. Artists are broadcasting their music live!';
        }

        // Song recognition
        if (lowerMessage.includes('recognize') || lowerMessage.includes('shazam') || lowerMessage.includes('identify')) {
            return '🔍 I can help identify songs! Play a track and I will analyze it for you. My music recognition system can identify most songs within seconds!';
        }

        // General help
        if (lowerMessage.includes('help') || lowerMessage.includes('what can you do')) {
            return '💬 I can help you with:\n• 🎵 Track information and recognition\n• 👥 Artist discovery\n• 🎤 Live session details\n• 🔍 Music identification\n• 💬 General MusicChain questions\n\nWhat would you like to know?';
        }

        // Default response
        const responses = [
            'That\'s interesting! I\'m here to help with MusicChain. Could you tell me more about what you\'d like to know?',
            '🎵 I\'d love to help! Try asking me about tracks, artists, live sessions, or song recognition!',
            '💬 Great question! I can assist with track information, artist details, and much more. What specific information are you looking for?',
            '🔍 I\'m here to help you explore MusicChain! Ask me about playing tracks, finding artists, or live sessions.'
        ];
        
        return responses[Math.floor(Math.random() * responses.length)];
    }

    showKAITyping() {
        if (!this.kaiChatMessages) return;

        const typingDiv = document.createElement('div');
        typingDiv.className = 'kai-message kai typing';
        typingDiv.id = 'kai-typing';
        typingDiv.innerHTML = `
            <div class="kai-message-content">
                <strong><img src="/static/img/KIQAI3.png" alt="KAI" width="20" height="20" style="vertical-align: middle; border-radius: 50%; margin-right: 4px;">KAI:</strong>
                <span class="typing-dots">
                    <span>.</span><span>.</span><span>.</span>
                </span>
            </div>
        `;
        
        this.kaiChatMessages.appendChild(typingDiv);
        this.kaiChatMessages.scrollTop = this.kaiChatMessages.scrollHeight;
    }

    hideKAITyping() {
        const typingIndicator = document.getElementById('kai-typing');
        if (typingIndicator) {
            typingIndicator.remove();
        }
    }

    // ===== Integration with existing systems =====
    showLoaderForOperation(operation) {
        const texts = {
            'loading': '..Loading..',
            'connecting': '..Connecting..',
            'streaming': '..Streaming..',
            'processing': '..Processing..',
            'analyzing': '..Analyzing..',
            'recognizing': '..Recognizing..'
        };
        
        this.showLoader(texts[operation] || '..Loading..');
    }

    // ===== Cleanup =====
    cleanup() {
        // Remove event listeners and cleanup
        this.hideLoader();
        this.hideKAIChat();
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.sidebarKAIIntegration = new SidebarKAIIntegration();
    
    // Global access for other scripts
    window.showSidebarLoader = (text) => {
        document.dispatchEvent(new CustomEvent('showSidebarLoader', { detail: { text } }));
    };
    
    window.hideSidebarLoader = () => {
        document.dispatchEvent(new CustomEvent('hideSidebarLoader'));
    };
    
    window.updateSidebarText = (text) => {
        document.dispatchEvent(new CustomEvent('updateSidebarText', { detail: { text } }));
    };
    
    window.trackPlaying = (trackData) => {
        document.dispatchEvent(new CustomEvent('trackPlaying', { detail: trackData }));
    };
    
    console.log('🎵 Sidebar KAI Integration ready');

    // ===== Master Universal Audio Mutex: Enforce Single Audio Site-Wide =====
    // Intercepts any HTML5 audio or video starting playback via capture phase.
    // Immediately pauses any other media stream to prevent duplicate/overlapping songs.
    const globalPlayerMediaIds = new Set(['mc-global-audio', 'mc-global-video', 'mc-mini-video']);

    document.addEventListener('play', (e) => {
        const activeMedia = e.target;
        if (!activeMedia || (activeMedia.tagName !== 'AUDIO' && activeMedia.tagName !== 'VIDEO')) return;
        if (activeMedia.paused) return;

        const activeIsGlobalPlayer = globalPlayerMediaIds.has(activeMedia.id);

        // 1. Pause all other audio and video elements in the DOM.
        // The mini player's audio and muted highlight reel are one player:
        // starting the reel must not pause the track (that was dropping
        // listenings before a pentablock could be committed).
        document.querySelectorAll('audio, video').forEach((media) => {
            if (media === activeMedia || media.paused) return;
            if (activeIsGlobalPlayer && globalPlayerMediaIds.has(media.id)) return;
            if (window.MCLibraryPlayer?.isPlaybackCompanion?.(activeMedia, media)) return;
            try { media.pause(); } catch (_) {}
        });

        // 2. Pause playlistManager off-DOM audio if distinct
        if (window.playlistManager && window.playlistManager.audio && window.playlistManager.audio !== activeMedia) {
            try {
                window.playlistManager.audio.pause();
                window.playlistManager.isPlaying = false;
                if (typeof window.playlistManager.updatePlayPauseButton === 'function') {
                    window.playlistManager.updatePlayPauseButton();
                }
            } catch (_) {}
        }

        // 3. Pause MCGlobalPlayer if another player started
        const gAudio = document.getElementById('mc-global-audio');
        const gVideo = document.getElementById('mc-global-video');
        if (window.MCGlobalPlayer && !activeIsGlobalPlayer && activeMedia !== gAudio && activeMedia !== gVideo) {
            try {
                if (window.MCGlobalPlayer.isPlaying && typeof window.MCGlobalPlayer.pause === 'function') {
                    window.MCGlobalPlayer.pause();
                }
            } catch (_) {}
        }
    }, true);
});
