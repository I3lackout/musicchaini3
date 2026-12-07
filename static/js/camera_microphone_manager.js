/**
 * Camera & Microphone Manager
 * Simplified version focused on core functionality
 */

class CameraMicrophoneManager {
    constructor() {
        this.cameraStreams = new Map();
        this.microphoneStream = null;
        this.activeCameras = new Set();
        this.activeMicrophone = false;
        this.maxCameras = 2;
        this.maxMicrophones = 1;
        this.peerConnections = new Map();
        this.socket = null;
        this.roomId = null;
        this.isInitialized = false;
        
        // Window management
        this.controlWindow = null;
        this.windowUrl = null;
        
        // Device management
        this.availableCameras = [];
        this.availableMicrophones = [];
        
        console.log('📹 CameraMicrophoneManager initialized');
    }

    // Initialize the manager with socket connection
    initialize(socket, roomId) {
        this.socket = socket;
        this.roomId = roomId;
        this.isInitialized = true;
        
        this.setupSocketHandlers();
        this.enumerateDevices();
        
        console.log('📹 CameraMicrophoneManager initialized');
    }

    // Setup socket handlers
    setupSocketHandlers() {
        if (!this.socket) return;

        this.socket.on('camera_request', async (data) => {
            console.log('📹 Camera request received:', data);
            await this.handleCameraRequest(data);
        });

        this.socket.on('ice_candidate', async (data) => {
            await this.handleIceCandidate(data);
        });

        this.socket.on('camera_answer', async (data) => {
            await this.handleAnswer(data);
        });
    }

    // Enumerate available devices
    async enumerateDevices() {
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            this.availableCameras = devices.filter(device => device.kind === 'videoinput');
            this.availableMicrophones = devices.filter(device => device.kind === 'audioinput');
            
            console.log('📹 Available cameras:', this.availableCameras.length);
            console.log('🎤 Available microphones:', this.availableMicrophones.length);
        } catch (error) {
            console.error('❌ Failed to enumerate devices:', error);
        }
    }

    // Start camera
    async startCamera(cameraIndex) {
        if (this.activeCameras.size >= this.maxCameras) {
            console.log('Maximum camera limit reached');
            return false;
        }

        const camera = this.availableCameras[cameraIndex];
        if (!camera) {
            console.log('Camera not found');
            return false;
        }

        try {
            const constraints = {
                video: {
                    deviceId: camera.deviceId,
                    width: { ideal: 1280, max: 1920 },
                    height: { ideal: 720, max: 1080 },
                    frameRate: { ideal: 30, max: 60 }
                },
                audio: false
            };

            const stream = await navigator.mediaDevices.getUserMedia(constraints);
            
            this.cameraStreams.set(cameraIndex, stream);
            this.activeCameras.add(cameraIndex);

            console.log(`Camera started: ${camera.label || `Camera ${cameraIndex + 1}`}`);
            return true;

        } catch (error) {
            console.error('Failed to start camera:', error);
            return false;
        }
    }

    // Stop camera
    stopCamera(cameraIndex) {
        const stream = this.cameraStreams.get(cameraIndex);
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            this.cameraStreams.delete(cameraIndex);
            this.activeCameras.delete(cameraIndex);
            console.log(`Camera stopped: ${cameraIndex}`);
        }
    }

    // Start microphone
    async startMicrophone(micIndex) {
        if (this.activeMicrophone) {
            console.log('Microphone already active');
            return false;
        }

        const microphone = this.availableMicrophones[micIndex];
        if (!microphone) {
            console.log('Microphone not found');
            return false;
        }

        try {
            const constraints = {
                video: false,
                audio: {
                    deviceId: microphone.deviceId,
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true
                }
            };

            const stream = await navigator.mediaDevices.getUserMedia(constraints);
            
            this.microphoneStream = stream;
            this.activeMicrophone = true;

            console.log(`Microphone started: ${microphone.label || `Microphone ${micIndex + 1}`}`);
            return true;

        } catch (error) {
            console.error('Failed to start microphone:', error);
            return false;
        }
    }

    // Stop microphone
    stopMicrophone() {
        if (this.microphoneStream) {
            this.microphoneStream.getTracks().forEach(track => track.stop());
        }
        
        this.microphoneStream = null;
        this.activeMicrophone = false;
        console.log('Microphone stopped');
    }

    // Handle camera request
    async handleCameraRequest(data) {
        try {
            const pc = this.getOrCreatePeerConnection(data.viewer_sid);
            
            // Add all active camera streams
            for (const [cameraId, stream] of this.cameraStreams) {
                stream.getTracks().forEach(track => {
                    if (track.kind === 'video') {
                        pc.addTrack(track, stream);
                    }
                });
            }
            
            // Add microphone stream if active
            if (this.microphoneStream && this.activeMicrophone) {
                this.microphoneStream.getTracks().forEach(track => {
                    if (track.kind === 'audio') {
                        pc.addTrack(track, this.microphoneStream);
                    }
                });
            }
            
            // Create offer
            const offer = await pc.createOffer();
            await pc.setLocalDescription(offer);
            
            // Send offer to viewer
            this.socket.emit('camera_offer', {
                viewer_sid: data.viewer_sid,
                room: this.roomId,
                offer: offer
            });
            
        } catch (error) {
            console.error('Failed to handle camera request:', error);
        }
    }

    // Get or create peer connection
    getOrCreatePeerConnection(viewerSid) {
        if (this.peerConnections.has(viewerSid)) {
            return this.peerConnections.get(viewerSid);
        }

        const config = {
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' },
                { urls: 'stun:stun1.l.google.com:19302' }
            ]
        };

        const pc = new RTCPeerConnection(config);
        this.peerConnections.set(viewerSid, pc);

        // Setup event handlers
        pc.onicecandidate = (event) => {
            if (event.candidate) {
                this.socket.emit('camera_ice_candidate', {
                    viewer_sid: viewerSid,
                    room: this.roomId,
                    candidate: event.candidate
                });
            }
        };

        pc.onconnectionstatechange = () => {
            console.log(`Camera connection state for ${viewerSid}:`, pc.connectionState);
        };

        return pc;
    }

    // Handle ICE candidate
    async handleIceCandidate(data) {
        try {
            const pc = this.peerConnections.get(data.viewer_sid);
            if (pc) {
                await pc.addIceCandidate(new RTCIceCandidate(data.candidate));
            }
        } catch (error) {
            console.error('Failed to handle ICE candidate:', error);
        }
    }

    // Handle answer
    async handleAnswer(data) {
        try {
            const pc = this.peerConnections.get(data.viewer_sid);
            if (pc) {
                await pc.setRemoteDescription(new RTCSessionDescription(data.answer));
            }
        } catch (error) {
            console.error('Failed to handle answer:', error);
        }
    }

    // Handle audio source change from mixer
    onAudioSourceChanged(sourceType) {
        console.log(`📹 CameraMicrophoneManager: Audio source changed to ${sourceType}`);
        
        // Update all active peer connections with new audio
        this.updateAllPeerConnectionsAudio();
    }

    // Update audio for all peer connections
    async updateAllPeerConnectionsAudio() {
        console.log('📹 Updating audio for all peer connections...');
        
        for (const [viewerSid, pc] of this.peerConnections) {
            try {
                // Get current audio tracks
                const audioTracks = pc.getSenders().filter(sender => sender.track && sender.track.kind === 'audio');
                
                // Remove existing audio tracks
                for (const sender of audioTracks) {
                    await pc.removeTrack(sender);
                    console.log(`📹 Removed audio track: ${sender.track.id}`);
                }
                
                // Add new audio track from mixer
                let audioStream = null;
                if (window.audioMixerManager) {
                    audioStream = window.audioMixerManager.getActiveAudioStream();
                }
                
                if (audioStream) {
                    const audioTracks = audioStream.getAudioTracks();
                    for (const track of audioTracks) {
                        await pc.addTrack(track, audioStream);
                        console.log(`📹 Added new audio track: ${track.id}`);
                    }
                }
                
            } catch (error) {
                console.error(`❌ Failed to update audio for viewer ${viewerSid}:`, error);
            }
        }
    }

    // Stop all streams
    stopAllStreams() {
        // Stop all cameras
        for (const cameraId of this.activeCameras) {
            this.stopCamera(cameraId);
        }
        
        // Stop microphone
        this.stopMicrophone();
        
        console.log('All streams stopped');
    }

    // Cleanup
    cleanup() {
        this.stopAllStreams();
        
        // Close control window
        if (this.controlWindow && !this.controlWindow.closed) {
            this.controlWindow.close();
        }
        
        // Clear peer connections
        for (const [viewerSid, pc] of this.peerConnections) {
            pc.close();
        }
        this.peerConnections.clear();
        
        console.log('📹 CameraMicrophoneManager cleaned up');
    }
}

// Create global instance
window.cameraMicrophoneManager = new CameraMicrophoneManager();

console.log('📹 CameraMicrophoneManager loaded');
