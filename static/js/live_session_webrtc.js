// 🎵 MusicChain Live Session WebRTC Manager
// Live Session WebRTC - Real-time video/audio streaming and device management

// Prevent redeclaration - make script idempotent
if (window.LiveSessionWebRTC) {
    console.log("⚠️ LiveSessionWebRTC already defined, skipping redeclaration");
} else {

// Simple loader object to replace missing MusicChainLoader
const MusicChainLoader = {
    showForDeviceConnection: () => {
        console.log('🔄 Showing device connection loader...');
    },
    showForLiveSession: () => {
        console.log('🔄 Showing live session loader...');
    },
    hide: () => {
        console.log('✅ Hiding loader...');
    }
};

class LiveSessionWebRTC {
    constructor(sessionId, isHost = false, isViewer = false, viewerCanPublish = false) {
        this.sessionId = sessionId;
        this.isHost = isHost;
        this.isViewer = isViewer;
        this.viewerCanPublish = viewerCanPublish;
        this.localStream = null;
        this.remoteStreams = new Map();
        this.peerConnections = new Map();
        this.viewerPeers = new Map(); // Initialize viewerPeers for host-side peer connections
        this.isBroadcasting = false;
        this.isCameraOn = false;
        this.isMicOn = false;
        
        // Media state management
        this.mediaState = {
            wantVideo: true,
            wantAudio: true,
            stream: null,
            lastVideoError: null
        };
        
        // ✅ Add host ready state management
        this.hostReady = false;
        this.retryCount = 0;
        this.maxRetries = 5;
        
        // ✅ Add deduplication tracking
        this.seenUsers = new Set();
        this.seenHostReady = false;
        
        // Helper function to stop streams
        this.stopStream = (stream) => {
            if (!stream) return;
            for (const track of stream.getTracks()) {
                track.stop();
            }
        };
        
        // WebRTC configuration
        this.config = {
            iceTransportPolicy: "all",
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' },
                { urls: 'stun:stun1.l.google.com:19302' },
                {
                    urls: [
                        'turn:openrelay.metered.ca:80',
                        'turn:openrelay.metered.ca:443',
                        'turn:openrelay.metered.ca:443?transport=tcp',
                        'turns:openrelay.metered.ca:443?transport=tcp'
                    ],
                    username: 'openrelayproject',
                    credential: 'openrelayproject'
                }
            ]
        };
        
        this.initializeElements();
        this.initializeWebSocket();
    }

    initializeElements() {
        // Video elements
        this.localVideo = document.getElementById('hostVideo');
        this.remoteVideos = document.querySelectorAll('.remote-video');
        
        // Control buttons
        this.toggleCameraBtn = document.getElementById('toggleCamera');
        this.toggleMicrophoneBtn = document.getElementById('toggleMicrophone');
        this.toggleMuteBtn = document.getElementById('toggleMute');
        this.toggleVideoBtn = document.getElementById('toggleVideo');
        this.endBroadcastBtn = document.getElementById('endBroadcastBtn');
        
        // Device selects
        this.cameraSelect = document.getElementById('cameraSelect');
        this.micSelect = document.getElementById('micSelect');
        
        // Status elements
        this.viewerCount = document.getElementById('viewerCount');
        this.liveIndicator = document.querySelector('.live-indicator');
        
        this.bindEvents();
    }

    bindEvents() {
        // Camera/Mic controls
        this.toggleCameraBtn?.addEventListener('click', () => this.toggleCamera());
        this.toggleMicrophoneBtn?.addEventListener('click', () => this.toggleMicrophone());
        this.toggleMuteBtn?.addEventListener('click', () => this.toggleMute());
        this.toggleVideoBtn?.addEventListener('click', () => this.toggleVideo());
        
        // Device selection
        this.cameraSelect?.addEventListener('change', () => this.switchCamera());
        this.micSelect?.addEventListener('change', () => this.switchMicrophone());
        
        // End broadcast (host only)
        this.endBroadcastBtn?.addEventListener('click', () => this.endBroadcast());
        
        // Join Live button (viewers only) - block for watch-only viewers
        const joinLiveBtn = document.getElementById('joinLiveBtn');
        if (joinLiveBtn && !this.isHost) {
            joinLiveBtn.addEventListener('click', (e) => {
                e.preventDefault();
                
                // Block watch-only viewers from joining with media
                if (this.isViewer && !this.viewerCanPublish) {
                    console.log('🎥 [Viewer] Watch-only: blocking join live button click');
                    return;
                }
                
                this.joinLiveSession();
            });
        }
        
        // Request device permissions on page load
        this.requestDevicePermissions();
    }

    async requestDevicePermissions() {
        // Skip device permissions for viewers in watch-only mode
        if (this.isViewer && !this.viewerCanPublish) {
            console.log('🎥 [Viewer] Skipping device permissions / enumeration in watch-only mode');
            return;
        }
        
        try {
            // Try to get permissions more gracefully
            let stream = null;
            
            // First try with both audio and video
            try {
                stream = await navigator.mediaDevices.getUserMedia({ 
                    video: true, 
                    audio: true 
                });
            } catch (e) {
                // If that fails, try video only
                try {
                    stream = await navigator.mediaDevices.getUserMedia({ 
                        video: true, 
                        audio: false 
                    });
                } catch (e2) {
                    // If that fails, try audio only
                    try {
                        stream = await navigator.mediaDevices.getUserMedia({ 
                            video: false, 
                            audio: true 
                        });
                    } catch (e3) {
                        throw new Error('No media devices available');
                    }
                }
            }
            
            // Stop the stream immediately - we just wanted permissions
            if (stream) {
                stream.getTracks().forEach(track => track.stop());
            }
            
            // Now enumerate devices
            await this.enumerateDevices();
            
            console.log('✅ Device permissions granted');
        } catch (error) {
            console.error('❌ Device permissions denied:', error);
            this.showNotification('Camera and microphone permissions are required for live sessions', 'error');
        }
    }

    async enumerateDevices() {
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            
            // Populate camera select
            if (this.cameraSelect) {
                this.cameraSelect.innerHTML = '<option value="">Select Camera</option>';
                const videoDevices = devices.filter(device => device.kind === 'videoinput');
                videoDevices.forEach((device, index) => {
                    const option = document.createElement('option');
                    option.value = device.deviceId;
                    option.text = device.label || `Camera ${index + 1}`;
                    this.cameraSelect.appendChild(option);
                });
            }
            
            // Populate microphone select
            if (this.micSelect) {
                this.micSelect.innerHTML = '<option value="">Select Microphone</option>';
                const audioDevices = devices.filter(device => device.kind === 'audioinput');
                audioDevices.forEach((device, index) => {
                    const option = document.createElement('option');
                    option.value = device.deviceId;
                    option.text = device.label || `Microphone ${index + 1}`;
                    this.micSelect.appendChild(option);
                });
            }
            
            console.log(`📹 Found ${devices.filter(d => d.kind === 'videoinput').length} cameras`);
            console.log(`🎤 Found ${devices.filter(d => d.kind === 'audioinput').length} microphones`);
        } catch (error) {
            console.error('❌ Error enumerating devices:', error);
        }
    }

    async toggleCamera() {
        if (this.isCameraOn) {
            await this.stopCamera();
        } else {
            await this.startCamera();
        }
    }

    async startCamera() {
        try {
            // Show magic cube loader for device connection
            MusicChainLoader.showForDeviceConnection();
            
            const constraints = {
                video: this.cameraSelect?.value ? 
                    { deviceId: { exact: this.cameraSelect.value } } : true,
                audio: false
            };
            
            if (!this.localStream) {
                this.localStream = await navigator.mediaDevices.getUserMedia(constraints);
            } else {
                // Add video track to existing stream
                const videoStream = await navigator.mediaDevices.getUserMedia(constraints);
                const videoTrack = videoStream.getVideoTracks()[0];
                this.localStream.addTrack(videoTrack);
            }
            
            if (this.localVideo) {
                this.localVideo.srcObject = this.localStream;
            }
            
            this.isCameraOn = true;
            this.updateButtonStates();
            
            // Fix 1: Attach stream to host core if available
            if (this.isHost && window.hostCore) {
                await window.hostCore.setLocalStream(this.localStream);
                console.log('📹 Stream attached to host core');
            }
            
            // Start broadcasting if host
            if (this.isHost && !this.isBroadcasting) {
                await this.startBroadcast();
            }
            
            console.log('📹 Camera started');
            this.showNotification('Camera started', 'success');
            
            // Hide loader with perfect timing
            setTimeout(() => {
                MusicChainLoader.hide();
            }, 600);
            
        } catch (error) {
            console.error('❌ Error starting camera:', error);
            MusicChainLoader.hide();
            this.showNotification('Failed to start camera', 'error');
        }
    }

    async stopCamera() {
        if (this.localStream) {
            const videoTracks = this.localStream.getVideoTracks();
            videoTracks.forEach(track => track.stop());
            videoTracks.forEach(track => this.localStream.removeTrack(track));
        }
        
        this.isCameraOn = false;
        this.updateButtonStates();
        
        console.log('📹 Camera stopped');
        this.showNotification('Camera stopped', 'info');
    }

    async toggleMicrophone() {
        if (this.isMicOn) {
            await this.stopMicrophone();
        } else {
            await this.startMicrophone();
        }
    }

    async startMicrophone() {
        try {
            // Show magic cube loader for device connection
            MusicChainLoader.showForDeviceConnection();
            
            const constraints = {
                video: false,
                audio: this.micSelect?.value ? 
                    { deviceId: { exact: this.micSelect.value } } : true
            };
            
            if (!this.localStream) {
                this.localStream = await navigator.mediaDevices.getUserMedia(constraints);
            } else {
                // Add audio track to existing stream
                const audioStream = await navigator.mediaDevices.getUserMedia(constraints);
                const audioTrack = audioStream.getAudioTracks()[0];
                this.localStream.addTrack(audioTrack);
            }
            
            this.isMicOn = true;
            this.updateButtonStates();
            
            // Fix 1: Attach stream to host core if available
            if (this.isHost && window.hostCore) {
                await window.hostCore.setLocalStream(this.localStream);
                console.log('🎤 Stream attached to host core');
            }
            
            // Start broadcasting if host
            if (this.isHost && !this.isBroadcasting) {
                await this.startBroadcast();
            }
            
            console.log('🎤 Microphone started');
            this.showNotification('Microphone started', 'success');
            
            // Hide loader with perfect timing
            setTimeout(() => {
                MusicChainLoader.hide();
            }, 600);
            
        } catch (error) {
            console.error('❌ Error starting microphone:', error);
            MusicChainLoader.hide();
            this.showNotification('Failed to start microphone', 'error');
        }
    }

    async stopMicrophone() {
        if (this.localStream) {
            const audioTracks = this.localStream.getAudioTracks();
            audioTracks.forEach(track => track.stop());
            audioTracks.forEach(track => this.localStream.removeTrack(track));
        }
        
        this.isMicOn = false;
        this.updateButtonStates();
        
        console.log('🎤 Microphone stopped');
        this.showNotification('Microphone stopped', 'info');
    }

    async switchCamera() {
        if (this.isCameraOn) {
            await this.stopCamera();
            await this.startCamera();
        }
    }

    async switchMicrophone() {
        if (this.isMicOn) {
            await this.stopMicrophone();
            await this.startMicrophone();
        }
    }

    updateButtonStates() {
        // Update camera button
        if (this.toggleCameraBtn) {
            this.toggleCameraBtn.textContent = this.isCameraOn ? '📹 Stop Camera' : '📹 Start Camera';
            this.toggleCameraBtn.className = this.isCameraOn ? 'btn btn-danger' : 'btn btn-success';
        }
        
        // Update microphone button
        if (this.toggleMicrophoneBtn) {
            this.toggleMicrophoneBtn.textContent = this.isMicOn ? '🎤 Stop Mic' : '🎤 Start Mic';
            this.toggleMicrophoneBtn.className = this.isMicOn ? 'btn btn-danger' : 'btn btn-success';
        }
    }

    initializeWebSocket() {
        // Use shared socket from live_socket.js to avoid conflicts
        try {
            // Wait for global socket to be available
            const checkSocket = () => {
                if (window.liveSocket && window.liveSocket.getInstance()) {
                    this.socket = window.liveSocket.getInstance();
                    console.log('🔗 Using shared socket from LiveSocketManager');
                    
                    this.setupSocketHandlers();
                } else {
                    setTimeout(checkSocket, 100);
                }
            };
            checkSocket();
            
        } catch (error) {
            console.error('❌ Failed to initialize WebSocket:', error);
            this.showNotification('Failed to connect to live session', 'error');
        }
    }

    setupSocketHandlers() {
        if (!this.socket) return;
        
        // Handle viewer events
        this.socket.on('viewer_joined', (data) => {
            const displayName = data.display_name || data.username || data.user_name || data.name || 'Viewer';
            this.showNotification(`${displayName} joined the session`, 'info');
        });
        
        this.socket.on('viewer_left', (data) => {
            const displayName = data.display_name || data.username || data.user_name || data.name || 'Viewer';
            this.showNotification(`${displayName} left the session`, 'info');
        });
        
        this.socket.on('tip-sent', (data) => {
            this.handleTip(data);
        });
        
        // WebRTC events are now handled by specialized classes
        // Remove duplicate handlers to prevent conflicts
    }

    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'viewer_count':
                this.updateViewerCount(data.count);
                break;
                
            case 'session_ended':
                this.showNotification('Live session has ended', 'info');
                this.cleanup();
                break;
                
            case 'host_joined':
                if (!this.isHost) {
                    this.showNotification('Host has joined the session', 'success');
                }
                break;
                
            case 'offer':
                // DISABLED - Now handled by WebRTCViewerCore
                console.log('🔍 [LEGACY WebSocket offer path - DISABLED]');
                // this.handleWebRTCOffer(data);
                break;
                
            case 'answer':
                this.handleWebRTCAnswer(data);
                break;
                
            case 'ice_candidate':
                this.handleICECandidate(data);
                break;
        }
    }

    async startBroadcast() {
        if (!this.localStream || !this.isHost) return;
        
        this.isBroadcasting = true;
        
        // Update live indicator
        if (this.liveIndicator) {
            this.liveIndicator.style.display = 'inline-block';
            this.liveIndicator.innerHTML = '🔴 LIVE';
        }
        
        // Send stream to WebSocket for broadcasting
        if (this.socket) {
            this.socket.emit("start_broadcast", {
                session_id: this.sessionId
            });
        }
        
        console.log('🎥 Broadcasting started');
        this.showNotification('Live broadcast started', 'success');
    }

    async joinLiveSession() {
        // Block viewers in watch-only mode from joining with media
        if (this.isViewer && !this.viewerCanPublish) {
            console.log('🎥 [Viewer] Watch-only: blocking joinLiveSession()');
            return { ok: false, skipped: 'viewer_watch_only' };
        }
        
        try {
            // Show magic cube loader
            MusicChainLoader.showForLiveSession();
            
            // Try different media configurations, similar to initializeWebRTC
            const mediaConfigs = [
                { video: true, audio: true },
                { video: true, audio: false },
                { video: false, audio: true },
                { video: false, audio: true } // fallback
            ];
            
            let stream = null;
            let lastError = null;
            
            for (let i = 0; i < mediaConfigs.length; i++) {
                try {
                    console.log(`🔄 Join: Trying configuration ${i + 1}:`, mediaConfigs[i]);
                    stream = await navigator.mediaDevices.getUserMedia(mediaConfigs[i]);
                    console.log('✅ Join: Media access granted');
                    break;
                } catch (err) {
                    console.warn(`❌ Join: Configuration ${i + 1} failed:`, err.message);
                    lastError = err;
                    
                    // If video fails, disable video attempts
                    if (err.name === 'NotReadableError' || err.name === 'NotFoundError' || err.name === 'OverconstrainedError') {
                        if (mediaConfigs[i].video) {
                            this.mediaState.wantVideo = false;
                            this.mediaState.lastVideoError = err;
                            console.log('📹 Join: Video disabled due to error:', err.message);
                        }
                    }
                    continue;
                }
            }
            
            if (!stream) {
                throw lastError || new Error('Unable to access any media devices');
            }
            
            this.localStream = stream;
            this.mediaState.stream = stream;
            
            // Update media state based on actual stream
            this.mediaState.wantVideo = stream.getVideoTracks().length > 0;
            this.mediaState.wantAudio = stream.getAudioTracks().length > 0;
            
            if (this.localVideo) {
                this.localVideo.srcObject = stream;
            }
            
            // Enable viewer controls based on actual capabilities
            this.isCameraOn = stream.getVideoTracks().length > 0;
            this.isMicOn = stream.getAudioTracks().length > 0;
            this.updateButtonStates();
            
            // Send join request to WebSocket with actual capabilities
            if (this.socket) {
                this.socket.emit("viewer_join", {
                    session_id: this.sessionId,
                    has_video: stream.getVideoTracks().length > 0,
                    has_audio: stream.getAudioTracks().length > 0
                });
                
                // ✅ Fix: Wait for host_ready before requesting offer
                console.log('⏳ [Viewer] Joined session, waiting for host_ready signal...');
                // Don't request offer immediately - wait for host_ready signal
            }
            
            // Final guard - ensure viewers never get here
            if (this.isViewer && !this.viewerCanPublish) {
                console.log('🎥 [Viewer] Watch-only: blocking final joinLiveSession completion');
                if (stream) {
                    stream.getTracks().forEach(track => track.stop());
                }
                MusicChainLoader.hide();
                return { ok: false, skipped: 'viewer_watch_only' };
            }
            
            const videoStatus = stream.getVideoTracks().length > 0 ? 'with video' : 'audio-only';
            console.log(`🎥 Joined live session ${videoStatus}`);
            this.showNotification(`Successfully joined live session ${videoStatus}!`, 'success');
            
            // Hide loader with slight delay for perfect timing
            setTimeout(() => {
                MusicChainLoader.hide();
            }, 800);
            
            // Hide join button
            const joinBtn = document.getElementById('joinLiveBtn');
            if (joinBtn) {
                joinBtn.style.display = 'none';
            }
            
        } catch (error) {
            console.error('❌ Error joining live session:', error);
            MusicChainLoader.hide();
            
            // Provide better error messages
            let errorMessage = 'Failed to join live session.';
            if (error.name === 'NotAllowedError') {
                errorMessage = 'Camera/microphone permission denied. Please allow access in your browser settings.';
            } else if (error.name === 'NotReadableError') {
                errorMessage = 'Camera/microphone is already in use by another application. Try closing other apps that use the camera.';
            } else if (error.name === 'NotFoundError') {
                errorMessage = 'No camera or microphone found. Please connect a device and try again.';
            }
            
            this.showNotification(errorMessage, 'error');
        }
    }

    async endBroadcast() {
        if (!this.isHost) return;
        
        this.isBroadcasting = false;
        
        // Stop all tracks
        await this.stopCamera();
        await this.stopMicrophone();
        
        // Notify WebSocket
        if (this.socket) {
            this.socket.emit("end_broadcast", {
                session_id: this.sessionId
            });
        }
        
        // Update live indicator
        if (this.liveIndicator) {
            this.liveIndicator.innerHTML = '⏸️ ENDED';
        }
        
        console.log('🛑 Broadcasting ended');
        this.showNotification('Live broadcast ended', 'info');
    }

    updateViewerCount(count) {
        if (this.viewerCount) {
            this.viewerCount.textContent = count;
        }
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;
        
        // Add to page
        document.body.appendChild(notification);
        
        // Auto remove after 3 seconds
        setTimeout(() => {
            notification.remove();
        }, 3000);
    }

    toggleMute() {
        if (this.localVideo) {
            this.localVideo.muted = !this.localVideo.muted;
            const icon = this.localVideo.muted ? '🔊' : '🔊';
            if (this.toggleMuteBtn) {
                this.toggleMuteBtn.textContent = icon;
            }
        }
    }

    toggleVideo() {
        if (this.localVideo) {
            this.localVideo.style.display = this.localVideo.style.display === 'none' ? 'block' : 'none';
            const icon = this.localVideo.style.display === 'none' ? '📹' : '📹';
            if (this.toggleVideoBtn) {
                this.toggleVideoBtn.textContent = icon;
            }
        }
    }

    cleanup() {
        // Stop all tracks
        if (this.localStream) {
            this.localStream.getTracks().forEach(track => track.stop());
        }
        
        // Close peer connections
        this.peerConnections.forEach(pc => pc.close());
        this.peerConnections.clear();
        
        // Clear remote streams
        this.remoteStreams.clear();
    }

    handleWebRTCAnswer(data) {
        if (!data || !data.answer) {
            console.error('❌ [WebRTC] Invalid answer received:', data);
            return;
        }

        const answer = data.answer;
        if (!answer.sdp || answer.type !== 'answer') {
            console.error('❌ [WebRTC] Invalid answer SDP received:', answer);
            return;
        }

        // For host: find the peer connection for this viewer and set remote description
        const viewerSid = data.fromSid; // Use fromSid to identify which viewer sent the answer
        if (!viewerSid) {
            console.error('❌ [WebRTC] Answer missing fromSid:', data);
            return;
        }

        const pc = this.viewerPeers.get(viewerSid); // FIXED: Use viewerPeers instead of peerConnections
        if (!pc) {
            console.error('❌ [WebRTC] No peer connection found for viewer:', viewerSid);
            console.log('🔍 Available viewer peers:', Array.from(this.viewerPeers.keys()));
            console.log('🔍 Full viewerPeers map:', this.viewerPeers);
            console.log('🔍 Looking for viewerSid:', viewerSid);
            console.log('🔍 Data received:', data);
            return;
        }

        console.log('📥 [WebRTC] Setting remote description from answer for viewer:', viewerSid);
        pc.setRemoteDescription(new RTCSessionDescription(answer))
            .then(() => {
                console.log('✅ [WebRTC] Remote description set successfully');
            })
            .catch(error => {
                console.error('❌ [WebRTC] Failed to set remote description:', error);
            });
    }

    handleWebRTCIce(data) {
        if (!data || !data.candidate) {
            console.error('❌ [WebRTC] Invalid ICE candidate received:', data);
            return;
        }

        // For host: find the peer connection for this viewer and add ICE candidate
        const viewerSid = data.fromSid; // Use fromSid to identify which viewer sent the ICE candidate
        if (!viewerSid) {
            console.error('❌ [WebRTC] ICE candidate missing fromSid:', data);
            return;
        }

        const pc = this.viewerPeers.get(viewerSid); // FIXED: Use viewerPeers instead of peerConnections
        if (!pc) {
            console.error('❌ [WebRTC] No peer connection found for viewer:', viewerSid);
            return;
        }

        console.log('🧊 [WebRTC] Adding ICE candidate for viewer:', viewerSid);
        pc.addIceCandidate(new RTCIceCandidate(data.candidate))
            .then(() => {
                console.log('✅ [WebRTC] ICE candidate added successfully');
            })
            .catch(error => {
                console.error('❌ [WebRTC] Failed to add ICE candidate:', error);
            });
    }

    // REMOVED - WebRTC viewer methods now handled by WebRTCViewerCore
    // These methods were causing duplicate offer handling
    /*
    ensureReceiverPeer() { ... }
    createReceiverPeer() { ... }
    getReceiverPeer() { ... }
    closeReceiverPeer() { ... }
    handleWebRTCOffer() { ... }
    handleWebRTCAnswer() { ... }
    handleWebRTCIce() { ... }
    */

}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    // DISABLED: LiveSessionWebRTC initialization is now handled by LiveSessionView.joinSessionAndInit()
    // after authoritative role is confirmed by server. This prevents premature initialization
    // and race conditions between template boot and socket role confirmation.
    console.log('🎵 [WebRTC] Auto-initialization disabled - will be handled by LiveSessionView after role confirmation');
    
    // Get session info from page (for debugging only)
    const sessionId = document.querySelector('meta[name="session-id"]')?.content;
    const isHost = document.querySelector('#endBroadcastBtn') !== null;
    
    // Detect viewer role - check if we have viewer-specific elements or meta tags
    const isViewer = !isHost && (
        document.querySelector('[data-viewer-mode]') !== null ||
        document.querySelector('meta[name="user-role"]')?.content === 'viewer' ||
        !document.querySelector('#startBroadcastBtn')
    );
    
    console.log('🎵 [WebRTC] Debug info:', { sessionId, isHost, isViewer });
    
    // Get viewer publish permissions from meta tag if available
    const viewerCanPublish = document.querySelector('meta[name="viewer-can-publish"]')?.content === 'true';
    
    // DISABLED: Don't instantiate here - let LiveSessionView handle it after role confirmation
    // if (sessionId) {
    //     window.liveSessionWebRTC = new LiveSessionWebRTC(sessionId, isHost, isViewer, viewerCanPublish);
    //     console.log('🎵 Live Session WebRTC initialized', { isHost, isViewer, viewerCanPublish });
    // }
});

// 🔄 Robust WebRTC Reconnection Pattern (Production-Grade)
class WebRTCResilience {
    constructor(pc, socket, sessionId) {
        this.pc = pc;
        this.socket = socket;
        this.sessionId = sessionId;

        this.lastConnected = Date.now();
        this.checkInterval = 5000;
        this.staleThreshold = 8000;
        
        // Fix 5: Throttle offer requests to prevent spam
        this.lastOfferRequest = 0;

        this.registerEvents();
        // Monitoring and event handlers will be set up when peer connection is created
    }

    registerPeerConnectionEvents(pc) {
        // Track connection health
        pc.onconnectionstatechange = () => {
            const state = pc.connectionState;
            console.log("🔌 PC state:", state);

            if (state === "connected") {
                this.lastConnected = Date.now();
            }

            if (state === "disconnected") {
                console.log("🔌 Connection disconnected - restarting ICE");
                this.restartIce();
            } else if (state === "failed") {
                console.error("❌ Connection failed - ICE restart won't help, requesting new offer");
                this.requestNewOffer();
            }
        };

        pc.oniceconnectionstatechange = () => {
            console.log("🧊 ICE state:", pc.iceConnectionState);

            if (pc.iceConnectionState === 'failed') {
                this._dumpIceStats?.('iceConnectionState_failed');
            }
        };

        pc.onicecandidateerror = (event) => {
            console.error('❌ [Viewer] ICE candidate error', {
                errorCode: event?.errorCode,
                errorText: event?.errorText,
                url: event?.url,
                hostCandidate: event?.hostCandidate,
                port: event?.port
            });
        };

        // Helper used above to dump stats on failure/disconnect
        this._dumpIceStats = async (reason) => {
            try {
                if (!pc || typeof pc.getStats !== 'function') return;
                const stats = await pc.getStats();

                let selectedPair = null;
                const localCandidates = new Map();
                const remoteCandidates = new Map();
                const candidatePairs = [];

                stats.forEach((report) => {
                    if (report.type === 'local-candidate') localCandidates.set(report.id, report);
                    if (report.type === 'remote-candidate') remoteCandidates.set(report.id, report);

                    if (report.type === 'candidate-pair') {
                        candidatePairs.push(report);
                        if (report.selected || report.state === 'succeeded') {
                            if (!selectedPair || report.selected) selectedPair = report;
                        }
                    }
                });

                const pick = selectedPair || candidatePairs.find(p => p.state === 'in-progress') || candidatePairs[0];
                const local = pick?.localCandidateId ? localCandidates.get(pick.localCandidateId) : null;
                const remote = pick?.remoteCandidateId ? remoteCandidates.get(pick.remoteCandidateId) : null;

                console.log('📊 [Viewer] ICE stats snapshot', {
                    reason,
                    connectionState: pc.connectionState,
                    iceConnectionState: pc.iceConnectionState,
                    signalingState: pc.signalingState,
                    selectedPair: pick ? {
                        state: pick.state,
                        nominated: pick.nominated,
                        selected: pick.selected,
                        currentRoundTripTime: pick.currentRoundTripTime,
                        totalRoundTripTime: pick.totalRoundTripTime,
                        availableOutgoingBitrate: pick.availableOutgoingBitrate,
                        availableIncomingBitrate: pick.availableIncomingBitrate
                    } : null,
                    localCandidate: local ? {
                        candidateType: local.candidateType,
                        protocol: local.protocol,
                        address: local.address,
                        port: local.port,
                        url: local.url
                    } : null,
                    remoteCandidate: remote ? {
                        candidateType: remote.candidateType,
                        protocol: remote.protocol,
                        address: remote.address,
                        port: remote.port,
                        url: remote.url
                    } : null
                });
            } catch (e) {
                console.warn('⚠️ [Viewer] Failed to dump ICE stats', e);
            }
        };
    }

    registerEvents() {
        // Network status monitoring
        window.addEventListener("online", () => {
            console.log("🌐 Network restored");
        });

        window.addEventListener("offline", () => {
            console.log("📵 Network lost - will retry on restore");
        });
    }

    startMonitoring() {
        this.monitorTimer = setInterval(() => this.verifyConnection(), this.checkInterval);
    }

    verifyConnection() {
        // Check if peer connection exists
        if (!this.pc) {
            console.warn("⚠️ [Viewer] Peer connection is null, stopping monitoring");
            // Stop monitoring to prevent repeated null checks
            if (this.monitorTimer) {
                clearInterval(this.monitorTimer);
                this.monitorTimer = null;
            }
            return;
        }
        
        const state = this.pc.connectionState;
        const iceState = this.pc.iceConnectionState;

        // Don't consider it stale if we're still connecting or if ICE is connecting
        if (state === "connected" || state === "connecting" || iceState === "connecting") {
            // Update lastConnected when making progress or when connected
            if (state === "connecting" || iceState === "connecting" || state === "connected") {
                this.lastConnected = Date.now();
                console.log("🔗 Connection progress - updating lastConnected", {
                    state, iceState, lastConnected: this.lastConnected
                });
            }
            return;
        }

        const stale = Date.now() - this.lastConnected > this.staleThreshold;

        if (stale) {
            console.log("⚠️ Connection stale → requesting new offer", {
                connectionState: state,
                iceConnectionState: iceState,
                timeSinceLastConnected: Date.now() - this.lastConnected
            });

            // Auto-trigger pipeline restart if needed
            this.ensurePipelineActive();

            // Fix 5: Throttle offer requests to prevent spam
            if (this.lastOfferRequest &&
                Date.now() - this.lastOfferRequest < 8000) {
                return;
            }

            this.lastOfferRequest = Date.now();
            this.socket.emit("viewer_request_offer", {
                session_id: this.sessionId
            });
        }
    }
    
    // Auto-start pipeline for new viewers
    ensurePipelineActive() {
        if (window.liveSessionView) {
            console.log('💡 [Viewer] Ensuring pipeline is active...');
            // Trigger pipeline start if not already active
            if (!window.liveSessionView.pipelineActive) {
                console.log('🔄 [Viewer] Auto-starting pipeline...');
                window.liveSessionView.startPipeline();
            }
        }
    }

    // ✅ Add requestOffer function with proper state checking
    requestOffer() {
        if (this.hostReady === undefined) this.hostReady = false;
        if (this.retryCount === undefined) this.retryCount = 0;
        if (this.maxRetries === undefined) this.maxRetries = 5;
        
        // Check if host is ready
        if (!this.hostReady) {
            console.log('⏳ [Viewer] Host not ready yet → skip request');
            return;
        }
        
        // Check retry limits
        if (this.retryCount >= this.maxRetries) {
            console.warn(`❌ [Viewer] Max retries reached (${this.maxRetries}), stopping requests`);
            return;
        }
        
        this.retryCount++;
        console.log(`📤 [Viewer] Requesting offer (attempt ${this.retryCount}/${this.maxRetries})`);

        // Prefer deterministic readiness-based trigger
        this.socket.emit('viewer_ready', { sessionId: String(this.sessionId) });
    }

    // Request a completely new offer when connection fails (ICE restart won't help)
    requestNewOffer() {
        const now = Date.now();
        const minIntervalMs = 4000;
        if (now - this.lastReofferAt < minIntervalMs) {
            console.warn('⚠️ [Viewer] Re-offer request throttled');
            return;
        }

        this.reofferAttempts += 1;
        if (this.reofferAttempts > this.maxReofferAttempts) {
            console.error(`🚫 [Viewer] Max re-offer attempts reached (${this.maxReofferAttempts}) - stopping`);
            return;
        }

        this.lastReofferAt = now;
        console.log(`🔄 [Viewer] Requesting new offer due to connection failure (attempt ${this.reofferAttempts}/${this.maxReofferAttempts})`);

        // Properly destroy the failed peer connection
        this.destroyPeer();

        // Trigger host offer via deterministic readiness flow (app.py viewer_ready -> viewer_joined)
        this.socket.emit('viewer_ready', { sessionId: String(this.sessionId) });
    }

    async restartIce() {
        try {
            console.log("🧊 Restarting ICE");

            const offer = await this.pc.createOffer({ iceRestart: true });
            await this.pc.setLocalDescription(offer);

            this.socket.emit("webrtc-renegotiate", {
                session_id: this.sessionId,
                offer: offer
            });
        } catch (error) {
            console.error("❌ ICE restart failed:", error);
            
            // Fallback: try to re-establish connection without ICE restart
            console.log("🔄 Attempting connection recovery without ICE restart...");
            try {
                const newOffer = await this.pc.createOffer();
                await this.pc.setLocalDescription(newOffer);
                
                this.socket.emit("webrtc-renegotiate", {
                    session_id: this.sessionId,
                    offer: newOffer
                });
                
                console.log("✅ Connection recovery initiated");
            } catch (recoveryError) {
                console.error("❌ Connection recovery failed:", recoveryError);
                
                // Last resort: notify user of connection failure
                if (window.liveSessionView) {
                    window.liveSessionView.showNotification(
                        'Connection failed. Please refresh the page.', 
                        'error'
                    );
                }
            }
        }
    }

    destroy() {
        if (this.monitorTimer) {
            clearInterval(this.monitorTimer);
            this.monitorTimer = null;
        }
    }
}

// 🎥 Stable Viewer WebRTC Core (Drop-in)
class WebRTCViewerCore {
    constructor(socket, sessionId) {
        this.socket = socket;
        this.sessionId = sessionId;

        this.pc = null;
        this.hostSid = null;

        // Fix 3: Use consistent iceQueue naming
        this.iceQueue = [];
        this.remoteDescSet = false;
        this.processingOffer = false;
        this.lastOfferSdp = null;
        this.lastOfferAt = 0;
        this._mlineRetryInProgress = false;
        this.reofferAttempts = 0;
        this.maxReofferAttempts = 3;
        this.lastReofferAt = 0;
        
        // Dynamic queuing system
        this.offerQueue = [];
        this.signalingState = 'stable';

        const forceRelay = (
            (typeof window !== 'undefined' && window.WEBRTC_FORCE_RELAY === true) ||
            (typeof localStorage !== 'undefined' && localStorage.getItem('WEBRTC_FORCE_RELAY') === '1')
        );

        this.config = {
            iceTransportPolicy: forceRelay ? "relay" : "all",
            iceServers: [
                // Primary STUN servers
                { urls: "stun:stun1.l.google.com:19302" },
                { urls: "stun:stun2.l.google.com:19302" },
                { urls: "stun:stun3.l.google.com:19302" },
                { urls: "stun:stun4.l.google.com:19302" },
                
                // Backup STUN servers
                { urls: "stun:stun.l.google.com:19302" },
                { urls: "stun:stun.services.mozilla.com" },
                
                // Working TURN server with proper credentials
                {
                    urls: [
                        "turn:openrelay.metered.ca:80",
                        "turn:openrelay.metered.ca:443",
                        "turn:openrelay.metered.ca:443?transport=tcp"
                    ],
                    username: "openrelayproject",
                    credential: "openrelayproject"
                }
            ]
        };

        this.registerSocketHandlers();
        
        // Initialize monitoring properties
        this.monitorTimer = null;
        this.checkInterval = 3000; // Check every 3 seconds
        this.lastConnected = Date.now(); // Initialize to current time, not 0
        
        // Initialize peer connection immediately
        this.ensurePeer();
    }

    // Add isReady method for compatibility
    isReady() {
        return this.pc !== null;
    }

    // Add flushQueuedOffers method to process queued offers
    flushQueuedOffers() {
        if (!window.liveSessionView || !window.liveSessionView._queuedWebRTCOffer) {
            return;
        }
        
        const queuedOffers = window.liveSessionView._queuedWebRTCOffer;
        // Handle both array and single item cases
        const offersArray = Array.isArray(queuedOffers) ? queuedOffers : [queuedOffers].filter(Boolean);
        
        if (offersArray.length > 0) {
            console.log(`🚀 [Viewer] Processing ${offersArray.length} queued offers`);
            offersArray.forEach((offerData, index) => {
                console.log(`📤 [Viewer] Processing queued offer ${index + 1}`);
                this.handleOffer(offerData);
            });
            window.liveSessionView._queuedWebRTCOffer = [];
        }
    }

    // Add flushQueuedICE method to process queued ICE candidates
    flushQueuedICE() {
        if (!window.liveSessionView || !window.liveSessionView._queuedWebRTCICE) {
            return;
        }
        
        const queuedICE = window.liveSessionView._queuedWebRTCICE;
        // Handle both array and single item cases
        const iceArray = Array.isArray(queuedICE) ? queuedICE : [queuedICE].filter(Boolean);
        
        if (iceArray.length > 0) {
            console.log(`🧊 [Viewer] Processing ${iceArray.length} queued ICE candidates`);
            iceArray.forEach((iceData, index) => {
                console.log(`📤 [Viewer] Processing queued ICE candidate ${index + 1}`);
                this.handleIceCandidate(iceData);
            });
            window.liveSessionView._queuedWebRTCICE = [];
        }
    }

    registerSocketHandlers() {
        // WebRTC offer handling is now delegated from live_session_view.js
        // Remove duplicate handler to prevent "Cannot set local answer when createAnswer has not been called"
        
        // Fallback: also listen for offers here so we never miss them due to listener-registration timing.
        // This is safe because handleOffer() has locking/queueing to avoid signaling-state races.
        this.socket.on('host_offer', (data) => {
            try {
                console.log('📥 [Viewer] host_offer received (core fallback)');

                if (window.liveSessionView) {
                    if (!window.liveSessionView._queuedWebRTCOffer) {
                        window.liveSessionView._queuedWebRTCOffer = [];
                    }
                    window.liveSessionView._queuedWebRTCOffer = [data];
                    setTimeout(() => this.flushQueuedOffers(), 0);
                } else {
                    this.handleOffer(data);
                }
            } catch (e) {
                console.error('❌ [Viewer] host_offer fallback handler failed:', e);
            }
        });

        this.socket.on('webrtc-offer', (data) => {
            try {
                console.log('📥 [Viewer] webrtc-offer received (core fallback)');

                if (window.liveSessionView) {
                    if (!window.liveSessionView._queuedWebRTCOffer) {
                        window.liveSessionView._queuedWebRTCOffer = [];
                    }
                    window.liveSessionView._queuedWebRTCOffer = [data];
                    setTimeout(() => this.flushQueuedOffers(), 0);
                } else {
                    this.handleOffer(data);
                }
            } catch (e) {
                console.error('❌ [Viewer] webrtc-offer fallback handler failed:', e);
            }
        });

        this.socket.on("webrtc-ice", (data) => {
            this.handleIce(data);
        });
        
        // ✅ Add host_ready handler for proper synchronization
        this.socket.on("host_ready", (data) => {
            if (this.seenHostReady === undefined) this.seenHostReady = false;
            
            if (this.seenHostReady) {
                console.log('⚠️ [Viewer] host_ready already received, ignoring duplicate');
                return;
            }
            this.seenHostReady = true;
            this.hostReady = true;
            
            console.log('🎯 [Viewer] Host READY → requesting offer');
            console.log('📊 [Viewer] Host stream info:', data.stream_info);
            
            // Reset retry count when host becomes ready
            this.retryCount = 0;
            
            // Now request the offer
            this.requestOffer();
        });
        
        // ✅ Add deduplication for user_joined events
        this.socket.on('user_joined', (data) => {
            // Initialize seenUsers if not exists (safety check)
            if (!this.seenUsers) {
                this.seenUsers = new Set();
            }
            
            if (this.seenUsers.has(data.sid)) {
                console.log('⚠️ [Viewer] Duplicate user_joined event for:', data.sid);
                return;
            }
            this.seenUsers.add(data.sid);
            
            const displayName = data.display_name || data.username || data.user_name || data.name || 'Viewer';
            console.log(`👋 [Viewer] User joined: ${displayName} (${data.role})`);

            if (data.role === 'host') {
                console.log('🎥 [Viewer] Host detected in session');
                // Don't request offer here - wait for host_ready signal
            }
        });
    }

    ensurePeer() {
        // Check if existing peer connection is valid
        if (this.pc) {
            // If peer connection is closed, destroy it and create a new one
            if (this.pc.signalingState === 'closed' || this.pc.connectionState === 'closed') {
                console.warn('⚠️ [Viewer] Existing peer connection is closed, destroying it');
                this.destroyPeer();
            } else {
                console.log('🔄 [Viewer] Using existing peer connection:', {
                    signalingState: this.pc.signalingState,
                    connectionState: this.pc.connectionState,
                    iceConnectionState: this.pc.iceConnectionState
                });
                return this.pc; // Return existing valid connection
            }
        }

        console.log("🎥 [Viewer] Creating receiver peer");

        const pc = new RTCPeerConnection(this.config);
        this.pc = pc;
        
        console.log('✅ [Viewer] Peer connection created:', {
            signalingState: pc.signalingState,
            connectionState: pc.connectionState,
            iceConnectionState: pc.iceConnectionState
        });

        // Start monitoring now that we have a peer connection
        if (!this.monitorTimer) {
            console.log('🔍 [DEBUG] Checking startMonitoring method:', typeof this.startMonitoring);
            console.log('🔍 [DEBUG] Available methods:', Object.getOwnPropertyNames(Object.getPrototypeOf(this)));
            if (typeof this.startMonitoring === 'function') {
                this.startMonitoring();
            } else {
                console.error('❌ [DEBUG] startMonitoring is not a function!');
            }
        }

        // Register peer connection event handlers
        this.registerPeerConnectionEvents(pc);

        // Add connection state monitoring
        pc.onconnectionstatechange = () => {
            console.log('🔗 [Viewer] Connection state changed:', pc.connectionState);
            if (pc.connectionState === 'failed') {
                console.error('❌ [Viewer] Connection failed - possible causes:');
                console.error('  - Network connectivity issues');
                console.error('  - Firewall blocking WebRTC');
                console.error('  - Host not reachable');
                console.error('  - ICE negotiation failed');
                
                // Auto-retry connection after delay
                setTimeout(() => {
                    console.log('🔄 [Viewer] Attempting to restart failed connection...');
                    this.restartConnection();
                }, 3000);
            }
        };

        pc.oniceconnectionstatechange = () => {
            console.log('🧊 [Viewer] ICE connection state changed:', pc.iceConnectionState);
            if (pc.iceConnectionState === 'failed') {
                console.error('❌ [Viewer] ICE connection failed - possible causes:');
                console.error('  - No compatible ICE candidates');
                console.error('  - NAT traversal failure');
                console.error('  - TURN server issues');
            }
        };

        pc.onsignalingstatechange = () => {
            console.log('📡 [Viewer] Signaling state changed:', pc.signalingState);
        };

        // Add ICE candidate type logging for debugging
        pc.onicecandidate = (event) => {
            if (event.candidate) {
                console.log('🧊 [Viewer] ICE candidate gathered:', {
                    type: event.candidate.type,
                    protocol: event.candidate.protocol,
                    address: event.candidate.address,
                    port: event.candidate.port,
                    foundation: event.candidate.foundation,
                    relatedAddress: event.candidate.relatedAddress,
                    relatedPort: event.candidate.relatedPort
                });
                
                // Critical: Log if we get relay candidates (TURN)
                if (event.candidate.type === 'relay') {
                    console.log('✅ [Viewer] TURN RELAY candidate found - TURN is working!');
                } else if (event.candidate.type === 'srflx') {
                    console.log('🌐 [Viewer] STUN candidate found - public address discovered');
                } else if (event.candidate.type === 'host') {
                    console.log('🏠 [Viewer] Host candidate found - local network');
                }
            } else {
                console.log('🧊 [Viewer] ICE gathering complete - no more candidates');
            }
        };

        // Add connection timeout
        setTimeout(() => {
            if (pc.connectionState === 'new' || pc.connectionState === 'connecting') {
                console.warn('⏰ [Viewer] Connection timeout - restarting...');
                this.restartConnection();
            }
        }, 15000); // 15 second timeout

        pc.addTransceiver("video", { direction: "recvonly" });
        pc.addTransceiver("audio", { direction: "recvonly" });

        pc.ontrack = (event) => {
            const stream = event.streams[0];
            const track = event.track;

            console.log("🎬 remote stream received", {
                trackKind: track?.kind,
                trackId: track?.id,
                trackEnabled: track?.enabled,
                trackLabel: track?.label,
                streamId: stream?.id,
                streamTracks: stream?.getTracks().map(t => ({ kind: t.kind, id: t.id, enabled: t.enabled })) || []
            });

            if (!track) {
                console.error("❌ No track received in ontrack event!");
                return;
            }

            if (!stream) {
                console.error("❌ No stream received in ontrack event!");
                return;
            }

            if (window.liveSessionView) {
                console.log("📺 Attaching stream to viewer with proper routing");

                // Use enhanced stream detection to route to correct element
                if (track.kind === 'video') {
                    const isScreenShare = (this.lastOfferMediaType === 'screen') || window.liveSessionView.detectScreenShareStream?.(track, stream);

                    if (isScreenShare) {
                        console.log("🖥️ Routing to screen share element");
                        window.liveSessionView.attachViewerScreenStream(stream);
                    } else {
                        console.log("🎥 Routing to camera element");
                        window.liveSessionView.attachViewerCameraStream(stream);
                    }
                } else if (track.kind === 'audio') {
                    // Audio tracks are handled within the attachment methods
                    console.log("🔊 Audio track received, will be added to video elements");
                }
            } else {
                console.error("❌ window.liveSessionView not available!");
            }
        };

        // Handle signaling state changes to process queued offers
        pc.onsignalingstatechange = () => {
            console.log('🔄 [Viewer] Signaling state changed to:', pc.signalingState);
            this.signalingState = pc.signalingState;

            // Process queued offers when we become stable
            if (pc.signalingState === 'stable' && this.offerQueue.length > 0) {
                console.log('📋 [Viewer] Processing queued offers, count:', this.offerQueue.length);
                const nextOffer = this.offerQueue.shift();
                this.processOffer(nextOffer, pc);
            }
        };

        pc.onicecandidate = (event) => {
            if (!event.candidate || !this.hostSid) return;

            // Prefer improved flow when we have a session id
            if (this.sessionId !== undefined && this.sessionId !== null && String(this.sessionId).length > 0) {
                this.socket.emit('ice_candidate', {
                    session_id: String(this.sessionId),
                    target_sid: 'host',
                    candidate: event.candidate
                });
            } else {
                // Legacy fallback
                this.socket.emit("webrtc-ice", {
                    toSid: this.hostSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    candidate: event.candidate
                });
            }
        };

        // Initialize resilience monitoring
        this.resilience = new WebRTCResilience(pc, this.socket, this.sessionId);

        // Flush any queued offers and ICE candidates now that peer is ready
        setTimeout(() => {
            this.flushQueuedOffers();
            this.flushQueuedICE();
        }, 100);

        return pc;
    }

    async handleOffer(data) {
        console.log("📥 OFFER received");
        console.log('🔍 [VIEWER CORE HANDLING OFFER]');

        // Deduplicate identical offers (host_offer + legacy webrtc-offer) to avoid double-processing.
        const incomingSdp = data?.offer?.sdp;
        if (incomingSdp) {
            const now = Date.now();
            if (this.lastOfferSdp === incomingSdp && (now - (this.lastOfferAt || 0)) < 5000) {
                console.warn('⚠️ [Viewer] Duplicate offer SDP received within window - ignoring');
                return;
            }
            this.lastOfferSdp = incomingSdp;
            this.lastOfferAt = now;
        }
        
        // Fix 1: Set hostSid from the offer data
        this.hostSid = data.fromSid;
        this.lastOfferMediaType = data?.mediaType || null;

        // If offer includes a session id, prefer it (improved flow)
        if (data && (data.session_id !== undefined && data.session_id !== null)) {
            this.sessionId = data.session_id;
        }
        
        // Fix 2: Use processingOffer lock to prevent race conditions
        if (this.processingOffer) {
            console.log('⚠️ Already processing offer, queueing. Current state:', this.signalingState);
            this.offerQueue.push(data);
            return;
        }
        
        this.processingOffer = true;
        
        try {
            let pc = this.ensurePeer();
            
            // If peer connection is closed or already negotiated (e.g. host upgraded from camera to screen share),
            // recreate a fresh peer connection so the new host PC's SDP/DTLS applies cleanly.
            if (pc.signalingState === 'closed' || pc.connectionState === 'closed' || pc.remoteDescription) {
                console.warn('🔄 [Viewer] Recreating peer connection for fresh host offer');
                this.destroyPeer();
                this.processingOffer = true;
                pc = this.ensurePeer();
            }
            
            // Fix 1: Remove processingOffer from second guard - it's always true after setting above
            if (pc.signalingState !== "stable") {
                console.log('⚠️ peer not stable, queueing offer. Current state:', pc.signalingState);
                this.offerQueue.push(data);
                return;
            }
            
            await this.processOffer(data, pc);
        } finally {
            this.processingOffer = false;
        }
    }
    
    async processOffer(data, pc) {
        try {
            console.log("STATE BEFORE setRemoteDescription:", pc.signalingState);
            
            // Validate offer data before processing
            if (!data || !data.offer) {
                console.error('❌ Invalid offer data:', data);
                throw new Error('Offer data is missing or null');
            }
            
            // Validate offer structure
            if (!data.offer.type || !data.offer.sdp) {
                console.error('❌ Invalid offer structure:', data.offer);
                throw new Error('Offer missing required type or sdp fields');
            }
            
            console.log('🔍 Processing offer:', {
                type: data.offer.type,
                sdpLength: data.offer.sdp?.length || 0,
                signalingState: pc.signalingState
            });
            
            await pc.setRemoteDescription(new RTCSessionDescription(data.offer));
            
            console.log("STATE AFTER setRemoteDescription:", pc.signalingState);

            this.remoteDescSet = true;

            console.log("✅ remote description set");

            const answer = await pc.createAnswer();
            console.log("STATE AFTER createAnswer:", pc.signalingState);
            
            // Check signaling state before setting local description
            if (pc.signalingState !== 'have-remote-offer' && pc.signalingState !== 'have-local-offer') {
                console.error('🚫 [WebRTC] Invalid signaling state for setLocalDescription:', pc.signalingState);
                throw new Error(`Cannot set local description in state: ${pc.signalingState}`);
            }
            
            await pc.setLocalDescription(answer);
            console.log("STATE AFTER setLocalDescription:", pc.signalingState);

            console.log("📤 sending answer");

            // Prefer improved flow when we have a session id (and/or host_offer marker)
            if (
                data &&
                (data.session_id !== undefined && data.session_id !== null) &&
                String(data.session_id).length > 0
            ) {
                this.socket.emit('viewer_answer', {
                    session_id: String(data.session_id),
                    answer: {
                        type: answer.type,
                        sdp: answer.sdp
                    }
                });
            } else {
                // Legacy fallback
                this.socket.emit("webrtc-answer", {
                    toSid: this.hostSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    answer: answer
                });
            }

            // flush ICE queue
            await this.flushIceQueue();

        } catch (err) {
            console.error("❌ offer handling failed", err);

            // Common failure when multiple offers race: m-line order mismatch.
            // Recover by recreating the peer connection and retrying exactly once.
            const msg = String(err?.message || '');
            if (
                !this._mlineRetryInProgress &&
                (err?.name === 'InvalidAccessError' || msg.includes('m-lines') || msg.includes('m-lines in subsequent offer'))
            ) {
                this._mlineRetryInProgress = true;
                try {
                    console.warn('🔄 [Viewer] m-line mismatch detected - recreating peer and retrying offer once');
                    this.destroyPeer();
                    const freshPc = this.ensurePeer();
                    // Ensure we retry from a stable state
                    if (freshPc.signalingState === 'stable') {
                        await this.processOffer(data, freshPc);
                        return;
                    }
                } catch (retryErr) {
                    console.error('❌ [Viewer] Retry after m-line mismatch failed:', retryErr);
                } finally {
                    this._mlineRetryInProgress = false;
                }
            }
            
            // More detailed error logging
            if (err.message.includes('null') || err.message.includes('enum value')) {
                console.error('🚫 [WebRTC] Invalid offer data detected - this usually means the host sent a corrupted offer');
                console.error('🔍 Debug info:', {
                    data: data,
                    offerType: data?.offer?.type,
                    offerSdpLength: data?.offer?.sdp?.length || 0,
                    peerConnectionState: pc?.signalingState || 'unknown'
                });
                
                // Notify host that we need a fresh offer
                this.socket.emit("request_fresh_offer", {
                    toSid: this.hostSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    reason: "invalid_offer"
                });
            } else if (err.message.includes('signaling state')) {
                console.error('🚫 [WebRTC] Signaling state error - connection may be in transition');
                console.log('🔄 [WebRTC] Current signaling state:', pc?.signalingState);
            } else {
                console.error('🚫 [WebRTC] Unexpected error during offer processing:', err);
            }
            
            // Reset connection state if needed
            if (pc && pc.signalingState === 'closed') {
                console.log('🔄 [WebRTC] Connection closed, will need to re-establish');
            }
        }
    }

    destroyPeer() {
        // Stop monitoring
        if (this.monitorTimer) {
            clearInterval(this.monitorTimer);
            this.monitorTimer = null;
        }
        
        if (this.pc) {
            console.log('🗑️ [Viewer] Destroying peer connection');
            this.pc.close();
            this.pc = null;
        }
        
        // Reset state
        this.signalingState = null;
        this.remoteDescSet = false;
        this.processingOffer = false;
        
        // Clear queues
        this.offerQueue = [];
        this.iceQueue = [];
        
        console.log('✅ [Viewer] Peer connection destroyed and state reset');
    }

    async handleIce(data) {
        if (!data.candidate) return;

        const pc = this.ensurePeer();

        // Check if peer connection is in a valid state for adding ICE candidates
        if (!pc || pc.signalingState === 'closed' || pc.connectionState === 'closed') {
            console.warn("⚠️ [Viewer] Peer connection is closed, queueing ICE candidate");
            this.iceQueue.push(data.candidate);
            return;
        }

        // Fix 3: Check actual peer remote description state instead of flag
        if (!pc.remoteDescription) {
            console.log("🧊 [Viewer] No remote description yet, queueing ICE candidate");
            this.iceQueue.push(data.candidate);
            return;
        }

        try {
            await pc.addIceCandidate(new RTCIceCandidate(data.candidate));
            console.log("🧊 [Viewer] ICE candidate added successfully");
        } catch (err) {
            console.error("ICE add error", err);
            
            // If the error is due to invalid state, queue the candidate
            if (err.name === 'InvalidStateError') {
                console.warn("⚠️ [Viewer] Invalid state for ICE, queuing candidate");
                this.iceQueue.push(data.candidate);
            }
        }
    }

    // Add handleIceCandidate method for compatibility
    async handleIceCandidate(data) {
        return this.handleIce(data);
    }

    // Method to flush queued ICE candidates
    async flushIceQueue() {
        for (const c of this.iceQueue) {
            try {
                await this.pc.addIceCandidate(new RTCIceCandidate(c));
                console.log("🧊 [Viewer] Queued ICE candidate added successfully");
            } catch (err) {
                console.error("❌ Queued ICE add failed", err);
            }
        }
        this.iceQueue = [];
        console.log("✅ [Viewer] ICE queue flushed");
    }

    destroy() {
        if (this.resilience) {
            this.resilience.destroy();
            this.resilience = null;
        }
        
        if (this.pc) {
            this.pc.close();
            this.pc = null;
        }
    }

    startMonitoring() {
        // Flush any queued offers that arrived before the peer was fully usable.
        // NOTE: Do NOT overwrite the isReady() method.
        if (this.offerQueue && this.offerQueue.length > 0 && typeof this.isReady === 'function' && this.isReady()) {
            console.log(`🔄 [Viewer] Flushing ${this.offerQueue.length} queued offers after ready...`);
            const queued = [...this.offerQueue];
            this.offerQueue = [];
            queued.forEach((offerData) => {
                this.handleOffer(offerData);
            });
        }

        this.monitorTimer = setInterval(() => this.verifyConnection(), this.checkInterval);
    }

    verifyConnection() {
        // Check if peer connection exists
        if (!this.pc) {
            console.warn("⚠️ [Viewer] Peer connection is null, stopping monitoring");
            // Stop monitoring to prevent repeated null checks
            if (this.monitorTimer) {
                clearInterval(this.monitorTimer);
                this.monitorTimer = null;
            }
            return;
        }
        
        const state = this.pc.connectionState;
        const iceState = this.pc.iceConnectionState;

        // Don't consider it stale if we're still connecting or if ICE is connecting
        if (state === "connected" || state === "connecting" || iceState === "connecting") {
            // Update lastConnected when making progress or when connected
            if (state === "connecting" || iceState === "connecting" || state === "connected") {
                this.lastConnected = Date.now();
            }
            return;
        }

        // If disconnected or failed, check if it's been too long
        // ✅ CRITICAL FIX: If connection is stuck in "new" state, don't keep retrying
        if (state === "new" && iceState === "new") {
            // Check how long it's been stuck in "new" state
            const timeSinceLastConnected = Date.now() - this.lastConnected;
            const stuckThreshold = 30000; // 30 seconds
            
            if (timeSinceLastConnected > stuckThreshold) {
                console.error("❌ [Viewer] Connection stuck in 'new' state - destroying and requesting new offer");
                this.destroyPeer();
                this.requestNewOffer();
                return;
            } else {
                console.log(`⏳ [Viewer] Connection still in 'new' state (${Math.round(timeSinceLastConnected/1000)}s), waiting...`);
                return;
            }
        }

        // If disconnected or failed, check if it's been too long
        const timeSinceLastConnected = Date.now() - this.lastConnected;
        const staleThreshold = 15000; // 15 seconds

        if (timeSinceLastConnected > staleThreshold) {
            console.warn(`⚠️ Connection stale → requesting new offer`, {
                connectionState: state,
                iceConnectionState: iceState,
                timeSinceLastConnected
            });
            
            // Check if we should restart ICE or request new offer
            if (state === "failed" || iceState === "failed") {
                console.log("❌ Connection failed - ICE restart won't help, requesting new offer");
                this.requestNewOffer();
            } else {
                console.log("🧊 Connection disconnected - trying ICE restart");
                this.restartIce();
            }
        }
    }

    requestNewOffer() {
        console.log("🔄 Requesting new offer due to connection failure");
        
        // Properly destroy the failed peer connection
        this.destroyPeer();
        
        // Trigger host offer via deterministic readiness flow
        this.socket.emit('viewer_ready', { sessionId: String(this.sessionId) });
    }

    async restartIce() {
        try {
            console.log("🧊 Restarting ICE");

            const offer = await this.pc.createOffer({ iceRestart: true });
            await this.pc.setLocalDescription(offer);

            this.socket.emit("webrtc-renegotiate", {
                session_id: this.sessionId,
                offer: offer
            });
        } catch (error) {
            console.error("❌ ICE restart failed:", error);
            
            // Fallback: try to re-establish connection without ICE restart
            console.log("🔄 Attempting connection recovery without ICE restart...");
            try {
                const newOffer = await this.pc.createOffer();
                await this.pc.setLocalDescription(newOffer);
                
                this.socket.emit("webrtc-renegotiate", {
                    session_id: this.sessionId,
                    offer: newOffer
                });
            } catch (fallbackError) {
                console.error("❌ Connection recovery failed:", fallbackError);
            }
        }
    }

    registerPeerConnectionEvents(pc) {
        const dumpIceStats = async (reason) => {
            try {
                if (!pc || typeof pc.getStats !== 'function') return;
                const stats = await pc.getStats();

                let selectedPair = null;
                const localCandidates = new Map();
                const remoteCandidates = new Map();
                const pairs = [];

                stats.forEach((r) => {
                    if (r.type === 'local-candidate') localCandidates.set(r.id, r);
                    if (r.type === 'remote-candidate') remoteCandidates.set(r.id, r);
                    if (r.type === 'candidate-pair') {
                        pairs.push(r);
                        if (r.selected) selectedPair = r;
                    }
                });

                const pair = selectedPair || pairs.find(p => p.state === 'succeeded') || pairs.find(p => p.state === 'in-progress') || pairs[0];
                const local = pair?.localCandidateId ? localCandidates.get(pair.localCandidateId) : null;
                const remote = pair?.remoteCandidateId ? remoteCandidates.get(pair.remoteCandidateId) : null;

                console.log('📊 [Viewer] ICE stats snapshot', {
                    reason,
                    connectionState: pc.connectionState,
                    iceConnectionState: pc.iceConnectionState,
                    signalingState: pc.signalingState,
                    pair: pair ? {
                        state: pair.state,
                        nominated: pair.nominated,
                        selected: pair.selected,
                        currentRoundTripTime: pair.currentRoundTripTime,
                        totalRoundTripTime: pair.totalRoundTripTime
                    } : null,
                    localCandidate: local ? {
                        candidateType: local.candidateType,
                        protocol: local.protocol,
                        address: local.address,
                        port: local.port,
                        url: local.url
                    } : null,
                    remoteCandidate: remote ? {
                        candidateType: remote.candidateType,
                        protocol: remote.protocol,
                        address: remote.address,
                        port: remote.port,
                        url: remote.url
                    } : null
                });
            } catch (e) {
                console.warn('⚠️ [Viewer] ICE stats dump failed', e);
            }
        };

        pc.onconnectionstatechange = async () => {
            console.log(`🔌 PC state: ${pc.connectionState}`);
            
            if (pc.connectionState === 'connected') {
                this.lastConnected = Date.now();
                return;
            }

            if (pc.connectionState === 'failed') {
                await dumpIceStats('connectionState_failed');
                console.log('❌ Connection failed - ICE restart won\'t help, requesting new offer');
                this.requestNewOffer();
                return;
            }

            if (pc.connectionState === 'disconnected') {
                await dumpIceStats('connectionState_disconnected');
            }
        };

        pc.oniceconnectionstatechange = async () => {
            console.log("🧊 ICE state:", pc.iceConnectionState);

            if (pc.iceConnectionState === 'failed') {
                await dumpIceStats('iceConnectionState_failed');
            }
        };

        pc.onicecandidateerror = (event) => {
            // Filter out common TURN server errors to reduce console spam
            if (event?.errorCode === 701) {
                // Error 701: TURN server connection failed - this is common with public TURN servers
                console.warn('⚠️ [Viewer] TURN server connection failed (error 701)', {
                    server: event?.url?.split('?')[0], // Remove sensitive params
                    candidate: event?.hostCandidate
                });
                
                // Don't treat TURN server failures as critical - they're expected with public servers
                return;
            }
            
            console.error('❌ [Viewer] ICE candidate error', {
                errorCode: event?.errorCode,
                errorText: event?.errorText,
                url: event?.url,
                hostCandidate: event?.hostCandidate,
                port: event?.port
            });
            
            // For other ICE errors, consider connection restart
            if (event?.errorCode >= 500 && this.pc) {
                console.warn('🔄 [Viewer] Critical ICE error detected, may restart connection');
                // Don't restart immediately - let ICE negotiation try other candidates first
            }
        };
    }

    // Add missing requestOffer method for WebRTCViewerCore
    requestOffer() {
        // Initialize properties if not exists (safety checks)
        if (!this.hostReady !== false) this.hostReady = false;
        if (!this.retryCount) this.retryCount = 0;
        if (!this.maxRetries) this.maxRetries = 5;
        
        // Check if host is ready
        if (!this.hostReady) {
            console.log('⏳ [Viewer] Host not ready yet → skip request');
            return;
        }
        
        // Check retry limits
        if (this.retryCount >= this.maxRetries) {
            console.warn(`❌ [Viewer] Max retries reached (${this.maxRetries}), stopping requests`);
            return;
        }
        
        this.retryCount++;
        console.log(`📤 [Viewer] Requesting offer (attempt ${this.retryCount}/${this.maxRetries})`);

        // Prefer deterministic readiness-based trigger
        this.socket.emit('viewer_ready', { sessionId: String(this.sessionId) });
    }

    // Restart failed WebRTC connection
    restartConnection() {
        console.log('🔄 [Viewer] Restarting WebRTC connection...');
        
        // Destroy existing peer connection
        if (this.pc) {
            this.pc.close();
            this.pc = null;
        }
        
        // Reset state
        this.remoteDescSet = false;
        this.processingOffer = false;
        this.lastOfferSdp = null;
        this.lastOfferAt = 0;
        
        // Create new peer connection
        this.ensurePeer();
        
        // Request new offer from host
        console.log('📤 [Viewer] Requesting new offer after restart...');
        this.socket.emit('viewer_request_offer', {
            session_id: this.sessionId,
            viewer_sid: this.socket.id
        });
    }
}

// 🎥 Stable Host WebRTC Core (Drop-in)
class WebRTCHostCore {
    constructor(socket, sessionId) {
        this.socket = socket;
        this.sessionId = sessionId;

        this.viewerPeers = new Map();
        this.localStream = null;

        this.config = {
            iceServers: [
                { urls: "stun:stun.l.google.com:19302" },
                { urls: "stun:stun1.l.google.com:19302" },
                {
                    urls: [
                        "turn:openrelay.metered.ca:80",
                        "turn:openrelay.metered.ca:443",
                        "turn:openrelay.metered.ca:443?transport=tcp",
                        "turns:openrelay.metered.ca:443?transport=tcp"
                    ],
                    username: "openrelayproject",
                    credential: "openrelayproject"
                }
            ]
        };

        this.registerSocketHandlers();
    }

    registerSocketHandlers() {
        this.socket.on("viewer_request_offer", async (data, ack) => {
            // Fix 5: Remove dangerous fallback to this.socket.id (host SID)
            const viewerSid = data.sid || data.viewer_sid || data.fromSid;
            
            if (!viewerSid) {
                console.error("❌ viewer_request_offer missing viewer sid");
                if (ack) ack({ ok: false, error: "Missing viewer sid" });
                return;
            }
            
            console.log("👀 viewer requesting stream:", viewerSid);

            await this.createPeerForViewer(viewerSid);

            if (ack) ack({ ok: true });
        });

        this.socket.on("webrtc-answer", async (data) => {
            // Fix 3: Use safer viewerSid extraction pattern
            const viewerSid = data.fromSid || data.viewer_sid || data.sid || data.toSid;
            const pc = this.viewerPeers.get(viewerSid);

            if (!pc) return;

            console.log("📥 answer received from viewer", viewerSid);

            await pc.setRemoteDescription(
                new RTCSessionDescription(data.answer)
            );
        });

        this.socket.on("webrtc-ice", async (data) => {
            // Fix 3: Use safer viewerSid extraction pattern
            const viewerSid = data.fromSid || data.viewer_sid || data.sid || data.toSid;
            const pc = this.viewerPeers.get(viewerSid);

            if (!pc) return;

            try {
                await pc.addIceCandidate(
                    new RTCIceCandidate(data.candidate)
                );
            } catch (err) {
                console.error("ICE add error", err);
            }
        });

        this.socket.on("viewer_left", (data) => {
            this.removeViewer(data.sid);
        });
    }

    async setLocalStream(stream) {
        console.log("🎥 host stream set");

        this.localStream = stream;

        for (const pc of this.viewerPeers.values()) {
            stream.getTracks().forEach(track => {
                pc.addTrack(track, this.localStream);
            });
        }
    }

    async createPeerForViewer(viewerSid) {
        if (this.viewerPeers.has(viewerSid)) {
            console.warn("peer already exists", viewerSid);
            return;
        }

        // Fix 2: Delay peer creation until host stream exists
        if (!this.localStream) {
            console.warn("⏳ host stream not ready yet - queue viewer");
            setTimeout(() => this.createPeerForViewer(viewerSid), 500);
            return;
        }

        console.log("🧩 creating peer for viewer", viewerSid);

        const pc = new RTCPeerConnection(this.config);

        this.viewerPeers.set(viewerSid, pc);

        if (this.localStream) {
            this.localStream.getTracks().forEach(track => {
                pc.addTrack(track, this.localStream);
            });
        }

        pc.onicecandidate = (event) => {
            if (!event.candidate) return;

            this.socket.emit("webrtc-ice", {
                toSid: viewerSid,
                fromSid: this.socket.id,
                roomId: `live:${this.sessionId}`,
                candidate: event.candidate
            });
        };

        pc.onconnectionstatechange = () => {
            console.log(
                "🔗 viewer",
                viewerSid,
                "connection:",
                pc.connectionState
            );

            if (pc.connectionState === "failed" ||
                pc.connectionState === "disconnected") {

                this.removeViewer(viewerSid);
            }
        };

        const offer = await pc.createOffer({
            offerToReceiveVideo: false,
            offerToReceiveAudio: false
        });

        await pc.setLocalDescription(offer);

        console.log("📤 sending offer to viewer", viewerSid);

        this.socket.emit("webrtc-offer", {
            toSid: viewerSid,
            fromSid: this.socket.id,
            roomId: `live:${this.sessionId}`,
            offer: offer,
            mediaType: "camera"
        });
    }

    removeViewer(viewerSid) {
        const pc = this.viewerPeers.get(viewerSid);

        if (!pc) return;

        console.log("❌ removing viewer peer", viewerSid);

        pc.close();

        this.viewerPeers.delete(viewerSid);
    }

    async replaceVideoTrack(track) {
        console.log("🔁 replacing video track");

        for (const pc of this.viewerPeers.values()) {
            // Fix 4: Use optional chaining and check for sender existence
            const sender = pc.getSenders().find(
                s => s.track?.kind === "video"
            );

            if (!sender) {
                console.warn("⚠️ no video sender found");
                continue;
            }

            await sender.replaceTrack(track);
        }
    }

    startMonitoring() {
        this.monitorTimer = setInterval(() => this.verifyConnection(), this.checkInterval);
    }

    verifyConnection() {
        // Check if peer connection exists
        if (!this.pc) {
            console.warn("⚠️ [Viewer] Peer connection is null, stopping monitoring");
            // Stop monitoring to prevent repeated null checks
            if (this.monitorTimer) {
                clearInterval(this.monitorTimer);
                this.monitorTimer = null;
            }
            return;
        }
        
        const state = this.pc.connectionState;
        const iceState = this.pc.iceConnectionState;

        // Don't consider it stale if we're still connecting or if ICE is connecting
        if (state === "connected" || state === "connecting" || iceState === "connecting") {
            // Update lastConnected when making progress or when connected
            if (state === "connecting" || iceState === "connecting" || state === "connected") {
                this.lastConnected = Date.now();
            }
            return;
        }

        // If disconnected or failed, check if it's been too long
        const timeSinceLastConnected = Date.now() - this.lastConnected;
        const staleThreshold = 15000; // 15 seconds

        if (timeSinceLastConnected > staleThreshold) {
            console.warn(`⚠️ Connection stale → requesting new offer`, {
                connectionState: state,
                iceConnectionState: iceState,
                timeSinceLastConnected
            });
            
            // Check if we should restart ICE or request new offer
            if (state === "failed" || iceState === "failed") {
                console.log("❌ Connection failed - ICE restart won't help, requesting new offer");
                this.requestNewOffer();
            } else {
                console.log("🧊 Connection disconnected - trying ICE restart");
                this.restartIce();
            }
        }
    }

    destroyPeer() {
        if (this.monitorTimer) {
            clearInterval(this.monitorTimer);
            this.monitorTimer = null;
        }
        
        if (this.pc) {
            this.pc.close();
            this.pc = null;
        }
        
        this.lastConnected = 0;
    }
}

// Global exports for browser usage (only if not already exported)
if (typeof window.LiveSessionWebRTC === 'undefined') {
    window.LiveSessionWebRTC = LiveSessionWebRTC;
    console.log("✅ LiveSessionWebRTC class defined and exported");
}
if (typeof window.WebRTCViewerCore === 'undefined') {
    window.WebRTCViewerCore = WebRTCViewerCore;
}
if (typeof window.WebRTCHostCore === 'undefined') {
    window.WebRTCHostCore = WebRTCHostCore;
}
if (typeof window.WebRTCResilience === 'undefined') {
    window.WebRTCResilience = WebRTCResilience;
}

} // End guard clause for LiveSessionWebRTC
