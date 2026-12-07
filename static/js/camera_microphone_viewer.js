/**
 * Camera & Microphone Viewer
 * Handles receiving camera/microphone streams from host
 * Supports up to 2 video streams + 1 microphone
 */

class CameraMicrophoneViewer {
    constructor(liveSessionView) {
        this.liveSessionView = liveSessionView;
        this.socket = null;
        this.roomId = null;
        this.peerConnections = new Map(); // hostSid -> RTCPeerConnection
        this.cameraStreams = new Map(); // cameraId -> MediaStream
        this.microphoneStream = null;
        this.activeCameras = new Set();
        this.hasMicrophone = false;
        
        // Video elements for displaying streams
        this.videoElements = new Map(); // cameraId -> HTMLVideoElement
        this.audioElement = null;
        
        console.log('📹 CameraMicrophoneViewer initialized');
    }

    // Initialize the viewer
    initialize(socket, roomId) {
        this.socket = socket;
        this.roomId = roomId;
        
        this.setupSocketHandlers();
        this.setupVideoElements();
        
        console.log('📹 CameraMicrophoneViewer initialized with socket and room');
    }

    // Setup socket event handlers
    setupSocketHandlers() {
        if (!this.socket) return;

        // Handle camera offers from host
        this.socket.on('camera_offer', async (data) => {
            const { viewer_sid, session_id, offer, active_cameras, has_microphone } = data;
            
            // Check if this offer is for us
            if (viewer_sid !== this.socket.id) return;
            
            console.log('📹 Received camera offer from host');
            await this.handleCameraOffer(offer, active_cameras, has_microphone);
        });

        // Handle camera ICE candidates from host
        this.socket.on('camera_ice', async (data) => {
            const { viewer_sid, candidate } = data;
            
            if (viewer_sid !== this.socket.id) return;
            
            await this.handleCameraIceCandidate(candidate);
        });

        // Handle camera added notifications
        this.socket.on('camera_added', (data) => {
            const { camera_id, active_cameras, has_microphone } = data;
            console.log(`📹 Camera added: ${camera_id}`);
            this.handleCameraAdded(camera_id, active_cameras, has_microphone);
        });

        // Handle camera removed notifications
        this.socket.on('camera_removed', (data) => {
            const { camera_id, active_cameras, has_microphone } = data;
            console.log(`📹 Camera removed: ${camera_id}`);
            this.handleCameraRemoved(camera_id, active_cameras, has_microphone);
        });

        // Handle microphone added notifications
        this.socket.on('microphone_added', (data) => {
            const { has_microphone, active_cameras } = data;
            console.log('🎤 Microphone added');
            this.handleMicrophoneAdded(has_microphone, active_cameras);
        });

        // Handle microphone removed notifications
        this.socket.on('microphone_removed', (data) => {
            const { has_microphone, active_cameras } = data;
            console.log('🎤 Microphone removed');
            this.handleMicrophoneRemoved(has_microphone, active_cameras);
        });
    }

    // Setup video elements for displaying streams
    setupVideoElements() {
        // Create container for camera streams if it doesn't exist
        let container = document.getElementById('cameraStreamsContainer');
        if (!container) {
            container = document.createElement('div');
            container.id = 'cameraStreamsContainer';
            container.className = 'camera-streams-container';
            
            // Add to video section
            const videoSection = document.querySelector('.video-section');
            if (videoSection) {
                videoSection.appendChild(container);
            }
        }

        // Create video elements for up to 2 cameras
        for (let i = 0; i < 2; i++) {
            const videoContainer = document.createElement('div');
            videoContainer.className = 'video-container camera-stream';
            videoContainer.id = `cameraStreamContainer${i}`;
            videoContainer.style.display = 'none'; // Hidden by default
            
            const video = document.createElement('video');
            video.id = `cameraVideo${i}`;
            video.className = 'video-element';
            video.autoplay = true;
            video.playsinline = true;
            video.muted = false; // Allow audio for microphone
            
            const overlay = document.createElement('div');
            overlay.className = 'video-overlay';
            
            const label = document.createElement('div');
            label.className = 'video-label';
            label.textContent = `📹 Camera ${i + 1}`;
            
            const controls = document.createElement('div');
            controls.className = 'video-controls';
            
            const muteBtn = document.createElement('button');
            muteBtn.className = 'control-btn';
            muteBtn.textContent = '🔊';
            muteBtn.onclick = () => this.toggleVideoMute(video);
            
            controls.appendChild(muteBtn);
            overlay.appendChild(label);
            overlay.appendChild(controls);
            
            videoContainer.appendChild(video);
            videoContainer.appendChild(overlay);
            container.appendChild(videoContainer);
            
            this.videoElements.set(i, video);
        }

        // Create audio element for microphone
        this.audioElement = document.createElement('audio');
        this.audioElement.id = 'microphoneAudio';
        this.audioElement.autoplay = true;
        this.audioElement.muted = false;
        document.body.appendChild(this.audioElement);

        console.log('📹 Video elements setup complete');
    }

    // Handle camera offer from host
    async handleCameraOffer(offer, activeCameras, hasMicrophone) {
        try {
            console.log('📹 Processing camera offer');
            
            // Create peer connection
            const pc = new RTCPeerConnection({
                iceServers: [
                    { urls: 'stun:stun.l.google.com:19302' },
                    { urls: 'stun:stun1.l.google.com:19302' },
                    { urls: 'stun:stun2.l.google.com:19302' },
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

            // Store peer connection
            this.peerConnections.set('host', pc);

            // Handle incoming tracks
            pc.ontrack = (event) => {
                console.log('📹 Received track:', event.track.kind, event.track.id);
                this.handleIncomingTrack(event.track, event.streams[0]);
            };

            // Handle ICE candidates
            pc.onicecandidate = (event) => {
                if (event.candidate) {
                    this.socket.emit('camera_answer', {
                        viewer_sid: this.socket.id,
                        answer: null, // Will be set after creating answer
                        candidate: event.candidate
                    });
                }
            };

            // Set remote description
            await pc.setRemoteDescription(new RTCSessionDescription(offer));

            // Create answer
            const answer = await pc.createAnswer();
            await pc.setLocalDescription(answer);

            // Send answer to host
            this.socket.emit('camera_answer', {
                viewer_sid: this.socket.id,
                answer: answer
            });

            console.log('📹 Camera answer sent to host');

        } catch (error) {
            console.error('❌ Failed to handle camera offer:', error);
        }
    }

    // Handle incoming media tracks
    handleIncomingTrack(track, stream) {
        if (track.kind === 'video') {
            // Find available video element
            let videoIndex = -1;
            for (let i = 0; i < 2; i++) {
                if (!this.cameraStreams.has(i)) {
                    videoIndex = i;
                    break;
                }
            }

            if (videoIndex === -1) {
                console.warn('⚠️ No available video slots for camera stream');
                return;
            }

            // Store stream and update video element
            this.cameraStreams.set(videoIndex, stream);
            this.activeCameras.add(videoIndex);

            const videoElement = this.videoElements.get(videoIndex);
            if (videoElement) {
                videoElement.srcObject = stream;
                
                // Show video container
                const container = document.getElementById(`cameraStreamContainer${videoIndex}`);
                if (container) {
                    container.style.display = 'block';
                }
                
                console.log(`📹 Camera ${videoIndex + 1} stream started`);
            }

        } else if (track.kind === 'audio') {
            // Handle microphone audio
            this.microphoneStream = stream;
            this.hasMicrophone = true;

            if (this.audioElement) {
                this.audioElement.srcObject = stream;
                console.log('🎤 Microphone stream started');
            }
        }

        this.updateStreamDisplay();
    }

    // Handle camera ICE candidate
    async handleCameraIceCandidate(candidate) {
        const pc = this.peerConnections.get('host');
        if (!pc) {
            console.warn('⚠️ No peer connection for ICE candidate');
            return;
        }

        try {
            await pc.addIceCandidate(new RTCIceCandidate(candidate));
            console.log('📹 Camera ICE candidate added');
        } catch (error) {
            console.error('❌ Failed to add camera ICE candidate:', error);
        }
    }

    // Handle camera added notification
    handleCameraAdded(cameraId, activeCameras, hasMicrophone) {
        console.log(`📹 Camera ${cameraId} added by host`);
        this.activeCameras = new Set(activeCameras);
        this.hasMicrophone = hasMicrophone;
        this.updateStreamDisplay();
    }

    // Handle camera removed notification
    handleCameraRemoved(cameraId, activeCameras, hasMicrophone) {
        console.log(`📹 Camera ${cameraId} removed by host`);
        
        // Find and remove the camera stream
        for (const [index, stream] of this.cameraStreams) {
            if (stream.id === cameraId) {
                this.cameraStreams.delete(index);
                this.activeCameras.delete(index);
                
                // Hide video element
                const videoElement = this.videoElements.get(index);
                if (videoElement) {
                    videoElement.srcObject = null;
                }
                
                const container = document.getElementById(`cameraStreamContainer${index}`);
                if (container) {
                    container.style.display = 'none';
                }
                
                break;
            }
        }
        
        this.activeCameras = new Set(activeCameras);
        this.hasMicrophone = hasMicrophone;
        this.updateStreamDisplay();
    }

    // Handle microphone added notification
    handleMicrophoneAdded(hasMicrophone, activeCameras) {
        console.log('🎤 Microphone added by host');
        this.hasMicrophone = hasMicrophone;
        this.activeCameras = new Set(activeCameras);
        this.updateStreamDisplay();
    }

    // Handle microphone removed notification
    handleMicrophoneRemoved(hasMicrophone, activeCameras) {
        console.log('🎤 Microphone removed by host');
        this.hasMicrophone = hasMicrophone;
        this.activeCameras = new Set(activeCameras);
        
        // Stop microphone audio
        if (this.audioElement) {
            this.audioElement.srcObject = null;
        }
        this.microphoneStream = null;
        
        this.updateStreamDisplay();
    }

    // Update stream display
    updateStreamDisplay() {
        // Update status indicators
        const statusElement = document.getElementById('cameraMicStatus');
        if (statusElement) {
            statusElement.innerHTML = `
                <span class="camera-status">📹 Cameras: ${this.activeCameras.size}/2</span>
                <span class="mic-status">🎤 Mic: ${this.hasMicrophone ? 'On' : 'Off'}</span>
            `;
        }

        // Update container visibility
        const container = document.getElementById('cameraStreamsContainer');
        if (container) {
            container.style.display = this.activeCameras.size > 0 ? 'block' : 'none';
        }

        console.log(`📹 Stream display updated: ${this.activeCameras.size} cameras, mic: ${this.hasMicrophone}`);
    }

    // Toggle video mute
    toggleVideoMute(videoElement) {
        videoElement.muted = !videoElement.muted;
        const btn = videoElement.parentElement.querySelector('.control-btn');
        if (btn) {
            btn.textContent = videoElement.muted ? '🔇' : '🔊';
        }
    }

    // Request camera streams from host
    requestCameraStreams() {
        if (!this.socket) return;

        console.log('📹 Requesting camera streams from host');
        
        this.socket.emit('viewer_request_camera', {
            viewer_sid: this.socket.id,
            session_id: this.roomId?.replace('live:', '')
        });
    }

    // Cleanup
    cleanup() {
        // Stop all streams
        for (const [index, stream] of this.cameraStreams) {
            stream.getTracks().forEach(track => track.stop());
        }
        this.cameraStreams.clear();

        if (this.microphoneStream) {
            this.microphoneStream.getTracks().forEach(track => track.stop());
            this.microphoneStream = null;
        }

        // Clear video elements
        for (const [index, video] of this.videoElements) {
            video.srcObject = null;
        }

        if (this.audioElement) {
            this.audioElement.srcObject = null;
        }

        // Close peer connections
        for (const [key, pc] of this.peerConnections) {
            pc.close();
        }
        this.peerConnections.clear();

        // Hide containers
        for (let i = 0; i < 2; i++) {
            const container = document.getElementById(`cameraStreamContainer${i}`);
            if (container) {
                container.style.display = 'none';
            }
        }

        const container = document.getElementById('cameraStreamsContainer');
        if (container) {
            container.style.display = 'none';
        }

        console.log('📹 CameraMicrophoneViewer cleaned up');
    }
}

// Create global instance
window.cameraMicrophoneViewer = new CameraMicrophoneViewer();

console.log('📹 CameraMicrophoneViewer loaded');
