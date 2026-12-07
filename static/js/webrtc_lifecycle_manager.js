 /**
 * WebRTC Lifecycle Manager
 * Centralized peer connection lifecycle management
 * Prevents the "pc = null" desync issues
 */

class WebRTCLifecycleManager {
    constructor(config = {}) {
        this.config = config;
        this.pc = null;
        this.isCreating = false;
        this.lastCreated = 0;
        this.creationAttempts = 0;
        this.maxCreationAttempts = 5;
        
        // Event callbacks
        this.onTrack = null;
        this.onIceCandidate = null;
        this.onConnectionStateChange = null;
        this.onIceConnectionStateChange = null;
        
        console.log('🔗 WebRTCLifecycleManager initialized');
    }

    // Create peer connection with proper lifecycle management
    async createPeerConnection() {
        if (this.isCreating) {
            console.log('⏳ Peer connection creation in progress, waiting...');
            return this.waitForCreation();
        }

        if (this.pc && this.pc.connectionState !== 'closed') {
            console.log('✅ Peer connection already exists, reusing:', this.pc.connectionState);
            return this.pc;
        }

        this.isCreating = true;
        this.creationAttempts++;

        try {
            console.log(`🔗 Creating peer connection (attempt ${this.creationAttempts}/${this.maxCreationAttempts})`);

            // Clean up existing connection properly
            if (this.pc) {
                this.destroyPeerConnection();
            }

            // Create new peer connection
            this.pc = new RTCPeerConnection(this.config);
            this.lastCreated = Date.now();

            // Setup event handlers
            this.setupEventHandlers();

            console.log('✅ Peer connection created successfully:', {
                connectionState: this.pc.connectionState,
                iceConnectionState: this.pc.iceConnectionState,
                id: this.pc.id || 'unknown'
            });

            this.creationAttempts = 0; // Reset on success
            return this.pc;

        } catch (error) {
            console.error('❌ Failed to create peer connection:', error);
            this.isCreating = false;
            
            if (this.creationAttempts >= this.maxCreationAttempts) {
                console.error('🚨 Max creation attempts reached, giving up');
                throw new Error('Failed to create peer connection after multiple attempts');
            }
            
            // Retry after delay
            await new Promise(resolve => setTimeout(resolve, 1000 * this.creationAttempts));
            return this.createPeerConnection();
        } finally {
            this.isCreating = false;
        }
    }

    // Wait for peer connection creation to complete
    waitForCreation(timeout = 10000) {
        return new Promise((resolve, reject) => {
            const startTime = Date.now();
            
            const checkCreation = () => {
                if (!this.isCreating && this.pc) {
                    resolve(this.pc);
                } else if (Date.now() - startTime > timeout) {
                    reject(new Error('Peer connection creation timeout'));
                } else {
                    setTimeout(checkCreation, 100);
                }
            };
            
            checkCreation();
        });
    }

    // Setup event handlers for peer connection
    setupEventHandlers() {
        if (!this.pc) return;

        // Track event
        this.pc.ontrack = (event) => {
            console.log('📹 Track received:', {
                kind: event.track.kind,
                id: event.track.id,
                label: event.track.label,
                streams: event.streams.length
            });
            
            if (this.onTrack) {
                this.onTrack(event);
            }
        };

        // ICE candidate event
        this.pc.onicecandidate = (event) => {
            if (event.candidate) {
                console.log('🧊 ICE candidate:', event.candidate.candidate.substring(0, 50) + '...');
                
                if (this.onIceCandidate) {
                    this.onIceCandidate(event);
                }
            }
        };

        // Connection state change
        this.pc.onconnectionstatechange = () => {
            const state = this.pc.connectionState;
            console.log('🔗 Connection state changed:', state);
            
            if (this.onConnectionStateChange) {
                this.onConnectionStateChange(state);
            }
            
            // Auto-restart on failure
            if (state === 'failed' || state === 'disconnected') {
                console.log('🔄 Connection failed, scheduling restart...');
                setTimeout(() => this.restartConnection(), 2000);
            }
        };

        // ICE connection state change
        this.pc.oniceconnectionstatechange = () => {
            const state = this.pc.iceConnectionState;
            console.log('🧊 ICE connection state changed:', state);
            
            if (this.onIceConnectionStateChange) {
                this.onIceConnectionStateChange(state);
            }
        };

        // Signaling state change
        this.pc.onsignalingstatechange = () => {
            console.log('📡 Signaling state changed:', this.pc.signalingState);
        };
    }

    // Restart connection properly
    async restartConnection() {
        console.log('🔄 Restarting WebRTC connection...');
        
        try {
            // Destroy current connection
            this.destroyPeerConnection();
            
            // Create new connection
            await this.createPeerConnection();
            
            console.log('✅ Connection restarted successfully');
            return this.pc;
            
        } catch (error) {
            console.error('❌ Failed to restart connection:', error);
            throw error;
        }
    }

    // Destroy peer connection properly
    destroyPeerConnection() {
        if (!this.pc) return;

        console.log('🗑️ Destroying peer connection...');

        try {
            // Remove event handlers to prevent memory leaks
            this.pc.ontrack = null;
            this.pc.onicecandidate = null;
            this.pc.onconnectionstatechange = null;
            this.pc.oniceconnectionstatechange = null;
            this.pc.onsignalingstatechange = null;

            // Close connection
            this.pc.close();
            
            console.log('✅ Peer connection destroyed');
        } catch (error) {
            console.error('❌ Error destroying peer connection:', error);
        } finally {
            this.pc = null;
        }
    }

    // Get current peer connection (never returns null if creation in progress)
    async getPeerConnection() {
        if (this.pc && this.pc.connectionState !== 'closed') {
            return this.pc;
        }
        
        return this.createPeerConnection();
    }

    // Check if peer connection is healthy
    isConnectionHealthy() {
        if (!this.pc) return false;
        
        const state = this.pc.connectionState;
        const iceState = this.pc.iceConnectionState;
        
        return (state === 'connected' || state === 'connecting') && 
               (iceState === 'connected' || iceState === 'connecting' || iceState === 'completed');
    }

    // Get connection status
    getConnectionStatus() {
        if (!this.pc) {
            return {
                exists: false,
                connectionState: 'none',
                iceConnectionState: 'none',
                isHealthy: false
            };
        }

        return {
            exists: true,
            connectionState: this.pc.connectionState,
            iceConnectionState: this.pc.iceConnectionState,
            signalingState: this.pc.signalingState,
            isHealthy: this.isConnectionHealthy(),
            lastCreated: this.lastCreated,
            creationAttempts: this.creationAttempts
        };
    }

    // Set event callbacks
    setEventCallbacks(callbacks) {
        this.onTrack = callbacks.onTrack || null;
        this.onIceCandidate = callbacks.onIceCandidate || null;
        this.onConnectionStateChange = callbacks.onConnectionStateChange || null;
        this.onIceConnectionStateChange = callbacks.onIceConnectionStateChange || null;
    }

    // Cleanup
    cleanup() {
        console.log('🧹 WebRTCLifecycleManager cleanup...');
        this.destroyPeerConnection();
        
        // Clear callbacks
        this.onTrack = null;
        this.onIceCandidate = null;
        this.onConnectionStateChange = null;
        this.onIceConnectionStateChange = null;
        
        this.isCreating = false;
        this.creationAttempts = 0;
    }
}

// Export for use
window.WebRTCLifecycleManager = WebRTCLifecycleManager;

console.log('🔗 WebRTCLifecycleManager loaded');
