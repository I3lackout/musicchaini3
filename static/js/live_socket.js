// Global Socket.IO instance manager for LiveSession
// Prevents duplicate connections and provides centralized socket management

class LiveSocketManager {
    constructor() {
        this.socket = null;
        this.isConnected = false;
        this.listeners = new Map();
    }

    getInstance() {
        if (!this.socket) {
            this.createSocket();
        } else if (!this.isConnected) {
            console.log('🔄 Socket exists but disconnected, reconnecting...');
            this.socket.connect();
        }
        return this.socket;
    }

    createSocket() {
        if (this.socket) {
            console.log('🔄 Socket already exists, returning existing instance');
            return this.socket;
        }

        // Use the page origin so socket URL matches HTTPS/www/nginx proxy (not hard-coded :5000)
        const socketUrl = window.location.origin;
        const isSecure = window.location.protocol === 'https:';
        
        console.log(`🔌 Creating global Socket.IO instance at: ${socketUrl}`);
        
        const socketOptions = {
            path: '/socket.io',
            transports: ['websocket'], // 🔥 Force WebSocket only - no polling fallback
            secure: isSecure,
            rejectUnauthorized: false,
            timeout: 20000,
            forceNew: false, // Don't force new - we want singleton
            reconnection: true,
            reconnectionAttempts: 10,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000
        };

        // Firefox-specific options
        const isFirefox = navigator.userAgent.toLowerCase().includes('firefox');
        if (isFirefox) {
            socketOptions.withCredentials = true;
        }

        this.socket = io(`${socketUrl}/live-session`, socketOptions);
        
        // Store socket reference globally for other modules
        window.globalSocket = this.socket;

        // Setup connection monitoring
        this.socket.on('connect', () => {
            this.isConnected = true;
            window.socket = this.socket;
            window.globalSocket = this.socket;
            console.log('✅ Global socket connected:', this.socket.id);
        });

        this.socket.on('disconnect', () => {
            this.isConnected = false;
            console.log('❌ Global socket disconnected');
        });

        this.socket.on('connect_error', (error) => {
            console.error('❌ Socket connection error:', error);
        });

        return this.socket;
    }

    // Event listener management with error handling
    on(event, callback) {
        try {
            const socket = this.getInstance();
            if (!socket) {
                console.error('❌ Socket not available for event:', event);
                return;
            }
            socket.on(event, callback);
            
            // Track listener for cleanup
            if (!this.listeners.has(event)) {
                this.listeners.set(event, []);
            }
            this.listeners.get(event).push(callback);
        } catch (error) {
            console.error('❌ Error setting up socket listener:', error);
        }
    }

    off(event, callback) {
        const socket = this.getInstance();
        socket.off(event, callback);
        
        // Remove from tracking
        if (this.listeners.has(event)) {
            const callbacks = this.listeners.get(event);
            const index = callbacks.indexOf(callback);
            if (index > -1) {
                callbacks.splice(index, 1);
            }
        }
    }

    emit(event, data) {
        try {
            const socket = this.getInstance();
            if (!socket) {
                console.error('❌ Socket not available for emit:', event);
                return false;
            }
            socket.emit(event, data);
            return true;
        } catch (error) {
            console.error('❌ Error emitting socket event:', error);
            return false;
        }
    }

    disconnect() {
        if (this.socket) {
            this.socket.disconnect();
            this.socket = null;
            this.isConnected = false;
            this.listeners.clear();
        }
    }
}

// Create global singleton
window.liveSocket = new LiveSocketManager();

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = window.liveSocket;
}
