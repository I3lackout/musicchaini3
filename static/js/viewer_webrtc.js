/**
 * Viewer WebRTC Implementation with Auto-Reconnect
 * Handles receiving offers, creating answers, and establishing WebRTC connections
 */

function viewerIceConfig() {
    if (typeof window !== 'undefined' && window.MusicChainIceConfig) {
        return window.MusicChainIceConfig.buildPeerConfig();
    }
    return {
        iceServers: [
            { urls: "stun:stun.l.google.com:19302" },
            { urls: "stun:stun1.l.google.com:19302" },
        ],
    };
}

class ViewerWebRTC {
    constructor(socket, videoElement) {
        // Use shared socket from LiveSocketManager
        if (window.liveSocket) {
            this.socket = window.liveSocket.getInstance();
            console.log('🔗 [Viewer] Using shared socket from LiveSocketManager');
        } else {
            if (typeof io === "undefined") {
                throw new Error("Socket.IO not loaded. Include /socket.io/socket.io.js first.");
            }
            console.log("🔌 [Viewer] No LiveSocketManager found, creating io() connection automatically");
            socket = io({ autoConnect: false }); // don't auto-connect yet
            this.socket = socket;
        }

        this.videoElement = videoElement;
        this.pc = null;
        this.isInitialized = false;
        
        // Reconnection settings
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        
        this.setupSocket();
    }

    setupSocket() {
        // Only setup connection events if we created our own socket
        if (!window.liveSocket) {
            // Socket.IO connection events
            this.socket.on("connect", () => {
                console.log(`🔌 [Viewer] Connected to server (id=${this.socket.id})`);
                this.reconnectAttempts = 0;
            });

            this.socket.on("disconnect", (reason) => {
                console.warn(`⚠️ [Viewer] Disconnected: ${reason}`);
                this.tryReconnect();
            });

            this.socket.on("connect_error", (error) => {
                console.error("❌ [Viewer] Connect error:", error);
                this.tryReconnect();
            });

            // Initial connection
            this.socket.connect();
        }

        // Register WebRTC events (always register these)
        this.registerSocketEvents();
    }

    tryReconnect() {
        if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            console.error("❌ [Viewer] Max reconnect attempts reached. Giving up.");
            return;
        }

        const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 30000); // exponential backoff capped at 30s
        console.log(`⏱ [Viewer] Attempting reconnect in ${delay / 1000}s`);
        
        setTimeout(() => {
            this.reconnectAttempts++;
            console.log(`🔌 [Viewer] Reconnecting attempt #${this.reconnectAttempts}`);
            this.socket.connect();
        }, delay);
    }

    registerSocketEvents() {
        // Handle new host offer format (improved flow)
        this.socket.on("host_offer", async (data) => {
            console.log("🎯 [Viewer] Received host offer via improved flow");
            
            if (!data || !data.offer) {
                console.error("❌ [Viewer] Invalid host offer data:", data);
                return;
            }

            try {
                const offer = data.offer;
                const sessionId = data.session_id;
                
                // Create peer connection
                this.pc = new RTCPeerConnection(viewerIceConfig());

                // Handle incoming media streams with proper routing
                this.pc.ontrack = (event) => {
                    const track = event.track;
                    const stream = event.streams[0];
                    
                    if (!stream) return;

                    console.log("🎬 [Viewer] Remote track received", {
                        kind: track.kind,
                        label: track.label || 'unknown',
                        streamId: stream.id,
                        tracksCount: stream.getTracks().length
                    });

                    if (track.kind !== 'video') return;

                    // Determine if this is screen share or camera based on track label
                    const label = (track.label || "").toLowerCase();
                    const isScreenShare = label.includes('screen') || label.includes('display') || label.includes('capture');
                    
                    if (isScreenShare) {
                        this.attachViewerScreenStream(stream);
                    } else {
                        this.attachViewerCameraStream(stream);
                    }
                };

                // Handle ICE candidates with improved flow
                this.pc.onicecandidate = (event) => {
                    if (event.candidate) {
                        // Use the new ice_candidate handler with ACK callback
                        this.socket.emit("ice_candidate", {
                            session_id: sessionId,
                            target_sid: 'host', // Will be resolved by server
                            candidate: event.candidate
                        }, (ack) => {
                            if (ack && ack.ok) {
                                console.log("✅ [Viewer] ICE candidate ACK received from server");
                            } else {
                                console.error("❌ [Viewer] ICE candidate ACK failed:", ack ? ack.error : "No response");
                                // Retry ICE candidate transmission
                                setTimeout(() => {
                                    console.log("🔄 [Viewer] Retrying ICE candidate transmission");
                                    this.socket.emit("ice_candidate", {
                                        session_id: sessionId,
                                        target_sid: 'host',
                                        candidate: event.candidate
                                    });
                                }, 500);
                            }
                        });
                    }
                };

                // Handle connection state changes
                this.pc.onconnectionstatechange = () => {
                    const state = this.pc.connectionState;
                    console.log(`🔗 [Viewer] Connection state: ${state}`);
                    
                    if (state === 'connected') {
                        console.log("✅ [Viewer] WebRTC connection established");
                    } else if (state === 'failed' || state === 'disconnected') {
                        console.warn("⚠️ [Viewer] Connection lost");
                        // Try to request new offer
                        this.requestNewOffer(sessionId);
                    }
                };

                // Set remote description (host's offer)
                await this.pc.setRemoteDescription(new RTCSessionDescription(offer));
                console.log("✅ [Viewer] Remote description set");

                // Create answer
                const answer = await this.pc.createAnswer();
                await this.pc.setLocalDescription(answer);
                console.log("✅ [Viewer] Local description set (answer created)");

                // Send answer using new viewer_answer handler with ACK callback
                this.socket.emit("viewer_answer", {
                    session_id: sessionId,
                    answer: {
                        type: answer.type,
                        sdp: answer.sdp
                    }
                }, (ack) => {
                    if (ack && ack.ok) {
                        console.log("✅ [Viewer] Answer ACK received from server");
                    } else {
                        console.error("❌ [Viewer] Answer ACK failed:", ack ? ack.error : "No response");
                        // Optionally retry sending answer
                        setTimeout(() => {
                            console.log("🔄 [Viewer] Retrying answer transmission");
                            this.socket.emit("viewer_answer", {
                                session_id: sessionId,
                                answer: {
                                    type: answer.type,
                                    sdp: answer.sdp
                                }
                            });
                        }, 1000);
                    }
                });
                console.log("📤 [Viewer] Answer sent to host via improved flow");

                this.isInitialized = true;
                this.currentSessionId = sessionId;

            } catch (error) {
                console.error("❌ [Viewer] Failed to process host offer:", error);
            }
        });

        // Handle ICE candidates from host with improved flow
        this.socket.on("ice_candidate", async (data) => {
            if (!this.pc || !data.candidate) return;

            // ICE candidate retry logic
            const maxRetries = 3;
            const retryDelays = [0, 100, 500]; // immediate, 100ms, 500ms
            
            for (let attempt = 0; attempt < maxRetries; attempt++) {
                try {
                    await this.pc.addIceCandidate(new RTCIceCandidate(data.candidate));
                    console.log(`🧊 [Viewer] ICE candidate added (attempt ${attempt + 1})`);
                    break; // Success, exit retry loop
                } catch (error) {
                    console.warn(`⚠️ [Viewer] ICE candidate failed (attempt ${attempt + 1}/${maxRetries}):`, error.message);
                    
                    if (attempt === maxRetries - 1) {
                        console.error("❌ [Viewer] All ICE candidate attempts failed");
                    } else {
                        // Wait before retry
                        await new Promise(resolve => setTimeout(resolve, retryDelays[attempt]));
                    }
                }
            }
        });

        // Fallback to legacy webrtc-offer handler
        this.socket.on("webrtc-offer", async (data) => {
            console.log("📡 [Viewer] Received legacy webrtc-offer, falling back");
            
            if (!data || !data.offer) {
                console.error("❌ [Viewer] Invalid legacy offer data:", data);
                return;
            }

            try {
                const offer = data.offer;
                
                // Create peer connection
                this.pc = new RTCPeerConnection(viewerIceConfig());

                // Handle incoming media streams with proper routing
                this.pc.ontrack = (event) => {
                    const track = event.track;
                    const stream = event.streams[0];
                    
                    if (!stream) return;

                    console.log("🎬 [Viewer] Remote track received (legacy)", {
                        kind: track.kind,
                        label: track.label || 'unknown',
                        streamId: stream.id,
                        tracksCount: stream.getTracks().length
                    });

                    if (track.kind !== 'video') return;

                    // Determine if this is screen share or camera based on track label
                    const label = (track.label || "").toLowerCase();
                    const isScreenShare = label.includes('screen') || label.includes('display') || label.includes('capture');
                    
                    if (isScreenShare) {
                        this.attachViewerScreenStream(stream);
                    } else {
                        this.attachViewerCameraStream(stream);
                    }
                };

                // Handle ICE candidates with legacy flow
                this.pc.onicecandidate = (event) => {
                    if (event.candidate) {
                        this.socket.emit("webrtc-ice", {
                            toSid: data.fromSid,
                            fromSid: this.socket.id,
                            candidate: event.candidate
                        }, (ack) => {
                            if (ack && ack.ok) {
                                console.log("✅ [Viewer] Legacy ICE candidate ACK received from server");
                            } else {
                                console.error("❌ [Viewer] Legacy ICE candidate ACK failed:", ack ? ack.error : "No response");
                                // Retry legacy ICE candidate transmission
                                setTimeout(() => {
                                    console.log("🔄 [Viewer] Retrying legacy ICE candidate transmission");
                                    this.socket.emit("webrtc-ice", {
                                        toSid: data.fromSid,
                                        fromSid: this.socket.id,
                                        candidate: event.candidate
                                    });
                                }, 500);
                            }
                        });
                    }
                };

                // Handle connection state changes
                this.pc.onconnectionstatechange = () => {
                    const state = this.pc.connectionState;
                    console.log(`🔗 [Viewer] Connection state (legacy): ${state}`);
                    
                    if (state === 'connected') {
                        console.log("✅ [Viewer] WebRTC connection established (legacy)");
                    } else if (state === 'failed' || state === 'disconnected') {
                        console.warn("⚠️ [Viewer] Connection lost (legacy)");
                    }
                };

                // Set remote description (host's offer)
                await this.pc.setRemoteDescription(new RTCSessionDescription(offer));
                console.log("✅ [Viewer] Remote description set (legacy)");

                // Create answer
                const answer = await this.pc.createAnswer();
                await this.pc.setLocalDescription(answer);
                console.log("✅ [Viewer] Local description set (legacy)");

                // Send answer to host with ACK callback
                this.socket.emit("webrtc-answer", {
                    toSid: data.fromSid,
                    fromSid: this.socket.id,
                    answer: {
                        type: answer.type,
                        sdp: answer.sdp
                    }
                }, (ack) => {
                    if (ack && ack.ok) {
                        console.log("✅ [Viewer] Legacy answer ACK received from server");
                    } else {
                        console.error("❌ [Viewer] Legacy answer ACK failed:", ack ? ack.error : "No response");
                        // Retry legacy answer transmission
                        setTimeout(() => {
                            console.log("🔄 [Viewer] Retrying legacy answer transmission");
                            this.socket.emit("webrtc-answer", {
                                toSid: data.fromSid,
                                fromSid: this.socket.id,
                                answer: {
                                    type: answer.type,
                                    sdp: answer.sdp
                                }
                            });
                        }, 1000);
                    }
                });
                console.log("📤 [Viewer] Answer sent to host (legacy)");

                this.isInitialized = true;

            } catch (error) {
                console.error("❌ [Viewer] Failed to process legacy offer:", error);
            }
        });

        // Handle legacy ICE candidates from host
        this.socket.on("webrtc-ice", async (data) => {
            if (!this.pc || !data.candidate) return;

            // ICE candidate retry logic
            const maxRetries = 3;
            const retryDelays = [0, 100, 500]; // immediate, 100ms, 500ms
            
            for (let attempt = 0; attempt < maxRetries; attempt++) {
                try {
                    await this.pc.addIceCandidate(new RTCIceCandidate(data.candidate));
                    console.log(`🧊 [Viewer] Legacy ICE candidate added (attempt ${attempt + 1})`);
                    break; // Success, exit retry loop
                } catch (error) {
                    console.warn(`⚠️ [Viewer] Legacy ICE candidate failed (attempt ${attempt + 1}/${maxRetries}):`, error.message);
                    
                    if (attempt === maxRetries - 1) {
                        console.error("❌ [Viewer] All legacy ICE candidate attempts failed");
                    } else {
                        // Wait before retry
                        await new Promise(resolve => setTimeout(resolve, retryDelays[attempt]));
                    }
                }
            }
        });
    }

    // Request new offer when connection fails
    requestNewOffer(sessionId) {
        if (!sessionId) return;
        
        console.log("🔄 [Viewer] Requesting new offer for session", sessionId);
        this.socket.emit("viewer_request_offer", {
            session_id: sessionId
        });
    }

    // Clean up connection
    disconnect() {
        // Stop reconnection attempts
        this.reconnectAttempts = this.maxReconnectAttempts; // Prevent further reconnects
        
        if (this.pc) {
            this.pc.close();
            this.pc = null;
        }
        
        if (this.socket) {
            this.socket.disconnect();
        }
        
        this.isInitialized = false;
        console.log("🔌 [Viewer] Disconnected");
    }

    // Attach camera stream to viewerRemoteVideo element
    attachViewerCameraStream(stream) {
        const video = document.getElementById('viewerRemoteVideo');
        if (!video) {
            console.error("❌ [Viewer] viewerRemoteVideo element not found");
            return;
        }

        // Create new MediaStream if not exists to avoid overwriting
        if (!video.srcObject) {
            video.srcObject = new MediaStream();
        }

        // Add all video tracks from the stream
        stream.getVideoTracks().forEach(track => {
            video.srcObject.addTrack(track);
        });

        // Try to play, create overlay if blocked
        video.play().catch(() => {
            console.log("🎬 [Viewer] Camera play blocked - creating tap-to-start overlay");
            this.createTapOverlay(video, 'camera');
        });

        console.log("📷 [Viewer] Camera stream attached to viewerRemoteVideo");
    }

    // Attach screen stream to viewerScreenVideo element
    attachViewerScreenStream(stream) {
        const video = document.getElementById('viewerScreenVideo');
        if (!video) {
            console.error("❌ [Viewer] viewerScreenVideo element not found");
            return;
        }

        // Create new MediaStream if not exists to avoid overwriting
        if (!video.srcObject) {
            video.srcObject = new MediaStream();
        }

        // Add all video tracks from the stream
        stream.getVideoTracks().forEach(track => {
            video.srcObject.addTrack(track);
        });

        // Try to play, create overlay if blocked
        video.play().catch(() => {
            console.log("🎬 [Viewer] Screen play blocked - creating tap-to-start overlay");
            this.createTapOverlay(video, 'screen');
        });

        console.log("🖥 [Viewer] Screen stream attached to viewerScreenVideo");
    }

    // Create tap-to-start overlay for autoplay restrictions
    createTapOverlay(video, type) {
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
        const videoContainer = video.parentElement;
        if (videoContainer) {
            videoContainer.style.position = 'relative';
            videoContainer.appendChild(overlay);

            overlay.addEventListener('click', () => {
                video.play().then(() => {
                    overlay.remove();
                    console.log(`✅ [Viewer] ${type} stream started`);
                }).catch(err => {
                    console.error(`❌ [Viewer] Failed to start ${type} stream:`, err);
                });
            });
        }
    }
}

// Export for global use
window.ViewerWebRTC = ViewerWebRTC;

// Bootstrap helper for proper initialization
window.initViewerWebRTC = function(videoElementId, socketNamespace = null) {
    // Create socket connection
    const socket = socketNamespace ? io(socketNamespace) : io();
    
    // Get video element
    const videoEl = document.getElementById(videoElementId);
    if (!videoEl) {
        throw new Error(`Video element with ID '${videoElementId}' not found`);
    }
    
    // Create and return viewer instance
    const viewer = new ViewerWebRTC(socket, videoEl);
    console.log('✅ ViewerWebRTC initialized successfully');
    
    return viewer;
};
