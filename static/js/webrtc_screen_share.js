/**
 * WebRTC Screen Sharing Implementation
 * Enables real-time screen sharing across multiple machines
 */

console.log('📦 WebRTC screen share script loading...');

// Prevent duplicate class definition
if (typeof window.WebRTCScreenShare !== 'undefined') {
    console.log('📦 WebRTC Screen Share already loaded, skipping duplicate');
    // Don't use return here - just exit the if block
} else {
    // Continue with class definition
    console.log('📦 WebRTC Screen Share loading for first time...');
}

class WebRTCScreenShare {
    constructor(liveSessionView) {
        console.log('🎥 WebRTCScreenShare constructor called');
        this.liveSessionView = liveSessionView;
        this.localStream = null;
        this.remoteStreams = new Map();
        this.peerConnections = new Map();
        this.roomId = null;
        this.userId = null;
        this.isSharing = false;
        this.isInitiator = false;
        
        // Add flags to prevent duplicate handler registration
        this._handlersRegistered = false;
        this._connectListenerRegistered = false;
        
        // Queue for ICE candidates that arrive before peer connections are ready
        this.pendingIceCandidates = new Map();
        
        // Queue for viewer requests that arrive before screen share is active
        this.pendingViewerRequests = new Map(); // viewer_sid => {session_id, timestamp}
        
        // STUN/TURN servers for NAT traversal
        this.iceServers = [
            { urls: 'stun:stun.l.google.com:19302' },
            { urls: 'stun:stun1.l.google.com:19302' },
            { urls: 'stun:stun2.l.google.com:19302' },
            { urls: 'stun:stun3.l.google.com:19302' },
            { urls: 'stun:stun4.l.google.com:19302' }
        ];
        
        // Don't initialize handlers immediately - wait for socket
        console.log('🔧 WebRTC Screen Share created, waiting for socket connection...');
    }
    
    setSocket(socket) {
        console.log('🔧 Socket injected into WebRTC Screen Share');
        this.liveSessionView.socket = socket;
        this.initializeEventHandlers();
    }
    
    // Socket-level guard to prevent duplicate handlers across instances
    static bindSocketHandlersOnce(socket) {
        if (!socket || !socket.on) return;
        
        const SCREENSHARE_HANDLERS_FLAG = '__screenShareHandlersBound';
        if (socket[SCREENSHARE_HANDLERS_FLAG]) {
            console.log('✅ ScreenShare socket handlers already bound; skipping.');
            return;
        }
        socket[SCREENSHARE_HANDLERS_FLAG] = true;
        console.log('🔧 Binding ScreenShare socket handlers for the first time...');
        
        // Define the handlers once
        const handlers = {
            'webrtc-offer': (data) => {
                console.log('🔔 === WEBRTC OFFER RECEIVED ===:', data);
                // Find the active WebRTC instance and handle the offer
                const instances = window._activeWebRTCInstances || [];
                instances.forEach(instance => {
                    if (instance.handleOffer) instance.handleOffer(data);
                });
            },
            'webrtc-answer': (data) => {
                console.log('🔔 === WEBRTC ANSWER RECEIVED ===:', data);
                const instances = window._activeWebRTCInstances || [];
                instances.forEach(instance => {
                    if (instance.handleAnswer) instance.handleAnswer(data);
                });
            },
            'webrtc-ice': (data) => {
                console.log('🔔 === WEBRTC ICE CANDIDATE RECEIVED ===:', data);
                const instances = window._activeWebRTCInstances || [];
                instances.forEach(instance => {
                    if (instance.handleIceCandidate) instance.handleIceCandidate(data);
                });
            },
            'webrtc-screen-share-started': (data) => {
                console.log('🔔 === WEBRTC SCREEN SHARE STARTED RECEIVED ===:', data);
                const instances = window._activeWebRTCInstances || [];
                instances.forEach(instance => {
                    if (instance.handleScreenShareStarted) instance.handleScreenShareStarted(data);
                });
            },
            'webrtc-screen-share-stopped': (data) => {
                console.log('🔔 === WEBRTC SCREEN SHARE STOPPED RECEIVED ===:', data);
                const instances = window._activeWebRTCInstances || [];
                instances.forEach(instance => {
                    if (instance.handleScreenShareStopped) instance.handleScreenShareStopped(data);
                });
            }
        };
        
        // Unbind any existing handlers to prevent duplicates
        Object.keys(handlers).forEach(event => {
            socket.off(event);
        });
        
        // Bind each handler once
        Object.entries(handlers).forEach(([event, handler]) => {
            socket.on(event, handler);
        });
        
        // Add general event listener
        socket.onAny((eventName, ...args) => {
            if (eventName.includes('webrtc') || eventName.includes('screen')) {
                console.log(`🔔 === ANY WEBRTC EVENT === ${eventName}:`, args);
            }
        });
    }
    
    initializeEventHandlers() {
        console.log('🔧 Initializing WebRTC event handlers...');
        console.log('🔧 Socket available:', !!this.liveSessionView.socket);
        console.log('🔧 Socket connected:', this.liveSessionView.socket?.connected);
        console.log('🔧 Socket ID:', this.liveSessionView.socket?.id);
        console.log('🔧 Socket namespace:', this.liveSessionView.socket?.nsp);
        
        if (!this.liveSessionView.socket) {
            console.error('❌ Socket not available - cannot init handlers');
            return;
        }

        // Add this instance to the global tracking array
        if (!window._activeWebRTCInstances) {
            window._activeWebRTCInstances = [];
        }
        if (!window._activeWebRTCInstances.includes(this)) {
            window._activeWebRTCInstances.push(this);
            console.log('🔧 Added WebRTC instance to tracking. Total instances:', window._activeWebRTCInstances.length);
        }

        // Use socket-level binding to prevent duplicates
        WebRTCScreenShare.bindSocketHandlersOnce(this.liveSessionView.socket);
        
        if (!this.liveSessionView.socket.connected) {
            console.warn('⚠️ Socket not connected yet - deferring until connect');
            if (!this._connectListenerRegistered) {
                this._connectListenerRegistered = true;
                this.liveSessionView.socket.once('connect', () => {
                    console.log('🔧 Socket connected, WebRTC handlers ready...');
                    this._connectListenerRegistered = false;
                });
            }
            return;
        }
        
        console.log('✅ WebRTC event handlers initialized successfully');
        
        // Add timestamps to socket events for debugging
        const ts = () => new Date().toISOString();
        this.liveSessionView.socket.on('connect', () => console.log(ts(), '🔌 Socket connected'));
        this.liveSessionView.socket.on('disconnect', (reason) => console.log(ts(), '🔌 Socket disconnected:', reason));
        this.liveSessionView.socket.io.on('reconnect_attempt', (n) => console.log(ts(), '🔄 Socket reconnect attempt:', n));
    }
    
        
    // Re-initialize event handlers when socket connects
    reinitializeEventHandlers() {
        console.log('🔄 Re-initializing WebRTC event handlers...');
        console.log('🔄 Resetting handlers registered flag');
        this._handlersRegistered = false;
        this._connectListenerRegistered = false;
        this.initializeEventHandlers();
    }
    
    async startScreenShare() {
        // Prevent duplicate capture attempts
        if (this.isStartingCapture) {
            console.warn('⚠️ [ScreenShare] Capture already starting, ignoring duplicate request');
            return;
        }
        
        // Reuse existing stream if still active
        if (this.localStream && this.localStream.active) {
            console.log('✅ [ScreenShare] Reusing existing active stream');
            this.isSharing = true;
            return;
        }
        
        this.isStartingCapture = true;
        
        try {
            console.log('🎥 Starting WebRTC screen share...');
            
            // Set sharing flag early so delegation works
            this.isSharing = true;
            this.isInitiator = true;
            
            // Update shared status object for automation panel
            if (window.liveSessionStatus) {
                window.liveSessionStatus.isSharing = true;
                window.liveSessionStatus.obs = true;
                console.log('🤖 [ScreenShare] Updated shared status - isSharing = true, obs = true');
            }
            
            // Initialize roomId and userId
            this.roomId = `live:${this.liveSessionView.sessionId}`;
            this.userId = this.liveSessionView.socket?.id || null;
            
            console.log('[ScreenShare] Initialized session:', { roomId: this.roomId, userId: this.userId });
            
            // Get screen share stream
            console.log('🖥️ [Host] Starting getDisplayMedia capture...');
            
            let displayStream;
            try {
                // First try with audio (may fail for DRM content like YouTube)
                displayStream = await navigator.mediaDevices.getDisplayMedia({
                    video: {
                        frameRate: { ideal: 30, max: 60 },
                        width: { ideal: 1920 },
                        height: { ideal: 1080 },
                        cursor: 'always',
                        displaySurface: 'monitor'
                    },
                    audio: true
                });
                console.log('🖥️ [Host] ✅ Captured screen with audio');
                
                // Debug the captured track immediately
                const screenTrack = displayStream.getVideoTracks()[0];
                if (screenTrack) {
                    debugTrack(screenTrack, 'hostScreenTrack');
                }
                
                // Log audio track details
                const audioTracks = displayStream.getAudioTracks();
                console.log('🎤 [Host] Audio tracks captured:', audioTracks.length);
                
                // Check browser audio support
                const userAgent = navigator.userAgent;
                const isChrome = userAgent.includes('Chrome');
                const isFirefox = userAgent.includes('Firefox');
                const isBrave = userAgent.includes('Brave');
                
                console.log('🎤 [Host] Browser audio support check:', {
                    userAgent: userAgent,
                    isChrome: isChrome,
                    isFirefox: isFirefox,
                    isBrave: isBrave,
                    supportsTabAudio: isChrome || isFirefox,
                    currentAudioTracks: audioTracks.length
                });
                
                if (audioTracks.length === 0) {
                    console.warn('🎤 [Host] ⚠️ NO AUDIO TRACKS FOUND - this is the issue!');
                    console.log('🎤 [Host] Stream details:', {
                        id: displayStream.id,
                        active: displayStream.active,
                        tracks: displayStream.getTracks().map(t => ({
                            kind: t.kind,
                            label: t.label,
                            enabled: t.enabled,
                            muted: t.muted,
                            readyState: t.readyState
                        }))
                    });
                    
                    if (isBrave) {
                        console.error('🎤 [Host] ❌ Brave browser detected - audio capture may not work');
                        console.log('🎤 [Host] Solution: Use Chrome or Firefox for audio capture');
                        console.log('🎤 [Host] Workaround: Share entire screen instead of tab');
                    }
                    
                    if (isChrome) {
                        console.error('🎤 [Host] ❌ Chrome audio capture failed');
                        console.log('🎤 [Host] Check: Did you check "Share audio" checkbox in Chrome?');
                        console.log('🎤 [Host] Check: Are you sharing a tab with audio content?');
                    }
                } else {
                    audioTracks.forEach((track, index) => {
                        console.log(`🎤 [Host] Audio track ${index}:`, {
                            id: track.id,
                            label: track.label,
                            enabled: track.enabled,
                            muted: track.muted,
                            readyState: track.readyState,
                            settings: track.getSettings ? track.getSettings() : 'N/A'
                        });
                    });
                }
            } catch (audioError) {
                console.warn('🖥️ [Host] ⚠️ Audio capture failed, trying video-only:', audioError);
                
                // Fallback to video-only capture
                displayStream = await navigator.mediaDevices.getDisplayMedia({
                    video: {
                        frameRate: { ideal: 30, max: 60 },
                        width: { ideal: 1920 },
                        height: { ideal: 1080 },
                        cursor: 'always',
                        displaySurface: 'monitor'
                    },
                    audio: false
                });
                
                // Try to get system audio separately
                try {
                    const systemAudio = await navigator.mediaDevices.getUserMedia({
                        audio: {
                            echoCancellation: false,
                            noiseSuppression: false,
                            autoGainControl: false
                        }
                    });
                    
                    // Add system audio track to the display stream
                    systemAudio.getAudioTracks().forEach(track => {
                        displayStream.addTrack(track);
                        console.log('🎤 [Host] ✅ Added system audio track:', {
                            id: track.id,
                            label: track.label,
                            enabled: track.enabled,
                            muted: track.muted,
                            readyState: track.readyState
                        });
                    });
                    
                    console.log('🖥️ [Host] ✅ Added system audio track to screen share');
                    
                    // Verify audio was actually added
                    const finalAudioTracks = displayStream.getAudioTracks();
                    console.log('🎤 [Host] Final audio tracks after system audio:', finalAudioTracks.length);
                    if (finalAudioTracks.length > 0) {
                        finalAudioTracks.forEach((track, index) => {
                            console.log(`🎤 [Host] Final audio track ${index}:`, {
                                id: track.id,
                                label: track.label,
                                enabled: track.enabled,
                                muted: track.muted,
                                readyState: track.readyState
                            });
                        });
                    } else {
                        console.warn('🎤 [Host] ⚠️ System audio addition failed - no audio tracks in stream');
                    }
                } catch (systemAudioError) {
                    console.warn('🖥️ [Host] ⚠️ System audio also failed, using video-only:', systemAudioError);
                }
            }
            
            // Extract screen video and audio tracks
            const screenVideoTrack = displayStream.getVideoTracks()[0];
            const screenAudioTrack = displayStream.getAudioTracks()[0] || null;
            
            // Get microphone audio as fallback
            const micAudioTrack = this.liveSessionView?.localStream?.getAudioTracks?.()[0] || 
                              this.microphoneStream?.getAudioTracks?.()[0] || 
                              null;
            
            console.log('🖥️ [Host] AUDIO SOURCE ANALYSIS:', {
                screenVideoTrack: !!screenVideoTrack,
                screenAudioTrack: !!screenAudioTrack,
                micAudioTrack: !!micAudioTrack,
                screenAudioLabel: screenAudioTrack?.label || 'none',
                micAudioLabel: micAudioTrack?.label || 'none'
            });
            
            // Build outbound tracks with proper audio fallback and mixing
            const outboundTracks = [];
            
            // Add video track if valid
            if (screenVideoTrack && screenVideoTrack instanceof MediaStreamTrack) {
                outboundTracks.push(screenVideoTrack);
                console.log('🖥️ [Host] ✅ Added video track:', screenVideoTrack.label);
            } else {
                console.error('🖥️ [Host] ❌ Invalid or missing video track');
            }
            
            let finalAudioTrack = null;
            
            if (screenAudioTrack && micAudioTrack) {
                console.log('🎤 [Host] ✅ Mixing screen and microphone audio tracks');
                
                // Create mixed audio track using Web Audio API
                try {
                    finalAudioTrack = await this.createMixedAudioTrack(screenAudioTrack, micAudioTrack);
                    if (finalAudioTrack && finalAudioTrack instanceof MediaStreamTrack) {
                        outboundTracks.push(finalAudioTrack);
                        console.log('🎤 [Host] ✅ Added mixed audio track');
                    } else {
                        console.error('🎤 [Host] ❌ Invalid mixed audio track, falling back to screen audio');
                        finalAudioTrack = screenAudioTrack;
                        if (finalAudioTrack && finalAudioTrack instanceof MediaStreamTrack) {
                            outboundTracks.push(finalAudioTrack);
                        }
                    }
                } catch (mixError) {
                    console.warn('🎤 [Host] Audio mixing failed, using screen audio only:', mixError);
                    finalAudioTrack = screenAudioTrack;
                    if (finalAudioTrack && finalAudioTrack instanceof MediaStreamTrack) {
                        outboundTracks.push(finalAudioTrack);
                    }
                }
            } else if (screenAudioTrack) {
                console.log('🎤 [Host] ✅ Using screen-share audio track:', screenAudioTrack.label);
                finalAudioTrack = screenAudioTrack;
                if (finalAudioTrack && finalAudioTrack instanceof MediaStreamTrack) {
                    outboundTracks.push(finalAudioTrack);
                }
            } else if (micAudioTrack) {
                console.warn('🎤 [Host] ⚠️ No audio tracks in screen stream; falling back to microphone audio.');
                finalAudioTrack = micAudioTrack;
                if (finalAudioTrack && finalAudioTrack instanceof MediaStreamTrack) {
                    outboundTracks.push(finalAudioTrack);
                }
            } else {
                console.error('🎤 [Host] ❌ CRITICAL: No audio sources available at all!');
            }
            
            // Create combined stream for WebRTC
            const combinedStream = new MediaStream(outboundTracks);
            this.localStream = combinedStream;
            
            const videoTracks = this.localStream.getVideoTracks();
            const audioTracks = this.localStream.getAudioTracks();
            
            console.log('🖥️ [Host] FINAL TRACK COUNTS:', {
                videoTracks: videoTracks.length,
                audioTracks: audioTracks.length,
                totalTracks: this.localStream.getTracks().length,
                hasVideo: videoTracks.length > 0,
                hasAudio: audioTracks.length > 0,
                audioSources: {
                    screen: !!screenAudioTrack,
                    mic: !!micAudioTrack
                }
            });
            
            // Only critical if NO audio sources available at all
            if (!screenAudioTrack && !micAudioTrack) {
                console.error('🎤 [Host] ❌ CRITICAL: No audio sources available - viewer will receive no audio!');
                console.log('🎤 [Host] Solutions:');
                console.log('🎤 [Host] 1. Check microphone permissions');
                console.log('🎤 [Host] 2. Try Chrome tab sharing with "Share audio" checkbox');
                console.log('🎤 [Host] 3. Try Firefox with "Share audio" option');
            }
            
            // Enhanced host capture diagnostics
            console.log('🎬 [Host] CAPTURE STREAM ANALYSIS:', {
                streamId: this.localStream.id,
                active: this.localStream.active,
                tracks: this.localStream.getTracks().map(t => ({
                    kind: t.kind,
                    id: t.id,
                    label: t.label,
                    enabled: t.enabled,
                    muted: t.muted,
                    readyState: t.readyState,
                    settings: t.getSettings ? t.getSettings() : 'N/A'
                }))
            });
            
            // Create local preview to test content
            const previewCanvas = document.createElement('canvas');
            const previewVideo = document.createElement('video');
            previewVideo.srcObject = this.localStream;
            previewVideo.muted = true;
            previewVideo.autoplay = true;
            previewVideo.playsInline = true;
            
            console.log('🖼️ [Host] Setting up local preview...');
            
            // Wait for preview to load then analyze
            previewVideo.onloadedmetadata = () => {
                console.log('🖼️ [Host] Preview metadata loaded:', {
                    videoWidth: previewVideo.videoWidth,
                    videoHeight: previewVideo.videoHeight,
                    readyState: previewVideo.readyState
                });
                
                previewVideo.play().then(() => {
                    console.log('🖼️ [Host] Preview playing, analyzing frames...');
                    
                    // CRITICAL: Set flags BEFORE processing queued viewers
                    this.localStream = combinedStream;
                    this.isSharing = true;
                    
                    // Add screen share audio to audio mixer if available
                    if (window.audioMixerManager && screenAudioTrack) {
                        // Create a stream with just the screen audio for the mixer
                        const screenAudioStream = new MediaStream([screenAudioTrack]);
                        window.audioMixerManager.addAudioSource('screen_share', screenAudioStream);
                        console.log('🎵 Screen share audio added to audio mixer');
                    }
                    
                    console.log('🎬 [Host] Screen share state ACTIVATED', {
                        isSharing: this.isSharing,
                        streamId: this.localStream.id,
                        trackCount: this.localStream.getTracks().length,
                        queuedViewers: this.pendingViewerRequests.size
                    });
                    
                    // Process queued viewers IMMEDIATELY
                    this.processQueuedViewerRequests();
                    
                    // CRITICAL: Notify automation panel that screen share started
                    this.notifyScreenShareStarted();
                    
                    // Take snapshot after 1.5 seconds
                    setTimeout(() => {
                        previewCanvas.width = previewVideo.videoWidth;
                        previewCanvas.height = previewVideo.videoHeight;
                        const ctx = previewCanvas.getContext('2d');
                        
                        try {
                            ctx.drawImage(previewVideo, 0, 0);
                            
                            // Sample center pixel for quick analysis
                            const centerPixel = ctx.getImageData(
                                previewCanvas.width / 2, 
                                previewCanvas.height / 2, 
                                1, 1
                            ).data;
                            
                            console.log('🖼️ [Host] PREVIEW CENTER PIXEL:', {
                                rgba: `[${centerPixel.slice(0, 3).join(',')}]`,
                                isBlack: centerPixel[0] < 10 && centerPixel[1] < 10 && centerPixel[2] < 10,
                                currentTime: previewVideo.currentTime,
                                paused: previewVideo.paused
                            });
                        } catch (error) {
                            console.error('🖼️ [Host] Preview analysis failed:', error);
                        }
                    }, 1500);
                }).catch(err => {
                    console.warn('🖼️ [Host] Preview play failed:', err);
                });
            };
            
            // Add local stream to local video element for host self-view
            const localVideo = document.getElementById('localScreenShareVideo');
            
            if (localVideo) {
                console.log('🖥️ [Host] Setting up host self-view video element');
                localVideo.srcObject = combinedStream;
                localVideo.style.display = 'block';
                localVideo.style.visibility = 'visible';
                localVideo.style.opacity = '1';
                
                // Make sure the container is visible
                const container = localVideo.closest('.video-container');
                if (container) {
                    container.style.display = 'block';
                    container.style.visibility = 'visible';
                    container.style.opacity = '1';
                    container.classList.add('host-sharing');
                    console.log('🖥️ [Host] Host local video container made visible with host-sharing class');
                }
                
                console.log('✅ [Host] Host self-view video element set up successfully');
            } else {
                console.warn('⚠️ [Host] Could not find localScreenShareVideo element for host self-view');
            }
            
            // Add display track lifecycle monitoring
            try {
                const displayTrack = this.localStream.getVideoTracks()[0];
                if (displayTrack) {
                    console.log('HOST display track initial', {
                        id: displayTrack.id,
                        kind: displayTrack.kind,
                        label: displayTrack.label,
                        enabled: displayTrack.enabled,
                        muted: displayTrack.muted,
                        readyState: displayTrack.readyState
                    });
                    
                    displayTrack.onmute = () => {
                        console.warn('HOST display track muted', {
                            id: displayTrack.id,
                            enabled: displayTrack.enabled,
                            muted: displayTrack.muted,
                            readyState: displayTrack.readyState
                        });
                    };
                    
                    displayTrack.onunmute = () => {
                        console.log('HOST display track unmuted', {
                            id: displayTrack.id,
                            enabled: displayTrack.enabled,
                            muted: displayTrack.muted,
                            readyState: displayTrack.readyState
                        });
                    };
                    
                    displayTrack.onended = () => {
                        console.warn('HOST display track ended', {
                            id: displayTrack.id,
                            enabled: displayTrack.enabled,
                            muted: displayTrack.muted,
                            readyState: displayTrack.readyState
                        });
                    };
                }
            } catch (error) {
                console.error('❌ Error setting up track monitoring:', error);
            }
        } catch (error) {
            console.error('❌ Error starting screen share:', error);
            
            // Specific error handling for CSP and permission issues
            let errorMessage = 'Failed to start screen sharing';
            let errorDetails = '';
            
            if (error.name === 'NotAllowedError') {
                if (error.message.includes('Permission denied') || error.message.includes('not allowed')) {
                    errorMessage = 'Screen sharing blocked by Content Security Policy';
                    errorDetails = 'The browser\'s security policies are preventing screen sharing. This may be due to CSP restrictions.';
                    
                    // Check if this might be CSP related
                    console.warn('🔒 CSP Restriction detected - checking Content-Security-Policy headers');
                    
                    // Try to detect CSP issues
                    const cspMeta = document.querySelector('meta[http-equiv="Content-Security-Policy"]');
                    if (cspMeta) {
                        console.warn('🔒 Found CSP meta tag:', cspMeta.content);
                        errorDetails += ' CSP meta tag found in HTML.';
                    }
                    
                    // Suggest the test page
                    errorDetails += ' Try visiting /screen-share-test to diagnose the issue.';
                } else {
                    errorMessage = 'Screen sharing permission denied';
                    errorDetails = 'You denied the screen sharing permission. Please try again and allow access when prompted.';
                }
            } else if (error.name === 'NotSupportedError') {
                errorMessage = 'Screen sharing not supported';
                errorDetails = 'Your browser or environment does not support screen sharing. Try using Chrome, Firefox, or Edge.';
            } else if (error.name === 'SecurityError') {
                errorMessage = 'Security restriction detected';
                errorDetails = 'A security policy is preventing screen sharing. This may be related to Content Security Policy or browser security settings.';
            } else if (error.name === 'TypeError' && error.message.includes('getDisplayMedia')) {
                errorMessage = 'Screen sharing API unavailable';
                errorDetails = 'The getDisplayMedia API is not available. This may be due to browser security policies or CSP restrictions.';
            }
            
            // Show detailed error message
            this.liveSessionView.showNotification(errorMessage, 'error');
            
            if (errorDetails) {
                console.error('🔒 Detailed error information:', errorDetails);
                // Show additional details in console for debugging
                setTimeout(() => {
                    console.log('💡 Debugging suggestions:');
                    console.log('1. Visit /screen-share-test to test permissions');
                    console.log('2. Check browser console for CSP violations');
                    console.log('3. Ensure HTTPS is being used');
                    console.log('4. Check if browser extensions are blocking screen share');
                }, 1000);
            }
        } finally {
            this.isStartingCapture = false;
        }
    }
    
    async rebindAfterReconnect() {
        if (!this.localStream) {
            console.warn('[ScreenShare] No existing localStream to rebind');
            return;
        }

        const track = this.localStream.getVideoTracks()[0];
        if (!track || track.readyState !== 'live') {
            console.warn('[ScreenShare] Existing display track is not live');
            return;
        }

        this.isSharing = true;
        window.liveSessionStatus.isSharing = true;
        window.liveSessionStatus.obs = true;

        console.log('[ScreenShare] Rebound live display stream after reconnect', {
            trackId: track.id,
            readyState: track.readyState,
            muted: track.muted
        });
    }
    
    // NEW: Run diagnostics on already-active screen share
    async runDiagnosticsOnActiveShare() {
        if (!this.localStream) {
            console.warn('🔍 [Host] No active stream to diagnose');
            return;
        }
        
        console.log('🔍 [Host] Running diagnostics on active screen share...');
        
        // Immediate stream analysis
        console.log('🖥️ [Host] ACTIVE STREAM ANALYSIS:', {
            streamId: this.localStream.id,
            active: this.localStream.active,
            tracks: this.localStream.getTracks().map(t => ({
                kind: t.kind,
                id: t.id,
                label: t.label,
                enabled: t.enabled,
                muted: t.muted,
                readyState: t.readyState
            }))
        });
        
        // Track counts
        const videoTracks = this.localStream.getVideoTracks();
        const audioTracks = this.localStream.getAudioTracks();
        
        console.log('🖥️ [Host] ACTIVE TRACK COUNTS:', {
            videoTracks: videoTracks.length,
            audioTracks: audioTracks.length,
            totalTracks: this.localStream.getTracks().length,
            hasVideo: videoTracks.length > 0,
            hasAudio: audioTracks.length > 0
        });
        
        // Quick content check
        if (videoTracks.length > 0) {
            const tempVideo = document.createElement('video');
            tempVideo.srcObject = this.localStream;
            tempVideo.muted = true;
            tempVideo.autoplay = true;
            tempVideo.playsInline = true;
            
            tempVideo.onloadedmetadata = () => {
                tempVideo.play().then(() => {
                    setTimeout(() => {
                        const canvas = document.createElement('canvas');
                        canvas.width = tempVideo.videoWidth;
                        canvas.height = tempVideo.videoHeight;
                        const ctx = canvas.getContext('2d');
                        
                        try {
                            ctx.drawImage(tempVideo, 0, 0);
                            const centerPixel = ctx.getImageData(
                                canvas.width / 2, 
                                canvas.height / 2, 
                                1, 1
                            ).data;
                            
                            console.log('🎬 [Host] QUICK CONTENT CHECK:', {
                                trackLabel: videoTracks[0].label,
                                centerPixel: `[${centerPixel.slice(0, 3).join(',')}]`,
                                isBlack: centerPixel[0] < 10 && centerPixel[1] < 10 && centerPixel[2] < 10,
                                videoWidth: tempVideo.videoWidth,
                                videoHeight: tempVideo.videoHeight,
                                currentTime: tempVideo.currentTime,
                                isProtectedContent: videoTracks[0].label.toLowerCase().includes('youtube') || 
                                                   videoTracks[0].label.toLowerCase().includes('netflix') ||
                                                   videoTracks[0].label.toLowerCase().includes('streaming') ||
                                                   videoTracks[0].label.toLowerCase().includes('brave'),
                                recommendation: this.getProtectedContentRecommendation(videoTracks[0].label)
                            });
                        } catch (error) {
                            console.warn('🔍 [Host] Active content check failed:', error);
                        }
                    }, 1000);
                }).catch(err => {
                    console.warn('🔍 [Host] Active temp preview play failed:', err);
                });
            };
        }
    }
    
    getProtectedContentRecommendation(trackLabel) {
        const label = trackLabel.toLowerCase();
        
        if (label.includes('youtube') || label.includes('netflix') || label.includes('streaming')) {
            return {
                issue: 'Protected video content detected',
                solutions: [
                    'Share entire screen instead of browser tab',
                    'Use Chrome/Firefox instead of Brave',
                    'Disable hardware acceleration in browser',
                    'Share a plain webpage or desktop app instead',
                    'Try sharing a different browser window'
                ],
                explanation: 'Protected/accelerated video surfaces often transmit as black frames via WebRTC'
            };
        }
        
        return {
            issue: 'Unknown capture issue',
            solutions: ['Try sharing entire screen', 'Test different capture source'],
            explanation: 'General capture troubleshooting'
        };
    }
    
    async stopScreenShare() {
        try {
            console.log('🛑 Stopping WebRTC screen share...');
            
            // Stop local stream
            if (this.localStream) {
                this.localStream.getTracks().forEach(track => track.stop());
                this.localStream = null;
            }
            
            // Close all peer connections
            this.peerConnections.forEach(pc => {
                pc.close();
            });
            this.peerConnections.clear();
            
            // Hide local video
            const localVideo = document.getElementById('localScreenShareVideo');
            if (localVideo) {
                localVideo.style.display = 'none';
                localVideo.srcObject = null;
            }
            
            // Clear remote videos
            this.remoteStreams.forEach((stream, userId) => {
                const video = document.getElementById(`remoteScreenShare_${userId}`);
                if (video) {
                    video.style.display = 'none';
                    video.srcObject = null;
                }
            });
            this.remoteStreams.clear();
            
            this.isSharing = false;
            this.isInitiator = false;
            
            // Update shared status object for automation panel
            if (window.liveSessionStatus) {
                window.liveSessionStatus.isSharing = false;
                window.liveSessionStatus.obs = false;
                console.log('🤖 [ScreenShare] Updated shared status - isSharing = false, obs = false');
            }
            
            // Remove from audio mixer if available
            if (window.audioMixerManager) {
                window.audioMixerManager.removeAudioSource('screen_share');
                console.log('🎵 Screen share audio removed from audio mixer');
            }
            
            // Notify room that screen sharing stopped
            this.notifyScreenShareStopped();
            
            console.log('✅ WebRTC screen share stopped');

            this.liveSessionView.showNotification('Screen sharing stopped', 'info');
            
        } catch (error) {
            console.error("❌ Error stopping screen share:", error);
        }

    }
    
    async createPeerConnection(remoteUserId) {
        try {
            console.log(`🔗 Creating peer connection with user ${remoteUserId}`);
            console.log(`🔗 Local stream available:`, !!this.localStream);
            console.log(`🔗 Is initiator:`, this.isInitiator);
            
            const pc = new RTCPeerConnection({
                iceServers: this.iceServers
            });
            
            // Add local stream to peer connection
            if (this.localStream) {
                console.log(`🔗 Adding local stream tracks to peer connection...`);
                console.log(`🔗 Local stream tracks:`, this.localStream.getTracks());
                
                this.localStream.getTracks().forEach(track => {
                    pc.addTrack(track, this.localStream);
                });
                
                // Apply sender parameters for optimal FPS and bitrate
                setTimeout(() => {
                    const senders = pc.getSenders();
                    senders.forEach(sender => {
                        if (sender.track && sender.track.kind === 'video') {
                            const params = sender.getParameters();
                            if (!params.encodings) {
                                params.encodings = [{}];
                            }
                            
                            // Enforce 30 FPS and appropriate bitrate
                            params.encodings[0].maxFramerate = 30;
                            params.encodings[0].maxBitrate = 4000000; // 4 Mbps for screen share
                            params.encodings[0].priority = 'high';
                            
                            sender.setParameters(params).then(() => {
                                console.log('🎬 [Host] ✅ Applied video sender parameters:', {
                                    maxFramerate: 30,
                                    maxBitrate: 4000000,
                                    trackLabel: sender.track.label
                                });
                            }).catch(err => {
                                console.warn('⚠️ [Host] Failed to set sender parameters:', err);
                            });
                        }
                    });
                }, 1000); // Wait a bit for tracks to be fully established
                
                console.log(`🔗 Tracks added successfully`);
            } else {
                console.error(`❌ No local stream available to add to peer connection`);
            }
            
            // Handle ICE candidates
            pc.onicecandidate = (event) => {
                if (event.candidate) {
                    this.sendIceCandidate(remoteUserId, event.candidate);
                }
            };
            
            // Handle remote streams
            pc.ontrack = (event) => {
                console.log(`📺 Received remote stream from ${remoteUserId}`);
                this.handleRemoteStream(remoteUserId, event.streams[0]);
            };
            
            // Handle connection state changes
            pc.onconnectionstatechange = () => {
                console.log(`🔗 Connection state with ${remoteUserId}: ${pc.connectionState}`);
            };
            
            this.peerConnections.set(remoteUserId, pc);
            
            // If initiator, create and send offer
            if (this.isInitiator && this.localStream) {
                console.log(`🔗 Creating offer for ${remoteUserId}...`);
                const offer = await pc.createOffer();
                console.log(`✅ Offer created:`, offer.type);
                await pc.setLocalDescription(offer);
                console.log(`✅ Local description set`);
                console.log(`📤 Sending offer to ${remoteUserId}...`);
                this.sendOffer(remoteUserId, offer);
            } else {
                console.log(`🔗 Not creating offer - isInitiator: ${this.isInitiator}, localStream: ${!!this.localStream}`);
            }
            
        } catch (error) {
            console.error(`❌ Error creating peer connection with ${remoteUserId}:`, error);
        }
    }
    
    async handleOffer(data) {
        try {
            console.log(`📨 Received offer from ${data.fromUserId}`);
            console.log(`📨 Offer data:`, data);
            
            let pc = this.peerConnections.get(data.fromUserId);
            if (!pc) {
                console.log(`🔗 Creating new peer connection for ${data.fromUserId}`);
                await this.createPeerConnection(data.fromUserId);
                pc = this.peerConnections.get(data.fromUserId);
            } else {
                console.log(`🔗 Using existing peer connection for ${data.fromUserId}`);
            }
            
            console.log(`📨 Setting remote description...`);
            await pc.setRemoteDescription(new RTCSessionDescription(data.offer));
            console.log(`✅ Remote description set successfully`);
            
            // Always create answer if we're not the initiator of this offer
            if (!this.isInitiator || data.fromUserId !== this.liveSessionView.getCurrentUserId()) {
                console.log(`📨 Creating answer (we're a viewer)...`);
                // We're not sharing, but we need to create an answer
                const answer = await pc.createAnswer();
                await pc.setLocalDescription(answer);
                console.log(`✅ Answer created and set locally`);
                console.log(`📤 Sending answer to ${data.fromUserId}`);
                this.sendAnswer(data.fromUserId, answer);
            } else {
                console.log(`📨 We're the sharer, not creating answer`);
            }
            
        } catch (error) {
            console.error('❌ Error handling offer:', error);
        }
    }
    
    async handleAnswer(data) {
        try {
            // Extract viewer SID from multiple possible field names
            const fromSid = data?.fromSid || data?.viewer_sid || data?.from || data?.senderSid || data?.sid;
            
            console.log(`📨 Received answer from ${fromSid}`);
            console.log(`📨 Answer data:`, data);
            
            if (!fromSid) {
                console.error("❌ Answer missing fromSid. Cannot route answer.");
                return;
            }
            
            const pc = this.peerConnections.get(fromSid);
            if (pc) {
                console.log(`📨 Setting remote description from answer...`);
                console.log(`📊 PC state before setRemoteDescription: ${pc.signalingState}`);
                
                // If already stable and remoteDescription exists, ignore duplicates
                if (pc.signalingState === 'stable' && pc.remoteDescription) {
                    console.warn(`⚠️ [ScreenShare] Duplicate answer ignored for ${fromSid}`);
                    return;
                }
                
                // Only valid transition for answer: have-local-offer -> stable
                if (pc.signalingState !== 'have-local-offer') {
                    console.warn(`⚠️ [ScreenShare] Unexpected signalingState for answer ${fromSid}: ${pc.signalingState}`);
                    return;
                }
                
                await pc.setRemoteDescription(new RTCSessionDescription(data.answer));
                console.log(`✅ Remote description set from answer for ${fromSid}`);
                console.log(`📊 PC state after setRemoteDescription: ${pc.signalingState}`);
            } else {
                console.error(`❌ No peer connection found for ${fromSid}`);
                console.error("📊 Available peer connections:", 
                    this.peerConnections instanceof Map ? Array.from(this.peerConnections.keys()) : Object.keys(this.peerConnections || {})
                );
            }
            
        } catch (error) {
            console.error('❌ Error handling answer:', error);
        }
    }
    
    async handleIceCandidate(data) {
        try {
            // Extract sender SID from multiple possible field names
            const fromSid = data?.fromSid || data?.viewer_sid || data?.from || data?.senderSid || data?.sid;
            
            console.log(`📨 Received ICE candidate from ${fromSid}`);
            
            if (!fromSid) {
                console.error("❌ ICE candidate missing fromSid. Cannot route.");
                return;
            }
            
            const pc = this.peerConnections.get(fromSid);
            if (pc) {
                await pc.addIceCandidate(new RTCIceCandidate(data.candidate));
                console.log(`✅ Added ICE candidate from ${fromSid}`);
                
                // Process any pending candidates for this peer
                const pending = this.pendingIceCandidates.get(fromSid);
                if (pending && pending.length > 0) {
                    console.log(`🔄 Processing ${pending.length} pending ICE candidates for ${fromSid}`);
                    for (const candidate of pending) {
                        try {
                            await pc.addIceCandidate(new RTCIceCandidate(candidate));
                        } catch (e) {
                            console.warn(`⚠️ Failed to add pending ICE candidate:`, e);
                        }
                    }
                    this.pendingIceCandidates.delete(fromSid);
                }
            } else {
                console.log(`⏳ No peer connection found for ${fromSid}, queuing ICE candidate`);
                
                // Queue the ICE candidate for later processing
                if (!this.pendingIceCandidates.has(fromSid)) {
                    this.pendingIceCandidates.set(fromSid, []);
                }
                this.pendingIceCandidates.get(fromSid).push(data.candidate);
                
                console.error(`❌ No peer connection found for ICE from ${fromSid}`);
                console.error("📊 Available peer connections:", 
                    this.peerConnections instanceof Map ? Array.from(this.peerConnections.keys()) : Object.keys(this.peerConnections || {})
                );
            }
            
        } catch (error) {
            console.error('❌ Error handling ICE candidate:', error);
        }
    }
    
    handleRemoteStream(remoteUserId, stream) {
        console.log(`📺 === REMOTE STREAM RECEIVED === from ${remoteUserId}`);
        console.log(`📺 Stream details:`, stream);
        console.log(`📺 Stream tracks:`, stream.getTracks());
        console.log(`📺 Stream active:`, stream.active);
        console.log(`📺 Stream ID:`, stream.id);
        
        this.remoteStreams.set(remoteUserId, stream);
        
        // For viewers receiving host stream, use existing video element
        if (!this.liveSessionView || !this.liveSessionView.isHost) {
            console.log(`📺 [Viewer] Attaching stream to existing viewerScreenVideo`);
            const viewerScreenVideo = document.getElementById('viewerScreenVideo');
            if (viewerScreenVideo) {
                viewerScreenVideo.srcObject = stream;
                viewerScreenVideo.style.display = 'block';
                viewerScreenVideo.muted = true;
                viewerScreenVideo.controls = true;
                
                // Update shared status for automation panel
                if (window.liveSessionStatus) {
                    window.liveSessionStatus.isReceivingStream = true;
                    console.log('🤖 [ScreenShare] Updated shared status - isReceivingStream = true');
                }
                
                console.log(`📺 [Viewer] Stream attached to viewerScreenVideo successfully`);
                return;
            } else {
                console.error(`❌ [Viewer] viewerScreenVideo element not found!`);
                return;
            }
        }
        
        // Create or update video element for remote stream
        let video = document.getElementById(`remoteScreenShare_${remoteUserId}`);
        if (!video) {
            console.log(`📺 Creating new video element for ${remoteUserId}`);
            video = document.createElement('video');
            video.id = `remoteScreenShare_${remoteUserId}`;
            video.autoplay = true;
            video.playsinline = true;
            video.className = 'remote-screen-share';
            video.style.cssText = `
                width: 100%;
                height: 400px;
                border: 2px solid #007bff;
                border-radius: 8px;
                margin: 10px 0;
            `;
            
            // Add to appropriate container
            let container;
            if (this.liveSessionView && this.liveSessionView.isHost) {
                // Host mode - add to remote container for multiple viewers
                container = document.getElementById('remoteScreenShareContainer');
            } else {
                // Viewer mode - add to main viewer container for host stream
                container = document.getElementById('viewerScreenContainer');
            }
            
            console.log(`📺 Looking for container...`);
            console.log(`📺 Container found:`, !!container);
            console.log(`📺 Container ID:`, container?.id);
            console.log(`📺 Container element:`, container);
            
            if (container) {
                console.log(`📺 Adding video to container`);
                container.appendChild(video);
                // Make container visible when we have remote streams
                container.style.display = 'block';
                console.log(`📺 Container made visible, display:`, container.style.display);
            } else {
                console.error(`❌ remoteScreenShareContainer not found!`);
                // Try to find any container that might hold screen shares
                const possibleContainers = [
                    'screenShareContainer',
                    'screen-share-container', 
                    'remoteScreenContainer',
                    'remote-screen-container'
                ];
                
                console.log(`📺 Searching for alternative containers...`);
                for (const containerId of possibleContainers) {
                    const altContainer = document.getElementById(containerId);
                    console.log(`📺 Checking ${containerId}:`, !!altContainer);
                    if (altContainer) {
                        console.log(`📺 Found alternative container: ${containerId}`);
                        altContainer.appendChild(video);
                        altContainer.style.display = 'block';
                        break;
                    }
                }
            }
        } else {
            console.log(`📺 Using existing video element for ${remoteUserId}`);
        }
        
        console.log(`📺 Setting video srcObject to stream`);
        video.srcObject = stream;
        video.style.display = 'block';
        
        // Add user label
        let label = document.getElementById(`remoteScreenShare_label_${remoteUserId}`);
        if (!label) {
            label = document.createElement('div');
            label.id = `remoteScreenShare_label_${remoteUserId}`;
            label.className = 'screen-share-label';
            label.textContent = `Screen Share - User ${remoteUserId}`;
            label.style.cssText = `
                background: #007bff;
                color: white;
                padding: 5px 10px;
                border-radius: 4px;
                margin: 5px 0;
                font-size: 12px;
            `;
            
            video.parentNode.insertBefore(label, video);
        }
        
        console.log(`✅ Remote stream handling completed for ${remoteUserId}`);
    }
    
    handleScreenShareStarted(data) {
        console.log(`📺 User ${data.userId} started screen sharing`);
        console.log(`🔄 Waiting for WebRTC offer from ${data.userId}...`);
        
        // Don't create connection immediately - wait for the offer
        // The connection will be created when we receive the offer
        this.liveSessionView.showNotification(`User ${data.userId} started screen sharing`, 'info');
    }
    
    handleScreenShareStopped(data) {
        console.log(`🛑 User ${data.userId} stopped screen sharing`);
        
        // Clean up remote stream
        const video = document.getElementById(`remoteScreenShare_${data.userId}`);
        if (video) {
            video.style.display = 'none';
            video.srcObject = null;
        }
        
        const label = document.getElementById(`remoteScreenShare_label_${data.userId}`);
        if (label) {
            label.style.display = 'none';
        }
        
        this.remoteStreams.delete(data.userId);
        
        // Close peer connection
        const pc = this.peerConnections.get(data.userId);
        if (pc) {
            pc.close();
            this.peerConnections.delete(data.userId);
        }
        
        this.liveSessionView.showNotification(`User ${data.userId} stopped screen sharing`, 'info');
    }
    
    // Signaling methods
    async sendOffer(remoteUserId, offer) {
        console.log(`📤 === SENDING WEBRTC OFFER === to ${remoteUserId}`);
        console.log(`📤 Offer data:`, offer);
        console.log(`📤 Socket connected:`, this.liveSessionView.socket?.connected);
        console.log(`📤 Socket ID:`, this.liveSessionView.socket?.id);

        if (this.liveSessionView?.hostScreenShareManager) {
            console.warn('⚠️ Legacy WebRTCScreenShare sendOffer suppressed (HostScreenShareManager active)');
            return;
        }
        
        if (this.liveSessionView.socket) {
            const eventData = {
                toSid: remoteUserId,  // Send to specific viewer, not "all"
                fromSid: this.liveSessionView.socket.id,
                roomId: `live:${this.liveSessionView.sessionId}`,
                offer: offer,
                mediaType: 'screen'
            };
            console.log(`📤 Emitting webrtc-offer with data:`, eventData);
            this.liveSessionView.socket.emit('webrtc-offer', eventData);
            console.log(`📤 webrtc-offer emitted successfully`);
        } else {
            console.error(`❌ Socket not available for sending offer`);
        }
    }
    
    async sendAnswer(remoteUserId, answer) {
        if (this.liveSessionView?.hostScreenShareManager) {
            console.warn('⚠️ Legacy WebRTCScreenShare sendAnswer suppressed (HostScreenShareManager active)');
            return;
        }
        if (this.liveSessionView.socket) {
            this.liveSessionView.socket.emit('webrtc-answer', {
                toSid: remoteUserId,
                fromSid: this.liveSessionView.socket.id,
                roomId: `live:${this.liveSessionView.sessionId}`,
                answer: answer
            });
        }
    }
    
    sendIceCandidate(remoteUserId, candidate) {
        if (this.liveSessionView?.hostScreenShareManager) {
            console.warn('⚠️ Legacy WebRTCScreenShare sendIceCandidate suppressed (HostScreenShareManager active)');
            return;
        }
        if (this.liveSessionView.socket) {
            this.liveSessionView.socket.emit('webrtc-ice', {
                toSid: remoteUserId,
                fromSid: this.liveSessionView.socket.id,
                roomId: `live:${this.liveSessionView.sessionId}`,
                candidate: candidate
            });
        }
    }
    
    // Handle viewer requests with queue to prevent race conditions
    handleViewerRequest(viewer_sid, session_id) {
        console.log(`📡 [Host] Handling viewer request: ${viewer_sid}, isSharing: ${this.isSharing}, hasStream: ${!!this.localStream}`);

        if (this.liveSessionView?.hostScreenShareManager) {
            console.warn('⚠️ Legacy WebRTCScreenShare handleViewerRequest suppressed (HostScreenShareManager active)');
            return;
        }
        
        if (this.isSharing && this.localStream) {
            // Screen share is active, proceed immediately
            console.log(`🎥 [Host] Screen share active - creating offer for viewer: ${viewer_sid}`);
            this.createOfferForViewer(viewer_sid);
        } else {
            // Not active yet, queue the request
            console.log(`⏳ [Host] Queuing viewer request for ${viewer_sid} (screen not active)`);
            this.pendingViewerRequests.set(viewer_sid, {
                session_id: session_id,
                timestamp: Date.now()
            });
        }
    }
    
    // Process all queued viewer requests when screen share becomes active
    processQueuedViewerRequests() {
        console.log(`🚀 [Host] Screen share active, processing ${this.pendingViewerRequests.size} queued viewers`);

        if (this.liveSessionView?.hostScreenShareManager) {
            console.warn('⚠️ Legacy WebRTCScreenShare processQueuedViewerRequests suppressed (HostScreenShareManager active)');
            this.pendingViewerRequests.clear();
            return;
        }
        
        for (const [viewer_sid, request] of this.pendingViewerRequests.entries()) {
            console.log(`📤 [Host] Processing queued request for viewer: ${viewer_sid}`);
            this.createOfferForViewer(viewer_sid);
            this.pendingViewerRequests.delete(viewer_sid);
        }
        
        if (this.pendingViewerRequests.size === 0) {
            console.log(`✅ [Host] All queued viewer requests processed`);
        }
    }
    
    notifyScreenShareStarted() {
        if (this.liveSessionView.socket) {
            this.liveSessionView.socket.emit('webrtc-screen-share-started', {
                userId: this.liveSessionView.getCurrentUserId(),
                roomId: `live:${this.liveSessionView.sessionId}`,
                timestamp: new Date().toISOString()
            });
        }
    }
    
    notifyScreenShareStopped() {
        if (this.liveSessionView.socket) {
            this.liveSessionView.socket.emit('webrtc-screen-share-stopped', {
                userId: this.liveSessionView.getCurrentUserId(),
                roomId: `live:${this.liveSessionView.sessionId}`,
                timestamp: new Date().toISOString()
            });
        }
    }
    
    // Utility methods
    async getRoomUsers() {
        // This would need to be implemented to get current users in the room
        // For now, return empty array
        return [];
    }
    
    setUserInfo(userId, roomId) {
        this.userId = userId;
        this.roomId = roomId;
    }
    
    toggleScreenShare() {
        console.log('🎥 WebRTC toggleScreenShare called');
        console.log('🎥 Current sharing state:', this.isSharing);
        
        if (this.isSharing) {
            console.log('🛑 Stopping screen share...');
            this.stopScreenShare();
        } else {
            console.log('🚀 Starting screen share...');
            this.startScreenShare();
        }
    }
    async createPeerConnections() {
        // Don't create peer connections automatically
        // Wait for viewer requests to create targeted connections
        console.log('🔗 Screen share ready - waiting for viewer requests...');
        console.log('🔗 Peer connections will be created per viewer on demand');
    }
    
    async createOfferForViewer(viewerSid) {
        console.log('[ScreenShare] createOfferForViewer', viewerSid);
        
        // Create + store PC BEFORE sending offer
        const pc = this._createPeerConnection(viewerSid);
        this.peerConnections.set(viewerSid, pc);
        
        // Add tracks from the screen stream
        if (!this.localStream) {
            throw new Error("No local screen stream available");
        }
        
        console.log('[ScreenShare] localStream tracks for viewer', viewerSid, 
            this.localStream.getTracks().map(t => ({
                kind: t.kind,
                id: t.id,
                enabled: t.enabled,
                readyState: t.readyState,
                label: t.label
            }))
        );
        
        // Wait for track to be ready before adding to peer connection
        const videoTrack = this.localStream.getVideoTracks()[0];
        if (videoTrack) {
            console.log('🎬 [Host] Waiting for track readiness before offer...');
            const ready = await waitForUnmute(videoTrack, 3000);
            console.log('🎬 [Host] Screen track ready for send:', ready);
            
            if (!ready) {
                console.warn('⚠️ [Host] Track not ready, proceeding anyway');
            }
        }
        
        this.localStream.getTracks().forEach(track => {
            console.log('🎬 [Host] ADDING TRACK TO PC:', {
                viewerSid: viewerSid,
                trackKind: track.kind,
                trackId: track.id,
                trackLabel: track.label,
                trackEnabled: track.enabled,
                trackMuted: track.muted,
                trackReadyState: track.readyState,
                settings: track.getSettings ? track.getSettings() : 'N/A'
            });
            pc.addTrack(track, this.localStream);
        });
        
        // Verify senders after adding tracks
        const senders = pc.getSenders();
        console.log('🎬 [Host] SENDER ANALYSIS for', viewerSid, ':', {
            totalSenders: senders.length,
            senders: senders.map(s => ({
                trackKind: s.track?.kind,
                trackId: s.track?.id,
                trackLabel: s.track?.label,
                trackEnabled: s.track?.enabled,
                trackMuted: s.track?.muted,
                trackReadyState: s.track?.readyState
            }))
        });
        
        // Check if we have both video and audio senders
        const videoSenders = senders.filter(s => s.track?.kind === 'video');
        const audioSenders = senders.filter(s => s.track?.kind === 'audio');
        
        console.log('🎬 [Host] TRACK SUMMARY:', {
            viewerSid: viewerSid,
            videoSenders: videoSenders.length,
            audioSenders: audioSenders.length,
            hasVideo: videoSenders.length > 0,
            hasAudio: audioSenders.length > 0,
            tracksInStream: this.localStream.getTracks().length
        });
        
        // Quick content analysis - check if video track is producing black frames
        if (videoSenders.length > 0) {
            const videoTrack = this.localStream.getVideoTracks()[0];
            if (videoTrack) {
                // Create a temporary preview to check content
                const tempVideo = document.createElement('video');
                tempVideo.srcObject = this.localStream;
                tempVideo.muted = true;
                tempVideo.autoplay = true;
                tempVideo.playsInline = true;
                
                tempVideo.onloadedmetadata = () => {
                    tempVideo.play().then(() => {
                        setTimeout(() => {
                            const canvas = document.createElement('canvas');
                            canvas.width = tempVideo.videoWidth;
                            canvas.height = tempVideo.videoHeight;
                            const ctx = canvas.getContext('2d');
                            
                            try {
                                ctx.drawImage(tempVideo, 0, 0);
                                const centerPixel = ctx.getImageData(
                                    canvas.width / 2, 
                                    canvas.height / 2, 
                                    1, 1
                                ).data;
                                
                                console.log('🎬 [Host] QUICK CONTENT CHECK:', {
                                    trackLabel: videoTrack.label,
                                    centerPixel: `[${centerPixel.slice(0, 3).join(',')}]`,
                                    isBlack: centerPixel[0] < 10 && centerPixel[1] < 10 && centerPixel[2] < 10,
                                    videoWidth: tempVideo.videoWidth,
                                    videoHeight: tempVideo.videoHeight,
                                    currentTime: tempVideo.currentTime
                                });
                            } catch (error) {
                                console.warn('🎬 [Host] Content check failed:', error);
                            }
                        }, 1000);
                    }).catch(err => {
                        console.warn('🎬 [Host] Temp preview play failed:', err);
                    });
                };
            }
        }
        
        // Create offer + setLocalDescription
        const offer = await pc.createOffer({ offerToReceiveAudio: false, offerToReceiveVideo: false });
        await pc.setLocalDescription(offer);
        
        // Emit offer
        this.liveSessionView.socket.emit('webrtc-offer', {
            toSid: viewerSid,
            fromSid: this.liveSessionView.socket.id,
            roomId: `live:${this.liveSessionView.sessionId}`,
            offer: {
                type: offer.type,
                sdp: offer.sdp
            },
            mediaType: 'screen'
        });
        
        console.log('[ScreenShare] offer sent ->', viewerSid);
    }
    
    _createPeerConnection(viewerSid) {
        const pc = new RTCPeerConnection({
            iceTransportPolicy: "all",
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' },
                { urls: 'stun:stun1.l.google.com:19302' },
                {
                    urls: [
                        'turn:relay.metered.ca:80',
                        'turn:relay.metered.ca:443'
                    ],
                    username: 'relay',
                    credential: 'relay'
                }
            ]
        });
        
        // Add detailed ICE logging
        pc.onicecandidateerror = (e) => {
            console.error('[ScreenShare] ICE candidate error for', viewerSid, {
                error: e.error,
                url: e.url,
                errorCode: e.errorCode,
                hostCandidate: e.hostCandidate,
                port: e.port
            });
        };
        
        pc.onicegatheringstatechange = () => {
            console.log('[ScreenShare] ICE gathering state', viewerSid, pc.iceGatheringState);
        };
        
        pc.oniceconnectionstatechange = () => {
            console.log('[ScreenShare] ICE state', viewerSid, pc.iceConnectionState);
        };
        
        pc.onconnectionstatechange = () => {
            console.log('[ScreenShare] PC state', viewerSid, pc.connectionState);
            
            // Clean up pending ICE candidates when connection is closed
            if (pc.connectionState === 'closed' || pc.connectionState === 'failed') {
                this.pendingIceCandidates.delete(viewerSid);
            }
        };
        
        pc.onicecandidate = (e) => {
            if (e.candidate) {
                this.liveSessionView.socket.emit('webrtc-ice', {
                    toSid: viewerSid,
                    fromSid: this.liveSessionView.socket.id,
                    roomId: `live:${this.liveSessionView.sessionId}`,
                    candidate: e.candidate
                });
            }
        };
        
        pc.onconnectionstatechange = () => console.log('[ScreenShare] PC state', viewerSid, pc.connectionState);
        pc.oniceconnectionstatechange = () => console.log('[ScreenShare] ICE state', viewerSid, pc.iceConnectionState);
        
        return pc;
    }

    // Create mixed audio track from screen and microphone audio
    async createMixedAudioTrack(screenAudioTrack, micAudioTrack) {
        try {
            console.log('🎤 [Host] Creating mixed audio track...');
            
            // Create audio context for mixing
            const audioContext = new AudioContext();
            const destination = audioContext.createMediaStreamDestination();
            
            // Create streams from tracks
            const screenStream = new MediaStream([screenAudioTrack]);
            const micStream = new MediaStream([micAudioTrack]);
            
            // Create sources and connect to destination
            const screenSource = audioContext.createMediaStreamSource(screenStream);
            const micSource = audioContext.createMediaStreamSource(micStream);
            
            // Connect both sources to the destination (mixing point)
            screenSource.connect(destination);
            micSource.connect(destination);
            
            // Get the mixed audio track
            const mixedAudioTrack = destination.stream.getAudioTracks()[0];
            
            console.log('🎤 [Host] ✅ Audio mixing successful');
            return mixedAudioTrack;
            
        } catch (error) {
            console.error('🎤 [Host] ❌ Audio mixing failed:', error);
            throw error;
        }
    }
}

// Add global diagnostic method for easy console access
window.runHostDiagnostics = function() {
    const instances = window._activeWebRTCInstances || [];
    const screenShareInstances = instances.filter(instance => instance.runDiagnosticsOnActiveShare);
    
    if (screenShareInstances.length === 0) {
        console.warn('🔍 No active screen share instances found');
        return;
    }
    
    screenShareInstances.forEach(instance => {
        instance.runDiagnosticsOnActiveShare();
    });
};

// Host track debugging function
window.debugTrack = function(track, label = 'screenTrack') {
    if (!track) {
        console.warn(`[Host] ${label} missing`);
        return;
    }

    console.log(`[Host] ${label} initial`, {
        id: track.id,
        kind: track.kind,
        label: track.label,
        enabled: track.enabled,
        muted: track.muted,
        readyState: track.readyState,
        settings: track.getSettings ? track.getSettings() : null
    });

    track.onmute = () => {
        console.warn(`[Host] ${label} MUTED`, {
            enabled: track.enabled,
            muted: track.muted,
            readyState: track.readyState
        });
    };

    track.onunmute = () => {
        console.log(`[Host] ${label} UNMUTED`, {
            enabled: track.enabled,
            muted: track.muted,
            readyState: track.readyState
        });
    };

    track.onended = () => {
        console.error(`[Host] ${label} ENDED`, {
            enabled: track.enabled,
            muted: track.muted,
            readyState: track.readyState
        });
    };
};

// Track readiness check
window.waitForUnmute = function(track, timeout = 3000) {
    return new Promise(resolve => {
        if (!track) return resolve(false);
        if (!track.muted) return resolve(true);

        const timer = setTimeout(() => resolve(false), timeout);
        track.onunmute = () => {
            clearTimeout(timer);
            resolve(true);
        };
    });
}

console.log('🔍 Host diagnostics available: runHostDiagnostics(), debugTrack(), sampleVideoPixels(), verifyLocalScreenPreview(), logHostVideoStats(), waitForUnmute()');

console.log('🔍 Host diagnostics available: runHostDiagnostics()');

console.log('✅ WebRTCScreenShare class defined successfully');
console.log('📦 WebRTC screen share script loaded completely');

// Assign to global scope and prevent duplicates
window.WebRTCScreenShare = WebRTCScreenShare;


// Export for use in live_session_view.js
if (typeof module !== 'undefined' && module.exports) {
    module.exports = WebRTCScreenShare;
}
