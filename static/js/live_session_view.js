// Live Session View - WebRTC, Chat, and Real-time Features

// Initialize shared status object for automation panel
if (!window.liveSessionStatus) {
    window.liveSessionStatus = {
        isHost: false,
        isSharing: false,
        isReceivingStream: false,
        hasReceivedOffer: false,
        obs: false,
        pipeline: false,
        monitoring: false,
        database: true,
        socketConnected: false
    };
}

// Event-driven status updater with throttling
function updateLiveSessionStatus(patch, reason = 'unknown') {
    const now = Date.now();
    
    // Initialize throttle tracking
    if (!window.liveSessionView || !window.liveSessionView._lastStatusUpdate) {
        if (window.liveSessionView) {
            window.liveSessionView._lastStatusUpdate = 0;
        }
    }
    
    // Skip if liveSessionView not ready
    if (!window.liveSessionView) {
        console.warn('⚠️ [STATUS] liveSessionView not ready, skipping update');
        return;
    }
    
    // Stronger throttling to prevent feedback loops (1500ms minimum)
    if (now - window.liveSessionView._lastStatusUpdate < 1500) {
        return; // Skip update to prevent storm
    }
    
    // Skip non-critical monitoring state changes that cause loops
    if (reason === 'media_flow_inactive' || reason === 'audio_level_low') {
        // Only allow these if they haven't fired recently
        if (window.liveSessionView._lastNonCriticalUpdate && 
            now - window.liveSessionView._lastNonCriticalUpdate < 3000) {
            return;
        }
        window.liveSessionView._lastNonCriticalUpdate = now;
    }
    
    window.liveSessionView._lastStatusUpdate = now;
    
    const prev = { ...window.liveSessionStatus };
    window.liveSessionStatus = {
        ...window.liveSessionStatus,
        ...patch
    };
    
    console.log('🤖 [STATUS UPDATE]', {
        reason,
        prev,
        patch,
        next: window.liveSessionStatus
    });
    
    // Emit events for state changes
    if (window.liveSessionBus) {
        Object.keys(patch).forEach(key => {
            if (prev[key] !== window.liveSessionStatus[key]) {
                const eventName = `${key}_changed`;
                window.liveSessionBus.emit(eventName, {
                    from: prev[key],
                    to: window.liveSessionStatus[key],
                    reason
                });
            }
        });
        
        // Emit general status update event
        window.liveSessionBus.emit('status_updated', {
            reason,
            prev,
            patch,
            next: window.liveSessionStatus
        });
    }
}

// 🚌 LiveSession Event Bus - Event-driven architecture
class LiveSessionEventBus {
    constructor() {
        this.listeners = {};
        this.debugMode = false;
    }

    on(event, handler) {
        if (!this.listeners[event]) {
            this.listeners[event] = [];
        }
        this.listeners[event].push(handler);
    }

    off(event, handler) {
        if (this.listeners[event]) {
            this.listeners[event] = this.listeners[event].filter(h => h !== handler);
        }
    }

    emit(event, data) {
        if (this.debugMode || event === '*') {
            console.log('🧭 [EventBus]', event, data);
        }

        // Wildcard listeners
        if (this.listeners['*']) {
            for (const handler of this.listeners['*']) {
                handler(event, data);
            }
        }

        // Specific event listeners
        if (!this.listeners[event]) return;
        
        for (const handler of this.listeners[event]) {
            try {
                handler(data);
            } catch (error) {
                console.error('❌ [EventBus] Handler error for event', event, error);
            }
        }
    }

    enableDebug() {
        this.debugMode = true;
        console.log('🐛 [EventBus] Debug mode enabled');
    }

    clear() {
        this.listeners = {};
        console.log('🧹 [EventBus] All listeners cleared');
    }
}

// Global event bus instance
window.liveSessionBus = new LiveSessionEventBus();

// Debug function for LiveSession core
window.debugLiveSessionCore = () => {
    console.log("====== LiveSession Core Debug ======");
    console.log("Status:", window.liveSessionStatus);
    console.log("Host:", {
        isHost: window.liveSessionStatus.isHost,
        sharing: window.liveSessionStatus.isSharing
    });
    console.log("Pipeline:", {
        active: window.liveSessionStatus.pipeline,
        viewers: window.liveSessionView?.viewerCount || 0
    });
    console.log("Monitoring:", window.liveSessionStatus.monitoring);
    console.log("Event Bus Listeners:", Object.keys(window.liveSessionBus.listeners));
    console.log("================================");
};

// Enable event bus debug mode
window.enableLiveSessionDebug = () => {
    window.liveSessionBus.enableDebug();
    console.log('🐛 LiveSession debug mode enabled - watch for 🧭 [EventBus] logs');
};

// 🎵 Live Session Core Class
class LiveSessionView {
    constructor() {
        // Media state management
        this.mediaState = {
            wantVideo: true,
            wantAudio: true,
            stream: null,
            lastVideoError: null
        };
        
        // Extract session ID from URL path /live_session/{id}/view
        const pathParts = window.location.pathname.split('/');
        this.sessionId = pathParts[2]; // Gets the session ID from position 2
        
        // Validate session ID
        if (!this.sessionId || isNaN(this.sessionId)) {
            console.error('❌ Invalid session ID:', this.sessionId);
            this.showNotification('Invalid session ID. Please check the URL and try again.', 'error');
            return;
        }
        
        console.log('🎥 Initializing LiveSessionView for session:', this.sessionId);
        
        // Read host role from meta tag
        const isHostMeta = document.querySelector('meta[name="is-host"]')?.getAttribute('content');
        this.isHost = isHostMeta === 'true';
        this.isViewer = !this.isHost;

        // Endpoint URLs rendered by the template (single source of truth)
        this.endpoints = this.readSessionEndpoints();
        
        console.log('🎭 [ROLE DEBUG] Initial role from meta tag:', {
            isHostMeta,
            isHost: this.isHost,
            isViewer: this.isViewer
        });
        
        // Event-driven status management
        this._lastStatusUpdate = 0;
        this._statusThrottle = 1200; // 1.2 seconds minimum between updates
        this._lastFlowState = null;
        this._lastMediaFlowState = null;
        
        this.socket = null;
        this.localStream = null;           // Camera/mic stream
        this.cameraStream = null;           // Separate camera stream
        this.screenShareStream = null;       // Separate screen share stream
        this.peers = {};
        this.isBroadcasting = false;
        this.viewerCount = 0;
        this.startTime = Date.now();
        
        // Viewer bootstrap state
        this._bootstrapRunning = false;
        this._receiverStarted = false;
        this._modeInitialized = false;
        
        // WebRTC initialization guard
        this.mediaInitStarted = false;
        
        // Viewer request deduplication - prevent multiple offers for same viewer
        this._pendingViewerRequests = new Set(); // viewerSid -> timestamp
        
        // Pipeline state management
        this.pipelineActive = false;
        
        this.initializeElements();
        this.initializeSocket();
        // WebRTC initialization moved to after socket join ACK
        this.initializeChat();
        this.initializeBroadcastControls();
        this.startSessionTimer();

        if (!this.isHost) {
            this.startWatchtimeTracking();
        }
    }
    
    stopStream(stream) {
        if (!stream) return;
        for (const track of stream.getTracks()) {
            track.stop();
        }
    }

    // Helper method to ensure WebRTC is initialized before accessing it
    ensureWebRTCReady() {
        if (!window.liveWebRTC || !window.webrtcViewerCore) {
            console.warn('⚠️ WebRTC not initialized yet');
            return false;
        }
        return true;
    }

    // Helper method to wait for WebRTCViewerCore to be available
    async waitForWebRTCViewerCore(maxRetries = 10, delay = 100) {
        // Check immediately first
        if (typeof WebRTCViewerCore !== 'undefined') {
            console.log('✅ WebRTCViewerCore class is available immediately');
            return true;
        }

        // If script is being loaded dynamically, wait a bit longer
        if (window._webrtcScriptLoading) {
            console.log('⏳ WebRTC script loading detected, extending wait time...');
            maxRetries = Math.max(maxRetries, 20);
        }

        for (let i = 0; i < maxRetries; i++) {
            if (typeof WebRTCViewerCore !== 'undefined') {
                console.log(`✅ WebRTCViewerCore class is available (${i + 1}/${maxRetries})`);
                return true;
            }
            console.log(`⏳ Waiting for WebRTCViewerCore class... (${i + 1}/${maxRetries})`);
            await new Promise(resolve => setTimeout(resolve, delay));
        }
        console.error('❌ WebRTCViewerCore class not available after waiting');
        return false;
    }

    // Helper method to dynamically load WebRTC script if needed
    async loadWebRTCScript() {
        // Check if classes are already available
        if (typeof WebRTCViewerCore !== 'undefined') {
            console.log('✅ WebRTC classes already available, skipping dynamic load');
            return true;
        }

        // Check if script is already being loaded
        if (window._webrtcScriptLoading) {
            console.log('⏳ WebRTC script already loading, waiting...');
            let attempts = 0;
            while (window._webrtcScriptLoading && attempts < 50) {
                await new Promise(resolve => setTimeout(resolve, 100));
                attempts++;
            }
            return typeof WebRTCViewerCore !== 'undefined';
        }

        console.log('🔄 Dynamically loading WebRTC script...');
        window._webrtcScriptLoading = true;
        
        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = '/static/js/live_session_webrtc.js?v=20260309-2';
            script.onload = () => {
                console.log('✅ WebRTC script loaded successfully');
                window._webrtcScriptLoading = false;
                // Give a brief moment for classes to be available
                setTimeout(() => {
                    if (typeof WebRTCViewerCore !== 'undefined') {
                        resolve(true);
                    } else {
                        console.error('❌ WebRTC script loaded but WebRTCViewerCore not available');
                        reject(new Error('WebRTCViewerCore not available after script load'));
                    }
                }, 100);
            };
            script.onerror = () => {
                console.error('❌ Failed to load WebRTC script');
                window._webrtcScriptLoading = false;
                reject(new Error('Failed to load WebRTC script'));
            };
            document.head.appendChild(script);
        });
    }
    
    initializeElements() {
        console.log('🔧 Creating device select elements...');
        
        // Cache all video elements - explicit 1:1 mapping
        this.hostVideo = document.getElementById('hostVideo');
        this.screenShareVideo = document.getElementById('screenShareVideo');
        this.localScreenShareVideo = document.getElementById('localScreenShareVideo');
        this.viewerRemoteVideo = document.getElementById('viewerRemoteVideo');
        this.viewerScreenVideo = document.getElementById('viewerScreenVideo');
        
        // Cache all containers
        this.hostContainer = document.getElementById('hostContainer');
        this.screenShareContainer = document.getElementById('screenShareContainer');
        this.localScreenShareContainer = document.getElementById('localScreenShareContainer');
        this.viewerRemoteContainer = document.getElementById('viewerRemoteContainer');
        this.viewerScreenContainer = document.getElementById('viewerScreenContainer');
        
        // Control elements
        this.toggleMuteBtn = document.getElementById('toggleMute');
        this.toggleVideoBtn = document.getElementById('toggleVideo');
        this.toggleCameraBtn = document.getElementById('toggleCamera');
        this.toggleMicrophoneBtn = document.getElementById('toggleMicrophone');
        this.toggleScreenShareBtn = document.getElementById('toggleScreenShare');
        this.toggleBroadcastBtn = document.getElementById('toggleBroadcast');
        this.recordSessionBtn = document.getElementById('recordSession');
        
        // Session duration element
        this.sessionDurationEl = document.getElementById('sessionDuration');
        
        // Viewer count element
        this.viewerCountEl = document.getElementById('viewerCount');
        
        // Tip count element
        this.tipCountEl = document.getElementById('tipCount');
        
        // Device select elements (will be created dynamically)
        this.cameraSelect = null;
        this.micSelect = null;
        
        // Pending streams for viewer
        this.pendingRemoteCameraStream = null;
        this.pendingRemoteScreenStream = null;
        
        // DOM readiness diagnostics
        console.log('🔧 DOM READY', {
            hostVideo: !!this.hostVideo,
            screenShareVideo: !!this.screenShareVideo,
            viewerRemoteVideo: !!this.viewerRemoteVideo,
            viewerScreenVideo: !!this.viewerScreenVideo,
            hostContainer: !!this.hostContainer,
            viewerRemoteContainer: !!this.viewerRemoteContainer,
            viewerScreenContainer: !!this.viewerScreenContainer
        });
        
        // Create a hidden device controls container
        const deviceControls = document.createElement('div');
        deviceControls.id = 'device-controls';
        deviceControls.style.cssText = `
            position: fixed;
            top: 10px;
            right: 10px;
            z-index: 1000;
            background: rgba(0,0,0,0.8);
            color: white;
            padding: 10px;
            border-radius: 5px;
            display: none;
        `;
        document.body.appendChild(deviceControls);
        this.deviceControls = deviceControls;
        
        // Chat elements
        this.chatMessages = document.getElementById('chatMessages');
        this.chatInput = document.getElementById('chatInput');
        this.sendMessageBtn = document.getElementById('sendMessage');
        this.participantsList = document.getElementById('participantsList');
        
        // Re-initialize chat elements if DOM wasn't ready during construction
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                this.reinitializeChatElements();
            });
        }
    }
    
    async logInboundVideoStats() {
        try {
            const pc = window.webrtcViewerCore?.pc;
            if (!pc) {
                console.warn('⚠️ No receiver peer connection for stats');
                return;
            }
            
            const stats = await pc.getStats();
            stats.forEach(report => {
                if (report.type === 'inbound-rtp' && report.kind === 'video') {
                    console.log('📊 inbound video stats', {
                        bytesReceived: report.bytesReceived,
                        framesDecoded: report.framesDecoded,
                        framesReceived: report.framesReceived,
                        keyFramesDecoded: report.keyFramesDecoded,
                        frameWidth: report.frameWidth,
                        frameHeight: report.frameHeight
                    });
                }
            });
        } catch (err) {
            console.warn('⚠️ Failed to get inbound video stats:', err);
        }
    }
    
    // Centralized function to show viewer video state and hide overlays
    showViewerVideoState() {
        const container = document.getElementById("viewerScreenContainer");
        const video = document.getElementById("viewerScreenVideo");
        const overlay = document.querySelector("#viewerScreenContainer .video-overlay")
            || document.querySelector(".video-overlay");
        const modal = document.querySelector(".modal.viewer-loading-modal")
            || document.querySelector(".viewer-loading-modal")
            || document.querySelector(".stream-loading-modal");

        console.log("🎯 [Viewer] Showing video state and hiding overlays", {
            container: !!container,
            video: !!video,
            overlay: !!overlay,
            modal: !!modal
        });

        // Make container and video visible
        if (container) {
            container.classList.remove("mc-hidden");
            container.style.display = "block";
        }
        if (video) {
            video.classList.remove("mc-hidden");
            video.style.display = "block";
        }

        // Hide overlay with multiple methods
        if (overlay) {
            overlay.classList.add("mc-hidden", "is-hidden");
            overlay.style.display = "none";
            overlay.style.visibility = "hidden";
            overlay.style.opacity = "0";
            overlay.style.pointerEvents = "none";

            console.log("✅ [Viewer] Hid video overlay", {
                className: overlay.className,
                display: getComputedStyle(overlay).display
            });
        }

        // Hide loading modal with multiple methods
        if (modal) {
            modal.classList.add("mc-hidden");
            modal.style.display = "none";
            modal.style.visibility = "hidden";
            modal.style.opacity = "0";
            modal.style.pointerEvents = "none";

            console.log("✅ [Viewer] Hid loading modal", {
                className: modal.className,
                display: getComputedStyle(modal).display
            });
        }
    }
    
    async attachViewerCameraStream(stream) {
        console.log('📹 ATTACH CAMERA', {
            elementExists: !!this.viewerRemoteVideo,
            streamId: stream?.id,
            tracks: stream?.getTracks().map(t => ({
                kind: t.kind,
                label: t.label,
                readyState: t.readyState,
                enabled: t.enabled
            }))
        });
        
        this.pendingRemoteCameraStream = stream;

        if (!this.viewerRemoteVideo) {
            console.error('❌ viewerRemoteVideo missing');
            return;
        }

        if (this.viewerRemoteVideo.srcObject !== stream) {
            // Warn if we're overwriting an existing stream
            if (this.viewerRemoteVideo.srcObject) {
                console.warn('⚠️ [Viewer] Video element already has a stream, overwriting:', {
                    existingStreamId: this.viewerRemoteVideo.srcObject.id,
                    newStreamId: stream.id
                });
            }
            
            this.viewerRemoteVideo.srcObject = stream;
        }

        // Set autoplay attributes for browser compliance
        this.viewerRemoteVideo.autoplay = true;
        this.viewerRemoteVideo.playsInline = true;
        this.viewerRemoteVideo.muted = true; // Start muted to comply with autoplay policies
        this.viewerRemoteContainer.style.display = 'block';

        // Add track lifecycle monitoring
        if (stream) {
            stream.getTracks().forEach(track => {
                track.onmute = () => console.warn('🔇 track muted', track.kind, track.id);
                track.onunmute = () => console.log('🔊 track unmuted', track.kind, track.id);
                track.onended = () => console.warn('🛑 track ended', track.kind, track.id);
                
                console.log('🎬 initial track state', {
                    kind: track.kind,
                    id: track.id,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    label: track.label
                });
            });
        }

        // Enhanced autoplay handling with metadata wait
        const attemptPlay = async () => {
            try {
                await this.viewerRemoteVideo.play();
                console.log('✅ viewer camera play OK', {
                    paused: this.viewerRemoteVideo.paused,
                    readyState: this.viewerRemoteVideo.readyState,
                    currentTime: this.viewerRemoteVideo.currentTime,
                    videoWidth: this.viewerRemoteVideo.videoWidth,
                    videoHeight: this.viewerRemoteVideo.videoHeight
                });
            } catch (err) {
                console.warn('⚠️ viewer camera play blocked', err, {
                    paused: this.viewerRemoteVideo.paused,
                    readyState: this.viewerRemoteVideo.readyState,
                    videoWidth: this.viewerRemoteVideo.videoWidth,
                    videoHeight: this.viewerRemoteVideo.videoHeight
                });
                
                // Show tap to start overlay if autoplay blocked
                if (err.name === 'NotAllowedError') {
                    this.showTapToStartOverlay(this.viewerRemoteVideo);
                } else {
                    // For other errors, try waiting for metadata and retry
                    console.log('🔄 Waiting for video metadata before retry...');
                    this.viewerRemoteVideo.onloadedmetadata = () => {
                        console.log('📺 Video metadata loaded, retrying play...');
                        setTimeout(() => attemptPlay(), 100);
                    };
                }
            }
        };

        // Wait for metadata before attempting play
        if (this.viewerRemoteVideo.readyState >= 1) {
            // Video already has metadata, try playing immediately
            attemptPlay();
        } else {
            // Wait for metadata before playing
            this.viewerRemoteVideo.onloadedmetadata = () => {
                console.log('📺 Video metadata loaded, attempting play...');
                attemptPlay();
            };
            
            // Fallback: try playing after a short delay
            setTimeout(() => {
                if (this.viewerRemoteVideo.paused) {
                    console.log('🔄 Timeout fallback: attempting play...');
                    attemptPlay();
                }
            }, 1000);
        }
    }
    
    async attachViewerScreenStream(stream) {
        console.log('🖥️ ATTACH SCREEN', {
            elementExists: !!this.viewerScreenVideo,
            streamId: stream?.id,
            tracks: stream?.getTracks().map(t => ({
                kind: t.kind,
                enabled: t.enabled,
                muted: t.muted,
                readyState: t.readyState,
                settings: t.getSettings()
            }))
        });
        
        this.pendingRemoteScreenStream = stream;

        if (!this.viewerScreenVideo) {
            // Fall back to viewerRemoteVideo if viewerScreenVideo is not in DOM
            if (this.viewerRemoteVideo) {
                console.warn('⚠️ viewerScreenVideo missing, falling back to viewerRemoteVideo');
                return this.attachViewerCameraStream(stream);
            }
            console.error('❌ viewerScreenVideo missing');
            return;
        }

        if (this.viewerScreenVideo.srcObject !== stream) {
            // Warn if we're overwriting an existing stream
            if (this.viewerScreenVideo.srcObject) {
                console.warn('⚠️ [Viewer] Screen video already has a stream, overwriting:', {
                    existingStreamId: this.viewerScreenVideo.srcObject.id,
                    newStreamId: stream.id
                });
            }
            
            this.viewerScreenVideo.srcObject = stream;
        }

        // CRITICAL FIX: Force container visibility with maximum specificity
        if (this.viewerScreenContainer) {
            // Remove all hiding classes and styles with maximum force
            this.viewerScreenContainer.classList.remove('mc-hidden', 'hidden', 'empty');
            
            // Override inline styles and CSS with !important
            this.viewerScreenContainer.style.setProperty('display', 'block', 'important');
            this.viewerScreenContainer.style.setProperty('visibility', 'visible', 'important');
            this.viewerScreenContainer.style.setProperty('opacity', '1', 'important');
            this.viewerScreenContainer.style.setProperty('pointer-events', 'auto', 'important');
            
            // Set proper dimensions
            this.viewerScreenContainer.style.width = '100%';
            this.viewerScreenContainer.style.height = '100%';
            this.viewerScreenContainer.style.minHeight = '360px';
            this.viewerScreenContainer.style.position = 'relative';
            this.viewerScreenContainer.style.background = '#000';
            
            // Add CSS class to mark as active for CSS targeting
            this.viewerScreenContainer.classList.add('screen-share-active');
            
            console.log('🖼️ [Viewer] FORCED container visible:', {
                display: this.viewerScreenContainer.style.display,
                visibility: this.viewerScreenContainer.style.visibility,
                opacity: this.viewerScreenContainer.style.opacity,
                className: this.viewerScreenContainer.className,
                computed: window.getComputedStyle(this.viewerScreenContainer).display
            });
        }

        // Force video element visibility with maximum specificity
        this.viewerScreenVideo.style.setProperty('display', 'block', 'important');
        this.viewerScreenVideo.style.setProperty('visibility', 'visible', 'important');
        this.viewerScreenVideo.style.setProperty('opacity', '1', 'important');
        this.viewerScreenVideo.classList.remove('mc-hidden', 'hidden', 'empty');
        this.viewerScreenVideo.classList.add('screen-share-active');

        // Set video properties
        this.viewerScreenVideo.autoplay = true;
        this.viewerScreenVideo.playsInline = true;
        this.viewerScreenVideo.muted = true; // Start muted to comply with autoplay policies
        this.viewerScreenVideo.style.width = '100%';
        this.viewerScreenVideo.style.height = '100%';
        this.viewerScreenVideo.style.objectFit = 'contain';
        this.viewerScreenVideo.style.background = '#000';

        // CRITICAL: Hide overlay when video actually starts playing
        const hideViewerOverlay = () => {
            const overlay = this.viewerScreenContainer?.querySelector('.video-overlay');
            if (overlay) {
                overlay.style.display = 'none';
                overlay.style.pointerEvents = 'none';
                overlay.classList.add('mc-hidden');
                console.log('🎯 [Overlay] Hidden viewer screen overlay');
            }
        };

        // Hide overlay when video starts playing
        this.viewerScreenVideo.onplaying = () => {
            console.log('▶️ [Viewer] Screen video really playing - hiding overlay');
            this.showViewerVideoState();
        };

        // Also hide on metadata load as backup
        this.viewerScreenVideo.onloadedmetadata = () => {
            console.log('📐 [Viewer] Metadata loaded - hiding overlay');
            this.showViewerVideoState();
        };

        // Add comprehensive track lifecycle monitoring
        if (stream) {
            stream.getTracks().forEach(track => {
                track.onmute = () => {
                    console.warn('🔇 [Viewer] Screen track MUTED', {
                        kind: track.kind,
                        id: track.id,
                        muted: track.muted,
                        enabled: track.enabled
                    });
                    
                    // Ensure video plays when track unmutes
                    this.viewerScreenVideo.play().catch(err => {
                        console.warn('❌ [Viewer] Play failed on unmute:', err);
                    });
                };
                
                track.onended = () => {
                    console.warn('🛑 [Viewer] Screen track ENDED', {
                        kind: track.kind,
                        id: track.id,
                        muted: track.muted,
                        enabled: track.enabled,
                        readyState: track.readyState
                    });
                };
                
                console.log('🎬 [Viewer] Initial track state', {
                    kind: track.kind,
                    id: track.id,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    label: track.label
                });

                // If track is muted but enabled, try to force it active
                if (track.enabled && track.muted) {
                    console.log('🔄 [Viewer] Track is enabled but muted, attempting refresh...');
                    const originalEnabled = track.enabled;
                    track.enabled = false;
                    setTimeout(() => {
                        track.enabled = originalEnabled;
                        console.log('🔄 [Viewer] Track refresh completed');
                    }, 200);
                }
            });
        }

        // Enhanced video element monitoring
        this.viewerScreenVideo.onloadedmetadata = () => {
            console.log('📐 [Viewer] Screen video metadata loaded', {
                videoWidth: this.viewerScreenVideo.videoWidth,
                videoHeight: this.viewerScreenVideo.videoHeight,
                readyState: this.viewerScreenVideo.readyState,
                paused: this.viewerScreenVideo.paused
            });
        };

        this.viewerScreenVideo.oncanplay = () => {
            console.log('✅ [Viewer] Screen video can play');
        };

        this.viewerScreenVideo.onplaying = () => {
            console.log('▶️ [Viewer] Screen video is playing', {
                videoWidth: this.viewerScreenVideo.videoWidth,
                videoHeight: this.viewerScreenVideo.videoHeight,
                paused: this.viewerScreenVideo.paused,
                currentTime: this.viewerScreenVideo.currentTime
            });
            
            // Use centralized function to hide overlays
            this.showViewerVideoState();
        };

        this.viewerScreenVideo.onstalled = () => {
            console.warn('⏸️ [Viewer] Screen video stalled');
        };

        this.viewerScreenVideo.onerror = (err) => {
            console.error('❌ [Viewer] Screen video error:', err);
        };

        console.log('✅ [Viewer] Screen stream attached - waiting for WebRTC connection to start playback');

        // Check top visible element at video center
        setTimeout(() => {
            const r = this.viewerScreenVideo.getBoundingClientRect();
            const x = r.left + r.width / 2;
            const y = r.top + r.height / 2;
            const topElement = document.elementFromPoint(x, y);
            
            console.log('🎯 [Debug] Top element at video center:', {
                element: topElement?.tagName,
                id: topElement?.id,
                className: topElement?.className,
                isVideo: topElement === this.viewerScreenVideo,
                isContainer: topElement === this.viewerScreenContainer
            });

            // Check for common overlays
            ['.loading-overlay', '.popup', '.modal', '.backdrop', '.reconnect-overlay', '.calculating-overlay', '.empty-state'].forEach(sel => {
                document.querySelectorAll(sel).forEach(el => {
                    const cs = window.getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    if (
                      cs.display !== 'none' &&
                      cs.visibility !== 'hidden' &&
                      cs.opacity !== '0' &&
                      rect.width > 0 &&
                      rect.height > 0
                    ) {
                        console.log('🔍 [Debug] Visible modal/backdrop:', {
                            el,
                            id: el.id,
                            className: el.className,
                            zIndex: cs.zIndex,
                            pointerEvents: cs.pointerEvents,
                            rect: {
                                top: rect.top,
                                left: rect.left,
                                width: rect.width,
                                height: rect.height
                            }
                        });
                    }
                });
            });
        }, 500);

        // Check if frames are actually advancing - reduced frequency and less intrusive
        let lastTime = 0;
        let blackFrameCount = 0;
        let totalFrameCount = 0;
        let isCheckingFrames = true;
        
        const frameChecker = setInterval(() => {
            // Stop checking if user has interacted with video (unmuted)
            if (!this.viewerScreenVideo.muted && isCheckingFrames) {
                console.log('🔊 [Frame Check] Video unmuted by user, stopping frame analysis');
                isCheckingFrames = false;
                clearInterval(frameChecker);
                return;
            }
            
            const currentTime = this.viewerScreenVideo.currentTime;
            if (lastTime === 0) {
                lastTime = currentTime;
                return;
            }
            
            const timeAdvanced = currentTime > lastTime;
            totalFrameCount++;
            
            // Only check for black frames if video appears to be playing but might have issues
            if (this.viewerScreenVideo.videoWidth > 0 && this.viewerScreenVideo.videoHeight > 0 && !timeAdvanced && totalFrameCount > 3) {
                const canvas = document.createElement('canvas');
                canvas.width = Math.min(this.viewerScreenVideo.videoWidth, 320); // Smaller sample for performance
                canvas.height = Math.min(this.viewerScreenVideo.videoHeight, 240);
                const ctx = canvas.getContext('2d');
                
                try {
                    ctx.drawImage(this.viewerScreenVideo, 0, 0, canvas.width, canvas.height);
                    const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
                    const pixels = imageData.data;
                    let totalBrightness = 0;
                    
                    // Sample every 4th pixel for performance
                    for (let i = 0; i < pixels.length; i += 16) {
                        const r = pixels[i];
                        const g = pixels[i + 1];
                        const b = pixels[i + 2];
                        totalBrightness += (r + g + b) / 3;
                    }
                    
                    const avgBrightness = totalBrightness / (pixels.length / 16);
                    
                    if (avgBrightness < 10) { // Slightly higher threshold for better detection
                        blackFrameCount++;
                        console.warn('⚠️ [Frame Check] Black screen detected!', {
                            avgBrightness: avgBrightness.toFixed(2),
                            blackFrameCount,
                            totalFrameCount,
                            blackPercentage: ((blackFrameCount / totalFrameCount) * 100).toFixed(1) + '%'
                        });
                        
                        // If we have consistent black frames, try to recover
                        if (blackFrameCount >= 3 && (blackFrameCount / totalFrameCount) > 0.7) {
                            console.error('❌ [Frame Check] Persistent black screen detected - attempting recovery');
                            this.handleBlackScreenRecovery();
                            clearInterval(frameChecker);
                            return;
                        }
                    } else {
                        blackFrameCount = 0; // Reset counter on non-black frame
                    }
                } catch (e) {
                    console.warn('⚠️ [Frame Check] Failed to analyze frame:', e);
                }
            }
            
            console.log('🎬 [Frame Check]', {
                currentTime: currentTime.toFixed(3),
                lastTime: lastTime.toFixed(3),
                advanced: timeAdvanced,
                paused: this.viewerScreenVideo.paused,
                ended: this.viewerScreenVideo.ended,
                readyState: this.viewerScreenVideo.readyState,
                blackFrameCount,
                totalFrameCount,
                muted: this.viewerScreenVideo.muted
            });
            
            if (!timeAdvanced && !this.viewerScreenVideo.paused && this.viewerScreenVideo.muted) {
                console.warn('⚠️ [Frame Check] Video not advancing despite playing state!');
            }
            
            lastTime = currentTime;
        }, 2000); // Reduced frequency from 1s to 2s

        // Clean up after 15 seconds (longer to account for slower startups)
        setTimeout(() => {
            if (isCheckingFrames) {
                clearInterval(frameChecker);
                console.log('🎬 [Frame Check] Frame checking completed normally');
            }
        }, 15000);

        // Log video element state for debugging
        setTimeout(() => {
            const rect = this.viewerScreenVideo.getBoundingClientRect();
            const styles = window.getComputedStyle(this.viewerScreenVideo);
            console.log('🖼️ [Viewer] Screen video element state:', {
                width: rect.width,
                height: rect.height,
                display: styles.display,
                visibility: styles.visibility,
                opacity: styles.opacity,
                zIndex: styles.zIndex,
                paused: this.viewerScreenVideo.paused,
                videoWidth: this.viewerScreenVideo.videoWidth,
                videoHeight: this.viewerScreenVideo.videoHeight,
                readyState: this.viewerScreenVideo.readyState
            });

            // Debug layout chain
            this.logLayoutChain(this.viewerScreenVideo);
            
            // Take frame snapshots to detect black content
            this.takeFrameSnapshots();
        }, 1000);
    }
    
    // Take frame snapshots to diagnose video content
    takeFrameSnapshots() {
        const video = this.viewerScreenVideo;
        if (!video || video.videoWidth === 0 || video.videoHeight === 0) {
            return;
        }
        
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext('2d', { willReadFrequently: true });
        
        const samplePoints = [
            { x: 10, y: 10, name: 'top-left' },
            { x: video.videoWidth / 2, y: video.videoHeight / 2, name: 'center' },
            { x: video.videoWidth - 10, y: video.videoHeight - 10, name: 'bottom-right' }
        ];
        
        console.log('📸 [Snapshot] Analyzing video content...');
        
        try {
            ctx.drawImage(video, 0, 0);
            
            samplePoints.forEach(point => {
                const pixelData = ctx.getImageData(point.x, point.y, 1, 1).data;
                const [r, g, b, a] = pixelData;
                
                console.log(`📸 [Snapshot] ${point.name} pixel:`, {
                    rgba: `[${r},${g},${b},${a}]`,
                    isBlack: r < 10 && g < 10 && b < 10,
                    isWhite: r > 245 && g > 245 && b > 245,
                    brightness: (r + g + b) / 3
                });
            });
            
            // Check overall image brightness
            const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
            const pixels = imageData.data;
            let totalBrightness = 0;
            let blackPixelCount = 0;
            
            for (let i = 0; i < pixels.length; i += 4) {
                const r = pixels[i];
                const g = pixels[i + 1];
                const b = pixels[i + 2];
                const brightness = (r + g + b) / 3;
                totalBrightness += brightness;
                
                if (brightness < 10) blackPixelCount++;
            }
            
            const avgBrightness = totalBrightness / (pixels.length / 4);
            const blackPercentage = (blackPixelCount / (pixels.length / 4)) * 100;
            
            console.log('📸 [Snapshot] Video content analysis:', {
                avgBrightness: avgBrightness.toFixed(2),
                blackPercentage: blackPercentage.toFixed(1) + '%',
                isMostlyBlack: blackPercentage > 90,
                isMostlyWhite: avgBrightness > 240,
                resolution: `${canvas.width}x${canvas.height}`,
                totalPixels: pixels.length / 4
            });
            
        } catch (error) {
            console.error('📸 [Snapshot] Failed to capture frame:', error);
        }
    }

    logLayoutChain(element) {
        let node = element;
        let depth = 0;

        console.log('🧱 [Layout Debug] Starting layout chain analysis for:', element?.id);

        while (node && depth < 6) {
            const rect = node.getBoundingClientRect();
            const cs = window.getComputedStyle(node);

            console.log(`🧱 [Layout ${depth}]`, {
                tag: node.tagName,
                id: node.id,
                className: node.className,
                width: rect.width,
                height: rect.height,
                display: cs.display,
                position: cs.position,
                visibility: cs.visibility,
                overflow: cs.overflow
            });

            node = node.parentElement;
            depth += 1;
        }
    }

    async attachViewerCameraStream(stream) {
        console.log('🎥 ATTACH CAMERA', {
            elementExists: !!this.viewerRemoteVideo,
            streamId: stream?.id,
            tracks: stream?.getTracks().map(t => ({
                kind: t.kind,
                label: t.label,
                readyState: t.readyState,
                enabled: t.enabled
            }))
        });
        
        if (!this.viewerRemoteVideo) {
            console.error('❌ viewerRemoteVideo missing');
            return;
        }

        if (this.viewerRemoteVideo.srcObject !== stream) {
            this.viewerRemoteVideo.srcObject = stream;
        }

        this.viewerRemoteVideo.autoplay = true;
        this.viewerRemoteVideo.playsInline = true;
        this.viewerRemoteVideo.muted = true; // Muted first for autoplay, unmute later
        this.viewerRemoteContainer.style.display = 'block';

        // Try to play with proper autoplay handling
        try {
            await this.viewerRemoteVideo.play();
            console.log('✅ viewer camera playing (muted)');
            // Show unmute button for user interaction
            this.showUnmuteButton(this.viewerRemoteVideo);
        } catch (err) {
            if (err.name === 'NotAllowedError') {
                console.warn('⚠️ viewer camera play blocked - requires user interaction', err);
                this.showTapToStartOverlay(this.viewerRemoteVideo);
            } else {
                console.warn('⚠️ viewer camera play failed', err);
            }
        }
    }

    async attachHostCameraStream(stream) {
        console.log('🎥 ATTACH HOST CAMERA', {
            elementExists: !!this.hostVideo,
            streamId: stream?.id
        });
        
        if (!this.hostVideo) {
            console.error('❌ hostVideo missing');
            return;
        }

        if (this.hostVideo.srcObject !== stream) {
            this.hostVideo.srcObject = stream;
        }

        this.hostVideo.muted = true;
        this.hostVideo.autoplay = true;
        this.hostVideo.playsInline = true;

        // Try to play with proper autoplay handling
        try {
            await this.hostVideo.play();
            console.log('✅ host camera playing (muted)');
        } catch (err) {
            if (err.name === 'NotAllowedError') {
                console.warn('⚠️ host camera play blocked - requires user interaction', err);
                this.showTapToStartOverlay(this.hostVideo);
            } else {
                console.warn('⚠️ host camera play failed', err);
            }
        }
    }

    // Helper function for debugging screen share visibility
    forceScreenShareVisibility() {
        console.log('🔧 Forcing screen share visibility...');
        
        const container = document.getElementById('viewerScreenContainer');
        const video = document.getElementById('viewerScreenVideo');
        
        if (container) {
            container.classList.remove('mc-hidden', 'hidden', 'empty');
            container.classList.add('screen-share-active');
            container.style.setProperty('display', 'block', 'important');
            container.style.setProperty('visibility', 'visible', 'important');
            container.style.setProperty('opacity', '1', 'important');
            container.style.setProperty('pointer-events', 'auto', 'important');
            container.style.width = '100%';
            container.style.height = '100%';
            container.style.minHeight = '360px';
            container.style.background = '#000';
            
            console.log('✅ Container forced visible:', {
                display: container.style.display,
                computed: window.getComputedStyle(container).display,
                className: container.className
            });
        }
        
        if (video) {
            video.classList.remove('mc-hidden', 'hidden', 'empty');
            video.classList.add('screen-share-active');
            video.style.setProperty('display', 'block', 'important');
            video.style.setProperty('visibility', 'visible', 'important');
            video.style.setProperty('opacity', '1', 'important');
            video.style.width = '100%';
            video.style.height = '100%';
            video.style.objectFit = 'contain';
            video.style.background = '#000';
            
            console.log('✅ Video forced visible:', {
                display: video.style.display,
                computed: window.getComputedStyle(video).display,
                className: video.className,
                srcObject: !!video.srcObject
            });
        }
        
        // Hide any overlays
        const overlay = container?.querySelector('.video-overlay');
        if (overlay) {
            overlay.style.display = 'none';
            overlay.classList.add('mc-hidden');
            console.log('✅ Overlay hidden');
        }
        
        return { container: !!container, video: !!video };
    }

    // Handle black screen recovery
    handleBlackScreenRecovery() {
        console.log('🔧 [Recovery] Starting black screen recovery process...');
        
        // 1. Try to force video restart
        if (this.viewerScreenVideo && this.pendingRemoteScreenStream) {
            console.log('🔄 [Recovery] Attempting video restart...');
            
            // Save current time
            const currentTime = this.viewerScreenVideo.currentTime;
            
            // Clear srcObject and reattach
            this.viewerScreenVideo.srcObject = null;
            
            // Force a layout refresh
            this.viewerScreenVideo.style.display = 'none';
            this.viewerScreenVideo.offsetHeight; // Force reflow
            this.viewerScreenVideo.style.display = 'block';
            
            // Reattach stream
            setTimeout(() => {
                this.viewerScreenVideo.srcObject = this.pendingRemoteScreenStream;
                this.viewerScreenVideo.currentTime = currentTime;
                
                // Try to play
                this.viewerScreenVideo.play().then(() => {
                    console.log('✅ [Recovery] Video restart successful');
                }).catch(err => {
                    console.warn('⚠️ [Recovery] Video restart failed:', err);
                    this.tryAlternativeRecovery();
                });
            }, 100);
        } else {
            this.tryAlternativeRecovery();
        }
    }
    
    // Alternative recovery methods
    tryAlternativeRecovery() {
        console.log('🔧 [Recovery] Trying alternative recovery methods...');
        
        // 2. Request host to restart screen share
        if (this.socket && this.socket.emit) {
            console.log('📡 [Recovery] Requesting host to restart screen share...');
            this.socket.emit('request-screen-share-restart', {
                sessionId: this.sessionId,
                reason: 'black_screen_detected'
            });
        }
        
        // 3. Show user notification
        this.showNotification('Screen share appears to be black. Requesting host to restart sharing...', 'warning');
        
        // 4. Try to refresh WebRTC connection after delay
        setTimeout(() => {
            if (window.webrtcViewerCore && window.webrtcViewerCore.pc) {
                console.log('🔄 [Recovery] Refreshing WebRTC connection...');
                // WebRTCViewerCore doesn't have restartReceiverConnection, just recreate the peer
                window.webrtcViewerCore.pc.close();
                window.webrtcViewerCore.pc = null;
                window.webrtcViewerCore.ensurePeer();
            }
        }, 2000);
    }

    showTapToStartOverlay(videoElement) {
        console.log('🎬 Creating tap-to-start overlay for video element');
        
        const overlay = document.createElement('div');
        overlay.style.cssText = 'position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); background: rgba(0, 0, 0, 0.8); color: white; padding: 20px; border-radius: 8px; text-align: center; cursor: pointer; z-index: 1000;';
        overlay.innerHTML = '<div>🎬 Tap to Start Video</div><div style="font-size: 12px; margin-top: 8px;">Click to enable audio/video</div>';
        
        // Position overlay relative to video element
        const videoContainer = videoElement.parentElement;
        videoContainer.style.position = 'relative';
        videoContainer.appendChild(overlay);
        
        // Add click handler to start playback and remove overlay
        overlay.addEventListener('click', async () => {
            try {
                videoElement.muted = false; // Unmute for user interaction
                await videoElement.play();
                console.log('✅ Video started via user interaction');
                overlay.remove();
            } catch (err) {
                console.error('❌ User-initiated play still failed:', err);
                overlay.innerHTML = '<div>❌ Failed to Start</div><div style="font-size: 12px; margin-top: 8px;">Please check browser settings</div>';
            }
        });
    }

    showTapToStartOverlay(videoElement) {
        console.log('🎬 Creating tap-to-start overlay for video element');
        
        const overlay = document.createElement('div');
        overlay.style.cssText = 'position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%); background: rgba(0, 0, 0, 0.8); color: white; padding: 20px; border-radius: 8px; text-align: center; cursor: pointer; z-index: 1000;';
        overlay.innerHTML = '<div>🎬 Tap to Start Video</div><div style="font-size: 12px; margin-top: 8px;">Click to enable audio/video</div>';
        
        // Position overlay relative to video element
        const videoContainer = videoElement.parentElement;
        videoContainer.style.position = 'relative';
        videoContainer.appendChild(overlay);
        
        // Add click handler to start playback and remove overlay
        overlay.addEventListener('click', async () => {
            try {
                videoElement.muted = false; // Unmute for user interaction
                await videoElement.play();
                console.log('✅ Video started via user interaction');
                overlay.remove();
            } catch (err) {
                console.error('❌ User-initiated play still failed:', err);
                overlay.innerHTML = '<div>❌ Failed to Start</div><div style="font-size: 12px; margin-top: 8px;">Please check browser settings</div>';
            }
        });
    }

    showUnmuteButton(videoElement) {
        console.log('🔊 Creating unmute button for video element');
        
        // Check if unmute button already exists
        const existingButton = videoElement.parentElement?.querySelector('.unmute-button');
        if (existingButton) {
            existingButton.remove();
        }
        
        const unmuteButton = document.createElement('button');
        unmuteButton.className = 'unmute-button';
        unmuteButton.style.cssText = `
            position: absolute;
            bottom: 20px;
            right: 20px;
            background: rgba(0, 0, 0, 0.7);
            color: white;
            border: 2px solid white;
            border-radius: 50%;
            width: 50px;
            height: 50px;
            cursor: pointer;
            z-index: 1000;
            font-size: 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.3s ease;
        `;
        unmuteButton.innerHTML = '🔊';
        unmuteButton.title = 'Click to unmute audio';
        
        unmuteButton.addEventListener('click', () => {
            videoElement.muted = false;
            unmuteButton.remove();
            console.log('🔊 Video unmuted by user');
        });
        
        unmuteButton.addEventListener('mouseenter', () => {
            unmuteButton.style.background = 'rgba(255, 255, 255, 0.9)';
            unmuteButton.style.color = 'black';
        });
        
        unmuteButton.addEventListener('mouseleave', () => {
            unmuteButton.style.background = 'rgba(0, 0, 0, 0.7)';
            unmuteButton.style.color = 'white';
        });
        
        // Add to video container
        const container = videoElement.parentElement;
        if (container && container.style.position !== 'relative') {
            container.style.position = 'relative';
        }
        container?.appendChild(unmuteButton);
    }

    createDeviceSelects() {
        console.log('🔧 Creating device select elements...');
        
        // Create a hidden device controls container
        const deviceControls = document.createElement('div');
        deviceControls.id = 'device-controls';
        deviceControls.style.cssText = 'position: fixed; bottom: 20px; right: 20px; background: rgba(0,0,0,0.8); padding: 15px; border-radius: 8px; color: white; z-index: 1000; min-width: 200px;';
        
        // Store reference for later use
        this.deviceControls = deviceControls;
        
        // Create camera select
        if (!this.cameraSelect) {
            const cameraLabel = document.createElement('label');
            cameraLabel.textContent = '📹 Camera:';
            cameraLabel.style.display = 'block';
            cameraLabel.style.marginBottom = '5px';
            
            this.cameraSelect = document.createElement('select');
            this.cameraSelect.id = 'cameraSelect';
            this.cameraSelect.style.cssText = `
                width: 100%;
                padding: 5px;
                margin-bottom: 10px;
                border: none;
                border-radius: 4px;
            `;
            
            deviceControls.appendChild(cameraLabel);
            deviceControls.appendChild(this.cameraSelect);
        }
        
        // Create microphone select
        if (!this.micSelect) {
            const micLabel = document.createElement('label');
            micLabel.textContent = '🎤 Microphone:';
            micLabel.style.display = 'block';
            micLabel.style.marginBottom = '5px';
            
            this.micSelect = document.createElement('select');
            this.micSelect.id = 'micSelect';
            this.micSelect.style.cssText = `
                width: 100%;
                padding: 5px;
                margin-bottom: 10px;
                border: none;
                border-radius: 4px;
            `;
            
            deviceControls.appendChild(micLabel);
            deviceControls.appendChild(this.micSelect);
        }
        
        // Add close button
        const closeBtn = document.createElement('button');
        closeBtn.textContent = '✕';
        closeBtn.style.cssText = `
            position: absolute;
            top: 5px;
            right: 5px;
            background: none;
            border: none;
            color: white;
            font-size: 16px;
            cursor: pointer;
        `;
        closeBtn.onclick = () => deviceControls.remove();
        
        deviceControls.style.position = 'relative';
        deviceControls.appendChild(closeBtn);
        
        document.body.appendChild(deviceControls);
        console.log('✅ Device controls created');
    }
    
    async rejoinLiveSession() {
        if (!this.socket || !this.socket.connected) {
            console.warn('[Rejoin] Socket not connected');
            return;
        }
        
        console.log('[Rejoin] Rejoining live session:', this.sessionId);
        
        this.socket.emit('join_live_session', {
            sessionId: this.sessionId,
            session_id: this.sessionId,
            role: this.isHost ? 'host' : 'viewer',
            username: this.username,
            display_name: this.displayName
        }, async (ack) => {   // ✅ FIX HERE
            if (!ack?.ok) {
                console.error('[Rejoin] Failed to rejoin session:', ack);
                return;
            }
            
            console.log('[Rejoin] Successfully rejoined session:', ack);
            
            // Restore role and status
            this.role = ack.role;
            this.isHost = ack.role === 'host';
            this.isViewer = ack.role === 'viewer';
            
            // Update shared status
            window.liveSessionStatus.isHost = this.isHost;
            window.liveSessionStatus.socketConnected = true;
            
            // Continue with viewer/host setup
            if (this.isViewer) {
                await this._continueViewerSetup(ack);  // now valid
            } else if (this.isHost) {
                this._continueHostSetup(ack);
            }
        });
    }
    
    _continueHostSetup(joinAck) {
        console.log('🎯 [Rejoin] Continuing host setup after rejoin');
        
        // CRITICAL: The normal join path goes through rejoinLiveSession() and never
        // through _viewerBootstrap(), so the host signaling handlers
        // (viewer_request_offer / viewer_joined / viewer_request_screen_share) must be
        // registered here as well. Without them viewers never receive an offer.
        if (this.isHost) {
            this.registerHostHandlers();
        }
        
        // Initialize WebRTC for host if not already done
        if (!this.webrtc) {
            console.log('🎥 [Rejoin] Initializing WebRTC for host...');
            
            // Check if LiveSessionWebRTC class is available
            if (typeof LiveSessionWebRTC === 'undefined') {
                console.error('❌ LiveSessionWebRTC class not loaded - waiting for script...');
                // More robust waiting - check for both class and DOM readiness
                let retryCount = 0;
                const maxRetries = 25; // 5 seconds max (25 * 200ms)
                
                const waitForClass = () => {
                    if (typeof LiveSessionWebRTC !== 'undefined') {
                        this.webrtc = new LiveSessionWebRTC(this.sessionId, true, false, false);
                        this.initializeWebRTC();
                    } else if (retryCount < maxRetries) {
                        retryCount++;
                        console.error(`❌ LiveSessionWebRTC still not available, retrying (${retryCount}/${maxRetries})...`);
                        setTimeout(waitForClass, 200);
                    } else {
                        console.error('❌ LiveSessionWebRTC failed to load after timeout - possible script error');
                        // Try to reload the script
                        const script = document.createElement('script');
                        script.src = '/static/js/live_session_webrtc.js';
                        script.onload = () => {
                            console.log('✅ LiveSessionWebRTC script reloaded, retrying...');
                            setTimeout(() => {
                                if (typeof LiveSessionWebRTC !== 'undefined') {
                                    this.webrtc = new LiveSessionWebRTC(this.sessionId, true, false, false);
                                    this.initializeWebRTC();
                                }
                            }, 100);
                        };
                        script.onerror = () => {
                            console.error('❌ Failed to reload LiveSessionWebRTC script');
                        };
                        document.head.appendChild(script);
                    }
                };
                
                // Start waiting, but also check if DOM is ready
                if (document.readyState === 'loading') {
                    document.addEventListener('DOMContentLoaded', waitForClass);
                } else {
                    waitForClass();
                }
                return;
            }
            
            this.webrtc = new LiveSessionWebRTC(this.sessionId, true, false, false);
            this.initializeWebRTC();
        }
        
        // Initialize WebRTC Screen Share for host if not already done
        if (!this.webrtcScreenShare) {
            console.log('🖥️ [Rejoin] Initializing WebRTC Screen Share for host...');
            this.initializeWebRTCScreenShare();
        }
        
        // Initialize host media if not already done
        if (!this.localStream) {
            console.log('🎬 [Rejoin] Initializing host media...');
            this.initializeHostMedia();
        }
        
        // Update shared status
        window.liveSessionStatus.isHost = true;
        window.liveSessionStatus.isSharing = false;
        console.log('🤖 [Host] Updated shared status - isHost = true');
    }
    
    async initializeHostMedia() {
        // Prevent duplicate media initialization
        console.log('🔍 [DEBUG] initializeHostMedia called, _mediaInitInProgress:', this._mediaInitInProgress);
        if (this._mediaInitInProgress) {
            console.log('⚠️ [Media] Media initialization already in progress, skipping');
            return;
        }
        
        this._mediaInitInProgress = true;
        
        try {
            console.log('🎬 [Host] Starting media initialization...');
            
            // Check if media devices are available
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                throw new Error('Media devices not supported in this browser');
            }
            
            // First, enumerate devices to see what's available
            const devices = await navigator.mediaDevices.enumerateDevices();
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            const audioDevices = devices.filter(device => device.kind === 'audioinput');
            
            console.log(`📹 Found ${videoDevices.length} cameras`);
            console.log(`🎤 Found ${audioDevices.length} microphones`);
            
            // Log detailed device information
            console.log('📹 Camera devices:', videoDevices.map(dev => ({
                deviceId: dev.deviceId,
                label: dev.label || 'Unknown Camera',
                groupId: dev.groupId,
                kind: dev.kind
            })));
            
            console.log('🎤 Microphone devices:', audioDevices.map(dev => ({
                deviceId: dev.deviceId,
                label: dev.label || 'Unknown Microphone', 
                groupId: dev.groupId,
                kind: dev.kind
            })));
            
            // Try different media configurations in order of preference
            const mediaConfigs = [
                // Try both video and audio first
                { video: true, audio: true },
                // Try video only
                { video: true, audio: false },
                // Try audio only
                { video: false, audio: true },
                // Try with lower constraints
                { 
                    video: { 
                        width: { min: 320, ideal: 640 },
                        height: { min: 240, ideal: 480 }
                    }, 
                    audio: true 
                },
                // Audio only as last resort
                { video: false, audio: true }
            ];
            
            let stream = null;
            let lastError = null;
            
            for (let i = 0; i < mediaConfigs.length; i++) {
                try {
                    console.log(`🔄 Trying configuration ${i + 1}:`, mediaConfigs[i]);
                    stream = await navigator.mediaDevices.getUserMedia(mediaConfigs[i]);
                    console.log('✅ Media access granted');
                    break;
                } catch (err) {
                    console.warn(`❌ Configuration ${i + 1} failed:`, err.message);
                    console.warn('❌ Full error details:', {
                        name: err.name,
                        message: err.message,
                        constraint: err.constraint,
                        toString: err.toString()
                    });
                    lastError = err;
                    
                    // If video fails with NotReadableError, disable video attempts
                    if (err.name === 'NotReadableError' || err.name === 'NotFoundError' || err.name === 'OverconstrainedError') {
                        if (mediaConfigs[i].video) {
                            this.mediaState.wantVideo = false;
                            this.mediaState.lastVideoError = err;
                            console.log('📹 Video disabled due to error:', err.message);
                        }
                    }
                    
                    // If audio fails with NotReadableError, disable audio attempts
                    if (err.name === 'NotReadableError' || err.name === 'NotFoundError' || err.name === 'OverconstrainedError') {
                        if (mediaConfigs[i].audio) {
                            this.mediaState.wantAudio = false;
                            this.mediaState.lastAudioError = err;
                            console.log('🎤 Audio disabled due to error:', err.message);
                        }
                    }
                }
            }
            
            if (!stream) {
                throw lastError || new Error('Unable to access any media devices');
            }
            
            this.localStream = stream;
            
            // IMPORTANT: Explicitly enable all tracks to ensure they are sent to viewers
            stream.getTracks().forEach(track => {
                track.enabled = true;
                console.log(`✅ [Host] Enabled ${track.kind} track: ${track.label} (enabled: ${track.enabled})`);
            });
            this.mediaState.stream = stream;
            
            // Log actual stream details
            const videoTracks = stream.getVideoTracks();
            const audioTracks = stream.getAudioTracks();
            
            console.log('📹 Stream obtained successfully:', {
                videoTracks: videoTracks.length,
                audioTracks: audioTracks.length,
                streamActive: stream.active,
                streamId: stream.id
            });
            
            if (videoTracks.length > 0) {
                console.log('📹 Video track details:', videoTracks.map(track => ({
                    id: track.id,
                    label: track.label,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    settings: track.getSettings()
                })));
            }
            
            if (audioTracks.length > 0) {
                console.log('🎤 Audio track details:', audioTracks.map(track => ({
                    id: track.id,
                    label: track.label,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    settings: track.getSettings()
                })));
            }
            
            // Update media state based on actual stream
            this.mediaState.wantVideo = stream.getVideoTracks().length > 0;
            this.mediaState.wantAudio = stream.getAudioTracks().length > 0;
            
            // Display local video if video tracks are available
            if (this.hostVideo && stream.getVideoTracks().length > 0) {
                this.hostVideo.srcObject = stream;
                console.log('📹 Local video displayed');
            } else {
                if (this.mediaState.wantVideo) {
                    console.warn('⚠️ Host video element not found but video tracks available');
                }
            }
            
            console.log('✅ Host media initialization complete');
            
            // CRITICAL: Pass the stream to screen share manager if it exists
            if (this.hostScreenShareManager && this.localStream) {
                console.log('🔗 [Host] Passing camera stream to screen share manager');
                this.hostScreenShareManager.setCameraStream(this.localStream);
            }
            
            // ✅ CRITICAL: Emit host_ready signal after media is fully initialized
            console.log('🎯 [Host] Media ready, emitting host_ready signal');
            console.log('🔍 [DEBUG] window.liveSocket exists:', !!window.liveSocket);
            console.log('🔍 [DEBUG] this.sessionId:', this.sessionId);
            
            if (window.liveSocket) {
                const socket = window.liveSocket.getInstance();
                console.log('🔍 [DEBUG] Got socket instance:', !!socket);
                socket.emit('host_ready', {
                    session_id: this.sessionId,  // Fixed: use this.sessionId instead of this.currentSessionId
                    stream_info: {
                        videoTracks: stream.getVideoTracks().length,
                        audioTracks: stream.getAudioTracks().length,
                        streamActive: stream.active
                    }
                });
                console.log('📤 [Host] host_ready signal emitted with session_id:', this.sessionId);
            } else {
                console.warn('⚠️ [Host] No socket available for host_ready signal');
            }
            
            // Start dynamic pipeline health monitoring
            this.startDynamicPipelineMonitoring();
            
        } catch (error) {
            console.error('❌ Host media initialization failed:', error);
            this.showNotification(`Failed to access camera/microphone: ${error.message}`, 'error');
        } finally {
            this._mediaInitInProgress = false;
        }
    }

    // Dynamic Pipeline Health Monitoring
    startDynamicPipelineMonitoring() {
        if (!this.localStream) {
            if (this.isViewer) {
                console.log('📺 [Pipeline] Pipeline monitoring not available in viewer mode');
            } else {
                console.warn('⚠️ [Pipeline] No local stream available for monitoring');
            }
            return;
        }

        console.log('🔧 [Pipeline] Starting dynamic health monitoring...');
        
        // Start video FPS monitoring
        this.monitorVideoFPS();
        
        // Start audio level monitoring  
        this.monitorAudioLevel();
        
        // Start peer connection monitoring
        this.monitorPeerConnections();
        
        // Start active media flow monitoring (NEW)
        this.monitorActiveMediaFlow();
        
        // Update status immediately
        updateLiveSessionStatus({
            obs: true,
            pipeline: true,
            monitoring: false // Will be updated by active media flow
        }, 'pipeline_monitoring_started');
    }

    monitorVideoFPS() {
        if (!this.hostVideo) {
            console.warn('⚠️ [Pipeline] Host video element not found for FPS monitoring');
            return;
        }

        let lastTime = performance.now();
        let frameCount = 0;

        const tick = () => {
            frameCount++;
            const now = performance.now();
            const delta = now - lastTime;

            if (delta >= 1000) { // 1 second interval
                const fps = (frameCount / delta) * 1000;
                frameCount = 0;
                lastTime = now;

                if (fps > 0) {
                    updateLiveSessionStatus({ pipeline: true }, 'video_fps_good');
                } else {
                    updateLiveSessionStatus({ pipeline: false }, 'video_fps_low');
                }
            }

            requestAnimationFrame(tick);
        };

        requestAnimationFrame(tick);
        console.log('📹 [Pipeline] Video FPS monitoring started');
    }

    monitorAudioLevel() {
        if (!this.localStream) {
            console.warn('⚠️ [Pipeline] No local stream for audio monitoring');
            return;
        }

        try {
            const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
            const analyser = audioCtx.createAnalyser();
            const source = audioCtx.createMediaStreamSource(this.localStream);
            source.connect(analyser);
            analyser.fftSize = 512;

            const dataArray = new Uint8Array(analyser.frequencyBinCount);
            let lastAudioState = null;
            
            const checkAudio = () => {
                analyser.getByteFrequencyData(dataArray);
                const avg = dataArray.reduce((a, b) => a + b) / dataArray.length;
                const currentAudioState = avg > 5;

                // Only emit events when state changes
                if (lastAudioState !== currentAudioState) {
                    lastAudioState = currentAudioState;
                    
                    if (currentAudioState) {
                        window.liveSessionBus.emit('audio_good', { level: avg });
                        updateLiveSessionStatus({ monitoring: true }, 'audio_level_good');
                    } else {
                        window.liveSessionBus.emit('audio_low', { level: avg });
                        updateLiveSessionStatus({ monitoring: false }, 'audio_level_low');
                    }
                }

                // Throttle audio checks to 2000ms
                setTimeout(() => requestAnimationFrame(checkAudio), 2000);
            };

            // Start with initial check
            setTimeout(() => requestAnimationFrame(checkAudio), 2000);
            console.log('🎤 [Pipeline] Event-driven audio monitoring started (2s interval)');
            
        } catch (error) {
            console.error('❌ [Pipeline] Audio monitoring setup failed:', error);
        }
    }

    monitorPeerConnections() {
        if (!this.peers) {
            console.warn('⚠️ [Pipeline] No peers object for connection monitoring');
            return;
        }

        let lastConnectionState = null;

        const monitorInterval = setInterval(() => {
            try {
                let activeConnections = 0;
                let totalConnections = 0;

                Object.entries(this.peers).forEach(([viewerSid, pc]) => {
                    totalConnections++;
                    
                    if (pc.connectionState === 'connected') {
                        activeConnections++;
                    } else if (pc.connectionState === 'disconnected' || pc.connectionState === 'failed') {
                        console.warn(`⚠️ [Pipeline] Viewer ${viewerSid} disconnected: ${pc.connectionState}`);
                    }
                });

                const currentConnectionState = {
                    active: activeConnections,
                    total: totalConnections,
                    hasActive: activeConnections > 0
                };

                // Only log on state changes to reduce spam
                if (JSON.stringify(lastConnectionState) !== JSON.stringify(currentConnectionState)) {
                    lastConnectionState = currentConnectionState;
                    console.log(`🔗 [Pipeline] Connection status: ${activeConnections}/${totalConnections} active`);
                    
                    if (activeConnections > 0) {
                        window.liveSessionBus.emit('peer_connections_active', currentConnectionState);
                        updateLiveSessionStatus({ pipeline: true }, 'peer_connections_active');
                    } else if (totalConnections > 0) {
                        window.liveSessionBus.emit('peer_connections_inactive', currentConnectionState);
                        updateLiveSessionStatus({ pipeline: false }, 'peer_connections_inactive');
                    }
                }
                
            } catch (error) {
                console.error('❌ [Pipeline] Connection monitoring error:', error);
            }
        }, 5000); // 5 second interval

        console.log('🔗 [Pipeline] Event-driven connection monitoring started (5s interval)');
        return monitorInterval;
    }

    // Dynamic viewer connection handling
    handleNewViewerConnection(viewerSid) {
        if (!this.localStream) {
            console.warn('⚠️ [Pipeline] Host media not ready, delaying viewer connection:', viewerSid);
            return;
        }

        console.log(`👥 [Pipeline] Handling new viewer: ${viewerSid}`);
        
        // The peer connection should already exist in this.peers
        const pc = this.peers[viewerSid];
        if (!pc) {
            console.warn(`⚠️ [Pipeline] No peer connection found for viewer: ${viewerSid}`);
            return;
        }

        // Remove old tracks to prevent duplicates
        pc.getSenders().forEach(sender => pc.removeTrack(sender));

        // Add host tracks to this connection
        this.localStream.getTracks().forEach(track => {
            pc.addTrack(track, this.localStream);
            console.log(`✅ [Pipeline] Added ${track.kind} track to viewer: ${viewerSid}`);
        });

        console.log(`✅ [Pipeline] Tracks attached to viewer: ${viewerSid}`);
    }

    // Cleanup method for monitoring
    cleanupPipelineMonitoring() {
        if (this._pipelineMonitorInterval) {
            clearInterval(this._pipelineMonitorInterval);
            this._pipelineMonitorInterval = null;
        }
        if (this._mediaFlowMonitorInterval) {
            clearInterval(this._mediaFlowMonitorInterval);
            this._mediaFlowMonitorInterval = null;
        }
        
        // Clean up all peer connections
        if (this.peers) {
            const viewerSids = Object.keys(this.peers);
            console.log('🧹 [Pipeline] Cleaning up', viewerSids.length, 'peer connections');
            viewerSids.forEach(viewerSid => {
                this.removeViewer(viewerSid);
            });
        }
        
        console.log('🧹 [Pipeline] Monitoring cleanup complete');
    }

    // Active Media Flow Monitoring - Verifies media is actually flowing to viewers
    monitorActiveMediaFlow() {
        if (!this.peers) {
            console.warn('⚠️ [Pipeline] No peers object for media flow monitoring');
            return;
        }

        // Initialize flow status tracking
        this._mediaFlowStatus = new Map(); // viewerSid → {video: bool, audio: bool, lastUpdate: timestamp}
        
        const checkMediaFlow = async () => {
            try {
                let anyViewerReceivingMedia = false;
                const now = Date.now();

                for (const [viewerSid, pc] of Object.entries(this.peers)) {
                    if (!this._mediaFlowStatus.has(viewerSid)) {
                        this._mediaFlowStatus.set(viewerSid, {
                            video: false,
                            audio: false,
                            lastUpdate: now
                        });
                    }

                    const status = this._mediaFlowStatus.get(viewerSid);
                    
                    // Check if peer connection is actively sending media
                    if (pc.connectionState === 'connected') {
                        try {
                            // Get WebRTC statistics to verify actual media flow
                            const stats = await pc.getStats();
                            let hasVideoPackets = false;
                            let hasAudioPackets = false;
                            let bytesSent = 0;

                            stats.forEach(report => {
                                // Check outbound RTP streams for actual media flow
                                if (report.type === 'outbound-rtp' && report.kind === 'video') {
                                    if (report.packetsSent && report.packetsSent > 0) {
                                        hasVideoPackets = true;
                                        bytesSent += report.bytesSent || 0;
                                    }
                                }
                                if (report.type === 'outbound-rtp' && report.kind === 'audio') {
                                    if (report.packetsSent && report.packetsSent > 0) {
                                        hasAudioPackets = true;
                                        bytesSent += report.bytesSent || 0;
                                    }
                                }
                                
                                // Also check track statistics
                                if (report.type === 'track' && report.kind === 'video') {
                                    status.video = report.framesSent > 0;
                                }
                                if (report.type === 'track' && report.kind === 'audio') {
                                    status.audio = report.totalSamplesSent > 0;
                                }
                            });

                            // Update flow status based on actual packet transmission
                            status.video = status.video || hasVideoPackets;
                            status.audio = status.audio || hasAudioPackets;

                            if (status.video || status.audio) {
                                anyViewerReceivingMedia = true;
                                console.log(`📡 [Pipeline] Media flow to ${viewerSid}: video=${status.video}, audio=${status.audio}, bytes=${bytesSent}`);
                            }

                        } catch (statsError) {
                            console.warn(`⚠️ [Pipeline] Failed to get stats for ${viewerSid}:`, statsError);
                            // Fallback to sender-based check
                            const senders = pc.getSenders();
                            status.video = senders.some(sender => 
                                sender.track && 
                                sender.track.kind === 'video' && 
                                sender.track.enabled && 
                                sender.track.readyState === 'live'
                            );
                            status.audio = senders.some(sender => 
                                sender.track && 
                                sender.track.kind === 'audio' && 
                                sender.track.enabled && 
                                sender.track.readyState === 'live'
                            );
                            
                            if (status.video || status.audio) {
                                anyViewerReceivingMedia = true;
                            }
                        }
                    } else {
                        // Reset status if connection is not active
                        status.video = false;
                        status.audio = false;
                    }
                    
                    status.lastUpdate = now;
                }

                // Track media flow state separately from monitoring
                const mediaFlowActive = anyViewerReceivingMedia;
                updateLiveSessionStatus({ 
                    mediaFlow: mediaFlowActive
                }, mediaFlowActive ? 'media_flow_active' : 'media_flow_inactive');

                // Only log when state changes to reduce spam
                if (this._lastMediaFlowState !== mediaFlowActive) {
                    this._lastMediaFlowState = mediaFlowActive;
                    if (anyViewerReceivingMedia) {
                        console.log('✅ [Pipeline] Active media flow detected - at least one viewer receiving media');
                    } else {
                        console.log('🔴 [Pipeline] No active media flow to viewers');
                    }
                }

            } catch (err) {
                console.warn('⚠️ [Pipeline] Failed to check media flow:', err);
            }
        };

        // Run initial check
        checkMediaFlow();
        
        // Set up periodic monitoring
        this._mediaFlowMonitorInterval = setInterval(checkMediaFlow, 2000); // Every 2 seconds for stats
        console.log('📡 [Pipeline] Active media flow monitoring started with WebRTC stats');
    }
    
    hideHostControls() {
        console.log('🔒 [Security] Hiding host-only controls from viewer');
        
        // Hide screen share button
        const screenShareBtn = document.getElementById('toggleScreenShare');
        if (screenShareBtn) {
            screenShareBtn.style.display = 'none';
            console.log('🔒 Hidden screen share button');
        }
        
        // Hide camera controls
        const cameraBtn = document.getElementById('toggleCamera');
        if (cameraBtn) {
            cameraBtn.style.display = 'none';
            console.log('🔒 Hidden camera button');
        }
        
        // Hide microphone controls
        const micBtn = document.getElementById('toggleMicrophone');
        if (micBtn) {
            micBtn.style.display = 'none';
            console.log('🔒 Hidden microphone button');
        }
        
        // Hide broadcast controls container
        const broadcastControls = document.querySelector('.broadcast-controls');
        if (broadcastControls) {
            broadcastControls.style.display = 'none';
            console.log('🔒 Hidden broadcast controls container');
        }
        
        // Hide device selection elements
        const deviceSelects = document.querySelectorAll('.device-select-group, .control-group');
        deviceSelects.forEach(element => {
            element.style.display = 'none';
        });
        console.log('🔒 Hidden device selection controls');
        
        // Show viewer-only message if needed
        this.showViewerOnlyMessage();
    }
    
    showViewerOnlyMessage() {
        // Find a good place to show viewer status
        const controlsSection = document.querySelector('.broadcast-section');
        if (controlsSection && !controlsSection.querySelector('.viewer-only-message')) {
            const message = document.createElement('div');
            message.className = 'viewer-only-message alert alert-info';
            message.innerHTML = '👁️ You are viewing as a viewer. Only the host can share their screen.';
            controlsSection.insertBefore(message, controlsSection.firstChild);
            console.log('📢 Added viewer-only message');
        }
    }

    async _continueViewerSetup(joinAck) {
        console.log('🎯 [Rejoin] Continuing viewer setup after rejoin');
        console.log('🔍 [DEBUG] WebRTCViewerCore class available:', typeof WebRTCViewerCore !== 'undefined');
        
        // Viewers use WebRTCViewerCore, not LiveSessionWebRTC
        console.log('🎥 [Rejoin] Using WebRTCViewerCore for viewer...');
        
        // SECURITY: Hide host-only controls from viewers
        this.hideHostControls();
        
        // Update shared status object (merge, don't overwrite)
        updateLiveSessionStatus({
            hasReceivedOffer: false,
            isHost: false,
            isSharing: false
        }, 'viewer_rejoin');
        
        // Initialize receiver mode
        await this._initializeReceiverMode();
    }
    
    async _initializeReceiverMode() {
        // Prevent duplicate receiver initialization
        if (this.viewerInitialized) {
            console.warn('⚠️ [Viewer] Receiver already initialized - skipping duplicate');
            return;
        }
        this.viewerInitialized = true;
        
        console.log('🎥 [Viewer] Initializing receiver mode after rejoin');
        
        // Ensure WebRTC is initialized for rejoin
        if (!window.liveWebRTC || !window.webrtcViewerCore) {
            console.log('🔄 [Rejoin] WebRTC not initialized - creating new instance');
            console.log('🔍 [DEBUG] About to waitForWebRTCViewerCore...');
            
            // Wait for WebRTCViewerCore class to be available
            const webrtcAvailable = await this.waitForWebRTCViewerCore();
            console.log('🔍 [DEBUG] waitForWebRTCViewerCore result:', webrtcAvailable);
            console.log('🔍 [DEBUG] WebRTCViewerCore class available now:', typeof WebRTCViewerCore !== 'undefined');
            if (!webrtcAvailable) {
                // Try to dynamically load the script
                try {
                    await this.loadWebRTCScript();
                    // Wait a bit more for the script to initialize
                    await this.waitForWebRTCViewerCore(5, 200);
                } catch (error) {
                    console.error('❌ [Rejoin] Failed to load WebRTC script:', error);
                    this.showNotification('WebRTC components not loaded. Please refresh the page.', 'error');
                    return;
                }
            }
            
            // Final check
            if (typeof WebRTCViewerCore === 'undefined') {
                console.error('❌ [Rejoin] WebRTCViewerCore class still not available - cannot initialize WebRTC');
                this.showNotification('WebRTC components not loaded. Please refresh the page.', 'error');
                return;
            }
            
            // Prevent duplicate core instances
            if (!window.webrtcViewerCore) {
                console.log('🔧 [DEBUG] Creating new WebRTCViewerCore instance...');
                window.liveWebRTC = new WebRTCViewerCore(this.socket, this.sessionId);
                window.webrtcViewerCore = window.liveWebRTC;
                console.log('✅ [DEBUG] WebRTCViewerCore instance created');
                console.log('🔍 [DEBUG] webrtcViewerCore.pc after creation:', window.webrtcViewerCore.pc);
            } else {
                console.log('🔄 [DEBUG] Using existing WebRTCViewerCore instance');
                window.liveWebRTC = window.webrtcViewerCore;
                console.log('🔍 [DEBUG] Existing webrtcViewerCore.pc:', window.webrtcViewerCore.pc);
            }
            console.log('✅ [Rejoin] WebRTCViewerCore instance created successfully');
            console.log('🔍 [DEBUG] window.liveWebRTC:', window.liveWebRTC);
            console.log('🔍 [DEBUG] window.webrtcViewerCore:', window.webrtcViewerCore);
            
            // Wait for WebRTCViewerCore to be ready before processing offers
            const waitForWebRTCReady = () => {
                if (window.webrtcViewerCore && window.webrtcViewerCore.isReady) {
                    console.log('✅ [Rejoin] WebRTCViewerCore is ready');
                    
                    // Process any queued WebRTC events now that webrtcViewerCore is ready
                    if (this._queuedWebRTCOffer && this._queuedWebRTCOffer.length > 0) {
                        console.log(`🔄 [Rejoin] Processing ${this._queuedWebRTCOffer.length} queued WebRTC offers`);
                        this._queuedWebRTCOffer.forEach(offerData => {
                            window.webrtcViewerCore.handleOffer(offerData);
                        });
                        this._queuedWebRTCOffer = [];
                    }
                    
                    // Process any queued ICE candidates now that webrtcViewerCore is ready
                    if (this._queuedWebRTCICE && this._queuedWebRTCICE.length > 0) {
                        console.log(`🧊 [Rejoin] Processing ${this._queuedWebRTCICE.length} queued ICE candidates`);
                        this._queuedWebRTCICE.forEach(iceData => {
                            window.webrtcViewerCore.handleIceCandidate(iceData);
                        });
                        this._queuedWebRTCICE = [];
                    }
                } else {
                    // WebRTCViewerCore not ready yet, wait a bit more
                    setTimeout(waitForWebRTCReady, 100);
                }
            };
            
            // Start waiting for readiness
            setTimeout(waitForWebRTCReady, 50);
        } else {
            // Initialize WebRTC receiver using existing WebRTCViewerCore
            window.webrtcViewerCore.ensurePeer();
        }
        
        // CRITICAL: Start content pipeline for viewers to show green status
        console.log('🚀 [Viewer] Starting content pipeline for status indicators...');
        await this.startPipeline();
        
        // Notify host that viewer is ready - CRITICAL FOR WEBRTC
        console.log('📤 [Viewer] Sending viewer_ready...');
        this.socket.emit("viewer_ready", { sessionId: String(this.sessionId) }, (ack) => {
            console.log("✅ [Viewer] viewer_ready ack:", ack);
        });

        // Add timeout to detect if no offers are received
        setTimeout(() => {
            if (!window.liveSessionStatus?.hasReceivedOffer) {
                console.warn('⚠️ [Viewer] No WebRTC offer received within 10 seconds');
                console.warn('⚠️ [Viewer] Possible issues: Host not sharing, network issues, or host offline');
                
                // Try requesting offer directly
                console.log('📤 [Viewer] Requesting offer directly...');
                this.socket.emit('viewer_request_offer', {
                    session_id: this.sessionId,
                    viewer_sid: this.socket.id
                });
            }
        }, 10000);

        // Viewer should not aggressively request offers during rejoin; the host will
        // react to viewer_ready via `viewer_joined`. We only send a lightweight request_stream
        // hint (no offer creation side-effects on server).
        this.socket.emit('request_stream', {
            session_id: this.sessionId,
            viewer_sid: this.socket.id
        });
    }
    
    async _viewerBootstrap() {
        if (this._bootstrapRunning) {
            console.log("⏭️ [Viewer] Bootstrap already running; skipping.");
            return;
        }
        this._bootstrapRunning = true;

        const sid = this.socket?.id;
        console.log("🚀 [Viewer] Starting bootstrap sequence...", { sessionId: this.sessionId, sid });

        try {
            // Step 1: JOIN (ACK required)
            const payload = {
                sessionId: String(this.sessionId),
                session_id: String(this.sessionId),
                role: "viewer",  // hint only
                username: window.liveSession?.username || null,
                display_name: window.currentUsername || "Viewer"
            };

            console.log("📤 [Viewer] Emitting join_live_session...", payload);

            const joinAck = await new Promise((resolve) => {
                let done = false;

                const t = setTimeout(() => {
                    if (done) return;
                    done = true;
                    console.warn("⏳ [Viewer] join_live_session ACK timeout (5s). socket.connected=", this.socket.connected);
                    resolve({ ok: false, timeout: true });
                }, 5000);

                this.socket.emit("join_live_session", payload, (ack) => {
                    if (done) return;
                    done = true;
                    clearTimeout(t);
                    resolve(ack);
                });
            });

            console.log("📥 [Viewer] join_live_session ACK:", joinAck);

            if (!joinAck?.ok) {
                throw new Error(`join failed: ${JSON.stringify(joinAck)}`);
            }

            // Set role from server response
            this.role = joinAck.role || "viewer";
            this.isHost = this.role === "host";
            this.isViewer = this.role === "viewer";
            window.liveSession.role = this.role;

            console.log("ROLE AUTH (host):", { role: this.role, isHost: this.isHost, sid: joinAck.sid });

            if (this.isHost) {
                // CRITICAL: Register host-specific handlers now that role is confirmed
                // This fixes the issue where handlers were registered before role confirmation
                this.registerHostHandlers();
                this.initHostMode();
            } else {
                await this.initViewerMode();
            }

            this._modeInitialized = true;
        } catch (e) {
            console.error("❌ join emit crashed", e);
        }
        
        // SECURITY: Hide host-only controls from viewers
        this.hideHostControls();
    }
    
    async initViewerMode() {
        if (this._receiverStarted) return;
        this._receiverStarted = true;

        console.log('🎥 [Viewer] Starting receiver mode...');

        // Wait for WebRTCViewerCore class to be available
        const webrtcAvailable = await this.waitForWebRTCViewerCore();
        if (!webrtcAvailable) {
            // Try to dynamically load the script
            try {
                await this.loadWebRTCScript();
                // Wait a bit more for the script to initialize
                await this.waitForWebRTCViewerCore(5, 200);
            } catch (error) {
                console.error('❌ [Viewer] Failed to load WebRTC script:', error);
                this.showNotification('WebRTC components not loaded. Please refresh the page.', 'error');
                return;
            }
        }

        // Final check
        if (typeof WebRTCViewerCore === 'undefined') {
            console.error('❌ [Viewer] WebRTCViewerCore class not available - cannot initialize WebRTC');
            this.showNotification('WebRTC components not loaded. Please refresh the page.', 'error');
            return;
        }

        // DON'T create LiveSessionWebRTC instance for viewers - it causes duplicate handlers
        // Only use WebRTCViewerCore for viewers
        if (!this.webrtcViewerCore) {
            if (window.webrtcViewerCore) {
                this.webrtcViewerCore = window.webrtcViewerCore;
            } else {
                this.webrtcViewerCore = new WebRTCViewerCore(this.socket, this.sessionId);
                window.webrtcViewerCore = this.webrtcViewerCore;
            }
        }
        window.liveWebRTC = this.webrtcViewerCore;
        
        console.log('✅ [Viewer] WebRTCViewerCore initialized and ready');

        // Process any queued WebRTC offers that arrived before initialization
        if (this._queuedWebRTCOffer && this._queuedWebRTCOffer.length > 0) {
            console.log(`🔄 Processing ${this._queuedWebRTCOffer.length} queued WebRTC offers`);
            this._queuedWebRTCOffer.forEach(offerData => {
                this.webrtcViewerCore.handleOffer(offerData);
            });
            this._queuedWebRTCOffer = [];
        }

        // Process any queued ICE candidates that arrived before initialization
        if (this._queuedWebRTCICE && this._queuedWebRTCICE.length > 0) {
            console.log(`🔄 Processing ${this._queuedWebRTCICE.length} queued ICE candidates`);
            this._queuedWebRTCICE.forEach(iceData => {
                // Re-emit the ICE event to be handled by the normal flow
                this.socket.emit('webrtc-ice', iceData);
            });
            this._queuedWebRTCICE = [];
        }

        // Start receiver-only mode
        this.setupWebRTCReceiver();

        console.log('Socket connected, joining session for authoritative role…');

        try {
            const payload = {
                sessionId: String(this.sessionId),
                session_id: String(this.sessionId),
                role: window.liveSession?.role_hint || "viewer",
                username: window.liveSession?.username || null,
                display_name: window.liveSession?.username || null
            };

            console.log("join_live_session payload", payload);

            // sanity: ack plumbing check
            this.socket.emit("ping_ack", { t: Date.now(), who: "host" }, (ack) => {
                console.log("ping_ack (host):", ack);
            });

            this.socket.emit("join_live_session", payload, async (ack) => {
                console.log("join_live_session ack (host)", ack);

                if (!ack?.ok) {
                    console.error("join_live_session failed", ack);
                    return;
                }

                this.role = ack.role || "viewer";
                this.isHost = this.role === "host";
                this.isViewer = this.role === "viewer";
                window.liveSession.role = this.role;

                console.log("ROLE AUTH (host):", { role: this.role, isHost: this.isHost, sid: ack.sid });

                if (this.isHost) {
                    this.initHostMode();
                } else {
                    // WebRTC already initialized above, no need to call initViewerMode again
                    console.log('🎥 [Viewer] WebRTC setup complete, role confirmed as viewer');
                    
                    // Auto-start pipeline for viewers (this creates WebRTCViewerCore)
                    console.log('🚀 [Viewer] Auto-starting content pipeline...');
                    await this.startPipeline();
                    
                    // CRITICAL: Only request offer AFTER WebRTCViewerCore is ready
                    console.log('📤 [Viewer] Requesting offer from host (after WebRTC ready)...');
                    requestOfferWithRetry();
                }

                this._modeInitialized = true;
                console.log("✅ [Viewer] viewer_ready ack:", ack);
            });

        } catch (error) {
            console.error('❌ [Viewer] Error during viewer setup:', error);
            this.showNotification('Failed to join live session: ' + error.message, 'error');
        }

        // Request offer from host with retry mechanism
        const requestOfferWithRetry = (retryCount = 0) => {
            console.log(`📤 [Viewer] Triggering host offer via viewer_ready... (attempt ${retryCount + 1})`);

            // Deterministic readiness trigger: app.py viewer_ready -> emits viewer_joined to room,
            // host reacts and sends offer.
            this.socket.emit('viewer_ready', { sessionId: String(this.sessionId) });

            // Lightweight hint for legacy flows
            this.socket.emit('request_stream', {
                session_id: this.sessionId,
                viewer_sid: this.socket.id
            });

            // Best-effort retry; we no longer depend on a server ACK path here
            if (retryCount < 3) {
                const delay = Math.min(1000 * Math.pow(2, retryCount), 5000);
                setTimeout(() => requestOfferWithRetry(retryCount + 1), delay);
            }
        };
        
        // NOTE: requestOfferWithRetry() is now called AFTER WebRTCViewerCore is ready in the viewer setup above
    }
    
    async initHostMode() {
        this.registerHostHandlers();
        if (this.webrtc) return;
        console.log('🎥 [Host] Initializing host mode with WebRTC...');
        this.webrtc = new LiveSessionWebRTC(this.sessionId, true, false, false);
        
        // ✅ CRITICAL: Initialize HostScreenShareManager immediately
        if (window.HostScreenShareManager && !this.hostScreenShareManager) {
            console.log('🔄 [Host] Creating HostScreenShareManager in initHostMode...');
            this.hostScreenShareManager = new window.HostScreenShareManager(
                `live:${this.sessionId}`,
                this.socket
            );
            console.log('✅ [Host] HostScreenShareManager created in initHostMode');
        }
        
        // CRITICAL: Auto-initialize host media for viewers to receive stream
        console.log('🎬 [Host] Auto-starting media initialization...');
        this.initializeHostMedia();
    }

    registerHostHandlers() {
        // Socket.IO keeps listeners across reconnects, so re-registering on the same
        // socket would make every viewer request/answer fire two or more times.
        if (this._hostHandlersSocket === this.socket) {
            console.log('🔧 [Host] Host handlers already registered for this socket - skipping');
            return;
        }
        this._hostHandlersSocket = this.socket;
        console.log('🔧 [Host] Registering host-specific Socket.IO handlers...');

        // Handle viewer request for offer
        this.socket.on('viewer_request_offer', async (data) => {
            console.log('📡 [Host] Received viewer_request_offer:', data);
            console.log('📡 [Host] Current viewer SID:', data.viewer_sid);
            console.log('📡 [Host] My socket ID:', this.socket.id);
            console.log('📡 [Host] Active screen share:', !!this.webrtcScreenShare);
            console.log('📡 [Host] Screen share isSharing:', this.webrtcScreenShare?.isSharing);

            // Check if we already have a pending request for this viewer
            if (this.isViewerRequestPending(data.viewer_sid)) {
                console.warn('⚠️ [Host] Request already pending for viewer:', data.viewer_sid, '- skipping duplicate');
                return;
            }

            // If screen sharing is available (even if not yet started), delegate to manager
            if (this.hostScreenShareManager) {
                console.log('🎥 [Host] Using manager for viewer:', data.viewer_sid);
                this.hostScreenShareManager.handleViewerRequest(data.viewer_sid, data.session_id);
            } else if (this.webrtc) {
                // Regular camera/mic WebRTC
                console.log('🎥 [Host] Using regular WebRTC for viewer:', data.viewer_sid);
                await this.sendOfferToViewer(data.viewer_sid);
            } else {
                console.warn('⚠️ [Host] No WebRTC or screen share available for viewer request');
                console.log('🔍 [Host] Debug info:', {
                    webrtcExists: !!this.webrtc,
                    webrtcScreenShareExists: !!this.webrtcScreenShare,
                    isHost: this.isHost,
                    localStreamExists: !!this.webrtc?.localStream,
                    webrtcInitialized: !!this.webrtc?.peerConnection
                });
            }
        });

        // Handle viewer_joined event from server (when viewer emits viewer_ready)
        this.socket.on('viewer_joined', async (data) => {
            try {
                const viewerSid = data?.viewer_sid;
                if (!viewerSid) return;

                console.log('👁️ [Host] viewer_joined (ready) received:', data);

                if (this.isViewerRequestPending(viewerSid)) {
                    console.warn('⚠️ [Host] Request already pending for viewer (viewer_joined):', viewerSid);
                    return;
                }

                if (this.hostScreenShareManager) {
                    console.log('🎥 [Host] Using manager for viewer (viewer_joined):', viewerSid);
                    this.hostScreenShareManager.handleViewerRequest(viewerSid, String(this.sessionId));
                } else if (this.webrtc) {
                    console.log('🎥 [Host] Using regular WebRTC for viewer (viewer_joined):', viewerSid);
                    await this.sendOfferToViewer(viewerSid);
                }
            } catch (e) {
                console.error('❌ [Host] Error handling viewer_joined:', e);
            }
        });

        // Fallback: handle viewer_ready event if backend broadcasts it
        this.socket.on('viewer_ready', async (data) => {
            try {
                const viewerSid = data?.viewer_sid || data?.viewerSid;
                if (!viewerSid) return;
                console.log('👁️ [Host] viewer_ready (fallback) received:', data);

                if (this.isViewerRequestPending(viewerSid)) {
                    console.warn('⚠️ [Host] Request already pending for viewer (viewer_ready fallback):', viewerSid);
                    return;
                }

                if (this.hostScreenShareManager) {
                    console.log('🎥 [Host] Using manager for viewer (viewer_ready fallback):', viewerSid);
                    this.hostScreenShareManager.handleViewerRequest(viewerSid, String(this.sessionId));
                } else if (this.webrtc) {
                    console.log('🎥 [Host] Using regular WebRTC for viewer (viewer_ready fallback):', viewerSid);
                    await this.sendOfferToViewer(viewerSid);
                }
            } catch (e) {
                console.error('❌ [Host] Error handling viewer_ready (fallback):', e);
            }
        });

        // Handle screen share request from viewer
        this.socket.on('viewer_request_screen_share', async (data) => {
            console.log('📡 [Host] Received viewer_request_screen_share:', data);
            console.log('📡 [Host] Current viewer SID:', data.viewerSid);
            console.log('📡 [Host] My socket ID:', this.socket.id);
            console.log('📡 [Host] Active screen share:', !!this.webrtcScreenShare);
            console.log('📡 [Host] Screen share isSharing:', this.webrtcScreenShare?.isSharing);

            try {
                const viewerSid = data.viewerSid || data.viewer_sid;
                if (!viewerSid) return;

                if (this.hostScreenShareManager) {
                    console.log('🎥 [Host] Using manager for screen share request:', viewerSid);
                    this.hostScreenShareManager.handleViewerRequest(
                        viewerSid,
                        data.session_id || String(this.sessionId),
                        { forceRenegotiate: true }
                    );
                } else if (this.webrtcScreenShare) {
                    console.log('🎥 [Host] Using regular screen share for viewer:', viewerSid);
                    await this.webrtcScreenShare.createOfferForViewer(viewerSid);
                } else {
                    console.warn('⚠️ [Host] No screen share available for viewer request');
                }
            } catch (err) {
                console.error('❌ [Host] Failed to create screen share offer:', err);
            }
        });

        console.log('✅ [Host] Host-specific handlers registered');
    }
    
    async sendOfferToViewer(viewerSid) {
        console.log('🎥 [Host] Creating WebRTC offer for viewer:', viewerSid);
        
        if (!this.webrtc) {
            console.error('❌ [Host] WebRTC not initialized');
            return;
        }
        
        // Check if request is already pending to prevent duplicate offers
        if (this.isViewerRequestPending(viewerSid)) {
            console.warn('⚠️ [Host] Offer already in progress for viewer:', viewerSid, '- skipping duplicate request');
            return;
        }
        
        // Mark request as pending
        this.addViewerRequest(viewerSid);
        
        // CRITICAL: Ensure pipeline is active before creating offers
        this.ensurePipelineActive();
        
        // Wait a moment for pipeline to start if it was just triggered
        if (!this.localStream) {
            console.log('⏳ [Host] Waiting for local stream to be ready...');
            await this.waitForLocalStream(5000); // Wait up to 5 seconds
        }
        
        // Reuse existing peer connection or create new one
        const pc = this.getOrCreatePeerConnection(viewerSid);
        
        // Check if connection creation failed due to limits
        if (!pc) {
            console.warn('⚠️ [Host] Cannot create offer - connection limit reached or failed to create connection for viewer:', viewerSid);
            return;
        }
        
        // Create and send offer using async/await
        try {
            // Only create offer if connection is in the right state
            if (pc.signalingState === 'stable' || pc.signalingState === 'have-remote-offer') {
                if (this.hostScreenShareManager) {
                    console.warn('⚠️ [Host] Legacy webrtc-offer suppressed (HostScreenShareManager active)');
                    return;
                }
                const offer = await pc.createOffer();
                await pc.setLocalDescription(offer);
                
                console.log('🎥 [Host] Sending offer to viewer:', viewerSid);
                this.socket.emit('webrtc-offer', {
                    toSid: viewerSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    offer: {
                        type: offer.type,
                        sdp: offer.sdp
                    },
                    mediaType: 'camera'
                });
            } else {
                console.log('🎥 [Host] Peer connection already in progress for viewer:', viewerSid, 'state:', pc.signalingState);
            }
        } catch (error) {
            console.error('❌ [Host] Failed to create offer:', error);
            // Clean up failed connection
            this.removeViewer(viewerSid);
        }
    }
    
    // Get or create peer connection for a viewer
    getOrCreatePeerConnection(viewerSid) {
        // Check connection limit to prevent browser crashes
        const currentConnectionCount = Object.keys(this.peers).length;
        const MAX_CONNECTIONS = 45; // Safe limit below browser threshold (~50)
        
        if (currentConnectionCount >= MAX_CONNECTIONS) {
            console.warn(`⚠️ [Host] Connection limit reached (${currentConnectionCount}/${MAX_CONNECTIONS}), cannot create new connection for viewer:`, viewerSid);
            // Try to clean up any dead connections first
            this.cleanupDeadConnections();
            return null;
        }
        
        // Check if we already have a connection for this viewer
        if (this.peers[viewerSid]) {
            const existingPc = this.peers[viewerSid];
            // Only reuse if the connection is still viable
            if (existingPc.connectionState !== 'failed' && existingPc.connectionState !== 'closed') {
                console.log('🔄 [Host] Reusing existing peer connection for viewer:', viewerSid);
                return existingPc;
            } else {
                // Clean up dead connection
                console.log('🧹 [Host] Removing dead connection for viewer:', viewerSid, 'state:', existingPc.connectionState);
                this.removeViewer(viewerSid);
            }
        }
        
        // Create new peer connection
        console.log('🆕 [Host] Creating new peer connection for viewer:', viewerSid, `(${currentConnectionCount + 1}/${MAX_CONNECTIONS})`);
        const pc = new RTCPeerConnection(this.webrtc.config);
        
        // CRITICAL: Disable automatic renegotiation to prevent connection instability
        pc.onnegotiationneeded = null;
        
        // Add local stream to peer connection
        console.log('🔍 [Host] Checking for local stream:', {
            hasLocalStream: !!this.localStream,
            streamId: this.localStream?.id,
            trackCount: this.localStream?.getTracks().length || 0,
            tracks: this.localStream?.getTracks().map(t => ({
                kind: t.kind,
                enabled: t.enabled,
                readyState: t.readyState
            })) || []
        });
        
        if (this.localStream) {
            this.localStream.getTracks().forEach(track => {
                console.log('🎥 [Host] Adding track to peer connection:', {
                    kind: track.kind,
                    id: track.id,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    label: track.label
                });
                pc.addTrack(track, this.localStream);
            });
            console.log(`✅ [Host] Added ${this.localStream.getTracks().length} tracks to peer connection for viewer: ${viewerSid}`);
        } else {
            console.warn('⚠️ [Host] No local stream available to add to peer connection');
            console.log('🔍 [Host] Debug info:', {
                webrtcExists: !!this.webrtc,
                isHost: this.isHost,
                mediaInitStarted: this.mediaInitStarted,
                localStreamExists: !!this.localStream
            });
        }
        
        // Handle ICE candidates
        pc.onicecandidate = (event) => {
            if (event.candidate) {
                if (this.hostScreenShareManager) {
                    return;
                }
                console.log('🎥 [Host] Sending ICE candidate to viewer:', viewerSid);
                this.socket.emit('webrtc-ice', {
                    toSid: viewerSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    candidate: event.candidate
                });
            }
        };
        
        // Handle connection state changes
        pc.onconnectionstatechange = () => {
            console.log('🔗 [Host] Connection state for viewer', viewerSid, ':', pc.connectionState);
            if (pc.connectionState === 'connected') {
                console.log('✅ [Host] ICE connection established for viewer:', viewerSid);
            } else if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
                console.log('🧹 [Host] Connection failed/disconnected, cleaning up viewer:', viewerSid);
                // Schedule cleanup after a short delay to handle temporary disconnections
                setTimeout(() => {
                    if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
                        this.removeViewer(viewerSid);
                    }
                }, 5000);
            }
        };
        
        // Add ICE connection state logging
        pc.oniceconnectionstatechange = () => {
            console.log('🧊 [Host] ICE connection state for viewer', viewerSid, ':', pc.iceConnectionState);
        };
        
        // Add ICE gathering state logging
        pc.onicegatheringstatechange = () => {
            console.log('🧊 [Host] ICE gathering state for viewer', viewerSid, ':', pc.iceGatheringState);
        };
        
        // Store peer connection
        this.peers[viewerSid] = pc;
        return pc;
    }
    
    // Auto-start pipeline for new viewers
    ensurePipelineActive() {
        console.log('💡 [Host] Ensuring pipeline is active for new viewer...');
        
        // Only hosts should manage pipeline
        if (!this.isHost) {
            console.log('🎥 [Viewer] Pipeline management not needed for viewer');
            return;
        }
        
        // Check if pipeline is already active
        if (this.pipelineActive && this.localStream) {
            console.log('✅ [Host] Pipeline already active with stream');
            return;
        }
        
        // Start pipeline if not active
        if (!this.pipelineActive) {
            console.log('🔄 [Host] Auto-starting pipeline...');
            this.startPipeline();
        }
        
        // If pipeline is active but no stream, try to get media
        if (this.pipelineActive && !this.localStream) {
            console.log('🎥 [Host] Pipeline active but no stream, initializing media...');
            this.initializeHostMedia();
        }
    }
    
    // Wait for local stream to be available
    waitForLocalStream(timeout = 5000) {
        return new Promise((resolve, reject) => {
            if (this.localStream) {
                resolve(this.localStream);
                return;
            }
            
            const checkInterval = 100;
            let elapsed = 0;
            
            const checkStream = () => {
                elapsed += checkInterval;
                
                if (this.localStream) {
                    console.log('✅ [Host] Local stream is ready');
                    resolve(this.localStream);
                } else if (elapsed >= timeout) {
                    console.warn('⚠️ [Host] Timeout waiting for local stream');
                    resolve(null);
                } else {
                    setTimeout(checkStream, checkInterval);
                }
            };
            
            checkStream();
        });
    }
    
    // Dynamic pipeline startup for new viewers
    async startPipeline() {
        console.log('🚀 [Pipeline] Starting content pipeline...');
        
        if (this.isHost) {
            console.log('🎥 [Host] Starting host pipeline...');
            await this.startHostPipeline();
        } else {
            console.log('👁️ [Viewer] Starting viewer pipeline...');
            await this.startViewerPipeline();
        }
    }
    
    // Host-specific pipeline logic
    async startHostPipeline() {
        console.log('🚀 [Host] Starting dynamic content pipeline...');
        
        try {
            // Initialize WebRTC if not already done
            if (!this.webrtc) {
                console.log('🔄 [Host] Initializing WebRTC for pipeline...');
                await this.initializeWebRTC();
            }
            
            // Get media stream if not already available
            if (!this.localStream) {
                console.log('🎥 [Host] Getting media stream for pipeline...');
                await this.initializeHostMedia();
            }
            
            // Mark pipeline as active
            this.pipelineActive = true;
            
            // Start monitoring if available
            if (typeof this.startDynamicPipelineMonitoring === 'function') {
                console.log('📊 [Host] Starting dynamic pipeline monitoring...');
                this.startDynamicPipelineMonitoring();
            }
            
            // Add tracks to all existing peer connections
            if (this.localStream) {
                Object.entries(this.peers).forEach(([viewerSid, pc]) => {
                    console.log(`🔗 [Host] Adding pipeline tracks to existing viewer: ${viewerSid}`);
                    this.localStream.getTracks().forEach(track => {
                        pc.addTrack(track, this.localStream);
                    });
                });
            }
            
            console.log('✅ [Host] Dynamic pipeline started successfully');
            
        } catch (error) {
            console.error('❌ [Host] Failed to start pipeline:', error);
            this.pipelineActive = false;
        }
    }
    
    // Viewer-specific pipeline logic
    async startViewerPipeline() {
        console.log('👁️ [Viewer] Setting up viewer pipeline to receive streams...');
        
        try {
            // Update status immediately to show pipeline starting
            updateLiveSessionStatus({ pipeline: true }, 'viewer_starting_pipeline');
            
            // Initialize WebRTC viewer core if not already done
            if (!this.webrtcViewerCore) {
                console.log('🔄 [Viewer] Initializing WebRTC viewer core...');
                if (window.webrtcViewerCore) {
                    this.webrtcViewerCore = window.webrtcViewerCore;
                } else {
                    this.webrtcViewerCore = new WebRTCViewerCore(this.socket, this.sessionId);
                    window.webrtcViewerCore = this.webrtcViewerCore;
                }
                
                // ✅ CRITICAL: Set global reference for offer handlers
                window.webrtcViewerCore = this.webrtcViewerCore;
                console.log('🌐 [Viewer] Set global webrtcViewerCore reference');
                
                // Wait for WebRTCViewerCore to be ready before processing offers
                const waitForViewerReady = () => {
                    // WebRTCViewerCore is ready when it has a peer connection
                    if (this.webrtcViewerCore && this.webrtcViewerCore.isReady) {
                        console.log('✅ [Viewer] WebRTCViewerCore is ready');
                        
                        // Process any queued offers now that webrtcViewerCore is ready
                        if (this._queuedWebRTCOffer && this._queuedWebRTCOffer.length > 0) {
                            console.log(`🔄 [Viewer] Processing ${this._queuedWebRTCOffer.length} queued offers`);
                            // Process only the latest offer to avoid duplicates
                            const latestOffer = this._queuedWebRTCOffer[this._queuedWebRTCOffer.length - 1];
                            this.webrtcViewerCore.handleOffer(latestOffer);
                            this._queuedWebRTCOffer = [];
                        }
                        
                        // Process any queued ICE candidates now that webrtcViewerCore is ready
                        if (this._queuedWebRTCICE && this._queuedWebRTCICE.length > 0) {
                            console.log(`🧊 [Viewer] Processing ${this._queuedWebRTCICE.length} queued ICE candidates`);
                            this._queuedWebRTCICE.forEach(iceData => {
                                this.webrtcViewerCore.handleIceCandidate(iceData);
                            });
                            this._queuedWebRTCICE = [];
                        }
                    } else {
                        // WebRTCViewerCore not ready yet, wait a bit more
                        setTimeout(waitForViewerReady, 100);
                    }
                };
                
                // Start waiting for readiness
                setTimeout(waitForViewerReady, 50);
            }
            
            // Ensure viewer is ready to receive offers
            if (this.webrtcViewerCore) {
                console.log('✅ [Viewer] WebRTC viewer core ready, waiting for host offers...');
        
        // CRITICAL: Emit viewer_ready AFTER WebRTC is fully initialized
        console.log('📤 [Viewer] Emitting viewer_ready AFTER WebRTC initialization...');
        this.socket.emit('viewer_ready', { 
            viewer_sid: this.socket.id,
            session_id: this.sessionId 
        }, (ack) => {
            console.log("✅ [Viewer] viewer_ready ack:", ack);
        });
        
        console.log('✅ [Viewer] Pipeline setup complete, ready to receive streams');
        
                if (!this.hasReceivedOffer) {
                    console.log('📤 [Viewer] Requesting stream from host...');
                    this.socket.emit('request_stream', {
                        session_id: this.sessionId,
                        viewer_sid: this.socket.id
                    });
                }
            }
            
            this.pipelineActive = true;
            console.log('✅ [Viewer] Pipeline setup complete, ready to receive streams');
            
            // Final status update
            updateLiveSessionStatus({ pipeline: true }, 'viewer_pipeline_active');
            
        } catch (error) {
            console.error('❌ [Viewer] Failed to setup viewer pipeline:', error);
            this.pipelineActive = false;
            updateLiveSessionStatus({ pipeline: false }, 'viewer_pipeline_failed');
        }
    }
    
    // Clean up dead or inactive connections
    cleanupDeadConnections() {
        const deadConnections = [];
        for (const [viewerSid, pc] of Object.entries(this.peers)) {
            if (pc.connectionState === 'failed' || pc.connectionState === 'closed' || pc.connectionState === 'disconnected') {
                deadConnections.push(viewerSid);
            }
        }
        
        if (deadConnections.length > 0) {
            console.log('🧹 [Host] Cleaning up', deadConnections.length, 'dead connections:', deadConnections);
            deadConnections.forEach(viewerSid => this.removeViewer(viewerSid));
        }
    }
    
    // Remove viewer and clean up their peer connection
    removeViewer(viewerSid) {
        const pc = this.peers[viewerSid];
        if (pc) {
            console.log('🧹 [Host] Removing viewer and closing connection:', viewerSid);
            try {
                pc.close();
            } catch (err) {
                console.warn('⚠️ [Host] Error closing peer connection:', err);
            }
            delete this.peers[viewerSid];
        }
        
        // Also remove from pending requests
        this._pendingViewerRequests.delete(viewerSid);
    }
    
    // Check if viewer request is already pending to prevent duplicate offers
    isViewerRequestPending(viewerSid) {
        return this._pendingViewerRequests.has(viewerSid);
    }
    
    // Add viewer request to pending set
    addViewerRequest(viewerSid) {
        this._pendingViewerRequests.add(viewerSid);
        // Auto-remove after 10 seconds to prevent stale entries
        setTimeout(() => {
            this._pendingViewerRequests.delete(viewerSid);
        }, 10000);
    }
    
    initializeSocket() {
        // Prevent multiple socket initializations
        if (this._socketInitialized) {
            console.log('🔌 Socket already initialized, skipping...');
            return;
        }
        this._socketInitialized = true;
        
        // Enhanced debugging - check environment
        console.log('🔧 [DEBUG] Starting socket initialization...');
        console.log('🌐 [DEBUG] Current URL:', window.location.href);
        console.log('🏷️ [DEBUG] Hostname:', window.location.hostname);
        console.log('🚪 [DEBUG] Port:', window.location.port || 'default');
        console.log('🔒 [DEBUG] Protocol:', window.location.protocol);
        
        // Check if Socket.IO is available
        if (typeof io === 'undefined') {
            console.error('❌ Socket.IO library not loaded!');
            console.error('🔍 [DEBUG] io object:', typeof io);
            console.error('🔍 [DEBUG] window.io:', window.io);
            this.showNotification('Socket.IO library not loaded. Please refresh the page.', 'error');
            return;
        }
        
        console.log('✅ [DEBUG] Socket.IO library is available');
        console.log('📦 [DEBUG] Socket.IO version:', io.version || 'unknown');
        
        // Detect current domain and configure Socket.IO connection
        const isProduction = window.location.hostname === 'musicchaini3.com';
        const protocol = isProduction ? 'https' : 'http';
        const socketUrl = `${protocol}://${window.location.hostname}${isProduction ? '' : ':' + (window.location.port || 5000)}`;
        
        console.log('🔧 [DEBUG] Production mode:', isProduction);
        console.log('🔧 [DEBUG] Socket URL:', socketUrl);
        console.log('🔧 [DEBUG] Namespace:', '/live-session');
        
        // Detect Firefox for special handling
        const isFirefox = navigator.userAgent.includes('Firefox');
        
        console.log('🔌 Connecting to Socket.IO at: ' + socketUrl + ' (Production: ' + isProduction + ', Firefox: ' + isFirefox + ')');
        console.log('🔧 Socket.IO version: ' + (io.version || 'unknown'));
        
        try {
            // Connect to Socket.IO with live-session namespace using WebSocket-only transport
            const socketOptions = {
                path: '/socket.io',
                transports: ['websocket'], // 🔥 Force WebSocket only - no polling fallback
                upgrade: false, // Disable transport upgrades since we only use WebSocket
                timeout: isFirefox ? 20000 : 10000, // Longer timeout for Firefox
                reconnection: true,
                reconnectionAttempts: 10,
                reconnectionDelay: 1000,
                reconnectionDelayMax: 5000,
                maxReconnectionAttempts: 10
            };
            
            console.log('⚙️ [DEBUG] Socket options:', socketOptions);
            
            // Firefox-specific options
            if (isFirefox) {
                console.log('🦊 Applying Firefox-specific socket options');
                socketOptions.secure = isProduction;
                socketOptions.rejectUnauthorized = false;
                socketOptions.withCredentials = true; // Important for CORS/cookies
            }
            
            console.log('🚀 [DEBUG] Getting global socket instance...');
            this.socket = window.liveSocket.getInstance();
            
            console.log('✅ [DEBUG] Socket.IO instance created successfully');
            console.log('🔍 [DEBUG] Socket object:', this.socket);
            console.log('🔍 [DEBUG] Socket connected state:', this.socket.connected);
            console.log('🔍 [DEBUG] Socket ID:', this.socket.id);
        } catch (error) {
            console.error('❌ Failed to create Socket.IO instance:', error);
            this.showNotification('Failed to initialize Socket.IO: ' + error.message, 'error');
            return;
        }
        
        // Strategy 2: Show user-friendly message after all attempts fail
        setTimeout(() => {
            if (!this.socket || this.socket.disconnected) {
                console.log('❌ All connection attempts failed');
                this.showNotification('Unable to connect to live session. The server may be down or experiencing issues. Please try again later.', 'error');
                // Could retry connection here if needed
            }
        }, 5000); // Wait 5 seconds before showing failure message
        
        this.socket.on('connect_error', (error) => {
            console.error('❌ Socket.IO connection error:', error);
            console.error('❌ Connection details:', {
                url: socketUrl,
                message: error.message,
                type: error.type,
                description: error.description,
                context: error.context,
                transport: error.transport?.name
            });
        });
        
        // Add comprehensive reconnection diagnostics
        this.socket.io.on('reconnect_attempt', (attemptNumber) => {
            console.log(`[Socket] Reconnection attempt #${attemptNumber}`);
        });
        
        this.socket.io.on('reconnect_error', (error) => {
            console.warn('[Socket] Reconnection error:', error?.message || error);
        });
        
        this.socket.io.on('reconnect_failed', () => {
            console.error('[Socket] All reconnection attempts failed');
        });
        
        this.socket.on('disconnect', (reason) => {
            console.warn('[Socket] Disconnected:', reason);
            if (reason === 'transport error') {
                console.warn('[Socket] Transport error detected - may indicate network issues');
            }
            
            // Mark as disconnected but don't destroy state
            this.isSocketConnected = false;
            
            // Update shared status object
            if (window.liveSessionStatus) {
                window.liveSessionStatus.socketConnected = false;
                console.log('🤖 [Socket] Updated shared status - socketConnected = false');
            }
            
            console.log('[Socket] Marked as disconnected, preserving media state');
            console.log('🧪 [DEBUG] Disconnect reason:', reason);
            console.log('🧪 [DEBUG] Socket connected state after disconnect:', this.socket ? this.socket.connected : 'no socket');
            
            // Only try fallback if not a clean disconnect AND socket is actually disconnected
            if (reason !== 'io client disconnect' && (!this.socket || !this.socket.connected)) {
                console.log('⚠️ [DEBUG] Triggering fallback connection - reason:', reason, 'socket state:', this.socket ? this.socket.connected : 'null');
                this.tryFallbackConnection();
            } else {
                console.log('⛔ [DEBUG] Skipping fallback - clean disconnect or socket still connected');
            }
        });
        
        this.socket.on('connect', async () => {
            console.log('✅ [DEBUG] Socket connect event fired!');
            console.log('✅ Connected to Socket.IO server');
            console.log('📡 Transport:', this.socket.io.engine.transport.name);
            console.log('🔌 Socket ID:', this.socket.id);
            console.log('🌐 Namespace:', this.socket.nsp);
            console.log('🔍 [DEBUG] Socket connected state after connect:', this.socket.connected);
            
            // Mark as connected
            this.isSocketConnected = true;
            console.log('🔍 [DEBUG] isSocketConnected set to:', this.isSocketConnected);
            
            // Update shared status object
            if (window.liveSessionStatus) {
                window.liveSessionStatus.socketConnected = true;
                console.log('🤖 [Socket] Updated shared status - socketConnected = true');
            }
            
            // Rejoin live session
            await this.rejoinLiveSession();
            
            // Restore host screen share state if applicable
            if (this.isHost && this.webrtcScreenShare && this.webrtcScreenShare.isSharing) {
                console.log('[Host] Restoring active screen share after reconnect');
                await this.webrtcScreenShare.rebindAfterReconnect();
            }
            
            // Update shared status object
            window.liveSessionStatus.pipeline = true;
            window.liveSessionStatus.monitoring = true;
            window.liveSessionStatus.isHost = this.isHost;
            console.log('🤖 [LiveSession] Updated shared status - socket connected');
            
            // Reset bootstrap state on reconnect
            this._bootstrapRunning = false;
            this._receiverStarted = false;
            this._modeInitialized = false;
        });
        
        this.socket.on('disconnect', (reason) => {
            console.log('🔌 Disconnected from socket:', reason);
            this.showNotification('Disconnected from live session', 'warning');
            
            // Reset bootstrap state so reconnect can restart cleanly
            this._bootstrapRunning = false;
            this._receiverStarted = false;
            this._modeInitialized = false;
            
            // Close WebRTC peer connections
            if (window.webrtcViewerCore && window.webrtcViewerCore.pc) {
                window.webrtcViewerCore.pc.close();
                window.webrtcViewerCore.pc = null;
            }
            
            // Clean up all host peer connections
            if (this.peers) {
                const viewerSids = Object.keys(this.peers);
                console.log('🧹 [Socket] Cleaning up', viewerSids.length, 'peer connections on disconnect');
                viewerSids.forEach(viewerSid => {
                    this.removeViewer(viewerSid);
                });
            }
            
            // Update UI to show disconnected state
            this.updateViewerCount(0);
            
            // DISABLED: Let Socket.IO handle reconnection automatically
            // Don't use fallback connection strategies - they break state management
            console.log('🔄 [Viewer] Letting Socket.IO handle reconnection automatically...');
        });
        
        this.socket.on('reconnect', (attemptNumber) => {
            console.log(`🔄 Reconnected after ${attemptNumber} attempts`);
            console.log('📡 Transport on reconnect:', this.socket.io.engine.transport.name);
            this.showNotification('Reconnected to live session', 'success');
        });
        
        this.socket.on('reconnect_attempt', (attemptNumber) => {
            console.log(`🔄 Reconnection attempt ${attemptNumber}`);
            if (attemptNumber > 3) {
                this.showNotification(`Trying to reconnect... (${attemptNumber}/10)`, 'info');
            }
        });
        
        this.socket.on('reconnect_failed', () => {
            console.error('❌ Failed to reconnect after all attempts');
            this.showNotification('Unable to reconnect to live session', 'error');
        });
        
        this.socket.on('viewer-joined', (data) => {
            this.handleViewerJoined(data);
        });
        
        // Track processed users to prevent duplicates
        this.processedUsers = new Set();
        
        this.socket.on('user_joined', (data) => {
            // Create unique identifier for this user
            const userId = data.sid || data.username || data.display_name;
            
            // Skip if already processed
            if (this.processedUsers.has(userId)) {
                console.log('👋 [User Joined] Skipping duplicate user:', userId);
                return;
            }
            
            // Mark as processed
            this.processedUsers.add(userId);
            
            console.log('👋 [User Joined] Received user_joined event:', data);
            console.log('👋 [User Joined] Data keys:', Object.keys(data));
            console.log('👋 [User Joined] display_name:', data.display_name);
            console.log('👋 [User Joined] username:', data.username);
            console.log('👋 [User Joined] All fields:', {
                display_name: data.display_name,
                username: data.username,
                user_name: data.user_name,
                name: data.name,
                sid: data.sid,
                role: data.role
            });
            
            // Route based on role
            if (data.role === 'viewer') {
                // Already handled by viewer-joined event above - skip duplicate
                console.log('👋 [User Joined] Viewer already handled by viewer-joined event');
            } else if (data.role === 'host') {
                this.handleHostJoined(data);
            } else {
                console.warn('🤔 [User Joined] Unknown role:', data.role);
            }
        });
        
        this.socket.on('viewer-left', (data) => {
            // Remove from processed users set
            const userId = data.sid || data.username || data.display_name;
            if (userId && this.processedUsers) {
                this.processedUsers.delete(userId);
                console.log('👋 [User Left] Removed from processed users:', userId);
            }
            
            this.handleViewerLeft(data);
        });
        
        // Chat message handler with deduplication
        if (!this._chatMessageHandlerBound) {
            this._chatMessageHandlerBound = true;
            this.socket.off('chat-message');
            this.socket.on('chat-message', (data) => {
                console.log('📨 [LiveSession] Processing chat message:', data);
                this.displayChatMessage(data);
            });
            this.socket.off('chat-moderated');
            this.socket.on('chat-moderated', (data) => {
                const msg = (data && data.error) || 'Message blocked by content moderation.';
                this.displayChatMessage({ isSystem: true, message: `🛡️ ${msg}` });
            });
        }

        // Host-specific WebRTC handlers are now registered separately via registerHostHandlers()
        // This ensures they are registered after role confirmation from the server

        // WebRTC signaling receive handlers (viewer only) - DELEGATE TO WebRTCViewerCore
        // IMPORTANT: The host page must NOT run these handlers, otherwise it will behave like a viewer
        // and queue its own offers / ICE.
        if (!this.isHost) {
            this.socket.on('host_offer', (data) => {
                console.log('📥 host_offer received → delegating to WebRTC core');
                console.log('🔍 [DEBUG] host_offer data:', data);
                console.log('🔍 [DEBUG] window.webrtcViewerCore exists:', !!window.webrtcViewerCore);

                // Update shared status - viewer has received offer
                updateLiveSessionStatus({
                    hasReceivedOffer: true
                }, 'viewer_offer_received');

                // Smart offer processing - simplified approach
                const processOffer = (offerData) => {
                    console.log('🔍 [DEBUG] Processing offer, webrtcViewerCore:', !!window.webrtcViewerCore);
                    
                    // Ensure WebRTCViewerCore exists and has peer connection
                    if (!window.webrtcViewerCore) {
                        console.warn('⚠️ WebRTCViewerCore not available, queuing offer');
                        if (!this._queuedWebRTCOffer) {
                            this._queuedWebRTCOffer = [];
                        }
                        this._queuedWebRTCOffer.push(offerData);
                        return;
                    }
                    
                    // Ensure peer connection exists
                    if (!window.webrtcViewerCore.pc) {
                        console.log('🔧 [DEBUG] Creating peer connection for offer...');
                        window.webrtcViewerCore.ensurePeer();
                    }
                    
                    console.log('✅ WebRTCViewerCore ready, processing offer immediately');
                    window.webrtcViewerCore.handleOffer(offerData);
                };

                // Process the offer immediately
                processOffer(data);
            });

            this.socket.on('webrtc-offer', (data) => {
                console.log('📥 offer received → delegating to WebRTC core');

                // Update shared status - viewer has received offer
                updateLiveSessionStatus({
                    hasReceivedOffer: true
                }, 'viewer_offer_received');

                // Smart offer processing - wait for readiness or add ready listener
                const processOffer = (offerData) => {
                    // WebRTCViewerCore is ready immediately after construction
                    const coreReady = !!window.webrtcViewerCore && (
                        (typeof window.webrtcViewerCore.isReady === 'function' && window.webrtcViewerCore.isReady()) ||
                        (typeof window.webrtcViewerCore.isReady === 'boolean' && window.webrtcViewerCore.isReady)
                    );

                    if (coreReady) {
                        console.log('✅ WebRTCViewerCore ready, processing offer immediately');
                        window.webrtcViewerCore.handleOffer(offerData);
                    } else if (window.webrtcViewerCore) {
                        // Add ready listener if core exists but isn't ready yet
                        console.log('⏳ WebRTCViewerCore exists but not ready, adding ready listener');
                        const onReady = () => {
                            console.log('✅ WebRTCViewerCore became ready, processing queued offer');
                            window.webrtcViewerCore.handleOffer(offerData);
                            // Remove listener after processing
                            if (window.webrtcViewerCore.off) {
                                window.webrtcViewerCore.off('ready', onReady);
                            }
                        };

                        // Try to add ready listener
                        if (window.webrtcViewerCore.on) {
                            window.webrtcViewerCore.on('ready', onReady);
                        } else {
                            // Fallback: wait for readiness
                            const checkReady = () => {
                                if (window.webrtcViewerCore.isReady && window.webrtcViewerCore.isReady()) {
                                    onReady();
                                } else {
                                    setTimeout(checkReady, 100);
                                }
                            };
                            setTimeout(checkReady, 50);
                        }
                    } else {
                        // Core doesn't exist yet, queue for later
                        console.warn('⚠️ WebRTCViewerCore not initialized yet - queuing offer');
                        if (!this._queuedWebRTCOffer) {
                            this._queuedWebRTCOffer = [];
                        }
                        // Add to queue (keep latest to avoid duplicates, but use array structure)
                        this._queuedWebRTCOffer = [offerData];
                    }
                };

                processOffer(data);
            });

            this.socket.on('ice_candidate', (data) => {
                console.log('🧊 ice_candidate received from host');
                console.log('🔍 [DEBUG] ice_candidate data:', data);
                console.log('🔍 [DEBUG] window.webrtcViewerCore exists:', !!window.webrtcViewerCore);

                // Smart ICE processing - simplified approach
                const processIce = (iceData) => {
                    console.log('🔍 [DEBUG] Processing ICE, webrtcViewerCore:', !!window.webrtcViewerCore);
                    
                    // Ensure WebRTCViewerCore exists and has peer connection
                    if (!window.webrtcViewerCore) {
                        console.warn('⚠️ WebRTCViewerCore not available, queuing ICE');
                        if (!this._queuedWebRTCICE) {
                            this._queuedWebRTCICE = [];
                        }
                        this._queuedWebRTCICE.push(iceData);
                        return;
                    }
                    
                    // Ensure peer connection exists
                    if (!window.webrtcViewerCore.pc) {
                        console.log('🔧 [DEBUG] Creating peer connection for ICE...');
                        window.webrtcViewerCore.ensurePeer();
                    }
                    
                    console.log('✅ WebRTCViewerCore ready, processing ICE immediately');
                    window.webrtcViewerCore.handleIceCandidate(iceData);
                };

                // Process ICE immediately
                processIce(data);
            });

            // Handle ICE candidates from host
            this.socket.on('webrtc-ice', (data) => {
                console.log('🧊 ICE candidate received from host');

                // Smart ICE processing - simplified approach
                const processIce = (iceData) => {
                    console.log('🔍 [DEBUG] Processing ICE (webrtc-ice), webrtcViewerCore:', !!window.webrtcViewerCore);
                    
                    // Ensure WebRTCViewerCore exists and has peer connection
                    if (!window.webrtcViewerCore) {
                        console.warn('⚠️ WebRTCViewerCore not available, queuing ICE');
                        if (!this._queuedWebRTCICE) {
                            this._queuedWebRTCICE = [];
                        }
                        this._queuedWebRTCICE.push(iceData);
                        return;
                    }
                    
                    // Ensure peer connection exists
                    if (!window.webrtcViewerCore.pc) {
                        console.log('🔧 [DEBUG] Creating peer connection for ICE...');
                        window.webrtcViewerCore.ensurePeer();
                    }
                    
                    console.log('✅ WebRTCViewerCore ready, processing ICE immediately');
                    window.webrtcViewerCore.handleIceCandidate(iceData);
                };

                // Process ICE immediately
                processIce(data);
            });

            // Handle WebRTC answers from host (viewer-side / legacy)
            this.socket.on('webrtc-answer', (data) => {
                console.log('📥 WebRTC answer received');
                if (window.webrtcViewerCore) {
                    window.webrtcViewerCore.handleAnswer(data);
                }
            });
        }
        
        this.socket.on('webrtc-answer', async (data) => {
            console.log('📥 [Host] Received WebRTC answer:', data);

            if (this.hostScreenShareManager) {
                console.warn('⚠️ [Host] Ignoring legacy webrtc-answer (HostScreenShareManager active)');
                return;
            }
            
            // If screen sharing is active, let screenShare handle the answer
            if (this.webrtcScreenShare?.isSharing) {
                console.log('🎥 [Host] Screen share active - delegating answer to screenShare');
                this.webrtcScreenShare.handleViewerAnswer(data.fromSid, data.answer);
                return;
            }
            if (this.webrtc && this.isHost) {
                // Find peer connection for this viewer
                const pc = this.peers[data.fromSid];
                if (pc) {
                    // Check signaling state to prevent duplicate answers
                    if (pc.signalingState !== 'have-local-offer') {
                        console.warn('⚠️ [Host] Ignoring answer in wrong state:', pc.signalingState, 'for viewer:', data.fromSid);
                        return;
                    }
                    
                    try {
                        console.log('🔄 [Host] Setting remote description, current state:', pc.signalingState);
                        await pc.setRemoteDescription(new RTCSessionDescription(data.answer));
                        console.log('✅ [Host] Set remote description from viewer, new state:', pc.signalingState);
                        
                        // Clear pending request since connection is now established
                        this._pendingViewerRequests.delete(data.fromSid);
                    } catch (error) {
                        console.error('❌ [Host] Failed to handle answer:', error);
                    }
                } else {
                    console.warn('⚠️ [Host] No peer connection found for viewer:', data.fromSid);
                }
            }
        });
        
        this.socket.on('webrtc-ice', async (data) => {
            console.log('📥 Received WebRTC ICE candidate:', data);
            
            // Route based on role
            if (this.isHost) {
                if (this.hostScreenShareManager) {
                    console.warn('⚠️ [Host] Ignoring legacy webrtc-ice (HostScreenShareManager active)');
                    return;
                }
                // Host: route to screen share or regular WebRTC
                if (this.webrtcScreenShare?.isSharing) {
                    console.log('🎥 [Host] Routing ICE to screen share');
                    this.webrtcScreenShare.handleIce(data);
                } else if (this.peers && data.fromSid) {
                    // Route to the correct peer connection for this viewer
                    const pc = this.peers[data.fromSid];
                    if (pc) {
                        console.log('🎥 [Host] Adding ICE candidate for viewer:', data.fromSid);
                        try {
                            await pc.addIceCandidate(new RTCIceCandidate(data.candidate));
                            console.log('✅ [Host] Added ICE candidate for viewer:', data.fromSid);
                        } catch (error) {
                            console.error('❌ [Host] Failed to add ICE candidate:', error);
                        }
                    } else {
                        console.warn('⚠️ [Host] No peer connection found for viewer:', data.fromSid);
                    }
                } else if (this.webrtc) {
                    console.log('🎥 [Host] Routing ICE to regular WebRTC (fallback)');
                    this.webrtc.handleIce(data);
                }
                return;
            }
            
            // Viewer: only accept ICE targeted to this viewer
            if (data.toSid !== this.socket.id && data.toSid !== 'all') {
                console.log('⏭️ [Viewer] Ignoring ICE for different viewer');
                return;
            }
            
            if (!this.ensureWebRTCReady()) {
                console.warn('⚠️ [Viewer] ICE received but WebRTC not ready; queueing anyway');
                // Queue the ICE candidate for when WebRTC is ready
                if (!this._queuedWebRTCICE) {
                    this._queuedWebRTCICE = [];
                }
                this._queuedWebRTCICE.push(data);
                return;
            }
            
            // Viewer: route to WebRTCViewerCore
            if (this.webrtcViewerCore) {
                console.log('🎥 [Viewer] Routing ICE to WebRTCViewerCore');
                this.webrtcViewerCore.handleIce(data);
            } else {
                console.warn('⚠️ [Viewer] ICE received but WebRTCViewerCore not ready; queueing anyway');
                // Queue the ICE candidate for when WebRTC is ready
                if (!this._queuedWebRTCICE) {
                    this._queuedWebRTCICE = [];
                }
                this._queuedWebRTCICE.push(data);
                return;
            }
        });
        
        this.socket.on('session-ended', () => {
            this.handleSessionEnded();
        });
        
        this.socket.on('gift-sent', (data) => {
            this.handleGiftReceived(data);
        });
        
        this.socket.on('viewer-count', (count) => {
            this.updateViewerCount(count);
        });
        
        // Session IO Automation Event Handlers
        this.socket.on('enhanced-tip-sent', (data) => {
            this.handleEnhancedTip(data);
        });
        
        this.socket.on('tip-action', (data) => {
            this.handleTipAction(data);
        });
        
        // WebRTC Screen Sharing Event Handlers - REMOVED DUPLICATE, handled by main handler above
        
        // Screen Share Status Events (for viewers)
        this.socket.on('webrtc-screen-share-started', (data) => {
            console.log('🤖 [Viewer] Host started screen share:', data);
            // Update viewer's shared status to reflect host's streaming
            window.liveSessionStatus.isSharing = true;
            window.liveSessionStatus.obs = true;
            console.log('🤖 [Viewer] Updated shared status - isSharing = true, obs = true (host streaming)');
            
            // CRITICAL: Request screen share stream from host with retry logic
            if (this.isViewer && this.socket && this.socket.connected) {
                // Prevent duplicate requests
                if (this.screenShareRequestInFlight) {
                    console.log('⚠️ [Viewer] Screen share request already in flight, ignoring duplicate');
                    return;
                }
                
                this.screenShareRequestInFlight = true;
                console.log('📤 [Viewer] Requesting screen share stream from host...');
                this.requestScreenShareWithRetry();
            }
        });
        
        this.socket.on('webrtc-screen-share-stopped', (data) => {
            console.log('🤖 [Viewer] Host stopped screen share:', data);
            // Update viewer's shared status to reflect host's streaming stopped
            window.liveSessionStatus.isSharing = false;
            window.liveSessionStatus.obs = false;
            if (this.viewerScreenVideo) {
                this.viewerScreenVideo.srcObject = null;
                this.viewerScreenVideo.classList.remove('screen-share-active');
            }
            if (this.viewerScreenContainer) {
                this.viewerScreenContainer.classList.remove('screen-share-active');
                this.viewerScreenContainer.style.display = 'none';
            }
            console.log('🤖 [Viewer] Updated shared status - isSharing = false, obs = false (host stopped)');
        });
        
        // Handle screen share restart requests from viewers
        this.socket.on('request-screen-share-restart', (data) => {
            console.log('📡 [Host] Received screen share restart request:', data);
            
            // SECURITY: Only hosts can restart screen share
            if (!this.isHost) {
                console.warn('🚫 [Security] Viewer attempted to trigger screen share restart - denied');
                return;
            }
            
            // Prevent rapid restarts
            if (this._screenShareRestartInProgress) {
                console.log('⚠️ [Host] Screen share restart already in progress - ignoring duplicate request');
                return;
            }
            
            console.log('🔄 [Host] Restarting screen share due to viewer request...');
            
            // Show notification to host
            this.showNotification('Viewer reported black screen. Restarting screen share...', 'info');
            
            // Set flag to prevent duplicate restarts
            this._screenShareRestartInProgress = true;
            
            // Stop current screen share if active
            if (this.webrtcScreenShare && this.webrtcScreenShare.isSharing) {
                this.webrtcScreenShare.stopScreenShare();
            }
            
            // Wait a moment then restart
            setTimeout(() => {
                this.startScreenShare();
                // Clear flag after restart attempt
                setTimeout(() => {
                    this._screenShareRestartInProgress = false;
                }, 2000);
            }, 1000);
        });
        
        this.socket.on('join-session-response', (response) => {
            console.log(' Join session response:', response);
            if (response && response.success) {
                console.log(' Successfully joined session');
                this.updateViewerCount(response.viewer_count || 0);
            } else {
                console.error(' Failed to join session:', response?.error || 'Unknown error');
                this.showNotification('Failed to join live session: ' + (response?.error || 'Unknown error'), 'error');
            }
        });
        
        this.socket.on('session-ended', (data) => {
            this.handleSessionEnded();
        });
        
        this.socket.on('gift-sent', (data) => {
            this.handleGiftReceived(data);
        });
        
        this.socket.on('viewer-count', (count) => {
            this.updateViewerCount(count);
        });
        
        // Session IO Automation Event Handlers
        this.socket.on('enhanced-tip-sent', (data) => {
            this.handleEnhancedTip(data);
        });

        this.socket.on('tip-action', (data) => {
            this.handleTipAction(data);
        });
    }

    tryFallbackConnection() {
        // 🛡️ Prevent fallback if socket is already connected
        if (this.socket && this.socket.connected) {
            console.log('⛔ Skipping fallback — socket already connected');
            console.log('🧪 Fallback check → connected:', this.socket.connected, 'transport:', this.socket.io.engine.transport.name);
            return;
        }

        console.log('⚠️ Attempting fallback connection...');
        
        // 🔥 Clean up existing socket before creating new one
        if (this.socket) {
            this.socket.disconnect();
            this.socket = null;
        }
        
        const hostname = window.location.hostname;
        const isProduction = hostname === 'musicchaini3.com';
        
        // Strategy 1: Try WebSocket-only reconnection
        setTimeout(() => {
            console.log('🔄 Attempting WebSocket-only reconnection...');
            try {
                const fallbackSocket = io(`${isProduction ? 'https://' : 'http://'}${hostname}${isProduction ? '' : ':' + (window.location.port || 5000)}/live-session`, {
                    path: '/socket.io',
                    transports: ['websocket'], // 🔥 WebSocket only - no polling
                    timeout: 10000,
                    forceNew: true
                });
                
                fallbackSocket.on('connect', () => {
                    console.log('✅ Fallback connection successful');
                    this.showNotification('Connected with fallback method', 'success');
                    // Replace the main socket
                    if (this.socket) {
                        this.socket.disconnect();
                    }
                    this.socket = fallbackSocket;
                    this.joinSession();
                });
                
                fallbackSocket.on('connect_error', (error) => {
                    console.error('❌ Fallback connection failed:', error);
                    fallbackSocket.disconnect();
                });
                
            } catch (error) {
                console.error('❌ Failed to create fallback socket:', error);
            }
        }, 2000);
        
        // Strategy 2: Show user-friendly message after all attempts fail
        setTimeout(() => {
            if (!this.socket || this.socket.disconnected) {
                console.log('❌ All connection attempts failed');
                this.showNotification('Unable to connect to live session. The server may be down or experiencing issues. Please try again later.', 'error');
                
                // Show troubleshooting options
                this.showTroubleshootingOptions();
            }
        }, 10000);
    }
    showTroubleshootingOptions() {
        const troubleshootingDiv = document.createElement('div');
        troubleshootingDiv.innerHTML = `
            <div style="position: fixed; top: 20px; right: 20px; background: #333; color: white; padding: 20px; border-radius: 8px; z-index: 10000; max-width: 400px;">
                <h4>🔧 Connection Troubleshooting</h4>
                <p>Unable to connect to the live session server. Try these steps:</p>
                <ul style="margin: 10px 0;">
                    <li>🔄 Refresh the page</li>
                    <li>🌐 Check your internet connection</li>
                    <li>🔒 Ensure you're on HTTPS (required for camera access)</li>
                    <li>🚫 Disable ad blockers or VPN</li>
                    <li>⏰ Try again in a few minutes</li>
                </ul>
                <div style="margin-top: 15px;">
                    <button onclick="location.reload()" style="background: #28a745; color: white; border: none; padding: 8px 16px; border-radius: 4px; margin-right: 10px;">Refresh Page</button>
                    <button onclick="this.parentElement.parentElement.remove()" style="background: #6c757d; color: white; border: none; padding: 8px 16px; border-radius: 4px;">Close</button>
                </div>
            </div>
        `;
        document.body.appendChild(troubleshootingDiv);
    }
    
    // Initialize when DOM is loaded
    initializeWhenReady() {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                this.initializeElements();
                this.initializeSocket();
                this.startSessionDuration();
            });
        } else {
            this.initializeElements();
            this.initializeSocket();
            this.startSessionDuration();
        }
    }
    initializeWebRTC = async () => {
        try {
            console.log('🎥 Initializing WebRTC for HOST mode…');
            
            // Prevent duplicate WebRTC initialization
            if (this.mediaInitStarted) {
                console.log('⚠️ [WebRTC] WebRTC initialization already started, skipping duplicate call');
                return;
            }
            this.mediaInitStarted = true;
            
            // Use authoritative role set by server ACK
            console.log(`🎥 Authoritative role: ${this.role}, isHost: ${this.isHost}`);
            
            if (!this.isHost) {
                console.warn('🎥 initializeWebRTC called but not host - skipping');
                return;
            }
            
            // Check if media devices are available
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                throw new Error('Media devices not supported in this browser');
            }
            
            // First, enumerate devices to see what's available
            const devices = await navigator.mediaDevices.enumerateDevices();
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            const audioDevices = devices.filter(device => device.kind === 'audioinput');
            
            console.log(`📹 Found ${videoDevices.length} cameras`);
            console.log(`🎤 Found ${audioDevices.length} microphones`);
            
            // Log detailed device information
            console.log('📹 Camera devices:', videoDevices.map(dev => ({
                deviceId: dev.deviceId,
                label: dev.label || 'Unknown Camera',
                groupId: dev.groupId,
                kind: dev.kind
            })));
            
            console.log('🎤 Microphone devices:', audioDevices.map(dev => ({
                deviceId: dev.deviceId,
                label: dev.label || 'Unknown Microphone', 
                groupId: dev.groupId,
                kind: dev.kind
            })));
            
            // Try different media configurations in order of preference
            const mediaConfigs = [
                // Try both video and audio first
                { video: true, audio: true },
                // Try video only
                { video: true, audio: false },
                // Try audio only
                { video: false, audio: true },
                // Try with lower constraints
                { 
                    video: { 
                        width: { ideal: 1280, max: 1920 },
                        height: { ideal: 720, max: 1080 }
                    }, 
                    audio: true 
                },
                // Try with minimal constraints
                { 
                    video: { 
                        width: { min: 320, ideal: 640 },
                        height: { min: 240, ideal: 480 }
                    }, 
                    audio: true 
                },
                // Audio only as last resort
                { video: false, audio: true }
            ];
            
            let stream = null;
            let lastError = null;
            
            for (let i = 0; i < mediaConfigs.length; i++) {
                try {
                    console.log(`🔄 Trying configuration ${i + 1}:`, mediaConfigs[i]);
                    stream = await navigator.mediaDevices.getUserMedia(mediaConfigs[i]);
                    console.log('✅ Media access granted');
                    break;
                } catch (err) {
                    console.warn(`❌ Configuration ${i + 1} failed:`, err.message);
                    console.warn('❌ Full error details:', {
                        name: err.name,
                        message: err.message,
                        constraint: err.constraint,
                        toString: err.toString()
                    });
                    lastError = err;
                    
                    // If video fails with NotReadableError, disable video attempts
                    if (err.name === 'NotReadableError' || err.name === 'NotFoundError' || err.name === 'OverconstrainedError') {
                        if (mediaConfigs[i].video) {
                            this.mediaState.wantVideo = false;
                            this.mediaState.lastVideoError = err;
                            console.log('📹 Video disabled due to error:', err.message);
                        }
                    }
                    continue;
                }
            }
            
            if (!stream) {
                throw lastError || new Error('Unable to access any media devices');
            }
            
            this.localStream = stream;
            
            // IMPORTANT: Explicitly enable all tracks to ensure they are sent to viewers
            stream.getTracks().forEach(track => {
                track.enabled = true;
                console.log(`✅ [Host] Enabled ${track.kind} track: ${track.label} (enabled: ${track.enabled})`);
            });
            this.mediaState.stream = stream;
            
            // Log actual stream details
            const videoTracks = stream.getVideoTracks();
            const audioTracks = stream.getAudioTracks();
            
            console.log('📹 Stream obtained successfully:', {
                videoTracks: videoTracks.length,
                audioTracks: audioTracks.length,
                streamActive: stream.active,
                streamId: stream.id
            });
            
            if (videoTracks.length > 0) {
                console.log('📹 Video track details:', videoTracks.map(track => ({
                    id: track.id,
                    label: track.label,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    settings: track.getSettings()
                })));
            }
            
            if (audioTracks.length > 0) {
                console.log('🎤 Audio track details:', audioTracks.map(track => ({
                    id: track.id,
                    label: track.label,
                    enabled: track.enabled,
                    muted: track.muted,
                    readyState: track.readyState,
                    settings: track.getSettings()
                })));
            }
            
            // Update media state based on actual stream
            this.mediaState.wantVideo = stream.getVideoTracks().length > 0;
            this.mediaState.wantAudio = stream.getAudioTracks().length > 0;
            
            // Display local video if video tracks are available
            if (this.hostVideo && stream.getVideoTracks().length > 0) {
                this.hostVideo.srcObject = stream;
                console.log('📹 Local video displayed');
            } else {
                if (this.mediaState.wantVideo) {
                    console.warn('⚠️ Wanted video but no video tracks available');
                } else {
                    console.log('📹 Video disabled - audio only mode');
                }
            }
            
            // Create device selects if they don't exist
            this.createDeviceSelects();
            
            // Populate device lists
            await this.populateDeviceLists();
            
            // Set up media controls
            this.setupMediaControls();
            
            console.log('🎉 WebRTC initialization completed');
            
        } catch (error) {
            console.error('❌ Error accessing media devices:', error);
            
            // Provide specific error messages
            let errorMessage = 'Unable to access camera/microphone';
            
            if (error.name === 'NotAllowedError') {
                errorMessage = 'Camera/microphone permission denied. Please allow access in your browser settings.';
            } else if (error.name === 'NotFoundError') {
                errorMessage = 'No camera or microphone found. Please connect a device and try again.';
            } else if (error.name === 'NotReadableError') {
                errorMessage = 'Camera/microphone is already in use by another application.';
            } else if (error.name === 'OverconstrainedError') {
                errorMessage = 'Camera does not meet the required constraints. Trying lower quality...';
                // Retry with basic constraints
                this.tryBasicMediaAccess();
                return;
            } else if (error.name === 'TypeError') {
                errorMessage = 'Media devices not supported in this browser. Please use a modern browser.';
            }
            
            this.showNotification(errorMessage, 'error');
            
            // Show troubleshooting tips
            this.showMediaTroubleshootingTips();
        }
    }
    setupWebRTCReceiver() {
        console.log('🎥 [Viewer] Setting up WebRTC receiver...');
        
        // WebRTC now handles ontrack internally - no competing handler needed
        if (window.webrtcViewerCore && window.webrtcViewerCore.ensurePeer) {
            window.webrtcViewerCore.ensurePeer();
            
            // Get the receiver peer connection and set up ontrack
            const pc = window.webrtcViewerCore.pc;
            if (pc) {
                pc.ontrack = (event) => {
                    console.log('🎬 [Viewer] === ONTRACK FIRED ===', event);
                    
                    const stream = event.streams?.[0];
                    const track = event.track;
                    
                    if (!stream || !track) {
                        console.warn('⚠️ [Viewer] Missing stream or track in ontrack');
                        return;
                    }
                    
                    console.log('🎬 [Viewer] Track details:', {
                        trackKind: track.kind,
                        trackId: track.id,
                        streamId: stream.id,
                        streamTracks: stream.getTracks().map(t => ({
                            kind: t.kind,
                            id: t.id,
                            enabled: t.enabled
                        }))
                    });
                    
                    // Determine which video element to use based on track kind and stream characteristics
                    let videoElement;
                    if (track.kind === 'video') {
                        // Enhanced detection for screen share vs camera
                        const isScreenShare = this.detectScreenShareStream(track, stream);
                        
                        if (isScreenShare) {
                            // Screen share goes to FIRST video element (viewerScreenVideo)
                            videoElement = this.viewerScreenVideo;
                            if (videoElement) {
                                videoElement.style.display = 'block';
                                document.getElementById('viewerScreenContainer').style.display = 'block';
                                console.log('🖥️ [Viewer] Screen share stream attached to FIRST video element (viewerScreenVideo)', {
                                    trackLabel: track.label,
                                    trackId: track.id,
                                    streamId: stream.id
                                });
                            }
                        } else {
                            // Camera goes to SECOND video element (viewerRemoteVideo)
                            videoElement = this.viewerRemoteVideo;
                            if (videoElement) {
                                videoElement.style.display = 'block';
                                console.log('🎥 [Viewer] Camera stream attached to SECOND video element (viewerRemoteVideo)', {
                                    trackLabel: track.label,
                                    trackId: track.id,
                                    streamId: stream.id
                                });
                            }
                        }
                    } else if (track.kind === 'audio') {
                        // Audio tracks should be added to both video elements for proper playback
                        console.log('🔊 [Viewer] Audio track received, adding to both elements:', track.label);
                        
                        // Add audio to both video elements
                        [this.viewerScreenVideo, this.viewerRemoteVideo].forEach(videoEl => {
                            if (videoEl && videoEl.srcObject) {
                                // Check if this audio track is already in the stream
                                const existingAudioTracks = videoEl.srcObject.getAudioTracks();
                                const hasThisTrack = existingAudioTracks.some(t => t.id === track.id);
                                
                                if (!hasThisTrack) {
                                    videoEl.srcObject.addTrack(track);
                                    console.log(`🔊 [Viewer] Added audio track to ${videoEl.id || 'video element'}`);
                                }
                            }
                        });
                        return; // Don't set srcObject for audio tracks
                    }
                    
                    if (videoElement && stream) {
                        videoElement.srcObject = stream;
                        videoElement.autoplay = true;
                        videoElement.playsInline = true;
                        videoElement.muted = false; // Unmute to allow audio playback
                        
                        videoElement.onloadedmetadata = () => {
                            console.log('🎞️ [Viewer] Video metadata loaded, attempting play...');
                            videoElement.play().catch(err => {
                                console.warn('❌ [Viewer] Video play failed:', err);
                            });
                        };
                        
                        videoElement.onplaying = () => {
                            console.log('▶️ [Viewer] Video is playing');
                        };
                        
                        // Update status
                        this.isReceivingStream = true;
                        
                        // Update shared status object for viewer
                        updateLiveSessionStatus({
                            isReceivingStream: true,
                            hasReceivedOffer: true,
                            obs: true,
                            pipeline: true,
                            monitoring: true
                        }, 'viewer_ontrack_received');
                        
                        console.log('✅ [Viewer] Stream successfully attached and playing - All status updated');
                    } else {
                        console.error('❌ [Viewer] Video element not found or no stream:', {
                            videoElement: !!videoElement,
                            stream: !!stream
                        });
                    }
                };
                
                // Enhanced detection for screen share vs camera streams
                this.detectScreenShareStream = (track, stream) => {
                    // Multiple detection methods for reliability
                    
                    // 1. Check track label
                    const trackLabel = (track.label || "").toLowerCase();
                    const labelIndicators = ['screen', 'display', 'capture', 'desktop', 'window', 'monitor'];
                    const hasScreenLabel = labelIndicators.some(indicator => trackLabel.includes(indicator));
                    
                    // 2. Check track settings (screen shares usually have specific dimensions)
                    const settings = track.getSettings();
                    const hasScreenSettings = settings && (
                        settings.displaySurface ||  // Chrome screen share indicator
                        settings.logicalSurface || // Another Chrome indicator
                        settings.cursor ||         // Mouse cursor included
                        (settings.width && settings.height && (
                            (settings.width >= 1024 && settings.height >= 768) || // Typical screen resolutions
                            settings.width === settings.screenWidth || // Full screen
                            settings.height === settings.screenHeight
                        ))
                    );
                    
                    // 3. Check stream characteristics
                    const videoTracks = stream.getVideoTracks();
                    const hasMultipleVideoTracks = videoTracks.length > 1;
                    
                    // 4. Check track capabilities
                    const capabilities = track.getCapabilities();
                    const hasScreenCapabilities = capabilities && (
                        capabilities.displaySurface || 
                        capabilities.logicalSurface
                    );
                    
                    const isScreenShare = hasScreenLabel || hasScreenSettings || hasScreenCapabilities;
                    
                    console.log('🔍 [Viewer] Stream detection:', {
                        trackLabel,
                        hasScreenLabel,
                        hasScreenSettings,
                        hasScreenCapabilities,
                        hasMultipleVideoTracks,
                        settings,
                        isScreenShare
                    });
                    
                    return isScreenShare;
                };
                
                pc.onconnectionstatechange = () => {
                    console.log('🔗 [Viewer] Connection state:', pc.connectionState);
                };
                
                pc.oniceconnectionstatechange = () => {
                    console.log('🧊 [Viewer] ICE connection state:', pc.iceConnectionState);
                };
            }
            
            // Show the viewer remote container
            const viewerContainer = document.getElementById('viewerRemoteContainer');
            if (viewerContainer) {
                viewerContainer.style.display = 'block';
                console.log('🎥 [Viewer] Viewer remote container shown');
            } else {
                console.error('🎥 [Viewer] viewerRemoteContainer not found');
            }
            
            // Add persistent control enforcement for the remote video
            const video = this.viewerRemoteVideo;
            if (video) {
                const enforceControls = () => {
                    if (!video.controls) {
                        video.controls = true;
                        video.setAttribute('controls', '');
                        console.log('🎥 [Viewer] Controls re-enforced by observer');
                    }
                };
                
                // Create a MutationObserver to watch for attribute changes
                const observer = new MutationObserver((mutations) => {
                    mutations.forEach((mutation) => {
                        if (mutation.type === 'attributes' && 
                            (mutation.attributeName === 'controls' || 
                             mutation.attributeName === 'style')) {
                            enforceControls();
                        }
                    });
                });
                
                // Start observing the video element
                observer.observe(video, {
                    attributes: true,
                    attributeFilter: ['controls', 'style']
                });
                
                // Also enforce controls periodically as backup
                const controlInterval = setInterval(enforceControls, 1000);
                
                // Clean up after 10 seconds to prevent memory leaks
                setTimeout(() => {
                    observer.disconnect();
                    clearInterval(controlInterval);
                    console.log('🎥 [Viewer] Control enforcement stopped after 10 seconds');
                }, 10000);
            }
        }
        
        // Notify host that viewer is ready
        console.log('📤 [Viewer] Sending viewer_ready...');
        this.socket.emit("viewer_ready", { sessionId: String(this.sessionId) }, (ack) => {
            console.log("✅ [Viewer] viewer_ready ack:", ack);
        });
        
        // Request offer from host with retry mechanism
        const requestOfferWithRetry = (retryCount = 0) => {
            console.log(`📤 [Viewer] Requesting offer from host... (attempt ${retryCount + 1})`);
            this.socket.emit("viewer_request_offer", { 
                sessionId: String(this.sessionId),
                viewer_sid: this.socket.id,
                session_id: String(this.sessionId) // Include both formats for compatibility
            }, (ack) => {
                console.log("✅ [Viewer] viewer_request_offer ack:", ack);
                
                // If no host available, retry after delay
                if (ack && !ack.ok && ack.error === "no_host" && retryCount < 5) {
                    const delay = Math.min(1000 * Math.pow(2, retryCount), 5000); // Exponential backoff, max 5s
                    console.log(`⏳ [Viewer] Host not ready, retrying in ${delay}ms...`);
                    setTimeout(() => requestOfferWithRetry(retryCount + 1), delay);
                } else if (ack && !ack.ok && ack.error === "no_host") {
                    console.error('❌ [Viewer] Host still not available after retries');
                    this.showNotification('Host is not available. Please wait a moment and refresh.', 'error');
                }
            });
        };
        
        requestOfferWithRetry();
    }
    
    async tryBasicMediaAccess() {
        if (!this.localStream) return;
        
        // Get video and audio tracks for logging
        const videoTracks = this.localStream.getVideoTracks();
        const audioTracks = this.localStream.getAudioTracks();
        
        console.log(`🎥 Basic media access: ${videoTracks.length} video tracks, ${audioTracks.length} audio tracks`);
    }
    
    setupMediaControls() {
        // Set up mute/unmute controls
        if (this.toggleMuteBtn) {
            this.toggleMuteBtn.addEventListener('click', () => {
                this.toggleAudio();
            });
            
            // Update button state
            this.updateMuteButton();
        }
        
        // Set up video controls
        if (this.toggleVideoBtn) {
            this.toggleVideoBtn.addEventListener('click', () => {
                this.toggleVideo();
            });
            
            // Update button state
            this.updateVideoButton();
        }
        
        console.log(`🎥 Media controls setup: ${this.localStream?.getVideoTracks().length || 0} video tracks, ${this.localStream?.getAudioTracks().length || 0} audio tracks`);
    }
    
    toggleAudio() {
        if (!this.localStream) return;
        
        const audioTracks = this.localStream.getAudioTracks();
        audioTracks.forEach(track => {
            track.enabled = !track.enabled;
        });
        
        this.updateMuteButton();
        this.showNotification(audioTracks[0]?.enabled ? 'Microphone unmuted' : 'Microphone muted', 'info');
    }

    // Enhanced detection for screen share vs camera streams
    detectScreenShareStream(track, stream) {
        // Multiple detection methods for reliability
        
        // 1. Check track label
        const trackLabel = (track.label || "").toLowerCase();
        const labelIndicators = ['screen', 'display', 'capture', 'desktop', 'window', 'monitor'];
        const hasScreenLabel = labelIndicators.some(indicator => trackLabel.includes(indicator));
        
        // 2. Check track settings (screen shares usually have specific dimensions)
        const settings = track.getSettings();
        const hasScreenSettings = settings && (
            settings.displaySurface ||  // Chrome screen share indicator
            settings.logicalSurface || // Another Chrome indicator
            settings.cursor ||         // Mouse cursor included
            (settings.width && settings.height && (
                (settings.width >= 1024 && settings.height >= 768) || // Typical screen resolutions
                settings.width === settings.screenWidth || // Full screen
                settings.height === settings.screenHeight
            ))
        );
        
        // 3. Check stream characteristics
        const videoTracks = stream.getVideoTracks();
        const hasMultipleVideoTracks = videoTracks.length > 1;
        
        // 4. Check track capabilities
        const capabilities = track.getCapabilities();
        const hasScreenCapabilities = capabilities && (
            capabilities.displaySurface || 
            capabilities.logicalSurface
        );
        
        const isScreenShare = hasScreenLabel || hasScreenSettings || hasScreenCapabilities;
        
        console.log('🔍 [Viewer] Stream detection:', {
            trackLabel,
            hasScreenLabel,
            hasScreenSettings,
            hasScreenCapabilities,
            hasMultipleVideoTracks,
            settings,
            isScreenShare
        });
        
        return isScreenShare;
    }

    toggleVideo() {
        if (!this.localStream) return;
        
        const videoTracks = this.localStream.getVideoTracks();
        videoTracks.forEach(track => {
            track.enabled = !track.enabled;
        });
        
        this.updateVideoButton();
        this.showNotification(videoTracks[0]?.enabled ? 'Camera enabled' : 'Camera disabled', 'info');
    }
    updateMuteButton() {
        if (!this.toggleMuteBtn || !this.localStream) return;
        
        const audioTracks = this.localStream.getAudioTracks();
        const isMuted = audioTracks.length > 0 && !audioTracks[0].enabled;
        
        this.toggleMuteBtn.textContent = isMuted ? '🔇 Unmute' : '🎤 Mute';
        this.toggleMuteBtn.classList.toggle('muted', isMuted);
    }
    updateVideoButton() {
        if (!this.toggleVideoBtn || !this.localStream) return;
        
        const videoTracks = this.localStream.getVideoTracks();
        const isVideoOff = videoTracks.length > 0 && !videoTracks[0].enabled;
        
        this.toggleVideoBtn.textContent = isVideoOff ? '📹 Start Video' : '⏹️ Stop Video';
        this.toggleVideoBtn.classList.toggle('video-off', isVideoOff);
    }
    
    updateScreenShareButton(isSharing) {
        if (!this.toggleScreenShareBtn) return;
        
        if (isSharing) {
            this.toggleScreenShareBtn.textContent = '🖥️ Stop Sharing';
            this.toggleScreenShareBtn.classList.add('active', 'btn-danger');
            this.toggleScreenShareBtn.classList.remove('btn-info');
        } else {
            this.toggleScreenShareBtn.textContent = '🖥️ Share Screen';
            this.toggleScreenShareBtn.classList.remove('active', 'btn-danger');
            this.toggleScreenShareBtn.classList.add('btn-info');
        }
    }
    showMediaTroubleshootingTips() {
        const tips = `
            <div class="troubleshooting-tips">
                <h4>🔧 Media Device Troubleshooting</h4>
                <ul>
                    <li>✅ Allow camera/microphone permissions in your browser</li>
                    <li>🔌 Check if your camera/microphone is connected</li>
                    <li>🚫 Close other apps using the camera/microphone</li>
                    <li>🔄 Refresh the page and try again</li>
                    <li>🌐 Use a modern browser (Chrome, Firefox, Safari, Edge)</li>
                    <li>🔒 Ensure you're on HTTPS (required for camera access)</li>
                </ul>
                <div class="troubleshooting-actions">
                    <button onclick="window.liveSessionView.requestMediaPermissions()">Request Permissions</button>
                    <button onclick="window.liveSessionView.retryMediaAccess()">Retry Access</button>
                    <button onclick="this.parentElement.parentElement.remove()">Close</button>
                </div>
            </div>
        `;
        
        // Create and show the tips modal
        const tipsEl = document.createElement('div');
        tipsEl.innerHTML = tips;
        tipsEl.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            z-index: 10000;
            max-width: 400px;
        `;
        
        // Add some basic styling
        const style = document.createElement('style');
        style.textContent = `
            .troubleshooting-tips h4 {
                margin: 0 0 15px 0;
                color: #333;
            }
            .troubleshooting-tips ul {
                margin: 0 0 20px 0;
                padding-left: 20px;
            }
            .troubleshooting-tips li {
                margin: 5px 0;
                color: #666;
            }
            .troubleshooting-actions {
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
            }
            .troubleshooting-actions button {
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                cursor: pointer;
                font-size: 14px;
            }
            .troubleshooting-actions button:first-child {
                background: #007bff;
                color: white;
            }
            .troubleshooting-actions button:nth-child(2) {
                background: #28a745;
                color: white;
            }
            .troubleshooting-actions button:last-child {
                background: #6c757d;
                color: white;
            }
        `;
        document.head.appendChild(style);
        
        document.body.appendChild(tipsEl);
        
        // Auto-remove after 15 seconds
        setTimeout(() => {
            if (tipsEl.parentElement) {
                tipsEl.remove();
            }
        }, 15000);
    }
    async requestMediaPermissions() {
        try {
            console.log('🔐 Requesting media permissions...');
            
            // First check if permissions are already granted
            const permissions = await navigator.permissions.query({ name: 'camera' });
            const micPermissions = await navigator.permissions.query({ name: 'microphone' });
            
            console.log('📹 Camera permission:', permissions.state);
            console.log('🎤 Microphone permission:', micPermissions.state);
            
            // If permissions are denied, show how to fix it
            if (permissions.state === 'denied' || micPermissions.state === 'denied') {
                this.showPermissionResetInstructions();
                return;
            }
            
            // Try to request permissions
            const stream = await navigator.mediaDevices.getUserMedia({ 
                video: true, 
                audio: true 
            });
            
            // Stop the stream immediately (we just wanted permissions)
            stream.getTracks().forEach(track => track.stop());
            
            this.showNotification('Permissions granted! Please retry media access.', 'success');
            
            // Remove the troubleshooting modal
            const modal = document.querySelector('.troubleshooting-tips');
            if (modal) modal.remove();
            
        } catch (error) {
            console.error('❌ Permission request failed:', error);
            this.showNotification('Permission request failed. Please check browser settings.', 'error');
        }
    }
    showPermissionResetInstructions() {
        const instructions = `
            <div class="permission-instructions">
                <h4>🔐 How to Reset Camera/Microphone Permissions</h4>
                <div class="browser-instructions">
                    <h5>Chrome/Edge:</h5>
                    <ol>
                        <li>Click the 🔒 icon in the address bar</li>
                        <li>Find "Camera" and "Microphone" permissions</li>
                        <li>Change from "Block" to "Allow"</li>
                        <li>Refresh the page</li>
                    </ol>
                    
                    <h5>Firefox:</h5>
                    <ol>
                        <li>Click the 🔒 icon in the address bar</li>
                        <li>Find "Camera" and "Microphone" permissions</li>
                        <li>Change from "Block" to "Allow"</li>
                        <li>Refresh the page</li>
                    </ol>
                    
                    <h5>Safari:</h5>
                    <ol>
                        <li>Go to Safari > Preferences > Websites</li>
                        <li>Select "Camera" and "Microphone" on the left</li>
                        <li>Find this website and change to "Allow"</li>
                        <li>Refresh the page</li>
                    </ol>
                </div>
                <button onclick="this.parentElement.remove()">Close</button>
            </div>
        `;
        
        const instructionsEl = document.createElement('div');
        instructionsEl.innerHTML = instructions;
        instructionsEl.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            z-index: 10001;
            max-width: 500px;
            max-height: 80vh;
            overflow-y: auto;
        `;
        
        // Add styling
        const style = document.createElement('style');
        style.textContent = `
            .permission-instructions h4 {
                margin: 0 0 15px 0;
                color: #333;
            }
            .permission-instructions h5 {
                margin: 15px 0 5px 0;
                color: #007bff;
            }
            .permission-instructions ol {
                margin: 0 0 15px 0;
                padding-left: 20px;
            }
            .permission-instructions li {
                margin: 3px 0;
                color: #666;
            }
            .permission-instructions button {
                margin-top: 15px;
                padding: 8px 16px;
                background: #007bff;
                color: white;
                border: none;
                border-radius: 4px;
                cursor: pointer;
            }
        `;
        document.head.appendChild(style);
        
        document.body.appendChild(instructionsEl);
    }
    async retryMediaAccess() {
        console.log('🔄 Retrying media access...');
        
        // Remove the troubleshooting modal
        const modal = document.querySelector('.troubleshooting-tips');
        if (modal) modal.remove();
        
        // Try to initialize WebRTC again
        await this.initializeWebRTC();
    }
    async populateDeviceLists() {
        try {
            // Guard against missing DOM elements
            if (!this.cameraSelect || !this.micSelect) {
                console.error('Device select elements not found:', { 
                    cameraSelect: this.cameraSelect, 
                    micSelect: this.micSelect 
                });
                return;
            }
            
            const devices = await navigator.mediaDevices.enumerateDevices();
            
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            const audioDevices = devices.filter(device => device.kind === 'audioinput');
            
            // Store previous selections
            const prevCam = this.cameraSelect.value;
            const prevMic = this.micSelect.value;
            
            // Clear existing options
            this.cameraSelect.innerHTML = '';
            this.micSelect.innerHTML = '';
            
            // Populate camera select
            videoDevices.forEach((device, idx) => {
                const option = document.createElement('option');
                option.value = device.deviceId;
                option.text = device.label || `Camera ${idx + 1}`;
                this.cameraSelect.appendChild(option);
            });
            
            // Disable camera select if video is not available
            this.cameraSelect.disabled = !this.mediaState.wantVideo;
            if (!this.mediaState.wantVideo) {
                const option = document.createElement('option');
                option.value = '';
                option.text = 'Video unavailable';
                this.cameraSelect.appendChild(option);
                this.cameraSelect.value = '';
            }
            
            // Populate microphone select
            audioDevices.forEach((device, idx) => {
                const option = document.createElement('option');
                option.value = device.deviceId;
                option.text = device.label || `Microphone ${idx + 1}`;
                this.micSelect.appendChild(option);
            });
            
            // Restore previous selection if possible, else pick first device
            if (prevCam && [...this.cameraSelect.options].some(o => o.value === prevCam)) {
                this.cameraSelect.value = prevCam;
            } else if (this.cameraSelect.options.length) {
                this.cameraSelect.selectedIndex = 0;
            }
            
            if (prevMic && [...this.micSelect.options].some(o => o.value === prevMic)) {
                this.micSelect.value = prevMic;
            } else if (this.micSelect.options.length) {
                this.micSelect.selectedIndex = 0;
            }
            
            // Update selected device labels
            this.updateSelectedDeviceLabels();
            
            // Bind change handlers if not already bound
            this.bindDeviceChangeHandlers();
            
            // Start local preview with selected devices
            await this.startLocalPreview();
            
        } catch (error) {
            console.error('Error enumerating devices:', error);
        }
    }
    bindDeviceChangeHandlers() {
        if (this.cameraSelect && !this.cameraSelect.hasAttribute('data-handler-bound')) {
            this.cameraSelect.addEventListener('change', () => this.startLocalPreview());
            this.cameraSelect.setAttribute('data-handler-bound', 'true');
        }
        
        if (this.micSelect && !this.micSelect.hasAttribute('data-handler-bound')) {
            this.micSelect.addEventListener('change', () => this.startLocalPreview());
            this.micSelect.setAttribute('data-handler-bound', 'true');
        }
    }
    async startLocalPreview() {
        try {
            const camId = this.cameraSelect?.value;
            const micId = this.micSelect?.value;
            
            // Respect media state - don't request video if it failed
            const constraints = {
                video: this.mediaState.wantVideo ? (camId ? { deviceId: { exact: camId } } : true) : false,
                audio: this.mediaState.wantAudio ? (micId ? { deviceId: { exact: micId } } : true) : true,
            };
            
            console.log('🎥 Starting preview with constraints:', constraints);
            
            // Stop old tracks before getting new ones
            this.stopStream(this.localStream);
            
            // Get new stream with selected devices
            this.localStream = await navigator.mediaDevices.getUserMedia(constraints);
            this.mediaState.stream = this.localStream;
            
            // Display local video if video tracks are available
            if (this.hostVideo && this.localStream.getVideoTracks().length > 0) {
                this.hostVideo.srcObject = this.localStream;
                await this.hostVideo.play().catch(() => {});
            }
            
            // Update selected device labels
            this.updateSelectedDeviceLabels(camId, micId);
            
            console.log('✅ Local preview started with selected devices');
            
        } catch (error) {
            console.error('❌ Error starting local preview:', error);
            this.showNotification('Failed to start preview with selected devices', 'error');
        }
    }
    updateSelectedDeviceLabels(camId = null, micId = null) {
        // Get current values if not provided
        camId = camId || this.cameraSelect?.value;
        micId = micId || this.micSelect?.value;
        
        // Update any UI elements that show selected device status
        const cameraLabel = document.getElementById('selectedCameraLabel');
        const micLabel = document.getElementById('selectedMicLabel');
        
        if (cameraLabel) {
            const camOption = this.cameraSelect?.options[this.cameraSelect?.selectedIndex];
            cameraLabel.textContent = camOption ? camOption.text : 'No camera selected';
        }
        
        if (micLabel) {
            const micOption = this.micSelect?.options[this.micSelect?.selectedIndex];
            micLabel.textContent = micOption ? micOption.text : 'No microphone selected';
        }
    }
    
    initializeChat() {
        // Send message
        this.sendMessageBtn?.addEventListener('click', () => this.sendMessage());
        this.chatInput?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendMessage();
            }
        });
        
        // SIA (Super Interactive Actions)
        this.initializeSIA();
        
        // Emoji picker
        document.getElementById('toggleEmoji')?.addEventListener('click', () => {
            this.toggleEmojiPicker();
        });
        
        // Gift modal
        document.getElementById('toggleGift')?.addEventListener('click', () => {
            this.toggleGiftModal();
        });
        
        // Clear chat
        document.getElementById('clearChat')?.addEventListener('click', () => {
            this.clearChat();
        });
        
        this.initializeEmojiPicker();
        this.initializeGiftModal();
    }
    
    initializeSIA() {
        // Initialize Super Interactive Actions (SIA)
        console.log('🚀 Initializing SIA (Super Interactive Actions)');
        
        // Love reaction
        document.getElementById('sendLoveCustom')?.addEventListener('click', () => {
            this.sendSIAAction('love');
        });
        
        // Boost interaction
        document.getElementById('sendBoostCustom')?.addEventListener('click', () => {
            this.sendSIAAction('boost');
        });
        
        // Tip functionality
        document.getElementById('sendTipCustom')?.addEventListener('click', () => {
            this.showTipModal();
        });
        
        // Share functionality
        document.getElementById('shareSession')?.addEventListener('click', () => {
            this.shareSession();
        });
        
        // Initialize SIA animations
        this.initializeSIAAnimations();
    }
    
    sendSIAAction(action, amount = null) {
        if (!this.socket || !this.socket.connected) {
            this.showNotification('Not connected to session', 'error');
            return;
        }
        
        const actionData = {
            sessionId: this.sessionId,
            action: action,
            timestamp: new Date().toISOString()
        };
        
        if (amount) {
            actionData.amount = amount;
        }
        
        try {
            this.socket.emit('tip-action', actionData);
            console.log('✅ SIA action sent:', action);
            this.animateSIAAction(action);
            
        } catch (error) {
            console.error('❌ Error sending SIA action:', error);
            this.showNotification('Failed to send action', 'error');
        }
    }
    
    animateSIAAction(action) {
        // Create floating animation for SIA actions
        const animationEl = document.createElement('div');
        animationEl.className = `sia-animation sia-${action}`;
        
        const icons = {
            'love': '❤️',
            'boost': '⚡',
            'tip': '💰',
            'share': '🔗'
        };
        
        animationEl.textContent = icons[action] || '✨';
        animationEl.style.cssText = `
            position: fixed;
            bottom: 20%;
            right: 10%;
            font-size: 2rem;
            z-index: 9999;
            animation: floatUp 2s ease-out forwards;
            pointer-events: none;
        `;
        
        document.body.appendChild(animationEl);
        
        // Remove after animation
        setTimeout(() => {
            animationEl.remove();
        }, 2000);
    }
    
    initializeSIAAnimations() {
        // Add CSS animations for SIA actions
        const style = document.createElement('style');
        style.textContent = `
            @keyframes floatUp {
                0% {
                    transform: translateY(0) scale(1);
                    opacity: 1;
                }
                100% {
                    transform: translateY(-100px) scale(1.5);
                    opacity: 0;
                }
            }
            
            .sia-animation {
                text-shadow: 0 0 10px rgba(255, 255, 255, 0.8);
            }
            
            .sia-love {
                color: #ff4757;
            }
            
            .sia-boost {
                color: #ffa502;
            }
            
            .sia-tip {
                color: #2ed573;
            }
            
            .sia-share {
                color: #5352ed;
            }
        `;
        document.head.appendChild(style);
    }
    
    showTipModal() {
        // Show tip amount selection modal
        const modal = document.createElement('div');
        modal.className = 'tip-modal';
        modal.innerHTML = `
            <div class="tip-modal-content">
                <h3>Send Tip</h3>
                <div class="tip-amounts">
                    <button data-amount="1">1 MCCC</button>
                    <button data-amount="5">5 MCCC</button>
                    <button data-amount="10">10 MCCC</button>
                    <button data-amount="25">25 MCCC</button>
                    <button data-amount="50">50 MCCC</button>
                    <button data-amount="100">100 MCCC</button>
                </div>
                <button class="cancel-tip">Cancel</button>
            </div>
        `;
        
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.8);
            display: flex;
            justify-content: center;
            align-items: center;
            z-index: 10000;
        `;
        
        document.body.appendChild(modal);
        
        // Handle tip selection
        modal.querySelectorAll('[data-amount]').forEach(btn => {
            btn.addEventListener('click', () => {
                const amount = parseFloat(btn.dataset.amount);
                this.sendSIAAction('tip', amount);
                modal.remove();
            });
        });
        
        // Handle cancel
        modal.querySelector('.cancel-tip').addEventListener('click', () => {
            modal.remove();
        });
        
        // Close on outside click
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.remove();
            }
        });
    }
    
    shareSession() {
        const shareUrl = window.location.href;
        const shareText = `Join my live session on MusicChain!`;
        
        if (navigator.share) {
            navigator.share({
                title: 'MusicChain Live Session',
                text: shareText,
                url: shareUrl
            }).catch(err => console.log('Share cancelled'));
        } else {
            // Fallback: copy to clipboard
            navigator.clipboard.writeText(shareUrl).then(() => {
                this.showNotification('Session link copied to clipboard!', 'success');
            }).catch(err => {
                console.error('Failed to copy link:', err);
                this.showNotification('Failed to copy link', 'error');
            });
        }
    }
    
    initializeBroadcastControls() {
        // Camera toggle
        this.toggleCameraBtn?.addEventListener('click', () => {
            this.toggleCamera();
        });
        
        // Microphone toggle
        this.toggleMicrophoneBtn?.addEventListener('click', () => {
            this.toggleMicrophone();
        });
        
        // Screen share
        this.toggleScreenShareBtn?.addEventListener('click', () => {
            this.toggleScreenShare();
        });
        
        // End broadcast
        this.toggleBroadcastBtn?.addEventListener('click', () => {
            this.endBroadcast();
        });
        // Second end button in the chat host controls (same full end flow)
        document.getElementById('endBroadcastChatBtn')?.addEventListener('click', () => {
            this.endBroadcast();
        });
        
        // Record session
        this.recordSessionBtn?.addEventListener('click', () => {
            this.toggleRecording();
        });
        
        // Video controls
        this.toggleMuteBtn?.addEventListener('click', () => {
            this.toggleMute();
        });
        
        this.toggleVideoBtn?.addEventListener('click', () => {
            this.toggleVideo();
        });
        
        // Fullscreen
        document.getElementById('toggleFullscreen')?.addEventListener('click', () => {
            this.toggleFullscreen();
        });
        
        // Share session
        document.getElementById('shareSession')?.addEventListener('click', () => {
            this.shareSession();
        });
        
        // Device changes
        this.cameraSelect?.addEventListener('change', () => {
            this.switchCamera();
        });
        
        this.micSelect?.addEventListener('change', () => {
            this.switchMicrophone();
        });
    }
    
    joinSession() {
        if (!this.socket) {
            console.error('❌ Socket not initialized');
            this.showNotification('Socket not initialized. Please refresh the page.', 'error');
            return;
        }
        
        if (!this.sessionId) {
            console.error('❌ No session ID available');
            this.showNotification('No session ID available. Please check the URL.', 'error');
            return;
        }
        
        console.log('🔗 Attempting to join session:', this.sessionId);
        console.log('👤 Current user ID:', this.getCurrentUserId());
        console.log('🔌 Socket connected:', this.socket.connected);
        console.log('🔌 Socket ID:', this.socket.id);
        console.log('🔍 [DEBUG] Socket object exists:', !!this.socket);
        console.log('🔍 [DEBUG] Socket type:', typeof this.socket);
        console.log('🔍 [DEBUG] Socket listeners:', this.socket ? this.socket._callbacks : 'N/A');
        
        // Additional debugging - check socket state in detail
        if (this.socket) {
            console.log('🔍 [DEBUG] Socket readyState:', this.socket.readyState);
            console.log('🔍 [DEBUG] Socket io state:', this.socket.io ? this.socket.io.readyState : 'N/A');
            console.log('🔍 [DEBUG] Socket engine:', this.socket.io ? this.socket.io.engine : 'N/A');
        }
        
        this.socket.emit('join-session', {
            session_id: this.sessionId,
            user_id: this.getCurrentUserId(),
            role: this.isHost ? 'host' : 'viewer'
        }, (response) => {
            console.log('📝 Join session ACK callback triggered');
            console.log('📝 Full ACK response:', response);
            console.log('📝 ACK JSON:', JSON.stringify(response));
            console.log('📝 Response type:', typeof response);
            console.log('📝 Response keys:', response ? Object.keys(response) : 'null');
            
            if (response && (response.success || response.ok)) {
                console.log('✅ Successfully joined session');
                this.updateViewerCount(response.viewer_count || 0);
                this.showNotification('Successfully joined live session', 'success');
            } else {
                // Extract detailed error information
                const errorType = response?.error || 'unknown_error';
                const errorDetails = response?.details || '';
                const errorMsg = response?.error || 'Unknown error';
                
                console.error('❌ Failed to join session:', errorType);
                console.error('❌ Error details:', errorDetails);
                
                // Handle specific error cases
                if (errorType === 'missing_session_id' || errorType === 'missing_user_id') {
                    this.showNotification('Invalid session request - missing required data', 'error');
                } else if (errorType === 'session_not_found') {
                    this.showNotification('Live session not found', 'warning');
                    // Redirect to discovery page after a delay
                    setTimeout(() => {
                        window.location.href = '/live_session_discovery';
                    }, 3000);
                } else if (errorType === 'session_not_active') {
                    this.showNotification('Live session is not currently active', 'warning');
                    // Redirect to discovery page after a delay
                    setTimeout(() => {
                        window.location.href = '/live_session_discovery';
                    }, 3000);
                } else if (errorType === 'database_failed' || errorType === 'database_error') {
                    this.showNotification('Database connection error - please try again', 'error');
                } else if (errorType === 'exception') {
                    this.showNotification(`Server error: ${errorDetails}`, 'error');
                } else {
                    this.showNotification('Failed to join live session: ' + errorMsg, 'error');
                }
            }
        });
    }
    
    async toggleCamera() {
        if (this.localStream) {
            const videoTrack = this.localStream.getVideoTracks()[0];
            if (videoTrack) {
                videoTrack.enabled = !videoTrack.enabled;
                this.toggleCameraBtn.textContent = videoTrack.enabled ? '📹 Stop Camera' : '📹 Start Camera';
                this.toggleCameraBtn.className = videoTrack.enabled ? 'btn btn-danger' : 'btn btn-success';
                
                this.socket.emit('camera-toggled', {
                    sessionId: this.sessionId,
                    enabled: videoTrack.enabled
                });
            }
        }
    };
    
    async toggleMicrophone() {
        if (this.localStream) {
            const audioTrack = this.localStream.getAudioTracks()[0];
            if (audioTrack) {
                audioTrack.enabled = !audioTrack.enabled;
                this.toggleMicrophoneBtn.textContent = audioTrack.enabled ? '🎤 Mute Mic' : '🎤 Unmute Mic';
                this.toggleMicrophoneBtn.className = audioTrack.enabled ? 'btn btn-warning' : 'btn btn-success';
                
                this.socket.emit('microphone-toggled', {
                    sessionId: this.sessionId,
                    enabled: audioTrack.enabled
                });
            }
        }
    };
    
    initializeWebRTCScreenShare() {
        // Skip old initialization - using new HostScreenShareManager instead
        console.log('🔄 [Host] Skipping old WebRTC Screen Share initialization - using new manager');
        
        // Initialize new manager if not already done
        if (window.HostScreenShareManager && !this.hostScreenShareManager) {
            this.hostScreenShareManager = new window.HostScreenShareManager(
                `live:${this.sessionId}`,
                this.socket
            );
        }
        
        // Create peer connection for monitoring
        const pc = new RTCPeerConnection({
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' },
                { urls: 'stun:stun1.l.google.com:19302' },
                { urls: 'stun:stun2.l.google.com:19302' },
                { urls: 'stun:stun3.l.google.com:19302' },
                { urls: 'stun:stun4.l.google.com:19302' },
                {
                    urls: [
                        "turn:openrelay.metered.ca:80",
                        "turn:openrelay.metered.ca:443"
                    ],
                    username: "openrelayproject",
                    credential: "openrelayproject"
                }
            ]
        });
        
        // Set up event handlers
        pc.onicecandidate = (event) => {
            console.log('🧊 [Viewer] ICE candidate received');
            if (event.candidate) {
                this.socket.emit('webrtc-ice', {
                    candidate: event.candidate,
                    toSid: this.socket.id
                });
            }
        };
        
        // Monitor connection state changes
        pc.onconnectionstatechange = () => {
            console.log('🔄 [Viewer] Connection state changed:', pc.connectionState);
            
            if (pc.connectionState === 'connected' || pc.iceConnectionState === 'connected') {
                console.log('✅ [Viewer] WebRTC connected - starting video playback');
                this.startVideoPlayback();
            }
        };
        
        pc.oniceconnectionstatechange = () => {
            console.log('🧊 [Viewer] ICE connection state changed:', pc.iceConnectionState);
            
            if (pc.iceConnectionState === 'connected') {
                console.log('✅ [Viewer] ICE connected - starting video playback');
                this.startVideoPlayback();
            }
        };
        
        // If already connected, start immediately
        if (pc.connectionState === 'connected' || pc.iceConnectionState === 'connected') {
            this.startVideoPlayback();
        }
    }
    
    startVideoPlayback() {
        if (!this.viewerScreenVideo || !this.viewerScreenVideo.srcObject) {
            console.warn('⚠️ [Viewer] Cannot start playback - no video or stream');
            return;
        }
        
        // Check if already playing
        if (!this.viewerScreenVideo.paused) {
            console.log('▶️ [Viewer] Video already playing');
            return;
        }
        
        console.log('🎬 [Viewer] Starting video playback...');
        
        // Force video to play
        this.viewerScreenVideo.play().then(() => {
            console.log('✅ [Viewer] Video playback started successfully');
            
            // Hide overlays and show video state
            this.showViewerVideoState();
            
            // Start frame snapshots
            setTimeout(() => {
                this.takeFrameSnapshots();
            }, 1000);
            
        }).catch(err => {
            console.error('❌ [Viewer] Video playback failed:', err);
            
            // Add click-to-play fallback
            this.showNotification('Click video to start playback', 'info');
            this.viewerScreenVideo.addEventListener('click', () => {
                console.log('🖱️ [Viewer] Video clicked - forcing play and unmute');
                
                this.viewerScreenVideo.play().then(() => {
                    console.log('✅ [Viewer] Video playing after click');
                    this.showViewerVideoState();
                }).catch(err => {
                    console.warn('❌ [Viewer] Play failed after click:', err);
                });
            }, { once: true });
        });
    }
    
    initializeViewerWebRTC() {
        console.log('🎥 [Viewer] Setting up WebRTC receiver...');
        
        // Create peer connection for receiving
        this.viewerPeerConnection = new RTCPeerConnection({
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' },
                { urls: 'stun:stun1.l.google.com:19302' }
            ]
        });
        
        // Handle incoming tracks
        this.viewerPeerConnection.ontrack = (event) => {
            console.log('🎥 [Viewer] Received remote track:', event);
            const [stream] = event.streams;
            
            if (!stream) return;
            
            // Get track info to determine stream type
            const videoTrack = stream.getVideoTracks()[0];
            if (!videoTrack) return;
            
            // Use enhanced detection for screen share vs camera
            const isScreenShare = this.detectScreenShareStream && 
                                this.detectScreenShareStream(videoTrack, stream);
            
            let videoElement;
            if (isScreenShare) {
                // Screen share goes to FIRST video element (viewerScreenVideo)
                videoElement = document.getElementById('viewerScreenVideo');
                console.log('🖥 [Viewer] Routing screen share to FIRST video element (viewerScreenVideo) - enhanced detection');
            } else {
                // Camera goes to SECOND video element (viewerRemoteVideo)
                videoElement = document.getElementById('viewerRemoteVideo');
                console.log('📷 [Viewer] Routing camera to SECOND video element (viewerRemoteVideo) - enhanced detection');
            }
            
            if (!videoElement) {
                console.error('❌ [Viewer] Video element not found for stream type:', isScreenShare ? 'screen' : 'camera');
                return;
            }
            
            // Create new MediaStream if not exists to avoid overwriting
            if (!videoElement.srcObject) {
                videoElement.srcObject = new MediaStream();
            }
            
            // Add track to the appropriate video element
            videoElement.srcObject.addTrack(videoTrack);
            
            // Try to play with overlay if blocked
            videoElement.play().catch(e => {
                console.log('🎬 [Viewer] Video play blocked - creating tap overlay');
                this.createTapOverlay(videoElement, isScreenShare ? 'screen' : 'camera');
            });
        };
        
        // Handle ICE candidates
        this.viewerPeerConnection.onicecandidate = (event) => {
            if (event.candidate) {
                // Store host SID from last offer we received
                const hostSid = this.lastHostSid;
                if (hostSid) {
                    console.log('🎥 [Viewer] Sending ICE candidate to host:', hostSid);
                    this.socket.emit('webrtc-ice', {
                        toSid: hostSid,
                        fromSid: this.socket.id,
                        roomId: `live:${this.sessionId}`,
                        candidate: event.candidate
                    });
                } else {
                    console.warn('⚠️ [Viewer] No host SID available for ICE candidate - queuing');
                    // Queue until we get host SID from offer
                    this._pendingViewerIce = this._pendingViewerIce || [];
                    this._pendingViewerIce.push(event.candidate);
                }
            }
        };
        
        // Listen for WebRTC offers from host - REMOVED DUPLICATE, handled by main handler above
        
        // Listen for ICE candidates from host
        this.socket.on('webrtc-ice', async (data) => {
            console.log('🎥 [Viewer] Received ICE candidate:', data);
            
            if (data.candidate) {
                try {
                    await this.viewerPeerConnection.addIceCandidate(data.candidate);
                    console.log('🎥 [Viewer] ICE candidate added');
                } catch (error) {
                    console.error('🎥 [Viewer] Error adding ICE candidate:', error);
                }
            }
        });
        
        console.log('🎥 [Viewer] WebRTC receiver initialized');
    }
    
    // Create tap-to-start overlay for autoplay restrictions
    createTapOverlay(videoElement, type) {
        const overlayId = `${type}-overlay-${Date.now()}`;
        const overlay = document.createElement('div');
        overlay.id = overlayId;
        overlay.style.cssText = `
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(0,0,0,0.8);
            color: white;
            padding: 20px;
            border-radius: 10px;
            cursor: pointer;
            z-index: 1000;
            font-family: Arial, sans-serif;
        `;
        overlay.innerHTML = `
            <div style="text-align: center;">
                <h3>🎬 Start ${type} Stream</h3>
                <p>Click to start playing</p>
            </div>
        `;

        // Position overlay relative to video container
        const videoContainer = videoElement.parentElement;
        if (videoContainer) {
            videoContainer.style.position = 'relative';
            videoContainer.appendChild(overlay);

            overlay.addEventListener('click', () => {
                videoElement.play().then(() => {
                    overlay.remove();
                    console.log(`✅ [Viewer] ${type} stream started`);
                }).catch(err => {
                    console.error(`❌ [Viewer] Failed to start ${type} stream:`, err);
                });
            });
        }
    }
    
    // Public method to manually re-initialize WebRTC
    reinitializeWebRTC() {
        // Prevent re-init in viewer mode
        if (this.isViewer) {
            console.warn('🎥 [Viewer] Ignoring manual WebRTC re-initialization in viewer mode');
            return;
        }
        
        if (!this.isHost) {
            console.warn('🎥 [Non-Host] Ignoring manual WebRTC re-initialization - not host');
            return;
        }
        
        console.log('🔄 Manual WebRTC re-initialization requested for HOST…');
        // Don't use old webrtcScreenShare - new manager handles it
        this.initializeWebRTCScreenShare();
    }
    async toggleScreenShare() {
        try {
            console.log('🖥️ Screen share button clicked');
            
            // SECURITY: Only hosts can share screen
            if (!this.isHost) {
                console.warn('🚫 [Security] Viewer attempted to share screen - denied');
                this.showNotification('Only the host can share screen', 'error');
                return;
            }
            
            console.log('🔍 New Host Screen Share Manager available:', !!this.hostScreenShareManager);
            console.log('🔍 Host Screen Share Manager instance:', this.hostScreenShareManager);
            
            // Use new Host Screen Share Manager if available
            if (window.HostScreenShareManager) {
                console.log('🎥 Using new Host Screen Share Manager...');
                
                // Initialize manager if not already done
                if (!this.hostScreenShareManager) {
                    console.log('🔄 [Host] Creating new HostScreenShareManager...');
                    this.hostScreenShareManager = new window.HostScreenShareManager(
                        `live:${this.sessionId}`,
                        this.socket
                    );
                    console.log('✅ [Host] HostScreenShareManager created:', !!this.hostScreenShareManager);
                    console.log('🔍 [Host] Manager details:', {
                        windowClass: !!window.HostScreenShareManager,
                        instance: !!this.hostScreenShareManager,
                        sessionId: this.sessionId
                    });
                }
                
                // Toggle screen share using manager
                if (this.hostScreenShareManager.isScreenSharing) {
                    this.hostScreenShareManager.stopScreenShare();
                    this.updateScreenShareButton(false);
                } else {
                    const started = await this.hostScreenShareManager.startScreenShare();
                    this.updateScreenShareButton(Boolean(started));
                }
                return;
            }
            
            // Fallback to old system if new manager not available
            if (this.webrtcScreenShare) {
                console.log('🎥 Using WebRTC screen share...');
                this.webrtcScreenShare.toggleScreenShare();
                return;
            }
            
            console.log('⚠️ WebRTC Screen Share not available, falling back to local screen share');
            
            // Fallback to local screen share
            if (this.screenShareVideo.srcObject) {
                // Stop screen share
                this.screenShareVideo.srcObject.getTracks().forEach(track => track.stop());
                this.screenShareVideo.srcObject = null;
                this.screenShareContainer.style.display = 'none';
                this.toggleScreenShareBtn.textContent = '🖥️ Share Screen';
                this.toggleScreenShareBtn.className = 'btn btn-info';
                
                // CRITICAL: Remove screen share stream from hostScreenShareManager
                if (this.hostScreenShareManager) {
                    console.log('🖥️ [Host] Removing screen share stream from screen share manager');
                    this.hostScreenShareManager.setScreenShareStream(null);
                }
                
                // Notify all viewers that screen share has stopped
                if (this.socket && this.socket.connected) {
                    this.socket.emit('webrtc-screen-share-stopped', {
                        userId: this.getCurrentUserId(),
                        roomId: `live:${this.sessionId}`,
                        timestamp: new Date().toISOString()
                    });
                    console.log('📺 Emitting webrtc-screen-share-stopped to server for room live:' + this.sessionId);
                }
                
                // Update shared status for OBS integration
                window.liveSessionStatus.isSharing = false;
                window.liveSessionStatus.obs = false;
                console.log('🤖 [Host] Updated shared status - isSharing = false, obs = false');
            } else {
                // Check if screen sharing is supported
                if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
                    throw new Error('Screen sharing is not supported in this browser');
                }
                
                // Check if we're on HTTPS (required for screen sharing in most browsers)
                const isSecureContext = window.isSecureContext;
                if (!isSecureContext && window.location.hostname !== 'localhost') {
                    throw new Error('Screen sharing requires HTTPS connection. Please use https://musicchaini3.com');
                }
                
                // Start screen share with proper constraints
                const screenStream = await navigator.mediaDevices.getDisplayMedia({
                    video: {
                        cursor: 'always'
                    },
                    audio: {
                        echoCancellation: true,
                        noiseSuppression: true,
                        sampleRate: 44100
                    }
                });
                
                this.screenShareVideo.srcObject = screenStream;
                this.screenShareContainer.style.display = 'block';
                this.toggleScreenShareBtn.textContent = '🖥️ Stop Sharing';
                this.toggleScreenShareBtn.className = 'btn btn-danger';
                
                // CRITICAL: Pass screen share stream to hostScreenShareManager
                if (this.hostScreenShareManager) {
                    console.log('🖥️ [Host] Passing screen share stream to screen share manager');
                    this.hostScreenShareManager.setScreenShareStream(screenStream);
                }
                
                // Notify all viewers that screen share has started
                if (this.socket && this.socket.connected) {
                    this.socket.emit('webrtc-screen-share-started', {
                        userId: this.getCurrentUserId(),
                        roomId: `live:${this.sessionId}`,
                        timestamp: new Date().toISOString()
                    });
                    console.log('📺 Emitting webrtc-screen-share-started to server for room live:' + this.sessionId);
                }
                
                // Update shared status for OBS integration
                window.liveSessionStatus.isSharing = true;
                window.liveSessionStatus.obs = true;
                console.log('🤖 [Host] Updated shared status - isSharing = true, obs = true');
                
                // Handle screen share end
                screenStream.getVideoTracks()[0].addEventListener('ended', () => {
                    this.toggleScreenShare();
                });
            }
        } catch (error) {
            console.error('Error toggling screen share:', error);
            
            // Provide specific error messages
            let errorMessage = 'Unable to share screen';
            
            if (error.name === 'NotAllowedError') {
                errorMessage = 'Screen sharing permission denied. Please allow screen sharing when prompted.';
            } else if (error.name === 'NotSupportedError') {
                errorMessage = 'Screen sharing is not supported in this browser. Please use Chrome, Firefox, or Edge.';
            } else if (error.name === 'NotReadableError') {
                errorMessage = 'Screen is already being shared by another application.';
            } else if (error.message?.includes('HTTPS')) {
                errorMessage = 'Screen sharing requires HTTPS. Please use https://musicchaini3.com';
            } else if (error.message?.includes('secure context')) {
                errorMessage = 'Screen sharing requires a secure connection (HTTPS). Please use https://musicchaini3.com';
            }
            
            this.showNotification(errorMessage, 'error');
            
            // Show troubleshooting tips for screen sharing
            this.showScreenShareTroubleshooting();
        }
    }
    
    showScreenShareTroubleshooting() {
        const tips = `
            <div class="screen-share-troubleshooting">
                <h4>🖥️ Screen Sharing Troubleshooting</h4>
                <p><strong>Screen sharing requires specific conditions:</strong></p>
                <ul>
                    <li>🔒 <strong>HTTPS Required:</strong> Screen sharing only works on HTTPS connections</li>
                    <li>🌐 <strong>Browser Support:</strong> Use Chrome, Firefox, Edge, or Safari 13+</li>
                    <li>👆 <strong>User Gesture:</strong> Must be triggered by clicking the Share Screen button</li>
                    <li>🔐 <strong>Permission:</strong> You must grant permission when prompted</li>
                    <li>🚫 <strong>No Incognito:</strong> Some browsers block screen sharing in private mode</li>
                </ul>
                <div class="troubleshooting-actions">
                    <button onclick="window.location.href='https://musicchaini3.com'">Try HTTPS Version</button>
                    <button onclick="window.liveSessionView.requestScreenSharePermission()">Request Permission</button>
                    <button onclick="this.parentElement.parentElement.remove()">Close</button>
                </div>
            </div>
        `;
        
        // Create and show the tips modal
        const tipsEl = document.createElement('div');
        tipsEl.innerHTML = tips;
        tipsEl.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            z-index: 10001;
            max-width: 500px;
            max-height: 80vh;
            overflow-y: auto;
        `;
        
        // Add styling
        const style = document.createElement('style');
        style.textContent = `
            .screen-share-troubleshooting h4 {
                margin: 0 0 15px 0;
                color: #dc3545;
            }
            .screen-share-troubleshooting p {
                margin: 0 0 10px 0;
                color: #333;
            }
            .screen-share-troubleshooting ul {
                margin: 0 0 20px 0;
                padding-left: 20px;
            }
            .screen-share-troubleshooting li {
                margin: 5px 0;
                color: #666;
            }
            .troubleshooting-actions {
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
            }
            .troubleshooting-actions button {
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                cursor: pointer;
                font-size: 14px;
            }
            .troubleshooting-actions button:first-child {
                background: #007bff;
                color: white;
            }
            .troubleshooting-actions button:nth-child(2) {
                background: #28a745;
                color: white;
            }
            .troubleshooting-actions button:last-child {
                background: #6c757d;
                color: white;
            }
        `;
        document.head.appendChild(style);
        
        document.body.appendChild(tipsEl);
        
        // Auto-remove after 30 seconds
        setTimeout(() => {
            if (tipsEl.parentElement) {
                tipsEl.remove();
            }
        }, 30000);
    }
    
    async requestScreenSharePermission() {
        try {
            // Try to request screen share permission to trigger the browser prompt
            const stream = await navigator.mediaDevices.getDisplayMedia({
                video: true,
                audio: false
            });
            
            // Immediately stop the stream - we just wanted to trigger the permission
            stream.getTracks().forEach(track => track.stop());
            
            this.showNotification('Screen sharing permission granted! Try sharing again.', 'success');
            
        } catch (error) {
            if (error.name === 'NotAllowedError') {
                this.showNotification('Permission denied. Please allow screen sharing in your browser settings.', 'error');
            } else {
                this.showNotification('Screen sharing not available in this browser or context.', 'error');
            }
        }
    }
    
    toggleMute() {
        if (this.hostVideo) {
            this.hostVideo.muted = !this.hostVideo.muted;
            this.toggleMuteBtn.textContent = this.hostVideo.muted ? '🔇' : '🔊';
            this.toggleMuteBtn.classList.toggle('muted');
        }
    }
    toggleVideo() {
        if (this.hostVideo) {
            this.hostVideo.style.display = this.hostVideo.style.display === 'none' ? 'block' : 'none';
            this.toggleVideoBtn.textContent = this.hostVideo.style.display === 'none' ? '📹' : '🖼️';
        }
    }
    
    toggleFullscreen() {
        const videoContainer = document.querySelector('.video-container');
        if (!document.fullscreenElement) {
            videoContainer.requestFullscreen();
        } else {
            document.exitFullscreen();
        }
    }
    
    shareSession() {
        const shareUrl = window.location.href;
        if (navigator.share) {
            navigator.share({
                title: 'Join my live session!',
                text: 'Come watch me live on MusicChain',
                url: shareUrl
            });
        } else {
            navigator.clipboard.writeText(shareUrl);
            this.showNotification('Session link copied to clipboard!', 'success');
        }
    }
    
    async switchCamera() {
        const deviceId = this.cameraSelect.value;
        if (deviceId && this.localStream) {
            try {
                const newStream = await navigator.mediaDevices.getUserMedia({
                    video: { deviceId: { exact: deviceId } },
                    audio: this.localStream.getAudioTracks()[0]?.getSettings()
                });
                
                // Replace video track
                const videoTrack = newStream.getVideoTracks()[0];
                const sender = this.localStream.getVideoTracks()[0];
                
                if (this.localStream) {
                    this.localStream.removeTrack(sender.track);  // Fix: remove the track, not sender
                    this.localStream.addTrack(videoTrack);
                }
                
                this.hostVideo.srcObject = newStream;
                this.localStream = newStream;
                
            } catch (error) {
                console.error('Error switching camera:', error);
            }
        }
    }
    
    async switchMicrophone() {
        const deviceId = this.micSelect.value;
        if (deviceId && this.localStream) {
            try {
                const newStream = await navigator.mediaDevices.getUserMedia({
                    video: this.localStream.getVideoTracks()[0]?.getSettings(),
                    audio: { deviceId: { exact: deviceId } }
                });
                
                // Replace audio track
                const audioTrack = newStream.getAudioTracks()[0];
                const sender = this.localStream.getAudioTracks()[0];
                
                if (this.localStream) {
                    this.localStream.removeTrack(sender.track);  // Fix: removeTrack track, not sender
                    this.localStream.addTrack(audioTrack);
                }
                
                this.localStream = newStream;
                
            } catch (error) {
                console.error('Error switching microphone:', error);
            }
        }
    }
    
    sendMessage() {
        if (!this.chatInput) {
            console.error('Chat input element not found');
            return;
        }
        
        const message = this.chatInput.value.trim();
        if (!message) {
            return; // Don't send empty messages
        }
        
        if (!this.socket || !this.socket.connected) {
            this.showNotification('Not connected to chat', 'error');
            return;
        }
        
        // Prevent duplicate sends
        if (this._sendingChat) {
            console.log('⏭️ [Chat] Already sending, skipping duplicate');
            return;
        }
        this._sendingChat = true;
        
        try {
            console.log('📤 Sending chat message:', {
                session_id: this.sessionId,
                user_id: this.getCurrentUserId(),
                message: message,
                timestamp: new Date().toISOString()
            });
            
            // Test event to see if server receives ANY client emissions
            try {
                this.socket.emit('test-event', {
                    session_id: this.sessionId,
                    message: 'Test message from client',
                    timestamp: new Date().toISOString()
                });
                console.log('🧪 Sent test event');
            } catch (error) {
                console.error('❌ Error sending test event:', error);
            }
            
            try {
                this.socket.emit('chat-message', {
                    session_id: this.sessionId,  // Use snake_case to match server expectation
                    user_id: this.getCurrentUserId(),
                    message: message,
                    timestamp: new Date().toISOString()
                });
                console.log('✅ Chat message sent:', message);
            } catch (error) {
                console.error('❌ Error sending chat message:', error);
            }
            
        } catch (error) {
            console.error('❌ Error sending chat message:', error);
            this.showNotification('Failed to send message', 'error');
        } finally {
            // Reset sending flag and clear input
            this._sendingChat = false;
            if (this.chatInput) {
                this.chatInput.value = '';
            }
        }
    }
    reinitializeChatElements() {
        console.log('🔄 Re-initializing chat elements...');
        
        // Prevent multiple initializations
        if (this._chatInitialized) {
            console.log('⏭️ Chat already initialized, skipping...');
            return;
        }
        this._chatInitialized = true;
        
        this.chatMessages = document.getElementById('chatMessages');
        this.chatInput = document.getElementById('chatInput');
        this.sendMessageBtn = document.getElementById('sendMessage');
        this.participantsList = document.getElementById('participantsList');
        
        // Reset binding flag to allow rebinding
        this._chatHandlersBound = false;
        
        console.log('📊 Chat elements status:', {
            chatMessages: !!this.chatMessages,
            chatInput: !!this.chatInput,
            sendMessageBtn: !!this.sendMessageBtn,
            participantsList: !!this.participantsList
        });
        
        // Re-bind chat send handler if elements are found
        if (this.chatInput && this.sendMessageBtn) {
            this.bindChatHandlers();
        }
    }
    
    bindChatHandlers() {
        if (this._chatHandlersBound) {
            console.log("⏭️ Chat handlers already bound; skipping.");
            return;
        }
        
        // Clean up old listeners if they exist
        if (this._onChatSendClick && this.sendMessageBtn) {
            this.sendMessageBtn.removeEventListener('click', this._onChatSendClick);
        }
        if (this._onChatKeyPress && this.chatInput) {
            this.chatInput.removeEventListener('keypress', this._onChatKeyPress);
        }
        
        // Store bound functions for cleanup
        this._onChatSendClick = (e) => {
            e.preventDefault();
            this.sendMessage();
        };
        this._onChatKeyPress = (e) => {
            if (e.key === 'Enter') {
                this.sendMessage();
            }
        };
        
        // Chat send handler
        this.sendMessageBtn.addEventListener('click', this._onChatSendClick);
        this.chatInput.addEventListener('keypress', this._onChatKeyPress);
        
        this._chatHandlersBound = true;
        console.log('✅ Chat handlers bound');
    }
    
    displayChatMessage(data) {
        console.log('📨 Displaying chat message:', data);
        console.log('📨 Data structure:', JSON.stringify(data, null, 2));
        console.log('📨 Chat messages element:', this.chatMessages);
        console.log('📨 Chat messages children count:', this.chatMessages ? this.chatMessages.children.length : 'N/A');
        
        // Ensure chatMessages element exists
        if (!this.chatMessages) {
            console.error('❌ chatMessages element not found! Re-initializing...');
            this.chatMessages = document.getElementById('chatMessages');
            if (!this.chatMessages) {
                console.error('❌ Still cannot find chatMessages element!');
                return;
            }
        }
        
        const escapeHtml = (value) => {
            const div = document.createElement('div');
            div.textContent = String(value ?? '');
            return div.innerHTML;
        };

        const messageEl = document.createElement('div');
        messageEl.className = `chat-message ${data.isHost ? 'host' : ''} ${data.isSystem ? 'system' : ''}`;
        if (data.user_id) {
            messageEl.dataset.chatUserId = String(data.user_id);
        }

        // Handle missing data gracefully
        const username = data.username || data.user || 'Anonymous';
        const message = data.message || data.text || 'No message content';
        const timestamp = data.timestamp ? new Date(data.timestamp).toLocaleTimeString() : new Date().toLocaleTimeString();

        console.log('📨 Processed data:', { username, message, timestamp });

        if (data.isSystem) {
            messageEl.innerHTML = `
                <span class="message-content">${escapeHtml(message)}</span>
                <span class="timestamp">${escapeHtml(timestamp)}</span>
            `;
        } else {
            messageEl.innerHTML = `
                <span class="username">${escapeHtml(username)}:</span>
                <span class="message-content">${escapeHtml(message)}</span>
                <span class="timestamp">${escapeHtml(timestamp)}</span>
            `;
            const selfUid = document.body?.dataset?.userId ? Number(document.body.dataset.userId) : null;
            const msgUid = data.user_id ? Number(data.user_id) : null;
            if ((!selfUid || !msgUid || msgUid !== selfUid) && (data.id || this.sessionId)) {
                const reportBtn = document.createElement('button');
                reportBtn.type = 'button';
                reportBtn.className = 'mc-chat-report-btn';
                reportBtn.title = 'Report abusive message or block user';
                reportBtn.textContent = '🚩';
                reportBtn.addEventListener('click', (e) => {
                    e.preventDefault();
                    if (window.MCModeration && typeof window.MCModeration.open === 'function') {
                        window.MCModeration.open({
                            targetType: 'chat_message',
                            targetId: Number(data.id || this.sessionId),
                            targetUserId: msgUid,
                            targetLabel: `Live chat from @${username}`,
                            onBlocked: (blockedUid) => {
                                this.chatMessages?.querySelectorAll(`[data-chat-user-id="${blockedUid}"]`).forEach((el) => el.remove());
                            }
                        });
                    }
                });
                messageEl.appendChild(reportBtn);
            }
        }
        
        this.chatMessages.appendChild(messageEl);
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
        console.log('✅ Message added to chat, total messages:', this.chatMessages.children.length);
    }
    
    updateViewerCount(count) {
        // Only update if we have a valid element and socket is connected
        if (!this.viewerCountEl) return;
        
        if (this.socket && this.socket.connected) {
            this.viewerCount = count;
            this.viewerCountEl.textContent = count;
            console.log(`👥 Viewer count updated: ${count}`);
        } else {
            // Show disconnected state instead of stale count
            this.viewerCountEl.textContent = '— (disconnected)';
            this.viewerCountEl.style.color = '#dc3545';
            console.log('🔌 Socket disconnected - showing offline viewer count');
        }
    }
    
    handleViewerJoined(data) {
        // Only process if socket is connected
        if (!this.socket || !this.socket.connected) {
            console.warn('⚠️ Received viewer-joined but socket not connected');
            return;
        }
        
        // Prevent duplicate viewer processing
        this.connectedViewers = this.connectedViewers || new Set();
        if (this.connectedViewers.has(data.sid)) {
            console.warn('⚠️ Viewer already processed, skipping duplicate:', data.sid);
            return;
        }
        this.connectedViewers.add(data.sid);
        
        console.log('👋 Viewer joined:', data);
        
        // Update viewer count if we have the data
        if (data.viewerCount !== undefined) {
            this.updateViewerCount(data.viewerCount);
        }
        
        // Add to participants list if element exists
        if (this.participantsList) {
            const displayName = data.display_name || data.username || data.user_name || data.name || 'Viewer';
            const participantEl = document.createElement('div');
            participantEl.className = 'participant-item';
            participantEl.innerHTML = `
                <span class="participant-name">${displayName}</span>
                <span class="participant-status online">🟢</span>
            `;
            this.participantsList.appendChild(participantEl);
        }
        
        // Show system message
        console.log('👋 [handleViewerJoined] Processing data:', data);
        const displayName = data.display_name || data.username || data.user_name || data.name || 'Viewer';
        console.log('👋 [handleViewerJoined] Final displayName:', displayName);
        console.log('👋 [handleViewerJoined] Fallback chain:', {
            display_name: data.display_name,
            username: data.username,
            user_name: data.user_name,
            name: data.name,
            final: displayName
        });
        this.displayChatMessage({
            username: displayName,
            message: 'joined the session',
            isSystem: true,
            timestamp: new Date().toISOString()
        });
        
        // Dynamic pipeline: Handle new viewer connection for hosts
        if (this.isHost && this.localStream) {
            console.log(`🔧 [Pipeline] Setting up dynamic connection for viewer: ${data.sid}`);
            this.handleNewViewerConnection(data.sid);
        }
    }
    
    handleHostJoined(data) {
        console.log('🎥 [Host Joined] Processing data:', data);
        const displayName = data.display_name || data.username || data.user_name || data.name || 'Host';
        console.log('🎥 [Host Joined] Final displayName:', displayName);
        
        // CRITICAL: If viewer is waiting for host, ensure WebRTCViewerCore is ready before requesting offer
        if (this.isViewer && !this.isHost) {
            console.log('🎥 Host appeared → ensuring WebRTCViewerCore is ready...');
            
            // Ensure WebRTCViewerCore is initialized
            if (!this.webrtcViewerCore) {
                console.log('🔄 [Host Joined] Initializing WebRTC viewer core...');
                this.webrtcViewerCore = new WebRTCViewerCore(this.socket, this.sessionId);
                window.webrtcViewerCore = this.webrtcViewerCore;
                console.log('🌐 [Host Joined] Set global webrtcViewerCore reference');
            }
            
            // CRITICAL: Prevent duplicate offer requests
            if (this._pendingViewerRequests.has(this.socket.id)) {
                console.log('🚫 [Host Joined] Offer request already pending, skipping duplicate');
                return;
            }
            
            console.log('🎥 Host ready → requesting offer');
            this._pendingViewerRequests.add(this.socket.id);
            
            this.socket.emit('viewer_request_offer', {
                session_id: this.sessionId
            });
        }
        
        // Show system message (only for new hosts)
        this.displayChatMessage({
            username: displayName,
            message: 'joined the session',
            isSystem: true,
            timestamp: new Date().toISOString()
        });
    }
    
    handleViewerLeft(data) {
        // Only process if socket is connected
        if (!this.socket || !this.socket.connected) {
            console.warn('⚠️ Received viewer-left but socket not connected');
            return;
        }
        
        console.log('👋 Viewer left:', data);
        
        // Clean up peer connection for this viewer
        if (data.viewerSid) {
            this.removeViewer(data.viewerSid);
        } else if (data.sid) {
            this.removeViewer(data.sid);
        } else if (data.socketId) {
            this.removeViewer(data.socketId);
        }
        
        // Update viewer count if we have the data
        if (data.viewerCount !== undefined) {
            this.updateViewerCount(data.viewerCount);
        }
        
        // Remove from participants list if element exists
        if (this.participantsList && data.username) {
            const participants = this.participantsList.querySelectorAll('.participant-item');
            participants.forEach(participant => {
                const nameEl = participant.querySelector('.participant-name');
                if (nameEl && nameEl.textContent === data.username) {
                    participant.remove();
                }
            });
        }
        
        // Show system message
        this.displayChatMessage({
            username: data.username || 'Anonymous',
            message: 'left the session',
            isSystem: true,
            timestamp: new Date().toISOString()
        });
    }
    
    addParticipant(data) {
        const participantEl = document.createElement('div');
        participantEl.className = 'participant';
        participantEl.id = `participant-${data.userId}`;
        participantEl.innerHTML = `
            <div class="participant-avatar">${data.username.charAt(0).toUpperCase()}</div>
            <div class="participant-name">${data.username}</div>
            <div class="participant-status"></div>
        `;
        
        this.participantsList.appendChild(participantEl);
        document.getElementById('participantCount').textContent = this.participantsList.children.length;
    }
    
    removeParticipant(userId) {
        const participantEl = document.getElementById(`participant-${userId}`);
        if (participantEl) {
            participantEl.remove();
            document.getElementById('participantCount').textContent = this.participantsList.children.length;
        }
    }
    startSessionTimer() {
        setInterval(() => {
            const duration = Date.now() - this.startTime;
            const hours = Math.floor(duration / 3600000);
            const minutes = Math.floor((duration % 3600000) / 60000);
            const seconds = Math.floor((duration % 60000) / 1000);
            
            this.sessionDurationEl.textContent = 
                `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
        }, 1000);
    }
    
    startSessionDuration() {
        // Alias for startSessionTimer for compatibility
        this.startSessionTimer();
    }
    
    initializeEmojiPicker() {
        const emojis = [
            '😀', '😃', '😄', '😁', '😆', '😅', '😂', '🤣', '😊', '😇', '🙂', '🙃', '😉', '😌', '😍', '🥰', '😘', '😗', '😙', '😚', '😋', '😛', '😝', '😜', '🤪', '🤨', '🧐', '🤓', '😎', '🤩', '🥳', '😏', '😒', '😞', '😔', '😟', '😕', '🙁', '☹️', '😣', '😖', '😫', '😩', '🥺', '😢', '😭', '😤', '😠', '😡', '🤬', '🤯', '😳', '🥵', '🥶', '😱', '😨', '😰', '😥', '😓', '🤗', '🤔', '🤭', '🤫', '🤥', '😶', '😐', '😑', '😬', '🙄', '😯', '😦', '😧', '😮', '😲', '🥱', '😴', '🤤', '😪', '😵', '🤐', '🥴', '🤢', '🤮', '🤧', '😷', '🤒', '🤕', '🤑', '🤠', '😈', '👿', '👹', '👺', '🤡', '💩', '👻', '💀', '☠️', '👽', '👾', '🤖', '🎃', '😺', '😸', '😹', '😻', '😼', '😽', '🙀', '😿', '😾', '�', '�️', '�', '�', '�', '�', '�', '�', '�'
        ];
        
        const emojiGrid = document.querySelector('.emoji-grid');
        if (!emojiGrid) return;
        
        emojis.forEach(emoji => {
            const emojiEl = document.createElement('div');
            emojiEl.className = 'emoji-item';
            emojiEl.textContent = emoji;
            emojiEl.addEventListener('click', () => {
                this.insertEmoji(emoji);
                this.toggleEmojiPicker();
            });
            emojiGrid.appendChild(emojiEl);
        });
    }
    
    initializeGiftModal() {
        const giftOptions = document.querySelectorAll('.gift-option');
        giftOptions.forEach(option => {
            option.addEventListener('click', () => {
                giftOptions.forEach(opt => opt.classList.remove('selected'));
                option.classList.add('selected');
            });
        });
        
        document.getElementById('sendGift')?.addEventListener('click', () => {
            this.sendGift();
        });
    }
    
    insertEmoji(emoji) {
        this.chatInput.value += emoji;
        this.chatInput.focus();
    }
    
    sendGift() {
        const selectedOption = document.querySelector('.gift-option.selected');
        if (selectedOption) {
            const amount = selectedOption.dataset.amount;
            const currency = selectedOption.dataset.currency;
            
            const sendGiftUrl = this.endpoints.sendGiftUrl || window.LIVE_SESSION?.sendGiftUrl || `/live_session/${this.sessionId}/send-gift`;
            fetch(sendGiftUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({
                    amount: amount,
                    currency: currency
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    this.showNotification(`Gift sent! ${amount} ${currency.toUpperCase()}`, 'success');
                    this.toggleGiftModal();
                } else {
                    this.showNotification('Failed to send gift: ' + data.error, 'error');
                }
            })
            .catch(error => {
                console.error('Error sending gift:', error);
                this.showNotification('Failed to send gift', 'error');
            });
        }
    }
    
    handleGiftReceived(data) {
        this.displayChatMessage({
            username: data.sender,
            message: `sent a gift of ${data.amount} ${data.currency.toUpperCase()}! 🎁`,
            isSystem: true,
            timestamp: new Date().toISOString()
        });
        
        // Update tip count
        const currentTips = parseFloat(this.tipCountEl.textContent) || 0;
        this.tipCountEl.textContent = `${(currentTips + parseFloat(data.amount)).toFixed(3)} MCCC`;
        
        // Show gift animation
        this.showGiftAnimation(data);
    }
    
    showGiftAnimation(data) {
        // Create floating gift animation
        const giftEl = document.createElement('div');
        giftEl.className = 'gift-animation';
        giftEl.innerHTML = '🎁';
        giftEl.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            font-size: 4rem;
            animation: giftFloat 3s ease-out forwards;
            z-index: 1000;
        `;
        
        document.body.appendChild(giftEl);
        
        setTimeout(() => {
            giftEl.remove();
        }, 3000);
    }
    
    handleEnhancedTip(data) {
        console.log('🎉 Enhanced tip received:', data);
        
        // Display enhanced tip message with action-specific formatting
        let actionMessage = '';
        let actionEmoji = '';
        
        switch(data.action) {
            case 'love':
                actionEmoji = '❤️';
                actionMessage = 'sent love';
                break;
            case 'boost':
                actionEmoji = '🚀';
                actionMessage = 'boosted the stream';
                break;
            case 'celebrate':
                actionEmoji = '🎉';
                actionMessage = 'celebrated';
                break;
            case 'support':
                actionEmoji = '💪';
                actionMessage = 'showed support';
                break;
            default:
                actionEmoji = '⭐';
                actionMessage = `sent ${data.action}`;
        }
        
        const message = data.message || `${actionEmoji} ${data.sender} ${actionMessage}!`;
        
        this.displayChatMessage({
            username: data.sender,
            message: message,
            isSystem: true,
            timestamp: data.timestamp || new Date().toISOString(),
            action: data.action,
            amount: data.amount
        });
        
        // Update tip count if amount is provided
        if (data.amount && this.tipCountEl) {
            const currentTips = parseFloat(this.tipCountEl.textContent) || 0;
            this.tipCountEl.textContent = `${(currentTips + parseFloat(data.amount)).toFixed(3)} MCCC`;
        }
        
        // Show enhanced animation based on action
        this.showEnhancedTipAnimation(data);
    }
    
    handleTipAction(data) {
        console.log('⚡ Tip action received:', data);
        
        // Handle tip actions (love, boost, etc.)
        let actionMessage = '';
        let actionEmoji = '';
        
        switch(data.action) {
            case 'love':
                actionEmoji = '❤️';
                actionMessage = 'sent love to the stream';
                break;
            case 'boost':
                actionEmoji = '🚀';
                actionMessage = 'boosted the stream';
                break;
            case 'celebrate':
                actionEmoji = '🎉';
                actionMessage = 'celebrated with the stream';
                break;
            case 'support':
                actionEmoji = '💪';
                actionMessage = 'showed support for the stream';
                break;
            default:
                actionEmoji = '✨';
                actionMessage = `performed ${data.action}`;
        }
        
        this.displayChatMessage({
            username: data.username,
            message: `${actionEmoji} ${actionMessage}!`,
            isSystem: true,
            timestamp: new Date().toISOString(),
            action: data.action
        });
        
        // Show action-specific animation
        this.showTipActionAnimation(data);
    }
    
    showEnhancedTipAnimation(data) {
        // Create enhanced animation based on action type
        const animationEl = document.createElement('div');
        animationEl.className = 'enhanced-tip-animation';
        
        let emoji = '';
        let animationClass = '';
        
        switch(data.action) {
            case 'love':
                emoji = '❤️';
                animationClass = 'love-animation';
                break;
            case 'boost':
                emoji = '🚀';
                animationClass = 'boost-animation';
                break;
            case 'celebrate':
                emoji = '🎉';
                animationClass = 'celebrate-animation';
                break;
            case 'support':
                emoji = '💪';
                animationClass = 'support-animation';
                break;
            default:
                emoji = '⭐';
                animationClass = 'default-tip-animation';
        }
        
        animationEl.innerHTML = `
            <div class="tip-emoji ${animationClass}">${emoji}</div>
            ${data.amount ? `<div class="tip-amount">+${data.amount} MCCC</div>` : ''}
            <div class="tip-sender">${data.sender}</div>
        `;
        
        animationEl.style.cssText = `
            position: fixed;
            top: 30%;
            left: 50%;
            transform: translate(-50%, -50%);
            text-align: center;
            z-index: 1000;
            animation: enhancedTipFloat 4s ease-out forwards;
        `;
        
        document.body.appendChild(animationEl);
        
        setTimeout(() => {
            animationEl.remove();
        }, 4000);
    }
    
    showTipActionAnimation(data) {
        // Create simple action animation
        const actionEl = document.createElement('div');
        actionEl.className = 'tip-action-animation';
        
        let emoji = '';
        switch(data.action) {
            case 'love': emoji = '❤️'; break;
            case 'boost': emoji = '🚀'; break;
            case 'celebrate': emoji = '🎉'; break;
            case 'support': emoji = '💪'; break;
            default: emoji = '✨'; break;
        }
        
        actionEl.innerHTML = `
            <div class="action-emoji">${emoji}</div>
            <div class="action-text">${data.username}</div>
        `;
        
        actionEl.style.cssText = `
            position: fixed;
            top: 20%;
            right: 10%;
            text-align: center;
            z-index: 999;
            animation: slideInRight 3s ease-out forwards;
        `;
        
        document.body.appendChild(actionEl);
        
        setTimeout(() => {
            actionEl.remove();
        }, 3000);
    }
    
    toggleEmojiPicker() {
        const modal = document.getElementById('emojiPicker');
        modal.style.display = modal.style.display === 'none' ? 'flex' : 'none';
    }
    
    toggleGiftModal() {
        const modal = document.getElementById('giftModal');
        modal.style.display = modal.style.display === 'none' ? 'flex' : 'none';
    }
    
    clearChat() {
        if (confirm('Clear all chat messages?')) {
            this.chatMessages.innerHTML = '';
            this.showNotification('Chat cleared', 'success');
        }
    }
    
    startWatchtimeTracking() {
        if (this._watchtimeTrackingStarted) return;
        this._watchtimeTrackingStarted = true;

        fetch(`/api/live_session/${this.sessionId}/viewer/join`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCsrfToken()
            }
        }).then(response => response.json()).then(data => {
            if (!data.success) {
                console.warn('⚠️ Watchtime resource tracking unavailable:', data.error);
            }
        }).catch(err => {
            console.warn('⚠️ Watchtime join failed:', err);
        });

        this._watchtimeInterval = setInterval(() => this.recordWatchtime(30), 30000);
        window.addEventListener('pagehide', () => this.flushWatchtime());
    }

    async recordWatchtime(seconds) {
        if (document.hidden) return;
        try {
            const response = await fetch(`/api/live-sessions/${this.sessionId}/watch`, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({ seconds })
            });
            if (!response.ok) {
                console.warn('⚠️ Watchtime recording failed:', response.status);
            }
        } catch (err) {
            console.warn('⚠️ Watchtime recording error:', err);
        }
    }

    flushWatchtime() {
        if (!this._watchtimeTrackingStarted) return;
        fetch(`/api/live-sessions/${this.sessionId}/watch`, {
            method: 'POST',
            credentials: 'same-origin',
            keepalive: true,
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCsrfToken()
            },
            body: JSON.stringify({ seconds: 0, flush: true })
        }).catch(() => {});
    }

    async endBroadcast() {
        if (!this.isHost) return;
        if (this._endingSession) return;
        if (!confirm('Are you sure you want to end this live session?')) return;

        this._endingSession = true;
        try {
            // Cleanup pipeline monitoring before ending
            try {
                this.cleanupPipelineMonitoring();
            } catch (err) {
                console.warn('⚠️ Pipeline cleanup failed:', err);
            }

            // Always release recording / screen share / camera first, so the
            // browser capture ends even if the server call fails.
            await this.stopAllHostMedia();

            // Prefer the JSON end-broadcast endpoint from the meta tag.
            const endBroadcastUrl =
                this.endpoints.endBroadcastUrl ||
                window.LIVE_SESSION_ENDPOINTS?.endBroadcastUrl ||
                window.LIVE_SESSION?.endBroadcastUrl ||
                `/live_session/${this.sessionId}/end-broadcast`;
            const response = await fetch(endBroadcastUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({ session_id: this.sessionId })
            });

            let payload = null;
            try {
                payload = await response.clone().json();
            } catch (_) {
                payload = null;
            }

            if (response.ok && (!payload || payload.success !== false)) {
                this.showNotification('Live session ended', 'success');
                setTimeout(() => {
                    window.location.href = '/live_session_discovery';
                }, 1500);
                return;
            }

            const reason = payload?.error || `HTTP ${response.status}`;
            console.error('❌ End session failed:', reason);
            this.showNotification(`Failed to end session: ${reason}`, 'error');
        } catch (error) {
            console.error('Error ending session:', error);
            this.showNotification('Failed to end session', 'error');
        } finally {
            this._endingSession = false;
        }
    }
    
    // Wait for host to be ready before requesting offer
    waitForHostReady() {
        return new Promise(resolve => {
            const checkHostReady = () => {
                const hostStatus = window.liveSessionStatus;
                if (hostStatus && (hostStatus.isHost || hostStatus.isSharing)) {
                    console.log('🎯 [Rejoin] Host is ready, requesting offer');
                    resolve(true);
                    return;
                }
                console.log('⏳ [Rejoin] Host not ready yet, waiting...');
            };
            
            // Check immediately
            if (checkHostReady()) {
                return;
            }
            
            // Set up listener for host status changes
            const statusChecker = setInterval(() => {
                if (checkHostReady()) {
                    clearInterval(statusChecker);
                    resolve(true);
                }
            }, 1000);
            
            // Timeout after 10 seconds
            setTimeout(() => {
                clearInterval(statusChecker);
                resolve(false);
            }, 10000);
        });
    }
    
    async rejoinSession() {
        console.log('🔄 [Rejoin] Attempting to rejoin session...');
        
        try {
            // Re-establish socket connection
            if (this.socket) {
                this.socket.disconnect();
            }
            
            await this.initializeWebSocket();
            await this.initializeWebRTC();
            
            // Wait for host to be ready
            const hostReady = await this.waitForHostReady();
            
            if (!hostReady) {
                console.warn('⚠️ [Rejoin] Host not available after timeout');
                this.showNotification('Host is not available. Please try again later.', 'warning');
                return;
            }
            
            console.log('🎯 [Rejoin] Host ready, requesting WebRTC offer');
            
            // Request offer with retry logic
            await this.requestOfferFromHost();
            
        } catch (error) {
            console.error('❌ [Rejoin] Failed to rejoin session:', error);
            this.showNotification('Failed to rejoin session. Please refresh the page.', 'error');
        }
    };
    
    handleSessionEnded() {
        this.showNotification('This live session has ended', 'info');
        setTimeout(() => {
            window.location.href = '/live_session_discovery';
        }, 3000);
    }
    
    getCurrentUserId() {
        return (
            document.querySelector('meta[name="user-id"]')?.getAttribute('content')
            || window.currentUserId
            || 'anonymous'
        );
    }
    
    getCsrfToken() {
        return document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
    }
    readSessionEndpoints() {
        const meta = document.querySelector('meta[name="live-session-endpoints"]');
        if (!meta) return {};
        try {
            return JSON.parse(meta.content) || {};
        } catch (err) {
            console.warn('⚠️ Invalid live-session-endpoints meta:', err);
            return {};
        }
    }
    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 15px 20px;
            border-radius: 8px;
            color: white;
            font-weight: bold;
            z-index: 1000;
            animation: slideIn 0.3s ease;
        `;
        
        switch (type) {
            case 'success':
                notification.style.background = '#28a745';
                break;
            case 'error':
                notification.style.background = '#dc3545';
                break;
            case 'warning':
                notification.style.background = '#ffc107';
                notification.style.color = '#212529';
                break;
            default:
                notification.style.background = '#17a2b8';
        }
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => {
                notification.remove();
            }, 300);
        }, 3000);
    }
    
    // Returns the stream that is currently being shared with viewers, if any.
    getActiveScreenShareStream() {
        const manager = this.hostScreenShareManager;
        if (manager?.isScreenSharing && manager.screenShareStream) {
            return manager.screenShareStream;
        }
        const legacy = this.screenShareVideo?.srcObject || null;
        if (legacy && legacy.getVideoTracks().some(t => t.readyState === 'live')) {
            return legacy;
        }
        return null;
    }

    setRecordButtonState(isRecording) {
        if (!this.recordSessionBtn) return;
        this.recordSessionBtn.textContent = isRecording ? '⏹️ Stop Recording' : '⏺️ Record';
        this.recordSessionBtn.className = isRecording ? 'btn btn-danger' : 'btn btn-warning';
    }

    // Stops the recorder (if running). Resolves after the file was saved.
    stopRecording() {
        const recorder = this.mediaRecorder;
        if (!recorder) return Promise.resolve();
        if (recorder.state === 'inactive') {
            this._finishRecording();
            return Promise.resolve();
        }
        return new Promise(resolve => {
            this._recordingStopResolvers = this._recordingStopResolvers || [];
            this._recordingStopResolvers.push(resolve);
            try {
                recorder.stop();
            } catch (err) {
                console.warn('⚠️ Recorder stop failed:', err);
                this._finishRecording();
            }
        });
    }

    _finishRecording() {
        if (this._recordingOwnStream) {
            // Stream was captured only for recording – release the browser capture.
            this._recordingOwnStream.getTracks().forEach(t => t.stop());
        }
        this._recordingOwnStream = null;
        this.mediaRecorder = null;
        this.setRecordButtonState(false);
        const resolvers = this._recordingStopResolvers || [];
        this._recordingStopResolvers = [];
        resolvers.forEach(resolve => resolve());
    }

    async toggleRecording() {
        // Recorder is running → stop it. An auto-stopped (inactive) recorder is
        // treated as stopped so the button can never get stuck.
        if (this.mediaRecorder) {
            const wasActive = this.mediaRecorder.state !== 'inactive';
            await this.stopRecording();
            if (wasActive) this.showNotification('Recording stopped', 'info');
            return;
        }

        try {
            // Record captures the live screen share (what viewers see).
            // If nothing is shared yet, start the real screen share first so
            // viewers get the stream too – recording alone is not enough.
            let stream = this.getActiveScreenShareStream();
            if (!stream && this.isHost) {
                await this.toggleScreenShare();
                stream = this.getActiveScreenShareStream();
            }
            if (!stream) {
                // Last resort (no share manager available): local capture for recording only.
                if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
                    throw new Error('Screen sharing is not supported in this browser.');
                }
                stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
                this._recordingOwnStream = stream;
            }

            const recorder = new MediaRecorder(stream);
            this.mediaRecorder = recorder;
            this.recordedChunks = [];

            recorder.ondataavailable = (event) => {
                if (event.data && event.data.size > 0) {
                    this.recordedChunks.push(event.data);
                }
            };

            recorder.onstop = () => {
                if (this.recordedChunks.length > 0) {
                    const blob = new Blob(this.recordedChunks, { type: 'video/webm' });
                    this.saveRecording(blob);
                }
                this.recordedChunks = [];
                if (this.mediaRecorder === recorder) {
                    this._finishRecording();
                }
            };

            // If the user stops sharing via the browser bar, end the recording cleanly.
            stream.getVideoTracks()[0]?.addEventListener('ended', () => {
                if (this.mediaRecorder === recorder && recorder.state !== 'inactive') {
                    recorder.stop();
                }
            });

            recorder.start(1000);
            this.setRecordButtonState(true);
            this.showNotification('Recording started', 'success');
        } catch (error) {
            console.error('Error starting recording:', error);
            if (this._recordingOwnStream) {
                this._recordingOwnStream.getTracks().forEach(t => t.stop());
                this._recordingOwnStream = null;
            }
            this.mediaRecorder = null;
            this.setRecordButtonState(false);
            this.showNotification('Failed to start recording', 'error');
        }
    }

    // Releases every capture (recording, screen share, camera/mic) on the host side.
    async stopAllHostMedia() {
        try {
            await this.stopRecording();
        } catch (err) {
            console.warn('⚠️ Error stopping recording:', err);
        }

        try {
            if (this.hostScreenShareManager?.isScreenSharing) {
                this.hostScreenShareManager.stopScreenShare();
            }
        } catch (err) {
            console.warn('⚠️ Error stopping screen share manager:', err);
        }

        const streams = [
            this.screenShareVideo?.srcObject,
            this.hostScreenShareManager?.cameraStream,
            this.hostScreenShareManager?.localStream,
            this.localStream,
            this.hostVideo?.srcObject,
        ];
        streams.forEach(stream => {
            try {
                stream?.getTracks?.().forEach(track => track.stop());
            } catch (err) {
                console.warn('⚠️ Error stopping track:', err);
            }
        });
        if (this.screenShareVideo) this.screenShareVideo.srcObject = null;
        if (this.hostVideo) this.hostVideo.srcObject = null;
        this.updateScreenShareButton(false);

        if (this.socket && this.socket.connected) {
            this.socket.emit('webrtc-screen-share-stopped', {
                userId: this.getCurrentUserId(),
                roomId: `live:${this.sessionId}`,
                timestamp: new Date().toISOString()
            });
        }
        if (window.liveSessionStatus) {
            window.liveSessionStatus.isSharing = false;
            window.liveSessionStatus.obs = false;
        }
    }
    
    saveRecording(blob) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `live-session-${this.sessionId}-${Date.now()}.webm`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        // Revoking immediately can cancel the download in some browsers.
        setTimeout(() => URL.revokeObjectURL(url), 60000);
    }
    
    // Request screen share with retry logic to handle race conditions
    async requestScreenShareWithRetry(maxRetries = 5, delayMs = 500) {
        let attempt = 0;
        
        while (attempt < maxRetries) {
            attempt++;
            console.log(`📤 [Viewer] Attempt ${attempt} to request screen share`);
            
            // Send request to host
            this.socket.emit('viewer_request_screen_share', {
                sessionId: String(this.sessionId),
                viewerSid: this.socket.id
            });
            
            // Wait briefly for host response
            const offerReceived = await this.waitForHostOffer(delayMs);
            
            if (offerReceived) {
                console.log(`✅ [Viewer] Received screen share offer on attempt ${attempt}`);
                this.screenShareRequestInFlight = false; // Reset flag on success
                return;
            } else {
                console.log(`⏳ [Viewer] No offer yet, retrying in ${delayMs}ms`);
                await new Promise(res => setTimeout(res, delayMs));
            }
        }
        
        console.warn(`⚠️ [Viewer] Max retries reached, could not get screen share`);
        this.screenShareRequestInFlight = false; // Reset flag on failure
    }
    
    // Helper to check if host sent offer within timeout
    waitForHostOffer(timeoutMs) {
        return new Promise(resolve => {
            let resolved = false;
            
            const onOffer = (offerData) => {
                if (!resolved) {
                    resolved = true;
                    this.socket.off('webrtc-offer', onOffer);
                    resolve(true);
                }
            };
            
            this.socket.on('webrtc-offer', onOffer);
            
            setTimeout(() => {
                if (!resolved) {
                    this.socket.off('webrtc-offer', onOffer);
                    resolve(false);
                }
            }, timeoutMs);
        });
    }

    // Request offer with retry logic and host-ready guard
    async requestOfferFromHost(maxRetries = 3, delayMs = 1000) {
        console.log('[Rejoin] Requesting offer from host...');

        for (let attempt = 1; attempt <= maxRetries; attempt++) {
            console.log(`[Rejoin] Offer attempt ${attempt}/${maxRetries}`);

            // Wait for host to be ready before requesting
            const hostReady = await this.waitForHostReady?.() ?? true;

            if (!hostReady) {
                console.warn(`[Rejoin] Host not ready for attempt ${attempt}, skipping`);
                continue;
            }

            // Only request if host is ready
            console.log('[Rejoin] Sending viewer_request_offer...');
            try {
                const ack = await this.socket.emitWithAck('viewer_request_offer', {
                    session_id: this.sessionId,
                    viewer_sid: this.sid
                }, 3000);

                if (ack.ok) {
                    console.log('[Rejoin] viewer_request_offer ack received');
                    return true; // Success
                } else {
                    console.warn(`[Rejoin] viewer_request_offer failed: ${ack.error}`);
                    if (attempt === maxRetries) return false; // Final failure
                }
            } catch (err) {
                console.error('[Rejoin] Error sending viewer_request_offer:', err);
            }

            // Wait before next attempt
            if (attempt < maxRetries) {
                await new Promise(resolve => setTimeout(resolve, delayMs));
            }
        }

        return false; // Default failure
    }
}

// Add global method to check both streams
window.checkBothStreams = function() {
    console.log('🔍 [Diagnostic] Checking both streams...');
    
    const view = window.liveSessionView;
    if (!view) {
        console.error('❌ No live session view found');
        return;
    }
    
    // Check camera/mic stream
    if (view.webrtc && view.webrtc.localStream) {
        const camAudioTracks = view.webrtc.localStream.getAudioTracks();
        console.log('🎤 [Diagnostic] Camera/Mic stream:', {
            hasStream: true,
            audioTracks: camAudioTracks.length,
            audioDetails: camAudioTracks.map(t => ({ id: t.id, label: t.label, enabled: t.enabled }))
        });
    } else {
        console.log('🎤 [Diagnostic] Camera/Mic stream: NOT AVAILABLE');
    }
    
    // Check screen share stream  
    if (view.webrtcScreenShare && view.webrtcScreenShare.localStream) {
        const screenAudioTracks = view.webrtcScreenShare.localStream.getAudioTracks();
        console.log('🎤 [Diagnostic] Screen Share stream:', {
            hasStream: true,
            audioTracks: screenAudioTracks.length,
            audioDetails: screenAudioTracks.map(t => ({ id: t.id, label: t.label, enabled: t.enabled }))
        });
    } else {
        console.log('🎤 [Diagnostic] Screen Share stream: NOT AVAILABLE');
    }
    
    // Check viewer elements
    console.log('📺 [Diagnostic] Viewer elements:', {
        viewerRemoteVideo: !!view.viewerRemoteVideo,
        viewerScreenVideo: !!view.viewerScreenVideo,
        remoteVideoSrc: view.viewerRemoteVideo?.srcObject?.getTracks().length || 0,
        screenVideoSrc: view.viewerScreenVideo?.srcObject?.getTracks().length || 0
    });
};

console.log('🔍 Stream diagnostic available: checkBothStreams()');

// Enhanced video diagnostics
window.checkVideoElements = function() {
    console.log('🎥 [Video Elements Diagnostic]');
    const view = window.liveSessionView;
    if (!view) {
        console.error('❌ No live session view found');
        return;
    }
    
    console.log('Host Video:', {
        element: !!view.hostVideo,
        srcObject: !!view.hostVideo?.srcObject,
        tracks: view.hostVideo?.srcObject?.getTracks().length || 0,
        videoWidth: view.hostVideo?.videoWidth,
        videoHeight: view.hostVideo?.videoHeight,
        readyState: view.hostVideo?.readyState
    });
    
    console.log('Viewer Remote Video:', {
        element: !!view.viewerRemoteVideo,
        srcObject: !!view.viewerRemoteVideo?.srcObject,
        tracks: view.viewerRemoteVideo?.srcObject?.getTracks().length || 0,
        videoWidth: view.viewerRemoteVideo?.videoWidth,
        videoHeight: view.viewerRemoteVideo?.videoHeight,
        readyState: view.viewerRemoteVideo?.readyState,
        muted: view.viewerRemoteVideo?.muted
    });
    
    console.log('Viewer Screen Video:', {
        element: !!view.viewerScreenVideo,
        srcObject: !!view.viewerScreenVideo?.srcObject,
        tracks: view.viewerScreenVideo?.srcObject?.getTracks().length || 0,
        videoWidth: view.viewerScreenVideo?.videoWidth,
        videoHeight: view.viewerScreenVideo?.videoHeight,
        readyState: view.viewerScreenVideo?.readyState,
        muted: view.viewerScreenVideo?.muted
    });
    
    console.log('Local Stream:', {
        exists: !!view.localStream,
        tracks: view.localStream?.getTracks().map(t => ({
            kind: t.kind,
            enabled: t.enabled,
            muted: t.muted,
            readyState: t.readyState
        })) || []
    });
    
    console.log('WebRTC Status:', {
        webrtc: !!view.webrtc,
        isHost: view.isHost,
        isViewer: view.isViewer,
        peers: Object.keys(view.peers || {}),
        mediaInitStarted: view.mediaInitStarted
    });
};

console.log('🔍 Enhanced video diagnostics available: checkVideoElements()');

// Add global method to force start screen share
window.forceStartScreenShare = async function() {
    console.log('🚀 Force starting screen share...');
    
    // SECURITY: Only hosts can force start screen share
    if (window.liveSessionView && !window.liveSessionView.isHost) {
        console.warn('🚫 [Security] Viewer attempted to force start screen share - denied');
        alert('Only the host can start screen share');
        return;
    }
    
    if (window.liveSessionView && window.liveSessionView.webrtcScreenShare) {
        try {
            // Check if we have user gesture (transient activation)
            if (!navigator.userActivation && !document.hasFocus()) {
                console.warn('⚠️ No user gesture detected - screen share requires user interaction');
                window.liveSessionView.showNotification('Click the screen share button to start sharing', 'warning');
                return;
            }
            
            await window.liveSessionView.webrtcScreenShare.startScreenShare();
            console.log('✅ Screen share force started');
        } catch (error) {
            console.error('❌ Force start failed:', error);
            if (error.name === 'NotAllowedError' || error.message.includes('transient activation')) {
                window.liveSessionView.showNotification('Please click the screen share button manually', 'warning');
            }
        }
    } else {
        console.warn('⚠️ No live session or screen share available');
    }
};

console.log('🚀 Force screen share available: forceStartScreenShare()');

// Add global method to force hide all modals and overlays
window.forceHideAllOverlays = function() {
    console.log('🔧 Force hiding all overlays and modals...');
    
    // Hide all modal types
    const modals = document.querySelectorAll('.modal, .viewer-loading-modal, .stream-loading-modal, .loading-overlay, .popup, .backdrop, .reconnect-overlay, .calculating-overlay, .empty-state');
    
    modals.forEach(el => {
        const cs = window.getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        
        console.log('🔧 Hiding overlay:', {
            id: el.id,
            className: el.className,
            currentDisplay: cs.display,
            currentVisibility: cs.visibility,
            currentOpacity: cs.opacity,
            zIndex: cs.zIndex,
            rect: {
                top: rect.top,
                left: rect.left,
                width: rect.width,
                height: rect.height
            }
        });
        
        // Force hide with multiple methods
        el.classList.add('mc-hidden', 'is-hidden');
        el.style.display = 'none';
        el.style.visibility = 'hidden';
        el.style.opacity = '0';
        el.style.pointerEvents = 'none';
        el.style.zIndex = '-1';
    });
    
    // Also hide video overlays specifically
    const videoOverlays = document.querySelectorAll('.video-overlay');
    videoOverlays.forEach(el => {
        console.log('🔧 Hiding video overlay:', {
            id: el.id,
            className: el.className
        });
        el.classList.add('mc-hidden', 'is-hidden');
        el.style.display = 'none';
        el.style.visibility = 'hidden';
        el.style.opacity = '0';
        el.style.pointerEvents = 'none';
    });
    
    console.log('✅ All overlays and modals force hidden');
};

console.log('🔧 Force overlay hide available: forceHideAllOverlays()');

// -------------------------
// 🎥 OBS Virtual Camera Integration
// -------------------------

class OBSMediaManager {
    constructor(liveSessionView) {
        this.liveSessionView = liveSessionView;
        this.currentSource = 'none'; // 'webcam', 'obs', 'screen'
        this.obsWebSocket = null;
        this.obsConnected = false;
    }

    // Get OBS Virtual Camera device
    async getOBSVideoDevice() {
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            
            // Look for OBS Virtual Camera
            const obsCam = devices.find(d => 
                d.kind === "videoinput" && 
                (d.label.toLowerCase().includes("obs") || 
                 d.label.toLowerCase().includes("virtual camera"))
            );

            if (obsCam) {
                console.log('📹 Found OBS Virtual Camera:', obsCam.label);
                return obsCam;
            } else {
                console.warn('📹 OBS Virtual Camera not found. Available devices:', 
                    devices.filter(d => d.kind === "videoinput").map(d => d.label));
                return null;
            }
        } catch (error) {
            console.error('📹 Error enumerating devices:', error);
            return null;
        }
    }

    // Get OBS stream
    async getOBSStream() {
        const device = await this.getOBSVideoDevice();
        if (!device) {
            throw new Error('OBS Virtual Camera not found or not enabled');
        }

        try {
            const stream = await navigator.mediaDevices.getUserMedia({
                video: { 
                    deviceId: { exact: device.deviceId },
                    width: { ideal: 1920, max: 1920 },
                    height: { ideal: 1080, max: 1080 }
                },
                audio: true
            });

            console.log('📹 OBS Virtual Camera stream obtained');
            return stream;
        } catch (error) {
            console.error('📹 Failed to get OBS Virtual Camera stream:', error);
            throw error;
        }
    }

    // Switch video source without breaking viewers
    async switchVideoSource(sourceType) {
        console.log(`🔄 Switching video source to: ${sourceType}`);
        
        let newStream = null;
        
        try {
            switch (sourceType) {
                case 'webcam':
                    newStream = await navigator.mediaDevices.getUserMedia({ 
                        video: true, 
                        audio: true 
                    });
                    break;
                    
                case 'obs':
                    newStream = await this.getOBSStream();
                    break;
                    
                case 'screen':
                    newStream = await navigator.mediaDevices.getDisplayMedia({ 
                        video: true, 
                        audio: true 
                    });
                    break;
                    
                default:
                    throw new Error(`Unknown source type: ${sourceType}`);
            }

            // Replace tracks across all peer connections
            await this.replaceTracksAcrossPeers(newStream);
            
            // Update current stream
            if (this.liveSessionView.localStream) {
                this.liveSessionView.stopStream(this.liveSessionView.localStream);
            }
            
            this.liveSessionView.localStream = newStream;
            this.currentSource = sourceType;
            
            // Update UI
            this.updateSourceUI(sourceType);
            
            // Update status
            updateLiveSessionStatus({ 
                obs: sourceType === 'obs' ? true : window.liveSessionStatus.obs,
                isSharing: sourceType === 'screen' ? true : window.liveSessionStatus.isSharing
            }, `source_switch_${sourceType}`);
            
            console.log(`✅ Successfully switched to ${sourceType}`);
            this.liveSessionView.showNotification(`Switched to ${sourceType}`, 'success');
            
        } catch (error) {
            console.error(`❌ Failed to switch to ${sourceType}:`, error);
            this.liveSessionView.showNotification(`Failed to switch to ${sourceType}: ${error.message}`, 'error');
        }
    }

    // Replace tracks without breaking viewer connections
    async replaceTracksAcrossPeers(newStream) {
        if (!window.liveWebRTC || !window.liveWebRTC.peerConnections) {
            console.warn('⚠️ No peer connections available for track replacement');
            return;
        }

        const peerConnections = window.liveWebRTC.peerConnections;
        const newVideoTrack = newStream.getVideoTracks()[0];
        const newAudioTrack = newStream.getAudioTracks()[0];

        for (const [peerId, pc] of Object.entries(peerConnections)) {
            try {
                // Replace video track
                const videoSender = pc.getSenders().find(s => s.track?.kind === 'video');
                if (videoSender && newVideoTrack) {
                    await videoSender.replaceTrack(newVideoTrack);
                    console.log(`🔄 Replaced video track for peer ${peerId}`);
                }

                // Replace audio track
                const audioSender = pc.getSenders().find(s => s.track?.kind === 'audio');
                if (audioSender && newAudioTrack) {
                    await audioSender.replaceTrack(newAudioTrack);
                    console.log(`🔄 Replaced audio track for peer ${peerId}`);
                }
            } catch (error) {
                console.error(`❌ Failed to replace tracks for peer ${peerId}:`, error);
            }
        }
    }

    // Update UI to reflect current source
    updateSourceUI(sourceType) {
        // Update source buttons
        document.querySelectorAll('.source-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        
        const activeBtn = document.querySelector(`[data-source="${sourceType}"]`);
        if (activeBtn) {
            activeBtn.classList.add('active');
        }

        // Update status display
        const statusElement = document.getElementById('currentSourceStatus');
        if (statusElement) {
            statusElement.textContent = `Current: ${sourceType}`;
        }
    }

    // Connect to OBS WebSocket for automation
    connectOBSWebSocket() {
        try {
            this.obsWebSocket = new WebSocket('ws://localhost:4455');
            
            this.obsWebSocket.onopen = () => {
                console.log('🔌 Connected to OBS WebSocket');
                this.obsConnected = true;
                updateLiveSessionStatus({ obs: true }, 'obs_websocket_connected');
                
                // Authenticate if password is required
                this.obsWebSocket.send(JSON.stringify({
                    'request-type': 'GetAuthRequired'
                }));
            };
            
            this.obsWebSocket.onmessage = (event) => {
                const data = JSON.parse(event.data);
                console.log('🔌 OBS WebSocket message:', data);
                
                // Handle authentication response
                if (data['request-type'] === 'GetAuthRequired') {
                    if (data.authRequired) {
                        console.log('🔌 OBS requires authentication');
                        // You would need to implement password handling here
                    }
                }
            };
            
            this.obsWebSocket.onerror = (error) => {
                console.error('🔌 OBS WebSocket error:', error);
                this.obsConnected = false;
                updateLiveSessionStatus({ obs: false }, 'obs_websocket_error');
            };
            
            this.obsWebSocket.onclose = () => {
                console.log('🔌 OBS WebSocket disconnected');
                this.obsConnected = false;
                updateLiveSessionStatus({ obs: false }, 'obs_websocket_disconnected');
            };
            
        } catch (error) {
            console.error('🔌 Failed to connect to OBS WebSocket:', error);
            this.obsConnected = false;
        }
    }

    // Get current stream quality metrics
    async getStreamQuality() {
        if (!window.liveWebRTC || !window.liveWebRTC.peerConnections) {
            return null;
        }

        const peerConnections = window.liveWebRTC.peerConnections;
        let totalBitrate = 0;
        let totalFramesEncoded = 0;
        let totalPacketsSent = 0;
        let activeConnections = 0;

        for (const [peerId, pc] of Object.entries(peerConnections)) {
            try {
                const stats = await pc.getStats();
                
                stats.forEach(report => {
                    if (report.type === 'outbound-rtp' && report.kind === 'video') {
                        totalBitrate += report.bytesSent || 0;
                        totalFramesEncoded += report.framesEncoded || 0;
                        totalPacketsSent += report.packetsSent || 0;
                        activeConnections++;
                    }
                });
            } catch (error) {
                console.error(`❌ Failed to get stats for peer ${peerId}:`, error);
            }
        }

        return {
            bitrate: totalBitrate,
            framesEncoded: totalFramesEncoded,
            packetsSent: totalPacketsSent,
            activeConnections,
            averageBitrate: activeConnections > 0 ? totalBitrate / activeConnections : 0
        };
    }
}

// Initialize OBS Media Manager when LiveSessionView is ready
if (typeof window.liveSessionView !== 'undefined') {
    window.liveSessionView.obsMediaManager = new OBSMediaManager(window.liveSessionView);
}

console.log('🔧 OBS Media Manager available: window.liveSessionView.obsMediaManager');

// -------------------------

console.log('🔧 Force overlay hide available: forceHideAllOverlays()');

// -------------------------
// Inject keyframes CSS safely
const style = document.createElement('style');
style.textContent = `
@keyframes giftFloat {
    0% {
        transform: translate(-50%, -50%) scale(0.5);
        opacity: 0;
    }
    50% {
        transform: translate(-50%, -50%) scale(1.2);
        opacity: 1;
    }
    100% {
        transform: translate(-50%, -150%) scale(1);
        opacity: 0;
    }
}`;
document.head.appendChild(style);

// -------------------------
// Initialize LiveSessionView globally
// -------------------------
document.addEventListener('DOMContentLoaded', () => {
    window.liveSessionView = new LiveSessionView();

    // Debugging helper
    window.forceScreenShareVisibility = function() {
        if (window.liveSessionView?.forceScreenShareVisibility) {
            return window.liveSessionView.forceScreenShareVisibility();
        } else {
            console.error('❌ LiveSessionView or forceScreenShareVisibility not available');
        }
    };

    console.log('✅ LiveSessionView initialized with giftFloat animation CSS');
});
