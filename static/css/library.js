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
    let isTrackPlaying = {};
    let lastPlayStart = {};
    let listeningIncremented = {};
    let lastCommittedPlaytime = {};
    let lastPlayedTrackId = null;
    let mcAttachedEl = null; // Track attached media element to prevent re-attachment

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
        Object.entries({ ...wavesurfers, ...videoPlayers }).forEach(([id, player]) => {
            if (id !== String(excludeTrackId) && isTrackPlaying[id]) {
                handleTrackPause(id, player);
            }
        });
    }

    // -------------------- CLEANUP & CACHING --------------------
    function cleanupAllTracks() {
        console.log("🧹 Cleaning up all tracks before page unload");
        Object.entries({ ...wavesurfers, ...videoPlayers }).forEach(([trackId, player]) => {
            if (isTrackPlaying[trackId]) {
                handleTrackPause(trackId, player);
                handleTrackEnd(trackId);
            }
        });
        
        // Save cache to localStorage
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
        console.log("🎵 playTrack function called with trackId:", trackId);
        const player = wavesurfers[trackId] || videoPlayers[trackId];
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
                const playWhenReady = () => {
                    console.log("🎵 Media loaded, now playing...");
                    player.play?.();
                    player.playVideo?.();
                };
                
                if (mediaElement.readyState >= 2) {
                    playWhenReady();
                } else {
                    mediaElement.addEventListener('loadeddata', playWhenReady, { once: true });
                    mediaElement.addEventListener('canplay', playWhenReady, { once: true });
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
        } else {
            console.warn(`🎵 WaveSurfer ${trackId} media element not available`);
        }

        isTrackPlaying[trackId] = true;
        lastPlayStart[trackId] = Date.now();
        console.info(`[PLAYER] Playing track ${trackId}`);

        // ===== MusicChain Visualizer Integration =====
        // Get track metadata from the playlist data
        const trackData = window.appData?.playlist?.find(track => track.id === trackId);
        console.log("🎵 playTrack called with trackId:", trackId, "trackData:", trackData);
        
        if (trackData && window.MCVisualizer) {
            console.log("🔗 Found MCVisualizer and trackData, attempting to connect...");
            
            // For MP3 files with WaveSurfer, connect to WaveSurfer's audio context
            // In v7, we need to access the media element directly
            if (player.getMediaElement && typeof player.getMediaElement === 'function') {
                console.log("🎵 Connecting visualizer to WaveSurfer v7 media element");
                
                // Add delay to ensure WaveSurfer is fully ready
                setTimeout(() => {
                    try {
                        const mediaElement = player.getMediaElement && typeof player.getMediaElement === 'function' ? player.getMediaElement() : null;
                        if (mediaElement && window.MCVisualizer) {
                            // ✅ only attach if it's a new element
                            if (mcAttachedEl !== mediaElement) {
                                mcAttachedEl = mediaElement;
                                window.MCVisualizer.attachToMediaElement(mediaElement);
                                console.log("✅ Visualizer attached to new element");
                            } else {
                                console.log("🔄 Visualizer already attached to this element");
                            }

                            window.MCVisualizer.showNowPlaying(
                                trackData.title || "Unknown Track",
                                trackData.artist || "Unknown Artist"
                            );

                            // Optional: inform overlay system about track changes
                            window.dispatchEvent(new CustomEvent("mc:trackchange", { detail: { trackId } }));

                            console.log("✅ Visualizer connected");
                        } else {
                            console.log("❌ Could not get WaveSurfer media element or MCVisualizer");
                        }
                    } catch (error) {
                        console.error("❌ Error connecting visualizer:", error);
                    }
                }, 300); // Delay to ensure WaveSurfer is fully initialized
            } else if (player.tagName === 'VIDEO' || player.querySelector?.('video')) {
                // Handle video players
                console.log("🎬 Found video player, connecting visualizer");
                const videoElement = player.tagName === 'VIDEO' ? player : player.querySelector('video');
                
                if (videoElement) {
                    console.log("🎬 Connecting to video element:", videoElement);
                    
                    // Create a new AudioContext for video visualizer
                    const videoContext = new (window.AudioContext || window.webkitAudioContext)();
                    const videoAnalyser = videoContext.createAnalyser();
                    videoAnalyser.fftSize = 256;
                    videoAnalyser.smoothingTimeConstant = 0.85;
                    
                    // Create MediaElementSource from video
                    const videoSource = videoContext.createMediaElementSource(videoElement);
                    videoSource.connect(videoAnalyser);
                    videoAnalyser.connect(videoContext.destination);
                    
                    // Tell MCVisualizer to use this analyser
                    window.MCVisualizer?.useExternalAnalyser(videoContext, videoAnalyser);
                    
                    window.MCVisualizer?.showNowPlaying(
                        trackData.title || "Unknown Track",
                        trackData.artist || "Unknown Artist"
                    );
                    
                    // Store for cleanup
                    window.videoVisualizerContext = videoContext;
                    window.videoVisualizerSource = videoSource;
                    
                    console.log("✅ Visualizer successfully connected to video player");
                } else {
                    console.log("❌ Could not find video element");
                }
            } else {
                console.log("❌ Could not find WaveSurfer audio context or video player");
                // Fallback to audio element
                const audioElement = document.querySelector(`#audio-${trackId}`);
                if (audioElement) {
                    console.log("🎵 Falling back to audio element for visualizer");
                    window.MCVisualizer.attachToMediaElement(audioElement);
                    window.MCVisualizer.showNowPlaying(
                        trackData.title || "Unknown Track",
                        trackData.artist || "Unknown Artist"
                    );
                }
            }
        } else {
            console.warn("⚠️ MCVisualizer not available or no trackData found");
            console.log("window.MCVisualizer:", !!window.MCVisualizer);
            console.log("window.appData:", !!window.appData);
        }

        // ===== Resource Tracker Integration =====
        // Dispatch track playing event for resource tracker
        const trackMetadata = {
            id: trackId,
            title: trackData?.title || 'Unknown Track',
            artist: trackData?.artistname || 'Unknown Artist'
        };
        document.dispatchEvent(new CustomEvent('trackPlaying', { detail: trackMetadata }));
    }

    function handleTrackPause(trackId, player) {
        if (!trackId || !player) return;
        const currentTime = player.getCurrentTime?.() ?? player.currentTime ?? 0;
        commitPlaytime(trackId, currentTime);
        player.pause?.();
        isTrackPlaying[trackId] = false;
        listeningIncremented[trackId] = false;
        lastPlayStart[trackId] = null;

        // ===== Resource Tracker Integration =====
        document.dispatchEvent(new CustomEvent('trackPaused', { detail: { id: trackId } }));

        // ===== MusicChain Visualizer Integration =====
        if (window.MCVisualizer) {
            window.MCVisualizer.setPaused(true);
        }
    }

    function handleTrackEnd(trackId) {
        const player = wavesurfers[trackId] || videoPlayers[trackId];
        if (!player) return;

        handleTrackPause(trackId, player);
        const totalTime = player.getCurrentTime?.() ?? player.currentTime ?? player.getDuration?.() ?? player.duration ?? 0;
        player.stop?.();
        player.pause?.();
        isTrackPlaying[trackId] = false;
        listeningIncremented[trackId] = false;
        lastPlayStart[trackId] = null;

        // ===== Resource Tracker Integration =====
        document.dispatchEvent(new CustomEvent('trackEnded', { detail: { id: trackId } }));

        // ===== MusicChain Visualizer Integration =====
        if (window.MCVisualizer) {
            window.MCVisualizer.setPaused(true);
            window.MCVisualizer.hideNowPlaying();
        }
    }

    function switchTrack(trackId, player) {
        if (!trackId || !player || isTrackPlaying[trackId]) return;
        if (lastPlayedTrackId && lastPlayedTrackId !== trackId) handleTrackEnd(lastPlayedTrackId);
        lastPlayedTrackId = trackId;
        
        // Fix 2: Ensure AudioContext is resumed on user interaction
        try {
            window.MCVisualizer?.audioCtx?.resume?.();
        } catch (e) {
            console.warn("🎵 Could not resume audio context:", e);
        }
        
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

        // Show loading state immediately to prevent fuel color screen
        mountEl.innerHTML = '<div style="display: flex; align-items: center; justify-content: center; height: 73px; color: #00ffff; font-size: 12px;">Loading waveform...</div>';

        const ws = WaveSurfer.create({
        container: mountSelector,
        waveColor: "rgba(0, 255, 255, 0.7)",
        progressColor: "rgba(0, 255, 255, 0.9)",
        cursorColor: "#00fff2ff",
        cursorWidth: 2,
        barWidth: Math.max(2, Math.floor(w / 500)),
        height: 73,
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

        ws.on("ready", () => {
        const durationEl = document.getElementById(`duration-${trackId}`);
        if (durationEl) durationEl.textContent = formatTime(ws.getDuration());
        
        // Debug: Check media element state
        const mediaElement = ws.getMediaElement();
        console.log(`🎵 WaveSurfer ${trackId} media element:`, mediaElement);
        console.log(`🎵 WaveSurfer ${trackId} media src:`, mediaElement?.src);
        console.log(`🎵 WaveSurfer ${trackId} readyState:`, mediaElement?.readyState);
        
        // Add event listeners for debugging
        if (mediaElement) {
            mediaElement.addEventListener('play', () => console.log(`🎵 WaveSurfer ${trackId} playing`));
            mediaElement.addEventListener('pause', () => console.log(`🎵 WaveSurfer ${trackId} paused`));
            mediaElement.addEventListener('ended', () => console.log(`🎵 WaveSurfer ${trackId} ended`));
            mediaElement.addEventListener('error', (e) => console.error(`🎵 WaveSurfer ${trackId} error:`, e));
            mediaElement.addEventListener('stalled', () => console.warn(`🎵 WaveSurfer ${trackId} stalled`));
        } else {
            console.warn(`🎵 WaveSurfer ${trackId} media element is null`);
        }
        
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
            if (ws.options?.progressColor !== rgba(0, 255, 255, 0.9)) {
                console.log(`🎵 Setting progress color from ${ws.options?.progressColor} to #ff6b35`);
                ws.setOptions({ progressColor: rgba(0, 255, 255, 0.7) });
            }
            if (ws.options?.cursorColor !== rgba(0, 255, 255, 0.9)) {
                console.log(`🎵 Setting cursor color from ${ws.options?.cursorColor} to #f7931e`);
                ws.setOptions({ cursorColor: rgba(0, 255, 255, 0.7) });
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

        ws.on("audioprocess", () => {
        const timeEl = document.getElementById(`current-time-${trackId}`);
        if (timeEl) timeEl.textContent = formatTime(ws.getCurrentTime());
        });

        ws.on("finish", () => handleTrackEnd(trackId));

        document
        .querySelector(`.play-button[data-track-id="${trackId}"]`)
        ?.addEventListener("click", () => switchTrack(trackId, ws));

        document
        .querySelector(`.pause-button[data-track-id="${trackId}"]`)
        ?.addEventListener("click", () => handleTrackPause(trackId, ws));

        document
        .querySelector(`#volume-${trackId}`)
        ?.addEventListener("input", (e) => ws.setVolume(parseFloat(e.target.value)));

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

        // Initialize volume to 50% (0.5)
        video.volume = 0.5;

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

        document.querySelector(`.play-button[data-track-id="${trackId}"]`)
            ?.addEventListener("click", () => switchTrack(trackId, video));

        document.querySelector(`.pause-button[data-track-id="${trackId}"]`)
            ?.addEventListener("click", () => handleTrackPause(trackId, video));

        // Volume control for video players
        document.querySelector(`#volume-${trackId}`)?.addEventListener("input", e => {
            const scaledVolume = parseFloat(e.target.value) * 0.5; // cap at 50%
            video.volume = scaledVolume;
        });
    });

    // -------------------- VISIBILITY / UNLOAD SAFEGUARDS --------------------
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

    // Add proper cleanup on page unload to prevent multiple blockchain commits
    window.addEventListener("beforeunload", cleanupAllTracks);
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
            this.element = document.getElementById('resource-tracker');
            if (!this.element) return;

            this.bindEvents();
            this.extractResourcesFromPage();
            this.startAutoUpdate();
            this.startPlaytimeTracking();
            console.log('🛢️ Library Resource Tracker initialized');
        },

        bindEvents() {
            // Only bind click event if this is the resource tracker button
            if (this.element && this.element.id === 'resource-tracker') {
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
                sidebar.classList.toggle('show');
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
                this.commitPlaytime();
                this.playtimeStartTime = null;
            }
        },

        onTrackEnd(trackData) {
            if (this.activeTrackId === trackData.id) {
                this.commitPlaytime();
                this.activeTrackId = null;
                this.playtimeStartTime = null;
                this.currentPlaytime = 0;
            }
        },

        async commitPlaytime() {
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
            this.updateInterval = setInterval(() => {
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
});
