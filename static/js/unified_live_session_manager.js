/**
 * Unified Live Session Manager
 * Coordinates initialization of all live session components
 * Prevents conflicts and ensures proper loading order
 */

class UnifiedLiveSessionManager {
    constructor() {
        this.isInitialized = false;
        this.components = new Map();
        this.sessionId = null;
        this.userRole = null; // 'host' or 'viewer'
        this.socket = null;
        
        // Initialization state tracking
        this.initState = {
            socket: false,
            webrtc: false,
            screenShare: false,
            viewer: false
        };
        
        console.log('🎵 [Unified] Manager created');
    }

    async initialize(sessionId, userRole = null) {
        if (this.isInitialized) {
            console.log('🎵 [Unified] Already initialized, skipping');
            return true;
        }

        this.sessionId = sessionId;
        this.userRole = user || this.detectUserRole();
        
        console.log(`🎵 [Unified] Initializing session ${sessionId} as ${this.userRole}`);
        
        try {
            // Step 1: Initialize socket connection
            await this.initializeSocket();
            
            // Step 2: Initialize core WebRTC components
            await this.initializeWebRTC();
            
            // Step 3: Initialize role-specific components
            if (this.userRole === 'host') {
                await this.initializeHostComponents();
            } else {
                await this.initializeViewerComponents();
            }
            
            // Step 4: Setup global event handlers
            this.setupGlobalHandlers();
            
            this.isInitialized = true;
            console.log('✅ [Unified] Live session fully initialized');
            return true;
            
        } catch (error) {
            console.error('❌ [Unified] Initialization failed:', error);
            this.cleanup();
            return false;
        }
    }

    detectUserRole() {
        // Check page elements to determine user role
        if (document.querySelector('#endBroadcastBtn') || 
            document.querySelector('#startBroadcastBtn') ||
            document.querySelector('[data-host-mode]')) {
            return 'host';
        }
        
        if (document.querySelector('#joinLiveBtn') ||
            document.querySelector('[data-viewer-mode]') ||
            document.querySelector('meta[name="user-role"]')?.content === 'viewer') {
            return 'viewer';
        }
        
        // Default to viewer if uncertain
        return 'viewer';
    }

    async initializeSocket() {
        return new Promise((resolve, reject) => {
            try {
                // Ensure LiveSocketManager is available
                if (!window.liveSocket) {
                    console.error('❌ [Unified] LiveSocketManager not found');
                    reject(new Error('LiveSocketManager not available'));
                    return;
                }

                // Get shared socket instance
                this.socket = window.liveSocket.getInstance();
                
                if (!this.socket) {
                    console.error('❌ [Unified] Failed to get socket instance');
                    reject(new Error('Socket initialization failed'));
                    return;
                }

                // Wait for connection
                const checkConnection = () => {
                    if (window.liveSocket.isConnected) {
                        console.log('✅ [Unified] Socket connected');
                        this.initState.socket = true;
                        resolve();
                    } else {
                        setTimeout(checkConnection, 100);
                    }
                };
                
                checkConnection();
                
            } catch (error) {
                reject(error);
            }
        });
    }

    async initializeWebRTC() {
        try {
            console.log('🔄 [Unified] Initializing WebRTC components');
            
            // Initialize LiveSessionWebRTC if available
            if (window.LiveSessionWebRTC && !window.liveSessionWebRTC) {
                window.liveSessionWebRTC = new window.LiveSessionWebRTC(
                    this.sessionId,
                    this.userRole === 'host',
                    this.userRole === 'viewer',
                    this.getViewerPublishPermissions()
                );
                this.components.set('webrtc', window.liveSessionWebRTC);
            }
            
            this.initState.webrtc = true;
            console.log('✅ [Unified] WebRTC initialized');
            
        } catch (error) {
            console.error('❌ [Unified] WebRTC initialization failed:', error);
            throw error;
        }
    }

    async initializeHostComponents() {
        try {
            console.log('🔄 [Unified] Initializing host components');
            
            // Initialize HostScreenShareManager if available
            if (window.HostScreenShareManager && !window.hostScreenShareManager) {
                window.hostScreenShareManager = new window.HostScreenShareManager(
                    `live:${this.sessionId}`,
                    this.socket
                );
                this.components.set('screenShare', window.hostScreenShareManager);
            }
            
            this.initState.screenShare = true;
            console.log('✅ [Unified] Host components initialized');
            
        } catch (error) {
            console.error('❌ [Unified] Host initialization failed:', error);
            throw error;
        }
    }

    async initializeViewerComponents() {
        try {
            console.log('🔄 [Unified] Initializing viewer components');
            
            // Initialize ViewerWebRTC if available
            if (window.ViewerWebRTC && !window.viewerWebRTC) {
                const videoElement = document.getElementById('viewerRemoteVideo') || 
                                 document.getElementById('remoteVideo');
                
                if (videoElement) {
                    window.viewerWebRTC = new window.ViewerWebRTC(this.socket, videoElement);
                    this.components.set('viewer', window.viewerWebRTC);
                }
            }
            
            this.initState.viewer = true;
            console.log('✅ [Unified] Viewer components initialized');
            
        } catch (error) {
            console.error('❌ [Unified] Viewer initialization failed:', error);
            throw error;
        }
    }

    getViewerPublishPermissions() {
        // Check if viewer is allowed to publish media
        const metaTag = document.querySelector('meta[name="viewer-can-publish"]');
        return metaTag ? metaTag.content === 'true' : false;
    }

    setupGlobalHandlers() {
        if (!this.socket) return;
        
        // Handle session events
        this.socket.on('session_ended', () => {
            console.log('🛑 [Unified] Session ended, cleaning up');
            this.cleanup();
        });
        
        this.socket.on('force_disconnect', () => {
            console.log('🔌 [Unified] Force disconnect received');
            this.cleanup();
        });
        
        // Handle connection issues
        this.socket.on('disconnect', () => {
            console.warn('⚠️ [Unified] Socket disconnected');
            // Attempt reconnection
            setTimeout(() => {
                if (window.liveSocket && !window.liveSocket.isConnected) {
                    window.liveSocket.getInstance();
                }
            }, 2000);
        });
    }

    getComponent(name) {
        return this.components.get(name);
    }

    isReady() {
        return this.isInitialized && this.socket && window.liveSocket.isConnected;
    }

    getInitializationState() {
        return { ...this.initState };
    }

    cleanup() {
        console.log('🧹 [Unified] Cleaning up components');
        
        // Cleanup all components
        this.components.forEach((component, name) => {
            try {
                if (typeof component.cleanup === 'function') {
                    component.cleanup();
                } else if (typeof component.disconnect === 'function') {
                    component.disconnect();
                }
                console.log(`✅ [Unified] Cleaned up ${name}`);
            } catch (error) {
                console.error(`❌ [Unified] Error cleaning up ${name}:`, error);
            }
        });
        
        // Clear references
        this.components.clear();
        this.isInitialized = false;
        this.initState = {
            socket: false,
            webrtc: false,
            screenShare: false,
            viewer: false
        };
    }
}

// Create global instance
window.unifiedLiveSessionManager = new UnifiedLiveSessionManager();

// Auto-initialize when DOM is ready
document.addEventListener('DOMContentLoaded', async () => {
    // Get session info from page
    const sessionId = document.querySelector('meta[name="session-id"]')?.content ||
                    document.querySelector('[data-session-id]')?.dataset.sessionId;
    
    if (sessionId) {
        console.log(`🎵 [Unified] Auto-initializing for session ${sessionId}`);
        const success = await window.unifiedLiveSessionManager.initialize(sessionId);
        
        if (!success) {
            console.error('❌ [Unified] Auto-initialization failed');
        }
    } else {
        console.log('🎵 [Unified] No session ID found, skipping auto-initialization');
    }
});

// Export for global use
window.UnifiedLiveSessionManager = UnifiedLiveSessionManager;
