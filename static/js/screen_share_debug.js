// Screen Share Debug Helper
// Add this to your live session page to debug screen sharing issues

class ScreenShareDebugger {
    constructor() {
        this.debugLog = [];
        this.isDebugging = true;
    }

    log(message, data = null) {
        const timestamp = new Date().toISOString();
        const logEntry = { timestamp, message, data };
        this.debugLog.push(logEntry);
        
        if (this.isDebugging) {
            console.log('🔍 [ScreenShare Debug]', message, data || '');
        }
    }

    checkBrowserSupport() {
        this.log('Checking browser support for screen sharing');
        
        const checks = {
            'navigator.mediaDevices': !!navigator.mediaDevices,
            'getDisplayMedia': !!(navigator.mediaDevices && navigator.mediaDevices.getDisplayMedia),
            'isSecureContext': window.isSecureContext,
            'protocol': window.location.protocol,
            'hostname': window.location.hostname,
            'userAgent': navigator.userAgent
        };

        this.log('Browser support checks', checks);
        
        // Check if running on HTTPS (required for screen sharing)
        if (!window.isSecureContext) {
            this.log('❌ ERROR: Not in secure context - screen sharing requires HTTPS');
            return false;
        }

        if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
            this.log('❌ ERROR: getDisplayMedia not available');
            return false;
        }

        this.log('✅ Browser supports screen sharing');
        return true;
    }

    async testScreenShare() {
        this.log('=== Testing Screen Share ===');
        
        if (!this.checkBrowserSupport()) {
            return false;
        }

        try {
            this.log('Requesting screen share permission...');
            
            const stream = await navigator.mediaDevices.getDisplayMedia({
                video: {
                    cursor: 'always',
                    width: { ideal: 1920 },
                    height: { ideal: 1080 },
                    frameRate: { ideal: 30 }
                },
                audio: false
            });

            this.log('✅ Screen share stream obtained', {
                tracks: stream.getTracks().length,
                active: stream.active,
                videoTracks: stream.getVideoTracks().length,
                audioTracks: stream.getAudioTracks().length
            });

            // Test the video track
            const videoTrack = stream.getVideoTracks()[0];
            if (videoTrack) {
                this.log('Video track info', {
                    id: videoTrack.id,
                    label: videoTrack.label,
                    enabled: videoTrack.enabled,
                    muted: videoTrack.muted,
                    settings: videoTrack.getSettings(),
                    capabilities: videoTrack.getCapabilities ? videoTrack.getCapabilities() : 'N/A'
                });
            }

            // Stop the stream after 3 seconds
            setTimeout(() => {
                stream.getTracks().forEach(track => track.stop());
                this.log('Test stream stopped');
            }, 3000);

            return true;

        } catch (error) {
            this.log('❌ Screen share failed', {
                name: error.name,
                message: error.message,
                constraint: error.constraint,
                toString: error.toString()
            });

            // Specific error handling
            if (error.name === 'NotAllowedError') {
                this.log('User denied screen sharing permission');
            } else if (error.name === 'NotFoundError') {
                this.log('No screen sharing device found');
            } else if (error.name === 'NotReadableError') {
                this.log('Screen sharing device is already in use');
            } else if (error.name === 'OverconstrainedError') {
                this.log('Screen sharing constraints cannot be satisfied');
            } else if (error.name === 'TypeError') {
                this.log('TypeError - possibly CSP or security issue');
            }

            return false;
        }
    }

    checkSocketConnection() {
        this.log('=== Checking Socket Connection ===');
        
        if (typeof window.liveSocket !== 'undefined') {
            const socket = window.liveSocket.getInstance();
            this.log('Global socket found', {
                connected: socket.connected,
                id: socket.id,
                nsp: socket.nsp
            });
            return true;
        } else {
            this.log('❌ Global socket not found - live_socket.js may not be loaded');
            return false;
        }
    }

    checkWebRTCSupport() {
        this.log('=== Checking WebRTC Support ===');
        
        const checks = {
            'RTCPeerConnection': !!window.RTCPeerConnection,
            'webkitRTCPeerConnection': !!window.webkitRTCPeerConnection,
            'mozRTCPeerConnection': !!window.mozRTCPeerConnection,
            'RTCDataChannel': !!window.RTCDataChannel,
            'webkitRTCPeerConnection': !!window.webkitRTCPeerConnection
        };

        this.log('WebRTC support checks', checks);
        
        return !!(window.RTCPeerConnection || window.webkitRTCPeerConnection || window.mozRTCPeerConnection);
    }

    runFullDiagnostic() {
        this.log('=== Starting Full Diagnostic ===');
        
        const results = {
            browserSupport: this.checkBrowserSupport(),
            socketConnection: this.checkSocketConnection(),
            webrtcSupport: this.checkWebRTCSupport()
        };

        this.log('Diagnostic results', results);
        
        // Test screen share if basic support is there
        if (results.browserSupport) {
            return this.testScreenShare();
        }

        return false;
    }

    getDebugLog() {
        return this.debugLog;
    }

    exportDebugLog() {
        const logText = this.debugLog.map(entry => 
            `${entry.timestamp} - ${entry.message}${entry.data ? '\n  Data: ' + JSON.stringify(entry.data, null, 2) : ''}`
        ).join('\n\n');
        
        console.log('=== Full Debug Log ===');
        console.log(logText);
        
        // Copy to clipboard if possible
        if (navigator.clipboard) {
            navigator.clipboard.writeText(logText);
            this.log('Debug log copied to clipboard');
        }
        
        return logText;
    }
}

// Create global instance
window.screenShareDebugger = new ScreenShareDebugger();

// Auto-run diagnostic when page loads (DISABLED to prevent automatic screen share popups)
// document.addEventListener('DOMContentLoaded', () => {
//     setTimeout(() => {
//         console.log('🔍 Running automatic screen share diagnostic...');
//         window.screenShareDebugger.runFullDiagnostic();
//     }, 2000);
// });

// Add manual trigger
window.debugScreenShare = () => {
    return window.screenShareDebugger.runFullDiagnostic();
};

window.exportDebugLog = () => {
    return window.screenShareDebugger.exportDebugLog();
};

console.log('🔍 Screen Share Debugger loaded. Run debugScreenShare() for manual test or exportDebugLog() for full log.');
