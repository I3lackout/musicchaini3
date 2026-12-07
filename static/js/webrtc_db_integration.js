/**
 * WebRTC + Database Integration
 * Integrates viewer tracking with existing WebRTC functionality
 */

// Extend your existing ViewerWebRTC class with database tracking
class ViewerWebRTCWithDB {
    constructor() {
        // Initialize existing WebRTC functionality
        this.viewerDB = new LiveSessionViewerDB();
        this.currentSessionId = null;
        this.currentUserId = null;
        this.isTracking = false;
        
        // Existing WebRTC properties
        this.localStream = null;
        this.remoteStream = null;
        this.peerConnection = null;
        this.socket = null;
    }

    /**
     * Join live session with database tracking
     */
    async joinLiveSession(sessionId, userId) {
        try {
            console.log(`🎥 Joining live session: ${sessionId}`);
            
            this.currentSessionId = sessionId;
            this.currentUserId = userId;
            
            // 1. Add viewer to database first
            const dbSuccess = await this.viewerDB.initializeViewerTracking(sessionId, userId);
            
            if (!dbSuccess) {
                console.error('❌ Failed to initialize database tracking');
                return false;
            }
            
            // 2. Setup WebRTC connection (your existing code)
            const webrtcSuccess = await this.setupWebRTCConnection(sessionId);
            
            if (!webrtcSuccess) {
                // If WebRTC fails, remove from database
                await this.viewerDB.removeViewerFromSession(sessionId, userId);
                return false;
            }
            
            // 3. Start tracking
            this.isTracking = true;
            this.startViewerUpdates();
            
            console.log('✅ Successfully joined live session with tracking');
            return true;
            
        } catch (error) {
            console.error('❌ Error joining live session:', error);
            // Cleanup on error
            if (this.currentSessionId && this.currentUserId) {
                await this.viewerDB.removeViewerFromSession(this.currentSessionId, this.currentUserId);
            }
            return false;
        }
    }

    /**
     * Setup WebRTC connection (your existing implementation)
     */
    async setupWebRTCConnection(sessionId) {
        try {
            console.log('🔗 Setting up WebRTC connection...');
            
            // Your existing WebRTC setup code goes here
            // This is where you'd initialize peer connections, etc.
            
            // Simulate WebRTC setup for now
            await new Promise(resolve => setTimeout(resolve, 1000));
            
            console.log('✅ WebRTC connection established');
            return true;
            
        } catch (error) {
            console.error('❌ WebRTC setup failed:', error);
            return false;
        }
    }

    /**
     * Start periodic viewer updates
     */
    startViewerUpdates() {
        // Update viewer count every 5 seconds
        setInterval(async () => {
            if (this.isTracking && this.currentSessionId) {
                const count = await this.viewerDB.getViewerCount(this.currentSessionId);
                this.updateViewerCountDisplay(count);
            }
        }, 5000);
    }

    /**
     * Update viewer count display
     */
    updateViewerCountDisplay(count) {
        // Update your UI elements
        const countElements = document.querySelectorAll('.viewer-count, .viewers-count, #viewerCount');
        countElements.forEach(element => {
            element.textContent = count;
        });
        
        console.log(`👥 Viewer count updated: ${count}`);
    }

    /**
     * Leave live session with cleanup
     */
    async leaveLiveSession() {
        try {
            if (!this.isTracking) {
                console.log('ℹ️ Not currently tracking a session');
                return;
            }
            
            console.log('🚪 Leaving live session...');
            
            // 1. Stop WebRTC connection
            await this.closeWebRTCConnection();
            
            // 2. Remove from database
            if (this.currentSessionId && this.currentUserId) {
                await this.viewerDB.removeViewerFromSession(
                    this.currentSessionId, 
                    this.currentUserId
                );
            }
            
            // 3. Reset tracking
            this.isTracking = false;
            this.currentSessionId = null;
            this.currentUserId = null;
            
            // 4. Update UI
            this.updateViewerCountDisplay(0);
            
            console.log('✅ Successfully left live session');
            
        } catch (error) {
            console.error('❌ Error leaving live session:', error);
        }
    }

    /**
     * Close WebRTC connection
     */
    async closeWebRTCConnection() {
        try {
            // Your existing WebRTC cleanup code
            if (this.peerConnection) {
                this.peerConnection.close();
                this.peerConnection = null;
            }
            
            if (this.localStream) {
                this.localStream.getTracks().forEach(track => track.stop());
                this.localStream = null;
            }
            
            if (this.remoteStream) {
                this.remoteStream.getTracks().forEach(track => track.stop());
                this.remoteStream = null;
            }
            
            console.log('✅ WebRTC connection closed');
            
        } catch (error) {
            console.error('❌ Error closing WebRTC:', error);
        }
    }

    /**
     * Debug database connection
     */
    async debugDatabase() {
        console.log('🔍 Debugging database connection...');
        const debugInfo = await this.viewerDB.debugDatabaseConnection();
        
        if (debugInfo) {
            console.log('✅ Database debug info:', debugInfo);
            
            // Show debug info in UI
            this.showDebugInfo(debugInfo);
        } else {
            console.error('❌ Database debug failed');
        }
    }

    /**
     * Show debug information in UI
     */
    showDebugInfo(debugInfo) {
        const debugDiv = document.getElementById('debug-info') || document.createElement('div');
        debugDiv.id = 'debug-info';
        debugDiv.style.cssText = `
            position: fixed;
            top: 10px;
            right: 10px;
            background: rgba(0,0,0,0.8);
            color: white;
            padding: 10px;
            border-radius: 5px;
            font-family: monospace;
            font-size: 12px;
            z-index: 9999;
            max-width: 300px;
        `;
        
        debugDiv.innerHTML = `
            <div><strong>🔍 Database Debug</strong></div>
            <div>Connected: ${debugInfo.database_connected ? '✅' : '❌'}</div>
            <div>Tables: ${debugInfo.tables ? Object.keys(debugInfo.tables).filter(key => debugInfo.tables[key]).join(', ') : '❌'}</div>
            ${debugInfo.stats ? `
                <div>Sessions: ${debugInfo.stats.live_session?.active_sessions || 0}/${debugInfo.stats.live_session?.total_sessions || 0}</div>
                <div>Viewers: ${debugInfo.stats.live_session_view?.total_viewers || 0}</div>
                <div>Users: ${debugInfo.stats.user?.total_users || 0}</div>
            ` : ''}
            <button onclick="this.parentElement.remove()" style="margin-top: 10px; padding: 5px 10px; background: red; color: white; border: none; border-radius: 3px; cursor: pointer;">Close</button>
        `;
        
        if (!document.getElementById('debug-info')) {
            document.body.appendChild(debugDiv);
        }
    }

    /**
     * Initialize on page load
     */
    async initialize() {
        console.log('🚀 Initializing WebRTC + Database integration...');
        
        // Check if we're on a live session page
        const sessionId = this.getSessionIdFromPage();
        const userId = this.getCurrentUserId();
        
        if (sessionId && userId) {
            console.log(`📺 Found session: ${sessionId}, user: ${userId}`);
            
            // Auto-join session
            await this.joinLiveSession(sessionId, userId);
        }
        
        // Add debug button to page
        this.addDebugButton();
        
        // Setup cleanup on page unload
        window.addEventListener('beforeunload', () => {
            this.leaveLiveSession();
        });
    }

    /**
     * Get session ID from current page
     */
    getSessionIdFromPage() {
        // Try various methods to get session ID
        const sources = [
            () => window.location.pathname.split('/').pop(),
            () => document.querySelector('[data-session-id]')?.getAttribute('data-session-id'),
            () => document.querySelector('meta[name="session-id"]')?.getAttribute('content'),
            () => new URLSearchParams(window.location.search).get('session_id')
        ];
        
        for (const getSource of sources) {
            try {
                const sessionId = getSource();
                if (sessionId && !isNaN(sessionId)) {
                    return parseInt(sessionId);
                }
            } catch (e) {
                continue;
            }
        }
        
        return null;
    }

    /**
     * Get current user ID
     */
    getCurrentUserId() {
        // Try various methods to get user ID
        const sources = [
            () => window.currentUserId,
            () => document.querySelector('meta[name="user-id"]')?.getAttribute('content'),
            () => window.user?.id,
            () => localStorage.getItem('user_id')
        ];
        
        for (const getSource of sources) {
            try {
                const userId = getSource();
                if (userId && !isNaN(userId)) {
                    return parseInt(userId);
                }
            } catch (e) {
                continue;
            }
        }
        
        return null;
    }

    /**
     * Add debug button to page
     */
    addDebugButton() {
        const debugBtn = document.createElement('button');
        debugBtn.textContent = '🔍 Debug DB';
        debugBtn.style.cssText = `
            position: fixed;
            bottom: 20px;
            right: 20px;
            padding: 10px;
            background: #007bff;
            color: white;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            z-index: 9998;
            font-size: 12px;
        `;
        
        debugBtn.onclick = () => this.debugDatabase();
        
        document.body.appendChild(debugBtn);
    }
}

// Export for global use
window.ViewerWebRTCWithDB = ViewerWebRTCWithDB;

// Auto-initialize when page loads
document.addEventListener('DOMContentLoaded', async () => {
    if (window.ViewerWebRTCWithDB) {
        const viewer = new ViewerWebRTCWithDB();
        await viewer.initialize();
    }
});

console.log('✅ WebRTC + Database Integration loaded');
