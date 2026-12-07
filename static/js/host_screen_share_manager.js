/**
 * Robust Host Screen Share Manager
 * Handles queued viewers, ICE retry, and mixed audio
 */

class HostScreenShareManager {
    constructor(roomId, socket) {
        this.roomId = roomId;
        
        // Use shared socket from LiveSocketManager if available
        if (window.liveSocket) {
            this.socket = window.liveSocket.getInstance();
            console.log('🔗 [Host] Using shared socket from LiveSocketManager');
        } else {
            this.socket = socket;
            console.log('🔗 [Host] Using provided socket');
        }
        
        this.localStream = null;
        this.isSharing = false;
        this.isScreenSharing = false;
        this._screenCaptureStream = null;
        this._audioContext = null;
        this.peerConnections = new Map(); // viewerSid -> RTCPeerConnection
        this.queuedViewers = new Set();   // viewerSids waiting for stream
        this.offerInProgress = new Set(); // viewerSids currently generating an offer
        this.iceRetryLimit = 3;
        this.iceRetries = new Map();     // viewerSid -> retry count

        this.offerCreatedAt = new Map(); // viewerSid -> ms timestamp

        // Track which viewers are using improved signaling so we can avoid legacy duplicates
        this.improvedViewers = new Set();
        
        // ✅ Add answer queuing system to prevent InvalidStateError
        this.pendingAnswers = new Map(); // viewerSid -> [answer, retryCount]
        
        // ✅ Add ICE queuing system to prevent race conditions
        this.pendingIce = new Map();     // viewerSid -> [candidate, ...]
        
        // Support multiple streams for camera + screen share
        this.cameraStream = null;        // Camera stream
        this.screenShareStream = null;   // Screen share stream
        this.localStream = null;         // Combined stream (for compatibility)
        
        // ✅ Add local video element for host to see their own screen
        this.localVideoElement = document.getElementById('localScreenShareVideo');
        
        console.log('🎥 HostScreenShareManager initialized for room:', roomId);
        console.log('🖥️ Local video element:', this.localVideoElement);
        
        // CRITICAL: Add missing listeners for viewer answers and ICE
        this.registerSocketHandlers();
    }

    registerSocketHandlers() {
        if (!this.socket) {
            console.error('❌ [Host] No socket available for registering handlers');
            return;
        }
        
        // Handle new viewer_answer format (improved flow)
        this.socket.on("viewer_answer", async (data) => {
            const viewerSid = data.viewer_sid;
            const sessionId = data.session_id;
            
            console.log("🎯 [Host] Received viewer answer via improved flow from", viewerSid);

            if (viewerSid) {
                this.improvedViewers.add(viewerSid);
            }
            
            // Ensure PC exists immediately - this is the critical fix
            const pc = this.peerConnections.get(viewerSid) || this.getOrCreatePC(viewerSid);

            if (!pc) {
                console.warn("⚠️ [Host] No peer connection for viewer:", viewerSid);
                return;
            }

            // Queue answer for proper state-based processing
            this.queueAnswerForViewer(viewerSid, data.answer);
        });

        // Handle new ice_candidate format (improved flow)
        this.socket.on("ice_candidate", async (data) => {
            const viewerSid = data.sender_sid;
            const candidate = data.candidate;
            const sessionId = data.session_id;
            
            console.log(`🧊 [Host] Received ICE candidate via improved flow from viewer: ${viewerSid}`);

            if (viewerSid) {
                this.improvedViewers.add(viewerSid);
            }
            
            const pc = this.peerConnections.get(viewerSid);

            if (!pc) {
                console.warn("[Host] PC not ready, queueing ICE (improved flow)");
                if (!this.pendingIce.has(viewerSid)) {
                    this.pendingIce.set(viewerSid, []);
                }
                this.pendingIce.get(viewerSid).push(candidate);
                return;
            }

            if (!pc.remoteDescription) {
                console.warn("[Host] Remote description not set, queueing ICE (improved flow)");
                if (!this.pendingIce.has(viewerSid)) {
                    this.pendingIce.set(viewerSid, []);
                }
                this.pendingIce.get(viewerSid).push(candidate);
                return;
            }

            try {
                await pc.addIceCandidate(new RTCIceCandidate(candidate));
                console.log(`🧊 [Host] ICE candidate added for viewer ${viewerSid} (improved flow)`);
            } catch (err) {
                console.error("❌ [Host] ICE add failed (improved flow):", err);
            }
        });

        // Handle viewer requests for offers
        // NOTE: viewer_request_offer is handled by LiveSessionView (host) which delegates
        // into this manager. We intentionally do not register a handler here to avoid
        // duplicate offer generation when both listeners exist on the same shared socket.

        // Fallback to legacy webrtc-answer handler
        this.socket.on("webrtc-answer", async (data) => {
            const viewerSid = data.fromSid;
            
            console.log("📡 [Host] Received legacy webrtc-answer from", viewerSid);

            if (viewerSid && this.improvedViewers.has(viewerSid)) {
                console.warn(`⚠️ [Host] Ignoring legacy webrtc-answer for viewer ${viewerSid} (improved flow active)`);
                return;
            }
            
            // Ensure PC exists immediately - this is the critical fix
            const pc = this.peerConnections.get(viewerSid) || this.getOrCreatePC(viewerSid);

            if (!pc) {
                console.warn("⚠️ [Host] No peer connection for viewer:", viewerSid);
                return;
            }

            // Queue answer for proper state-based processing
            this.queueAnswerForViewer(viewerSid, data.answer);
        });

        // Fallback to legacy webrtc-ice handler
        this.socket.on("webrtc-ice", async (data) => {
            const viewerSid = data.fromSid;
            const candidate = data.candidate;
            
            console.log(`🧊 [Host] Received legacy ICE candidate for viewer: ${viewerSid}`);

            if (viewerSid && this.improvedViewers.has(viewerSid)) {
                console.warn(`⚠️ [Host] Ignoring legacy webrtc-ice for viewer ${viewerSid} (improved flow active)`);
                return;
            }
            
            const pc = this.peerConnections.get(viewerSid);

            if (!pc) {
                console.warn("[Host] PC not ready, queueing ICE (legacy)");
                if (!this.pendingIce.has(viewerSid)) {
                    this.pendingIce.set(viewerSid, []);
                }
                this.pendingIce.get(viewerSid).push(candidate);
                return;
            }

            if (!pc.remoteDescription) {
                console.warn("[Host] Remote description not set, queueing ICE (legacy)");
                if (!this.pendingIce.has(viewerSid)) {
                    this.pendingIce.set(viewerSid, []);
                }
                this.pendingIce.get(viewerSid).push(candidate);
                return;
            }

            try {
                await pc.addIceCandidate(new RTCIceCandidate(candidate));
                console.log(`🧊 [Host] Legacy ICE candidate added for viewer ${viewerSid}`);
            } catch (err) {
                console.error("❌ [Host] Legacy ICE add failed:", err);
            }
        });
    }

    // Create and send offer to specific viewer using improved flow
    async createOfferForViewer(viewerSid, sessionId) {
        try {
            console.log(`🎯 [Host] Creating offer for viewer ${viewerSid} (improved flow)`);
            
            const pc = this.getOrCreatePC(viewerSid);
            
            // Check if we have any streams to share
            const hasScreenShare = !!this.screenShareStream;
            const hasCamera = !!this.cameraStream;
            const hasLocalStream = !!this.localStream;
            
            console.log('🔍 [Host] Stream availability check:', {
                hasScreenShare,
                hasCamera,
                hasLocalStream,
                screenShareTracks: this.screenShareStream?.getTracks().length || 0,
                cameraTracks: this.cameraStream?.getTracks().length || 0,
                localTracks: this.localStream?.getTracks().length || 0
            });
            
            if (!hasScreenShare && !hasCamera && !hasLocalStream) {
                console.warn('⚠️ [Host] No streams available for viewer, queuing request:', viewerSid);
                this.queuedViewers.add(viewerSid);
                return;
            }
            
            // Add streams to the peer connection
            if (this.screenShareStream) {
                this.screenShareStream.getTracks().forEach(track => {
                    console.log(`📡 [Host] Adding SCREEN SHARE track: ${track.kind} (${track.id})`);
                    pc.addTrack(track, this.screenShareStream);
                });
            }
            
            if (this.cameraStream) {
                this.cameraStream.getTracks().forEach(track => {
                    console.log(`📡 [Host] Adding CAMERA track: ${track.kind} (${track.id})`);
                    pc.addTrack(track, this.cameraStream);
                });
            }
            
            // Fallback to localStream for compatibility
            if (this.localStream && !this.screenShareStream && !this.cameraStream) {
                this.localStream.getTracks().forEach(track => {
                    console.log(`📡 [Host] Adding LOCAL STREAM track: ${track.kind} (${track.id})`);
                    pc.addTrack(track, this.localStream);
                });
            }

            // Create offer
            const offer = await pc.createOffer();
            await pc.setLocalDescription(offer);

            this.offerCreatedAt.set(viewerSid, Date.now());
            console.log(`✅ [Host] Offer created and set for viewer ${viewerSid}`);

            // Send offer using new host_offer handler
            this.socket.emit("host_offer", {
                viewer_sid: viewerSid,
                session_id: sessionId,
                offer: offer
            });
            console.log(`📤 [Host] Offer sent to viewer ${viewerSid} via improved flow`);

        } catch (error) {
            console.error(`❌ [Host] Failed to create offer for viewer ${viewerSid}:`, error);
        }
    }

    // Simple centralized peer connection management to prevent race conditions
    getOrCreatePC(viewerSid) {
        if (!this.peerConnections.has(viewerSid)) {
            console.log(`🔧 [Host] Creating and storing peer connection immediately for viewer: ${viewerSid}`);
            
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

            // STORE IMMEDIATELY - this is the critical fix for race conditions
            this.peerConnections.set(viewerSid, pc);
            console.log(`💾 [Host] Peer connection stored immediately for viewer: ${viewerSid}`);
        }
        
        return this.peerConnections.get(viewerSid);
    }

    // Queue answer for processing when PeerConnection is ready
    queueAnswerForViewer(viewerSid, answer) {
        if (!this.pendingAnswers.has(viewerSid)) {
            this.pendingAnswers.set(viewerSid, []);
        }
        
        this.pendingAnswers.get(viewerSid).push({ answer, timestamp: Date.now() });
        
        // Try to process immediately
        this.processPendingAnswers(viewerSid);
    }

    // Process queued answers when signaling state allows
    async processPendingAnswers(viewerSid) {
        const pc = this.peerConnections.get(viewerSid);
        if (!pc) return;

        const pending = this.pendingAnswers.get(viewerSid);
        if (!pending || pending.length === 0) return;

        // Check if we can process answers now
        if (pc.signalingState === "have-local-offer") {
            const answerData = pending.shift();
            await this.setRemoteDescriptionSafely(viewerSid, answerData.answer);
            
            // Continue processing if more answers are queued
            if (pending.length > 0) {
                setTimeout(() => this.processPendingAnswers(viewerSid), 50);
            }
        } else if (pc.signalingState === "stable") {
            // PC is stable, likely already connected - clear old answers
            console.warn(`⚠️ [Host] PC stable for viewer ${viewerSid}, clearing ${pending.length} old answers`);
            this.pendingAnswers.delete(viewerSid);
        } else {
            // PC not ready, answers will be processed when state changes
            console.log(`⏳ [Host] Queued ${pending.length} answers for viewer ${viewerSid}, waiting for have-local-offer state`);
        }
    }

    // Safely set remote description with error handling
    async setRemoteDescriptionSafely(viewerSid, answer) {
        const pc = this.peerConnections.get(viewerSid);
        if (!pc) return;

        try {
            // Deduplicate / ignore if answer already applied
            if (pc.currentRemoteDescription && pc.currentRemoteDescription.type === 'answer') {
                const existingSdp = pc.currentRemoteDescription.sdp;
                const incomingSdp = answer?.sdp;
                if (incomingSdp && existingSdp && incomingSdp === existingSdp) {
                    console.warn(`⚠️ [Host] Duplicate answer for viewer ${viewerSid} - ignoring`);
                    return;
                }

                // If we already have an answer set, don't attempt to set again.
                console.warn(`⚠️ [Host] Remote answer already set for viewer ${viewerSid} (state=${pc.signalingState}) - ignoring new answer`);
                return;
            }

            // Only valid to apply answer when we have a local offer outstanding.
            if (pc.signalingState !== 'have-local-offer') {
                console.warn(`⚠️ [Host] Skipping setRemoteDescription for viewer ${viewerSid} - wrong signaling state: ${pc.signalingState}`);
                // If we're stable but don't have a remote answer yet, this is likely a race.
                // Re-queue for later in case a new offer is created.
                this.queueAnswerForViewer(viewerSid, answer);
                return;
            }

            await pc.setRemoteDescription(new RTCSessionDescription(answer));
            console.log(` [Host] Remote description set for viewer ${viewerSid}`);
            
            // Process queued ICE candidates immediately after setting remote description
            await this.processQueuedIce(viewerSid);
        } catch (err) {
            console.error(` [Host] Failed to set remote description for viewer ${viewerSid}:`, err);
            
            // If it's a state error, retry after delay
            if (err.name === 'InvalidStateError') {
                setTimeout(() => this.processPendingAnswers(viewerSid), 200);
            }
        }
    }

    // Process queued ICE candidates after remote description is set
    async processQueuedIce(viewerSid) {
        const pc = this.peerConnections.get(viewerSid);
        const queued = this.pendingIce.get(viewerSid);

        if (!pc || !queued || queued.length === 0) return;

        console.log(`🧊 [Host] Processing ${queued.length} queued ICE candidates for viewer ${viewerSid}`);

        for (const candidate of queued) {
            try {
                await pc.addIceCandidate(new RTCIceCandidate(candidate));
                console.log(`🧊 [Host] Queued ICE candidate added for viewer ${viewerSid}`);
            } catch (err) {
                console.error(`❌ [Host] Failed to add queued ICE candidate for viewer ${viewerSid}:`, err);
            }
        }

        this.pendingIce.delete(viewerSid);
        console.log(`🧊 [Host] ICE queue cleared for viewer ${viewerSid}`);
    }

    async startScreenShare() {
        if (this.isScreenSharing) return true;

        try {
            console.log('🖥️ Starting screen capture...');
            let screenStream;
            try {
                screenStream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
            } catch (err) {
                if (err && err.name === 'NotAllowedError') throw err;
                console.warn('⚠️ Screen capture with audio failed, retrying video-only:', err);
                screenStream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
            }

            if (!screenStream || screenStream.getVideoTracks().length === 0) {
                throw new Error('Screen capture returned no video track');
            }

            const micStream = await navigator.mediaDevices.getUserMedia({ audio: true }).catch(() => null);
            const audioInputs = [screenStream, micStream].filter(
                stream => stream && stream.getAudioTracks().length > 0
            );

            const finalStream = new MediaStream(screenStream.getVideoTracks());
            if (audioInputs.length > 0) {
                try {
                    const audioContext = new AudioContext();
                    const dest = audioContext.createMediaStreamDestination();
                    audioInputs
                        .map(stream => audioContext.createMediaStreamSource(stream))
                        .forEach(source => source.connect(dest));
                    finalStream.addTrack(dest.stream.getAudioTracks()[0]);
                    this._audioContext = audioContext;
                    console.log('🎤 Mixed screen + microphone audio');
                } catch (err) {
                    console.warn('⚠️ Audio mixing failed, sharing video only:', err);
                }
            } else {
                console.warn('⚠️ Screen capture returned no audio track; sharing video only');
            }

            this._screenCaptureStream = screenStream;
            this.localStream = finalStream;
            this.screenShareStream = finalStream;
            this.isSharing = true;
            this.isScreenSharing = true;
            console.log('✅ Host screen ready, isScreenSharing = true');

            // Browser "Stop sharing" bar → clean up and reset the button.
            screenStream.getVideoTracks()[0]?.addEventListener('ended', () => {
                if (this._screenCaptureStream !== screenStream) return;
                console.log('🛑 Screen capture ended by browser');
                this.stopScreenShare();
                window.liveSessionView?.updateScreenShareButton?.(false);
            });

            this.showLocalPreview(finalStream);

            if (window.liveSessionStatus) {
                window.liveSessionStatus.isSharing = true;
                window.liveSessionStatus.obs = true;
            }
            if (this.socket && this.socket.connected) {
                this.socket.emit('webrtc-screen-share-started', {
                    userId: window.liveSessionView?.getCurrentUserId?.() || window.currentUserId,
                    roomId: this.roomId,
                    timestamp: new Date().toISOString()
                });
            }

            // Renegotiate with any already-connected viewers so they receive the screen share
            // without needing to reload or rejoin.
            const sessionId = this.roomId?.replace('live:', '');
            const existingViewers = Array.from(this.peerConnections.keys());
            for (const viewerSid of existingViewers) {
                this.createOfferForViewer(viewerSid, sessionId, { forceRenegotiate: true });
            }

            this.processQueuedViewers();
            return true;
        } catch (err) {
            console.error('❌ Failed to start screen share:', err);
            if (window.liveSessionView?.showNotification) {
                window.liveSessionView.showNotification(`Screen share failed: ${err.message || err}`, 'error');
            }
            return false;
        }
    }

    showLocalPreview(stream) {
        if (!this.localVideoElement) {
            this.localVideoElement = document.getElementById('localScreenShareVideo');
        }
        if (!this.localVideoElement) {
            console.error('❌ Could not find localScreenShareVideo element');
            return;
        }

        this.localVideoElement.srcObject = stream;
        this.localVideoElement.style.display = 'block';
        this.localVideoElement.style.visibility = 'visible';
        this.localVideoElement.style.opacity = '1';

        const container = this.localVideoElement.closest('.video-container');
        if (container) {
            container.style.display = 'block';
            container.style.visibility = 'visible';
            container.style.opacity = '1';
            container.classList.add('host-sharing');
        }
        console.log('🖥️ Host local video set for self-view');
    }

    handleViewerRequest(viewerSid, sessionId, options = {}) {
        if (!this.localStream) {
            console.log(`⏳ Queuing viewer ${viewerSid} (host stream not ready)`);
            this.queuedViewers.add(viewerSid);
            return;
        }
        
        if (!options.forceRenegotiate && this.queuedViewers.has(viewerSid)) {
            console.log(`✅ Viewer ${viewerSid} already queued, skipping`);
            return;
        }
        
        this.queuedViewers.delete(viewerSid);

        // Prefer improved flow (host_offer) when we have a session id
        if (sessionId) {
            this.createOfferForViewer(viewerSid, sessionId, options);
        } else {
            this.createOfferForViewer(viewerSid, undefined, options);
        }
    }

    processQueuedViewers() {
        if (!this.localStream || !this.isSharing) {
            console.log('⚠️ Cannot process queued viewers - stream not ready');
            return;
        }
        
        console.log(`🚀 Processing ${this.queuedViewers.size} queued viewers`);

        const sessionId = this.roomId?.replace('live:', '');
        
        for (const viewerSid of this.queuedViewers) {
            this.createOfferForViewer(viewerSid, sessionId);
        }
        
        this.queuedViewers.clear();
        console.log('✅ All queued viewers processed');
    }

    async createOfferForViewer(viewerSid, sessionId, options = {}) {
        if (this.offerInProgress.has(viewerSid)) {
            console.warn(`⚠️ [Host] Offer generation already in progress for viewer: ${viewerSid} - skipping`);
            return;
        }

        this.offerInProgress.add(viewerSid);

        try {
            let pc = this.peerConnections.get(viewerSid);

            if (pc) {
                console.log(`🔄 [Host] Found existing connection for viewer: ${viewerSid}`);

                if (options.forceRenegotiate) {
                    console.log(`🔄 [Host] Force-renegotiating PC for viewer ${viewerSid} with updated stream`);
                    this.cleanupViewer(viewerSid);
                    pc = null;
                } else if (pc.connectionState === 'connected' || pc.connectionState === 'connecting') {
                    console.warn(`⚠️ [Host] Connection already active for viewer: ${viewerSid}, skipping offer`);
                    return;
                } else if (pc.signalingState === 'have-local-offer') {
                    const createdAt = this.offerCreatedAt.get(viewerSid) || 0;
                    const ageMs = Date.now() - createdAt;
                    if (ageMs >= 0 && ageMs < 15000) {
                        console.warn(`⚠️ [Host] Existing offer still in-flight for viewer ${viewerSid} (age=${Math.round(ageMs)}ms), skipping reset/re-offer`);
                        return;
                    }
                }

                if (
                    pc && (
                        pc.signalingState === 'have-local-offer' ||
                        pc.connectionState === 'closed'
                    )
                ) {
                    console.warn(`🧹 [Host] Resetting existing PC for viewer ${viewerSid} (conn=${pc.connectionState}, sig=${pc.signalingState})`);
                    this.cleanupViewer(viewerSid);
                    pc = null;
                }
            }

            console.log(`🎥 [Host] Creating WebRTC offer for viewer: ${viewerSid}`);

            const forceRelay = (
                (typeof window !== 'undefined' && window.WEBRTC_FORCE_RELAY === true) ||
                (typeof localStorage !== 'undefined' && localStorage.getItem('WEBRTC_FORCE_RELAY') === '1')
            );

            pc = new RTCPeerConnection({
                iceTransportPolicy: forceRelay ? 'relay' : 'all',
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

            this.peerConnections.set(viewerSid, pc);

            if (window.liveSessionView && window.liveSessionView.peers) {
                window.liveSessionView.peers[viewerSid] = pc;
                console.log(`🔗 [Host] Stored peer connection in liveSessionView.peers for viewer: ${viewerSid}`);
            }

            pc.oniceconnectionstatechange = () => {
                const state = pc.iceConnectionState;
                console.log(`[Viewer ${viewerSid}] ICE state: ${state}`);

                if (state === 'failed') {
                    let retries = this.iceRetries.get(viewerSid) || 0;
                    if (retries < this.iceRetryLimit) {
                        console.warn(`[Viewer ${viewerSid}] ICE failed, retrying... (${retries + 1}/${this.iceRetryLimit})`);
                        this.iceRetries.set(viewerSid, retries + 1);
                        setTimeout(() => pc.restartIce(), 1000);
                    } else {
                        console.error(`[Viewer ${viewerSid}] ICE failed permanently after ${retries} attempts`);
                        this.peerConnections.delete(viewerSid);
                        this.iceRetries.delete(viewerSid);
                    }
                } else if (state === 'connected') {
                    console.log(`✅ [Viewer ${viewerSid}] ICE connected successfully`);
                    this.iceRetries.delete(viewerSid);
                }
            };

            pc.onconnectionstatechange = () => {
                const state = pc.connectionState;
                console.log(`[Viewer ${viewerSid}] Connection state: ${state}`);

                if (state === 'closed') {
                    console.warn(`[Viewer ${viewerSid}] Connection closed, cleaning up`);
                    this.cleanupViewer(viewerSid);
                    return;
                }

                // Avoid tearing down immediately on transient states.
                // ICE retry logic (oniceconnectionstatechange) will attempt recovery.
                if (state === 'failed' || state === 'disconnected') {
                    console.warn(`[Viewer ${viewerSid}] Connection ${state} - waiting for ICE retry before cleanup`);
                }
            };

            pc.onsignalingstatechange = () => {
                console.log(`[Viewer ${viewerSid}] Signaling state: ${pc.signalingState}`);

                if (pc.signalingState === "have-local-offer") {
                    setTimeout(() => this.processPendingAnswers(viewerSid), 10);
                }
            };

            pc.onicecandidate = (event) => {
                if (event.candidate) {
                    this.socket.emit('ice_candidate', {
                        session_id: this.roomId.replace('live:', ''),
                        target_sid: viewerSid,
                        candidate: event.candidate
                    });

                    // Only emit legacy when we don't have improved session context
                    if (!sessionId) {
                        this.socket.emit('webrtc-ice', {
                            toSid: viewerSid,
                            fromSid: this.socket.id,
                            roomId: this.roomId,
                            candidate: event.candidate
                        });
                    }
                    console.log(`🧊 [Host] ICE candidate sent for viewer: ${viewerSid}`);
                } else {
                    console.log(`🧊 [Host] ICE gathering complete for viewer: ${viewerSid}`);
                }
            };

            console.log('🔍 [Host] Available streams before adding tracks:', {
                hasCameraStream: !!this.cameraStream,
                hasScreenShareStream: !!this.screenShareStream,
                hasLocalStream: !!this.localStream,
                cameraTracks: this.cameraStream?.getTracks().map(t => ({ kind: t.kind, enabled: t.enabled, id: t.id })) || [],
                screenTracks: this.screenShareStream?.getTracks().map(t => ({ kind: t.kind, enabled: t.enabled, id: t.id })) || []
            });

            let tracksAdded = 0;

            // IMPORTANT: Send only one media source per PC to keep SDP/m-line ordering stable.
            // Prefer screen share stream when available.
            const preferredStream = this.screenShareStream || this.cameraStream || this.localStream;
            if (preferredStream) {
                const label = (preferredStream === this.screenShareStream)
                    ? 'SCREEN SHARE'
                    : (preferredStream === this.cameraStream)
                        ? 'CAMERA'
                        : 'LOCAL STREAM';

                preferredStream.getTracks().forEach(track => {
                    console.log(`📡 [Host] Adding ${label} track to PC: ${track.kind} (${track.id})`);
                    pc.addTrack(track, preferredStream);
                    tracksAdded++;
                });
            }

            if (tracksAdded === 0) {
                console.error('❌ [Host] No tracks available to add to peer connection!');
                return;
            }

            console.log(`✅ [Host] Added ${tracksAdded} tracks to peer connection`);

            if (pc.signalingState !== 'stable') {
                console.warn(`⚠️ [Host] Cannot create offer, signaling state is: ${pc.signalingState}`);
                return;
            }

            const offer = await pc.createOffer();
            await pc.setLocalDescription(offer);

            console.log('🔍 [Host] Offer SDP contains media:', {
                hasVideo: offer.sdp.includes('m=video'),
                hasAudio: offer.sdp.includes('m=audio'),
                sdpPreview: offer.sdp.substring(0, 200) + '...'
            });

            if (!offer.sdp.includes('m=video') && !offer.sdp.includes('m=audio')) {
                console.error('❌ [Host] SDP missing media sections - no tracks were added!');
                return;
            }

            this.socket.emit('host_offer', {
                viewer_sid: viewerSid,
                session_id: this.roomId.replace('live:', ''),
                offer: {
                    type: offer.type,
                    sdp: offer.sdp
                },
                mediaType: (preferredStream === this.screenShareStream && this.isScreenSharing) ? 'screen' : 'camera'
            });

            // Only emit legacy when we don't have improved session context
            if (!sessionId) {
                this.socket.emit('webrtc-offer', {
                    toSid: viewerSid,
                    fromSid: this.socket.id,
                    roomId: this.roomId,
                    offer: {
                        type: offer.type,
                        sdp: offer.sdp
                    }
                });
            }

            console.log(`✅ [Host] Offer sent to viewer: ${viewerSid}`);

        } catch (err) {
            console.error(`❌ [Host] Failed to create offer for ${viewerSid}:`, err);
            this.cleanupViewer(viewerSid);
        } finally {
            this.offerInProgress.delete(viewerSid);
        }
    }

    // ✅ Add method to handle viewer disconnections
    handleViewerDisconnect(viewerSid) {
        console.log(`👋 [Host] Viewer disconnected: ${viewerSid}`);
        this.cleanupViewer(viewerSid);
        this.queuedViewers.delete(viewerSid);
    }

    // Set camera stream separately
    setCameraStream(stream) {
        console.log('🎥 [HostScreenShareManager] Setting camera stream');
        this.cameraStream = stream;
        this.updateCombinedStream();
    }

    // Set screen share stream separately  
    setScreenShareStream(stream) {
        console.log('🖥️ [HostScreenShareManager] Setting screen share stream');
        this.screenShareStream = stream;
        this.updateCombinedStream();
    }

    // Update combined stream for compatibility
    updateCombinedStream() {
        // Create combined stream for backward compatibility
        const tracks = [];
        
        if (this.cameraStream) {
            tracks.push(...this.cameraStream.getTracks());
        }
        
        if (this.screenShareStream) {
            tracks.push(...this.screenShareStream.getTracks());
        }
        
        if (tracks.length > 0) {
            this.localStream = new MediaStream(tracks);
            this.isSharing = true;
        } else {
            this.localStream = null;
            this.isSharing = false;
        }
        
        console.log('🔄 [Host] Updated combined stream:', {
            totalTracks: tracks.length,
            videoTracks: tracks.filter(t => t.kind === 'video').length,
            audioTracks: tracks.filter(t => t.kind === 'audio').length
        });
        
        // Process any queued viewers now that we have streams
        if (this.localStream && this.queuedViewers.size > 0) {
            console.log(`🚀 Processing ${this.queuedViewers.size} queued viewers with updated streams`);
            this.processQueuedViewers();
        }
    }

    // Legacy method for backward compatibility
    setHostStream(stream) {
        console.log('🎥 [HostScreenShareManager] Setting host stream (legacy method)');
        console.log('🔍 [DEBUG] setHostStream called with:', {
            hasStream: !!stream,
            streamId: stream?.id,
            tracks: stream?.getTracks().length || 0,
            currentIsSharing: this.isSharing,
            queuedViewers: this.queuedViewers.size
        });
        
        this.localStream = stream;
        this.isSharing = true;
        
        // Process any queued viewers now that we have a stream
        if (stream && this.queuedViewers.size > 0) {
            console.log(`🚀 Processing ${this.queuedViewers.size} queued viewers with camera stream`);
            this.processQueuedViewers();
        } else {
            console.log('🔍 [DEBUG] No queued viewers to process');
        }
    }

    stopScreenShare() {
        const stoppedTrackIds = new Set();
        [this._screenCaptureStream, this.screenShareStream].forEach(stream => {
            if (!stream) return;
            stream.getTracks().forEach(track => {
                if (stoppedTrackIds.has(track.id)) return;
                stoppedTrackIds.add(track.id);
                track.stop();
            });
        });

        if (this._audioContext) {
            try {
                this._audioContext.close();
            } catch (err) {
                console.warn('⚠️ Error closing screen share audio context:', err);
            }
            this._audioContext = null;
        }

        this._screenCaptureStream = null;
        this.screenShareStream = null;
        this.isScreenSharing = false;

        this.peerConnections.forEach((pc, viewerSid) => {
            this.cleanupViewer(viewerSid);
        });
        this.peerConnections.clear();
        this.pendingAnswers.clear();
        this.iceRetries.clear();

        if (this.cameraStream && this.cameraStream.getTracks().length > 0) {
            this.updateCombinedStream();
        } else {
            this.localStream = null;
            this.isSharing = false;
            this.queuedViewers.clear();
        }

        if (this.localVideoElement) {
            this.localVideoElement.srcObject = null;
            this.localVideoElement.style.display = 'none';
            this.localVideoElement.style.visibility = 'hidden';
            this.localVideoElement.style.opacity = '0';

            const container = this.localVideoElement.closest('.video-container');
            if (container) {
                container.style.display = 'none';
                container.style.visibility = 'hidden';
                container.style.opacity = '0';
                container.classList.remove('host-sharing');
            }
            console.log('🖥️ Host local video cleared');
        }

        if (window.liveSessionStatus) {
            window.liveSessionStatus.isSharing = false;
            window.liveSessionStatus.obs = false;
        }
        if (this.socket && this.socket.connected) {
            this.socket.emit('webrtc-screen-share-stopped', {
                userId: window.liveSessionView?.getCurrentUserId?.() || window.currentUserId,
                roomId: this.roomId,
                timestamp: new Date().toISOString()
            });
        }

        console.log('🛑 Screen share stopped');
    }

    // ✅ Proper cleanup method for individual viewers
    cleanupViewer(viewerSid) {
        const pc = this.peerConnections.get(viewerSid);
        if (pc) {
            try {
                pc.close();
            } catch (err) {
                console.warn(`⚠️ [Host] Error closing connection for viewer ${viewerSid}:`, err);
            }
        }
        
        // Clean up all related data
        this.peerConnections.delete(viewerSid);
        this.iceRetries.delete(viewerSid);
        this.pendingAnswers.delete(viewerSid);
        this.pendingIce.delete(viewerSid); // Clean up ICE queue too
        
        // Also clean up from liveSessionView.peers for monitoring system
        if (window.liveSessionView && window.liveSessionView.peers) {
            delete window.liveSessionView.peers[viewerSid];
            console.log(`🔗 [Host] Removed peer connection from liveSessionView.peers for viewer: ${viewerSid}`);
        }
        
        console.log(`🧹 [Host] Cleaned up connection for viewer: ${viewerSid}`);
    }

    // Get status for debugging
    getStatus() {
        return {
            isSharing: this.isSharing,
            hasStream: !!this.localStream,
            queuedViewers: this.queuedViewers.size,
            activeConnections: this.peerConnections.size,
            iceRetries: Object.fromEntries(this.iceRetries.entries())
        };
    }

    // Retry setting remote description with proper state checking
    async retrySetRemoteDescription(viewerSid, answer) {
        const pc = this.peerConnections.get(viewerSid);
        if (!pc) return;

        const maxRetries = 5;
        const retryDelay = 200; // Start with 200ms

        for (let attempt = 0; attempt < maxRetries; attempt++) {
            try {
                // Wait for signaling state to be ready
                if (pc.signalingState === "have-local-offer") {
                    await pc.setRemoteDescription(new RTCSessionDescription(answer));
                    console.log(`✅ [Host] Remote description set on retry ${attempt + 1} for viewer ${viewerSid}`);
                    return; // Success, exit retry loop
                } else if (pc.signalingState === "stable") {
                    console.warn(`⚠️ [Host] Peer connection is stable, likely already connected. Skipping retry ${attempt + 1}`);
                    return;
                }

                // Wait before next attempt
                await new Promise(resolve => setTimeout(resolve, retryDelay));
                retryDelay = Math.min(retryDelay * 1.5, 2000); // Exponential backoff, max 2s

            } catch (err) {
                console.warn(`⚠️ [Host] Retry ${attempt + 1} failed for viewer ${viewerSid}:`, err.message);
                
                if (attempt === maxRetries - 1) {
                    console.error(`❌ [Host] All retries failed for viewer ${viewerSid}, cleaning up connection`);
                    this.peerConnections.delete(viewerSid);
                    this.iceRetries.delete(viewerSid);
                }
            }
        }
    }
}

// Export for use in existing code
window.HostScreenShareManager = HostScreenShareManager;
