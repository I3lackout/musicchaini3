// Live Session View - WebRTC, Chat, and Real-time Features

class LiveSessionView {
    constructor() {
        // Media state management
        this.mediaState = {
            wantVideo: true,
            wantAudio: true,
            stream: null,
            lastVideoError: null
        };
        
        // Helper function to stop streams
        this.stopStream = (stream) => {
            if (!stream) return;
            for (const track of stream.getTracks()) {
                track.stop();
            }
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
        
        this.socket = null;
        this.localStream = null;
        this.peers = {};
        this.isHost = false;
        this.isBroadcasting = false;
        this.viewerCount = 0;
        this.startTime = Date.now();
        
        // Viewer bootstrap state
        this._bootstrapRunning = false;
        this._receiverStarted = false;
        this._modeInitialized = false;
        
        this.initializeElements();
        this.initializeSocket();
        // WebRTC initialization moved to after socket join ACK
        this.initializeChat();
        this.initializeBroadcastControls();
        this.startSessionTimer();
    }
    
    initializeElements() {
        // Video elements
        this.hostVideo = document.getElementById('hostVideo');
        this.screenShareVideo = document.getElementById('screenShareVideo');
        this.screenShareContainer = document.getElementById('screenShareContainer');
        
        // Control elements
        this.toggleMuteBtn = document.getElementById('toggleMute');
        this.toggleVideoBtn = document.getElementById('toggleVideo');
        this.toggleCameraBtn = document.getElementById('toggleCamera');
        this.toggleMicrophoneBtn = document.getElementById('toggleMicrophone');
        this.toggleScreenShareBtn = document.getElementById('toggleScreenShare');
        this.toggleBroadcastBtn = document.getElementById('toggleBroadcast');
        this.recordSessionBtn = document.getElementById('recordSession');
        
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
        } else {
            // DOM already loaded, re-initialize now
            setTimeout(() => this.reinitializeChatElements(), 100);
        }
        
        // Info elements
        this.viewerCountEl = document.getElementById('viewerCount');
        this.sessionDurationEl = document.getElementById('sessionDuration');
        this.qualityIndicatorEl = document.getElementById('qualityIndicator');
        this.currentTrackEl = document.getElementById('currentTrack');
        this.tipCountEl = document.getElementById('tipCount');
        
        // Device selects - with fallback handling
        this.cameraSelect = document.getElementById('cameraSelect') || 
                          document.getElementById('camera-select') || 
                          document.querySelector('select[name="camera"]');
        this.micSelect = document.getElementById('micSelect') || 
                       document.getElementById('microphone-select') || 
                       document.getElementById('microphoneSelect') ||
                       document.querySelector('select[name="microphone"]');
        
        console.log('📹 Device elements found:', { 
            cameraSelect: !!this.cameraSelect, 
            micSelect: !!this.micSelect 
        });
        
        // Initialize WebRTC Screen Sharing (will be initialized after socket connects)
        this.webrtcScreenShare = null;
        
        // Create device selects if they don't exist
        if (!this.cameraSelect || !this.micSelect) {
            this.createDeviceSelects();
        }
    }
    
    createDeviceSelects() {
        console.log('🔧 Creating device select elements...');
        
        // Create a hidden device controls container
        const deviceControls = document.createElement('div');
        deviceControls.id = 'device-controls';
        deviceControls.style.cssText = `
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: rgba(0,0,0,0.8);
            padding: 15px;
            border-radius: 8px;
            color: white;
            z-index: 1000;
            min-width: 200px;
        `;
        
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
            window.liveSession.role = this.role;
            
            // Mark as joined to prevent duplicate joins
            this._joinedRoom = true;
            this._roomId = joinAck.room;

            console.log("🎯 [Viewer] Server-assigned role:", { role: this.role, isHost: this.isHost, sid: joinAck.sid });

            // Step 3: Initialize mode based on authoritative role
            if (this.isHost) {
                console.log("🎥 [Viewer] Server says we're the host - initializing host mode");
                this.initHostMode();
            } else {
                console.log("🎥 [Viewer] Server confirms we're a viewer - initializing receiver");
                this.initViewerMode();
            }

        } catch (err) {
            console.error("❌ [Viewer] Bootstrap failed:", err);
        } finally {
            this._bootstrapRunning = false;
            console.log("✅ [Viewer] Bootstrap finished.");
        }
    }
    
    joinSessionAndInit() {
        // Prevent double initialization
        if (this._modeInitialized) {
            console.log('🎥 Mode already initialized, skipping');
            return;
        }
        
        console.log('🎥 Socket connected, joining session for authoritative role…');
        
        try {
            const payload = {
                sessionId: String(this.sessionId),
                session_id: String(this.sessionId),
                role: window.liveSession?.role_hint || "viewer",
                username: window.liveSession?.username || null,
                display_name: window.liveSession?.username || null
            };

            console.log("📤 join_live_session payload", payload);

            // sanity: ack plumbing check right here
            this.socket.emit("ping_ack", { t: Date.now(), who: "host" }, (ack) => {
                console.log("✅ ping_ack (host):", ack);
            });

            this.socket.emit("join_live_session", payload, (ack) => {
                console.log("✅ join_live_session ack (host)", ack);

                if (!ack?.ok) {
                    console.error("❌ join_live_session failed", ack);
                    return;
                }

                this.role = ack.role || "viewer";
                this.isHost = this.role === "host";
                window.liveSession.role = this.role;

                console.log("ROLE AUTH (host):", { role: this.role, isHost: this.isHost, sid: ack.sid });

                if (this.isHost) this.initHostMode();
                else this.initViewerMode();
                
                this._modeInitialized = true;
            });
        } catch (e) {
            console.error("❌ join emit crashed", e);
        }
    }
    
    initHostMode() {
        if (this.webrtc) return;
        console.log('🎥 [Host] Initializing host mode with WebRTC...');
        this.webrtc = new LiveSessionWebRTC(this.sessionId, true, false, false);
        this.initializeWebRTC();
        
        // Initialize WebRTC Screen Share for host
        this.initializeWebRTCScreenShare();
    }
    
    initViewerMode() {
        if (this._receiverStarted) return;
        this._receiverStarted = true;
        
        console.log('🎥 [Viewer] Starting receiver mode...');
        
        // Create WebRTC instance for viewer
        this.webrtc = new LiveSessionWebRTC(this.sessionId, false, true, false);
        
        // Start receiver-only mode
        this.initializeViewerReceiverOnly();
    }
    
    initializeViewerReceiverOnly() {
        console.log('🎥 [Viewer] Initializing receiver-only mode...');
        
        // Set up ontrack handler to attach remote stream
        if (this.webrtc && this.webrtc.ensureReceiverPeer) {
            this.webrtc.ensureReceiverPeer();
            
            // Set up ontrack to attach stream to video element
            const pc = this.webrtc.getReceiverPeer();
            if (pc) {
                pc.ontrack = (event) => {
                    console.log('🎬 [Viewer] ontrack', event.streams);
                    const stream = event.streams[0];
                    const videoEl = document.getElementById('hostVideo');
                    if (videoEl && stream) {
                        videoEl.srcObject = stream;
                        // videoEl.play().catch(console.warn);
                        console.log('✅ [Viewer] attached remote stream to video');
                    } else {
                        console.warn('⚠️ [Viewer] missing video element or stream');
                    }
                };
            }
        }
        
        // Notify host that viewer is ready
        console.log('📤 [Viewer] Sending viewer_ready...');
        this.socket.emit("viewer_ready", { sessionId: String(this.sessionId) }, (ack) => {
            console.log("✅ [Viewer] viewer_ready ack:", ack);
        });
        
        // Request offer from host
        console.log('📤 [Viewer] Requesting offer from host...');
        this.socket.emit("viewer_request_offer", { sessionId: String(this.sessionId) }, (ack) => {
            console.log("✅ [Viewer] viewer_request_offer ack:", ack);
        });
    }
    
    sendOfferToViewer(viewerSid) {
        console.log('🎥 [Host] Creating WebRTC offer for viewer:', viewerSid);
        
        if (!this.webrtc) {
            console.error('❌ [Host] WebRTC not initialized');
            return;
        }
        
        // Create peer connection for this viewer
        const pc = new RTCPeerConnection(this.webrtc.config);
        
        // Add local stream to the peer connection
        if (this.webrtc.localStream) {
            this.webrtc.localStream.getTracks().forEach(track => {
                pc.addTrack(track, this.webrtc.localStream);
            });
        }
        
        // Handle ICE candidates
        pc.onicecandidate = (event) => {
            if (event.candidate) {
                console.log('🎥 [Host] Sending ICE candidate to viewer:', viewerSid);
                this.socket.emit('webrtc-ice', {
                    toSid: viewerSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    candidate: event.candidate
                });
            }
        };
        
        // Create and send offer
        pc.createOffer()
            .then(offer => pc.setLocalDescription(offer))
            .then(() => {
                console.log('🎥 [Host] Sending offer to viewer:', viewerSid);
                this.socket.emit('webrtc-offer', {
                    toSid: viewerSid,
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    offer: {
                        type: offer.type,
                        sdp: offer.sdp
                    }
                });
                
                // Store peer connection
                this.peers[viewerSid] = pc;
            })
            .catch(error => {
                console.error('❌ [Host] Failed to create offer:', error);
            });
    }
    
    initializeSocket() {
        // Prevent multiple socket initializations
        if (this._socketInitialized) {
            console.log('🔌 Socket already initialized, skipping...');
            return;
        }
        this._socketInitialized = true;
        
        // Check if Socket.IO is available
        if (typeof io === 'undefined') {
            console.error('❌ Socket.IO library not loaded!');
            this.showNotification('Socket.IO library not loaded. Please refresh the page.', 'error');
            return;
        }
        
        // Detect current domain and configure Socket.IO connection
        const isProduction = window.location.hostname === 'musicchaini3.com';
        const protocol = isProduction ? 'https' : 'http';
        const socketUrl = `${protocol}://${window.location.hostname}${isProduction ? '' : ':' + (window.location.port || 5000)}`;
        
        console.log(`🔌 Connecting to Socket.IO at: ${socketUrl} (Production: ${isProduction})`);
        console.log('🔧 Socket.IO version:', io.version || 'unknown');
        
        try {
            // Connect to Socket.IO with live-session namespace using proper syntax
            this.socket = io(`${socketUrl}/live-session`, {
                path: '/socket.io',
                transports: ['websocket', 'polling'], // Try WebSocket first, then polling
                secure: isProduction,
                rejectUnauthorized: false,
                timeout: 20000, // Increased timeout
                forceNew: true,
                reconnection: true,
                reconnectionAttempts: 10, // More attempts
                reconnectionDelay: 2000, // Longer delay
                reconnectionDelayMax: 10000,
                randomizationFactor: 0.5,
                autoConnect: true,
                withCredentials: true // Important for CORS/cookies
            });
            
            console.log('✅ Socket.IO instance created successfully');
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
            
            // Try fallback connection
            this.tryFallbackConnection();
        });
        
        this.socket.on('connect', () => {
            console.log('✅ Connected to Socket.IO server');
            console.log('📡 Transport:', this.socket.io.engine.transport.name);
            console.log('🔌 Socket ID:', this.socket.id);
            console.log('🌐 Namespace:', this.socket.nsp);
            
            // Reset bootstrap state on reconnect
            this._bootstrapRunning = false;
            this._receiverStarted = false;
            this._modeInitialized = false;
            
            console.log('✅ socket connected, starting viewer bootstrap');
            this._viewerBootstrap();
        });
        
        this.socket.on('disconnect', (reason) => {
            console.log('🔌 Disconnected from socket:', reason);
            this.showNotification('Disconnected from live session', 'warning');
            
            // Reset bootstrap state so reconnect can restart cleanly
            this._bootstrapRunning = false;
            this._receiverStarted = false;
            this._modeInitialized = false;
            
            // Close WebRTC peer connections
            if (this.webrtc && this.webrtc.closeReceiverPeer) {
                this.webrtc.closeReceiverPeer();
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
        
        this.socket.on('user_joined', (data) => {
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
            this.handleViewerJoined(data);
        });
        
        this.socket.on('viewer-left', (data) => {
            this.handleViewerLeft(data);
        });
        
        this.socket.on('chat-message', (data) => {
            this.displayChatMessage(data);
        });
        
        // Viewer-specific WebRTC handlers
        this.socket.on('viewer_request_offer', async (data) => {
            console.log('📡 [Host] Received viewer_request_offer:', data);
            if (this.isHost) {
                // If screen sharing is active, delegate to screenShare
                if (this.webrtcScreenShare?.isSharing) {
                    console.log('🎥 [Host] Delegating to screen share for viewer:', data.viewer_sid);
                    await this.webrtcScreenShare.createOfferForViewer(data.viewer_sid);
                } else if (this.webrtc) {
                    // Regular camera/mic WebRTC
                    this.sendOfferToViewer(data.viewer_sid);
                }
            }
        });
        
        // WebRTC signaling handlers
        this.socket.on('webrtc-offer', async (data) => {
            console.log('📥 [Viewer] Received WebRTC offer:', data);
            
            // Only accept offers targeted specifically to this viewer
            if (data.toSid !== this.socket.id) {
                console.log('⏭️ [Viewer] Ignoring broadcast offer, waiting for targeted offer');
                return;
            }
            
            console.log('📥 [Viewer] offer -> applying', { from: data.fromSid, to: data.toSid });
            
            // Get the receiver peer connection
            const pc = this.webrtc?.getReceiverPeer();
            if (!pc) {
                console.error('❌ [Viewer] receiverPc missing when offer arrived');
                return;
            }
            
            try {
                await pc.setRemoteDescription(new RTCSessionDescription(data.offer));
                console.log('✅ [Viewer] setRemoteDescription OK');
                
                // Set flag for ICE queue processing
                this.webrtc._remoteDescSet = true;
                
                // Flush queued ICE candidates
                if (this.webrtc._pendingIce?.length) {
                    console.log('🧊 [Viewer] flushing ICE queue:', this.webrtc._pendingIce.length);
                    for (const candidate of this.webrtc._pendingIce) {
                        await pc.addIceCandidate(new RTCIceCandidate(candidate));
                    }
                    this.webrtc._pendingIce = [];
                    console.log('✅ [Viewer] flushed ICE OK');
                }
                
                const answer = await pc.createAnswer();
                await pc.setLocalDescription(answer);
                console.log('✅ [Viewer] setLocalDescription OK');
                
                this.socket.emit('webrtc-answer', {
                    toSid: data.fromSid,
                    fromSid: this.socket.id,
                    roomId: data.roomId,
                    answer
                });
                
                console.log('✅ [Viewer] Answer sent');
            } catch (error) {
                console.error('❌ [Viewer] offer handling failed:', error);
            }
        });
        
        this.socket.on('webrtc-answer', (data) => {
            console.log('📥 [Host] Received WebRTC answer:', data);
            
            // If screen sharing is active, let screenShare handle the answer
            if (this.webrtcScreenShare?.isSharing) {
                console.log('🎥 [Host] Screen share active - delegating answer to screenShare');
                return;
            }
            if (this.webrtc && this.isHost) {
                // Find peer connection for this viewer
                const pc = this.peers[data.fromSid];
                if (pc) {
                    try {
                        pc.setRemoteDescription(new RTCSessionDescription(data.answer));
                        console.log('✅ [Host] Set remote description from viewer');
                    } catch (error) {
                        console.error('❌ [Host] Failed to handle answer:', error);
                    }
                }
            }
        });
        
        this.socket.on('webrtc-ice', async (data) => {
            console.log('📥 Received WebRTC ICE candidate:', data);
            
            // Route based on role
            if (this.isHost) {
                // Host: route to screen share or regular WebRTC
                if (this.webrtcScreenShare?.isSharing) {
                    console.log('🎥 [Host] Routing ICE to screen share');
                    this.webrtcScreenShare.handleIce(data);
                } else if (this.webrtc) {
                    console.log('🎥 [Host] Routing ICE to regular WebRTC');
                    this.webrtc.handleIce(data);
                }
                return;
            }
            
            // Viewer: only accept ICE targeted to this viewer
            if (data.toSid !== this.socket.id && data.toSid !== 'all') {
                console.log('⏭️ [Viewer] Ignoring ICE for different viewer');
                return;
            }
            
            const pc = this.webrtc?.getReceiverPeer();
            if (!pc) {
                console.warn('⚠️ [Viewer] ICE received but receiverPc missing; queueing anyway');
                this.webrtc._pendingIce = this.webrtc._pendingIce || [];
                this.webrtc._pendingIce.push(data.candidate);
                return;
            }
            
            // Initialize ICE queue if not exists
            this.webrtc._pendingIce = this.webrtc._pendingIce || [];
            this.webrtc._remoteDescSet = this.webrtc._remoteDescSet || false;
            
            if (!this.webrtc._remoteDescSet) {
                this.webrtc._pendingIce.push(data.candidate);
                console.log('🧊 [Viewer] queued ICE (remote desc not set). queue =', this.webrtc._pendingIce.length);
                return;
            }
            
            try {
                await pc.addIceCandidate(new RTCIceCandidate(data.candidate));
                console.log('✅ [Viewer] addIceCandidate OK');
            } catch (error) {
                console.error('❌ [Viewer] addIceCandidate failed:', error);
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
        
        // WebRTC Screen Sharing Event Handlers
        this.socket.on('webrtc-offer', (data) => {
            if (this.webrtcScreenShare) {
                this.webrtcScreenShare.handleOffer(data);
            }
        });
        
        this.socket.on('webrtc-answer', (data) => {
            if (this.webrtcScreenShare) {
                this.webrtcScreenShare.handleAnswer(data);
            }
        });
        
        this.socket.on('join-session-response', (response) => {
            console.log('📝 Join session response:', response);
            if (response && response.success) {
                console.log('✅ Successfully joined session');
                this.updateViewerCount(response.viewer_count || 0);
            } else {
                console.error('❌ Failed to join session:', response?.error || 'Unknown error');
                this.showNotification('Failed to join live session: ' + (response?.error || 'Unknown error'), 'error');
            }
        });
        
        this.socket.on('chat-message', (data) => {
            this.displayChatMessage(data);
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
        
        // WebRTC Screen Sharing Event Handlers
        this.socket.on('webrtc-offer', (data) => {
            if (this.webrtcScreenShare) {
                this.webrtcScreenShare.handleOffer(data);
            }
        });
        
        this.socket.on('webrtc-answer', (data) => {
            if (this.webrtcScreenShare) {
                this.webrtcScreenShare.handleAnswer(data);
            }
        });
        
        this.socket.on('join-session-response', (response) => {
            console.log('📝 Join session response:', response);
            if (response && response.success) {
                console.log('✅ Successfully joined session');
                this.updateViewerCount(response.viewer_count || 0);
            } else {
                console.error('❌ Failed to join session:', response?.error || 'Unknown error');
                this.showNotification('Failed to join live session: ' + (response?.error || 'Unknown error'), 'error');
            }
        });
        
        this.socket.on('disconnect', (reason) => {
            console.log('🔌 Disconnected from socket:', reason);
            this.showNotification('Disconnected from live session', 'warning');
            this.updateViewerCount(0);
        });
    }
    
    tryFallbackConnection() {
        console.log('🔄 Trying fallback connection strategies...');
        
        const isProduction = window.location.hostname === 'musicchaini3.com';
        const hostname = window.location.hostname;
        
        // Strategy 1: Try without namespace first
        setTimeout(() => {
            console.log('🔄 Trying connection without namespace...');
            try {
                const fallbackSocket = io(`${isProduction ? 'https://' : 'http://'}${hostname}${isProduction ? '' : ':' + (window.location.port || 5000)}/live-session`, {
                    path: '/socket.io',
                    transports: ['polling'],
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
                    this.setupSocketEventHandlers();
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
    
    async initializeWebRTC() {
        try {
            console.log('🎥 Initializing WebRTC for HOST mode…');
            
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
            this.mediaState.stream = stream;
            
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
        
        // Set up ontrack handler to attach remote stream
        if (this.webrtc && this.webrtc.ensureReceiverPeer) {
            this.webrtc.ensureReceiverPeer();
            
            // Set up ontrack to attach stream to video element
            const pc = this.webrtc.getReceiverPeer();
            if (pc) {
                pc.ontrack = (event) => {
                    console.log('🎬 [Viewer] ontrack', event.streams);
                    const stream = event.streams[0];
                    const videoEl = document.getElementById('hostVideo');
                    if (videoEl && stream) {
                        videoEl.srcObject = stream;
                        // videoEl.play().catch(console.warn);
                        console.log('✅ [Viewer] attached remote stream to video');
                    } else {
                        console.warn('⚠️ [Viewer] missing video element or stream');
                    }
                };
            }
        }
        
        // Notify host that viewer is ready
        console.log('📤 [Viewer] Sending viewer_ready...');
        this.socket.emit("viewer_ready", { sessionId: String(this.sessionId) }, (ack) => {
            console.log("✅ [Viewer] viewer_ready ack:", ack);
        });
        
        // Request offer from host
        console.log('📤 [Viewer] Requesting offer from host...');
        this.socket.emit("viewer_request_offer", { sessionId: String(this.sessionId) }, (ack) => {
            console.log("✅ [Viewer] viewer_request_offer ack:", ack);
            if (ack?.host_sid && this.webrtc?.setHostSid) {
                this.webrtc.setHostSid(ack.host_sid);
            }
        });
    }
    
    initializeViewerReceiverOnly() {
        console.log('🎥 [Viewer] Initializing receiver-only mode...');
        
        // Check if already joined via bootstrap
        if (this._joinedRoom) {
            console.log('🎥 [Viewer] Already joined via bootstrap, skipping duplicate join');
            // Still set up WebRTC receiver
            this.setupWebRTCReceiver();
            return;
        }
        
        // Arm-and-fire pattern - prevent duplicate starts
        if (this._viewerReceiverStarted) {
            console.log('🎥 [Viewer] Receiver already started; skipping.');
            return;
        }

        const start = () => {
            if (this._viewerReceiverStarted) return;
            this._viewerReceiverStarted = true;

            console.log('🎥 [Viewer] Socket connected, joining session and initializing WebRTC...');
            this.joinAndStartReceiver();
        };

        if (this.socket && this.socket.connected) {
            start();
        } else {
            console.log('🎥 [Viewer] Socket not connected yet; will start on connect.');
            // IMPORTANT: use once() so you don't stack handlers on reconnects
            if (this.socket) {
                this.socket.once('connect', start);
            } else {
                console.error('❌ [Viewer] Socket not available for receiver initialization');
            }
        }
    }
    
    joinAndStartReceiver() {
        console.log('🎥 [Viewer] Joining live session as viewer...');
        
        // Add comprehensive socket event debugging
        console.log('🔍 [Viewer] Socket state check:', {
            connected: this.socket.connected,
            id: this.socket.id,
            namespace: this.socket.nsp,
            io: {
                uri: this.socket.io?.uri,
                opts: {
                    path: this.socket.io?.opts?.path
                },
                engine: {
                    transport: {
                        name: this.socket.io.engine?.transport?.name
                    }
                }
            }
        });
        
        // Test ACK plumbing with ping_ack
        console.log('🔍 [Viewer] Testing ACK plumbing with ping_ack...');
        this.socket.emit('ping_ack', { t: Date.now() }, (ack) => {
            console.log('✅ ping_ack:', ack);
        });
        
        // Add catch-all event logging to find "joined session" source
        const EVENTS = [
            'user_joined', 'viewer_joined', 'host_joined', 'system', 
            'system_message', 'join_notice', 'room_joined', 'join-session-response'
        ];
        EVENTS.forEach(evt => {
            this.socket.on(evt, (data) => {
                console.log('📩 EVENT', evt, data, data ? Object.keys(data) : null);
            });
        });
        
        // Log critical signaling events for debugging
        [
            'room_joined',
            'viewer_joined', 
            'host_ready',
            'webrtc_offer',
            'webrtc_answer', 
            'webrtc_ice',
            'signal',
            'peer_joined',
            'peer_left',
            'viewer_ready',
            'join_live_session',
            'connect_error',
            'disconnect',
            'error',
            // Additional possible offer event names
            'screenshare_offer',
            'screenshare_ice',
            'rtc_signal',
            'offer',
            'ice_candidate'
        ].forEach(evt => {
            this.socket.on(evt, (payload) => console.log('📩 [Viewer] event:', evt, payload));
        });
        
        // Join with acknowledgment for reliability
        console.log('🎥 [Viewer] Emitting join_live_session with data:', {
            session_id: this.sessionId,
            sessionId: String(this.sessionId), // Include both key formats
            role: 'viewer'
        });
        
        const payload = {
            session_id: this.sessionId,
            sessionId: String(this.sessionId), // Include both key formats
            role: 'viewer',
            // Identity fields for safe display
            username: window.currentUsername || null,
            user_id: window.currentUserId || null,
            display_name: window.displayName || null,
            viewer_label: 'Viewer'
        };
        
        this.socket.emit('join_live_session', payload, (ack) => {
            // Clear the timeout since we got ACK
            if (this._joinAckTimer) {
                clearTimeout(this._joinAckTimer);
                this._joinAckTimer = null;
            }
            
            console.log('✅ [Viewer] join_live_session ack:', ack);
            
            if (!ack || ack.ok !== true) {
                console.error('❌ [Viewer] Failed to join live session room:', ack);
                // Allow retry on reconnect
                this._viewerReceiverStarted = false;
                return;
            }
            
            console.log('✅ [Viewer] Successfully joined live session');
            
            // Initialize WebRTC for receiving (only once)
            console.log('🎥 [Viewer] Initializing WebRTC for receiving screen shares...');
            this.initializeViewerWebRTC();
            
            // Hide device controls for viewers
            this.hideDeviceControls?.();
            
            // Show watch-only UI
            this.showWatchOnlyUI?.();
            
            // Notify server we're ready and request offer
            this.socket.emit('viewer_ready', {
                session_id: this.sessionId
            }, (ack2) => {
                console.log('✅ [Viewer] viewer_ready ack:', ack2);
            });
            
            console.log('🎥 [Viewer] Emitted viewer_ready, waiting for host offer...');
            
            // Explicitly request an offer from host
            this.socket.emit('viewer_request_offer', {
                session_id: this.sessionId
            }, (ack3) => {
                console.log('✅ [Viewer] viewer_request_offer ack:', ack3);
            });
            
            console.log('🎥 [Viewer] Receiver-only initialization completed');
        });
        
        // Add timeout to detect if no ACK is received
        this._joinAckTimer = setTimeout(() => {
            if (this._joinAckTimer) {  // Only fire if not cleared
                console.warn('⚠️ [Viewer] No join_ack received within 5 seconds - checking server connection');
                console.log('🔍 [Viewer] Socket still connected?', this.socket.connected);
            }
        }, 5000);
    }
    
    async tryBasicMediaAccess() {
        try {
            console.log('🔄 Trying basic media access...');
            const stream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { min: 320, max: 640 },
                    height: { min: 240, max: 480 }
                },
                audio: true
            });
            
            this.localStream = stream;
            
            if (this.hostVideo) {
                this.hostVideo.srcObject = stream;
            }
            
            await this.populateDeviceLists();
            this.setupMediaControls();
            
            this.showNotification('Basic media access granted', 'success');
            
        } catch (error) {
            console.error('❌ Basic media access also failed:', error);
            this.showNotification('Unable to access any media devices', 'error');
        }
    }
    
    setupMediaControls() {
        if (!this.localStream) return;
        
        // Get video and audio tracks
        const videoTracks = this.localStream.getVideoTracks();
        const audioTracks = this.localStream.getAudioTracks();
        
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
        
        console.log(`🎥 Media controls setup: ${videoTracks.length} video tracks, ${audioTracks.length} audio tracks`);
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
        
        this.socket.emit('join-session', {
            session_id: this.sessionId,
            user_id: this.getCurrentUserId()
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
    }
    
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
    }
    
    initializeWebRTCScreenShare() {
        // Singleton pattern - prevent multiple instances
        if (this.webrtcScreenShare) {
            console.warn('⚠️ WebRTC Screen Share already exists - skipping creation');
            return this.webrtcScreenShare;
        }
        
        // For viewers, only create if viewerCanPublish is true
        if (this.isViewer && !this.viewerCanPublish) {
            console.log('🎥 [Viewer] Watch-only mode: not creating WebRTCScreenShare');
            return null;
        }
        
        // Load WebRTC screen share class if available
        console.log('🔍 Checking WebRTCScreenShare class availability...');
        console.log('🔍 typeof WebRTCScreenShare:', typeof WebRTCScreenShare);
        
        if (typeof WebRTCScreenShare !== 'undefined') {
            console.log('✅ WebRTCScreenShare class found, creating instance...');
            this.webrtcScreenShare = new WebRTCScreenShare(this);
            
            // Inject the socket if it's available
            if (this.socket) {
                this.webrtcScreenShare.setSocket(this.socket);
            } else {
                console.warn('⚠️ Socket not available yet, WebRTC handlers will be initialized when socket connects');
            }
            
            console.log('🎥 WebRTC Screen Share initialized');
            return this.webrtcScreenShare;
        } else {
            console.log('⚠️ WebRTC Screen Share not available, falling back to local screen share');
            console.log('🔍 Available window properties with WebRTC/Screen:');
            for (let prop in window) {
                if (prop.toLowerCase().includes('webrtc') || prop.toLowerCase().includes('screen')) {
                    console.log(`- ${prop}: ${typeof window[prop]}`);
                }
            }
            
            // Retry after a short delay (in case script is still loading)
            setTimeout(() => {
                if (!this.webrtcScreenShare && typeof WebRTCScreenShare !== 'undefined') {
                    console.log('✅ WebRTCScreenShare class found on retry, creating instance...');
                    this.webrtcScreenShare = new WebRTCScreenShare(this);
                    
                    // Inject the socket if it's available
                    if (this.socket) {
                        this.webrtcScreenShare.setSocket(this.socket);
                    }
                    
                    console.log('🎥 WebRTC Screen Share initialized (retry)');
                } else {
                    console.log('❌ WebRTCScreenShare class still not available on retry');
                }
            }, 1000);
            return null;
        }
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
            
            // Find video element and attach stream
            const videoElement = document.getElementById('viewerVideo') || 
                                document.querySelector('video') || 
                                document.createElement('video');
            
            if (!document.getElementById('viewerVideo')) {
                videoElement.id = 'viewerVideo';
                videoElement.autoplay = true;
                videoElement.playsInline = true;
                videoElement.muted = true;
                document.body.appendChild(videoElement);
            }
            
            videoElement.srcObject = stream;
            videoElement.play().catch(e => console.log('🎥 [Viewer] Video play failed:', e));
            
            console.log('🎥 [Viewer] Video stream attached successfully');
        };
        
        // Handle ICE candidates
        this.viewerPeerConnection.onicecandidate = (event) => {
            if (event.candidate) {
                console.log('🎥 [Viewer] Sending ICE candidate');
                this.socket.emit('webrtc-ice', {
                    toSid: 'all',
                    fromSid: this.socket.id,
                    roomId: `live:${this.sessionId}`,
                    candidate: event.candidate
                });
            }
        };
        
        // Listen for WebRTC offers from host
        this.socket.on('webrtc-offer', async (data) => {
            console.log('🎥 [Viewer] Received WebRTC offer:', data);
            
            if (data.offer && data.fromSid) {
                try {
                    await this.viewerPeerConnection.setRemoteDescription(data.offer);
                    const answer = await this.viewerPeerConnection.createAnswer();
                    await this.viewerPeerConnection.setLocalDescription(answer);
                    
                    // Send answer back to host
                    this.socket.emit('webrtc-answer', {
                        toSid: data.fromSid,
                        fromSid: this.socket.id,
                        roomId: `live:${this.sessionId}`,
                        answer: answer
                    });
                    
                    console.log('🎥 [Viewer] Answer sent to host');
                } catch (error) {
                    console.error('🎥 [Viewer] Error handling offer:', error);
                }
            }
        });
        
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
        this.webrtcScreenShare = null;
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
            
            console.log('🔍 WebRTC Screen Share available:', !!this.webrtcScreenShare);
            console.log('🔍 WebRTC Screen Share instance:', this.webrtcScreenShare);
            
            // Use WebRTC screen share if available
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
                
                // Notify all viewers that screen share has stopped
                if (this.socket && this.socket.connected) {
                    this.socket.emit('webrtc-screen-share-stopped', {
                        userId: this.getCurrentUserId(),
                        roomId: `session_${this.sessionId}`,
                        timestamp: new Date().toISOString()
                    });
                    console.log('📺 Notified viewers that screen share stopped');
                }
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
                
                // Notify all viewers that screen share has started
                if (this.socket && this.socket.connected) {
                    this.socket.emit('webrtc-screen-share-started', {
                        userId: this.getCurrentUserId(),
                        roomId: `session_${this.sessionId}`,
                        timestamp: new Date().toISOString()
                    });
                    console.log('📺 Notified viewers that screen share started');
                }
                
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
                    this.localStream.removeTrack(sender);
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
                    this.localStream.removeTrack(sender);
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
        
        const messageEl = document.createElement('div');
        messageEl.className = `chat-message ${data.isHost ? 'host' : ''} ${data.isSystem ? 'system' : ''}`;
        
        // Handle missing data gracefully
        const username = data.username || data.user || 'Anonymous';
        const message = data.message || data.text || 'No message content';
        const timestamp = data.timestamp ? new Date(data.timestamp).toLocaleTimeString() : new Date().toLocaleTimeString();
        
        console.log('📨 Processed data:', { username, message, timestamp });
        
        if (data.isSystem) {
            messageEl.innerHTML = `
                <span class="message-content">${message}</span>
                <span class="timestamp">${timestamp}</span>
            `;
        } else {
            messageEl.innerHTML = `
                <span class="username">${username}:</span>
                <span class="message-content">${message}</span>
                <span class="timestamp">${timestamp}</span>
            `;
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
    }
    
    handleViewerLeft(data) {
        // Only process if socket is connected
        if (!this.socket || !this.socket.connected) {
            console.warn('⚠️ Received viewer-left but socket not connected');
            return;
        }
        
        console.log('👋 Viewer left:', data);
        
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
            
            const sendGiftUrl = window.LIVE_SESSION?.sendGiftUrl || `/live-session/${this.sessionId}/send-gift`;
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
    
    async endBroadcast() {
        if (confirm('Are you sure you want to end this live session?')) {
            try {
                const endBroadcastUrl = window.LIVE_SESSION?.endBroadcastUrl || `/live-session/${this.sessionId}/end`;
                const response = await fetch(endBroadcastUrl, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': this.getCsrfToken()
                    }
                });
                
                if (response.ok) {
                    this.showNotification('Live session ended', 'success');
                    setTimeout(() => {
                        window.location.href = '/live_session_discovery';
                    }, 2000);
                } else {
                    this.showNotification('Failed to end session', 'error');
                }
            } catch (error) {
                console.error('Error ending session:', error);
                this.showNotification('Failed to end session', 'error');
            }
        }
    }
    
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
    
    async toggleRecording() {
        if (!this.mediaRecorder) {
            try {
                // Record captures the screen share, not the webcam.
                let stream = this.screenShareVideo?.srcObject || null;
                if (!stream) {
                    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
                        throw new Error('Screen sharing is not supported in this browser.');
                    }
                    stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
                    stream.getVideoTracks()[0]?.addEventListener('ended', () => {
                        if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
                            this.mediaRecorder.stop();
                        }
                    });
                }
                this.mediaRecorder = new MediaRecorder(stream);
                this.recordedChunks = [];
                
                this.mediaRecorder.ondataavailable = (event) => {
                    if (event.data.size > 0) {
                        this.recordedChunks.push(event.data);
                    }
                };
                
                this.mediaRecorder.onstop = () => {
                    const blob = new Blob(this.recordedChunks, { type: 'video/webm' });
                    this.saveRecording(blob);
                };
                
                this.mediaRecorder.start();
                this.recordSessionBtn.textContent = '⏹️ Stop Recording';
                this.recordSessionBtn.className = 'btn btn-danger';
                this.showNotification('Recording started', 'success');
                
            } catch (error) {
                console.error('Error starting recording:', error);
                this.showNotification('Failed to start recording', 'error');
            }
        } else {
            this.mediaRecorder.stop();
            this.mediaRecorder = null;
            if (this.toggleMicrophoneBtn) {
                this.toggleMicrophoneBtn.disabled = true;
                this.toggleMicrophoneBtn.textContent = '🎤 Mic Unavailable';
            }
            this.recordSessionBtn.textContent = '⏺️ Record';
            this.recordSessionBtn.className = 'btn btn-warning';
            this.showNotification('Recording stopped', 'info');
        }
    }
    
    saveRecording(blob) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `live-session-${this.sessionId}-${Date.now()}.webm`;
        a.click();
        URL.revokeObjectURL(url);
    }
}

// Add CSS animations
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
    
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
    }
`;
document.head.appendChild(style);

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.liveSessionView = new LiveSessionView();
});
