/**
 * Simple WebRTC Core - Screen Share + Microphone Only
 * Focused, stable implementation without camera complexity
 */

class SimpleWebRTCCore {
    constructor() {
        this.pc = null;
        this.localStream = null;
        this.isSharing = false;
        this.socket = null;
        this.roomId = null;
        
        console.log('🎥 SimpleWebRTCCore initialized');
    }

    // Initialize with socket and room
    initialize(socket, roomId) {
        this.socket = socket;
        this.roomId = roomId;
        
        this.setupSocketHandlers();
        console.log('✅ SimpleWebRTCCore initialized with socket and room');
    }

    // Setup socket handlers
    setupSocketHandlers() {
        if (!this.socket) return;

        // Handle WebRTC offers
        this.socket.on('webrtc_offer', async (data) => {
            console.log('📡 Received WebRTC offer');
            await this.handleOffer(data);
        });

        // Handle ICE candidates
        this.socket.on('ice_candidate', async (data) => {
            console.log('🧊 Received ICE candidate');
            await this.handleIceCandidate(data);
        });

        // Handle screen share requests
        this.socket.on('screen_share_request', async () => {
            console.log('📺 Screen share request received');
            await this.startScreenShare();
        });
    }

    // Start screen sharing with microphone
    async startScreenShare() {
        try {
            console.log('🖥️ Starting screen share with microphone...');
            
            // Get screen share with audio
            const displayStream = await navigator.mediaDevices.getDisplayMedia({
                video: {
                    width: { ideal: 1920, max: 1920 },
                    height: { ideal: 1080, max: 1080 },
                    frameRate: { ideal: 30, max: 60 }
                },
                audio: true
            });

            // Get microphone audio
            const micStream = await navigator.mediaDevices.getUserMedia({
                video: false,
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true
                }
            });

            // Combine streams
            const combinedStream = new MediaStream();
            
            // Add screen video track
            const videoTrack = displayStream.getVideoTracks()[0];
            if (videoTrack) {
                combinedStream.addTrack(videoTrack);
            }

            // Add microphone audio track (prioritize mic over screen audio)
            const micAudioTrack = micStream.getAudioTracks()[0];
            if (micAudioTrack) {
                combinedStream.addTrack(micAudioTrack);
            } else if (displayStream.getAudioTracks().length > 0) {
                // Fallback to screen audio if no mic
                const screenAudioTrack = displayStream.getAudioTracks()[0];
                combinedStream.addTrack(screenAudioTrack);
            }

            this.localStream = combinedStream;
            this.isSharing = true;

            // Create peer connection
            await this.createPeerConnection();

            // Add tracks to peer connection
            combinedStream.getTracks().forEach(track => {
                this.pc.addTrack(track, combinedStream);
            });

            // Create and send offer
            const offer = await this.pc.createOffer();
            await this.pc.setLocalDescription(offer);

            this.socket.emit('screen_share_started', {
                room: this.roomId,
                offer: offer
            });

            // Show local preview
            this.showLocalPreview(combinedStream);

            console.log('✅ Screen share started successfully');
            return true;

        } catch (error) {
            console.error('❌ Failed to start screen share:', error);
            return false;
        }
    }

    // Stop screen sharing
    async stopScreenShare() {
        try {
            console.log('🛑 Stopping screen share...');

            if (this.localStream) {
                this.localStream.getTracks().forEach(track => track.stop());
                this.localStream = null;
            }

            if (this.pc) {
                this.pc.close();
                this.pc = null;
            }

            this.isSharing = false;

            this.socket.emit('screen_share_stopped', {
                room: this.roomId
            });

            // Hide local preview
            this.hideLocalPreview();

            console.log('✅ Screen share stopped');
            return true;

        } catch (error) {
            console.error('❌ Failed to stop screen share:', error);
            return false;
        }
    }

    // Create peer connection
    async createPeerConnection() {
        try {
            console.log('🔗 Creating peer connection...');

            const config = {
                iceServers: [
                    { urls: 'stun:stun.l.google.com:19302' },
                    { urls: 'stun:stun1.l.google.com:19302' }
                ]
            };

            this.pc = new RTCPeerConnection(config);

            // Setup event handlers
            this.pc.onicecandidate = (event) => {
                if (event.candidate) {
                    this.socket.emit('ice_candidate', {
                        room: this.roomId,
                        candidate: event.candidate
                    });
                }
            };

            this.pc.onconnectionstatechange = () => {
                console.log('🔗 Connection state:', this.pc.connectionState);
            };

            console.log('✅ Peer connection created');
            return this.pc;

        } catch (error) {
            console.error('❌ Failed to create peer connection:', error);
            throw error;
        }
    }

    // Handle WebRTC offer
    async handleOffer(data) {
        try {
            if (!this.pc) {
                await this.createPeerConnection();
            }

            await this.pc.setRemoteDescription(new RTCSessionDescription(data.offer));
            
            const answer = await this.pc.createAnswer();
            await this.pc.setLocalDescription(answer);

            this.socket.emit('webrtc_answer', {
                room: this.roomId,
                answer: answer
            });

            console.log('✅ Handled WebRTC offer');

        } catch (error) {
            console.error('❌ Failed to handle offer:', error);
        }
    }

    // Handle ICE candidate
    async handleIceCandidate(data) {
        try {
            if (!this.pc) return;

            await this.pc.addIceCandidate(new RTCIceCandidate(data.candidate));
            console.log('✅ Added ICE candidate');

        } catch (error) {
            console.error('❌ Failed to add ICE candidate:', error);
        }
    }

    // Show local preview
    showLocalPreview(stream) {
        let previewVideo = document.getElementById('localPreview');
        
        if (!previewVideo) {
            previewVideo = document.createElement('video');
            previewVideo.id = 'localPreview';
            previewVideo.autoplay = true;
            previewVideo.muted = true;
            previewVideo.style.width = '320px';
            previewVideo.style.height = '180px';
            previewVideo.style.border = '2px solid #007bff';
            previewVideo.style.borderRadius = '8px';
            
            // Add to preview container
            const container = document.querySelector('.video-container') || document.body;
            container.appendChild(previewVideo);
        }

        previewVideo.srcObject = stream;
    }

    // Hide local preview
    hideLocalPreview() {
        const previewVideo = document.getElementById('localPreview');
        if (previewVideo) {
            previewVideo.srcObject = null;
        }
    }

    // Get current status
    getStatus() {
        return {
            isSharing: this.isSharing,
            hasStream: !!this.localStream,
            connectionState: this.pc?.connectionState || 'none'
        };
    }

    // Cleanup
    cleanup() {
        console.log('🧹 SimpleWebRTCCore cleanup...');
        
        this.stopScreenShare();
        this.socket = null;
        this.roomId = null;
    }
}

// Create global instance
window.simpleWebRTCCore = new SimpleWebRTCCore();

console.log('🎥 SimpleWebRTCCore loaded');
