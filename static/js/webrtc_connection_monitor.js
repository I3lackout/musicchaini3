/**
 * WebRTC Connection Monitor
 * Resilient monitoring system that works with WebRTCLifecycleManager
 */

class WebRTCConnectionMonitor {
    constructor(lifecycleManager, options = {}) {
        this.lifecycleManager = lifecycleManager;
        this.checkInterval = options.checkInterval || 3000;
        this.staleTimeout = options.staleTimeout || 15000;
        this.monitorTimer = null;
        this.isMonitoring = false;
        this.lastHealthyCheck = 0;
        
        // Event callbacks
        this.onConnectionLost = null;
        this.onConnectionRestored = null;
        this.onConnectionUnhealthy = null;
        
        console.log('👁️ WebRTCConnectionMonitor initialized');
    }

    // Start monitoring
    start() {
        if (this.isMonitoring) {
            console.log('👁️ Monitoring already active');
            return;
        }

        console.log('👁️ Starting WebRTC connection monitoring...');
        this.isMonitoring = true;
        this.lastHealthyCheck = Date.now();
        
        this.monitorTimer = setInterval(() => {
            this.performHealthCheck();
        }, this.checkInterval);
    }

    // Stop monitoring
    stop() {
        if (!this.isMonitoring) return;

        console.log('👁️ Stopping WebRTC connection monitoring...');
        this.isMonitoring = false;
        
        if (this.monitorTimer) {
            clearInterval(this.monitorTimer);
            this.monitorTimer = null;
        }
    }

    // Perform health check
    async performHealthCheck() {
        try {
            const status = this.lifecycleManager.getConnectionStatus();
            const now = Date.now();
            
            console.log('🔍 Connection health check:', {
                exists: status.exists,
                connectionState: status.connectionState,
                iceConnectionState: status.iceConnectionState,
                isHealthy: status.isHealthy,
                timeSinceLastHealthy: now - this.lastHealthyCheck
            });

            // Case 1: No peer connection exists
            if (!status.exists) {
                console.warn('⏳ No peer connection exists, waiting for creation...');
                await this.handleNoConnection();
                return;
            }

            // Case 2: Connection is healthy
            if (status.isHealthy) {
                this.lastHealthyCheck = now;
                if (this.onConnectionRestored) {
                    this.onConnectionRestored(status);
                }
                return;
            }

            // Case 3: Connection is unhealthy
            const timeUnhealthy = now - this.lastHealthyCheck;
            
            if (timeUnhealthy > this.staleTimeout) {
                console.error('🚨 Connection unhealthy for too long, triggering restart...');
                await this.handleUnhealthyConnection(status);
            } else {
                console.warn(`⚠️ Connection unhealthy (${Math.round(timeUnhealthy/1000)}s), waiting...`);
                if (this.onConnectionUnhealthy) {
                    this.onConnectionUnhealthy(status, timeUnhealthy);
                }
            }

        } catch (error) {
            console.error('❌ Error during health check:', error);
        }
    }

    // Handle no connection scenario
    async handleNoConnection() {
        try {
            // Try to create a new connection
            console.log('🔧 Attempting to create new peer connection...');
            await this.lifecycleManager.createPeerConnection();
            this.lastHealthyCheck = Date.now();
        } catch (error) {
            console.error('❌ Failed to create peer connection:', error);
            
            if (this.onConnectionLost) {
                this.onConnectionLost('creation_failed', error);
            }
        }
    }

    // Handle unhealthy connection scenario
    async handleUnhealthyConnection(status) {
        try {
            console.log('🔄 Restarting unhealthy connection...');
            
            if (this.onConnectionLost) {
                this.onConnectionLost('unhealthy', status);
            }
            
            // Restart the connection
            await this.lifecycleManager.restartConnection();
            this.lastHealthyCheck = Date.now();
            
            console.log('✅ Connection restart completed');
            
        } catch (error) {
            console.error('❌ Failed to restart connection:', error);
        }
    }

    // Manual health check
    async checkNow() {
        await this.performHealthCheck();
        return this.lifecycleManager.getConnectionStatus();
    }

    // Set event callbacks
    setEventCallbacks(callbacks) {
        this.onConnectionLost = callbacks.onConnectionLost || null;
        this.onConnectionRestored = callbacks.onConnectionRestored || null;
        this.onConnectionUnhealthy = callbacks.onConnectionUnhealthy || null;
    }

    // Get monitor status
    getMonitorStatus() {
        return {
            isMonitoring: this.isMonitoring,
            checkInterval: this.checkInterval,
            staleTimeout: this.staleTimeout,
            lastHealthyCheck: this.lastHealthyCheck,
            timeSinceLastHealthy: Date.now() - this.lastHealthyCheck
        };
    }

    // Cleanup
    cleanup() {
        console.log('🧹 WebRTCConnectionMonitor cleanup...');
        this.stop();
        
        // Clear callbacks
        this.onConnectionLost = null;
        this.onConnectionRestored = null;
        this.onConnectionUnhealthy = null;
    }
}

// Export for use
window.WebRTCConnectionMonitor = WebRTCConnectionMonitor;

console.log('👁️ WebRTCConnectionMonitor loaded');
