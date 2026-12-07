// WebRTC Connection Test Script
// Helps debug host-to-viewer stream connectivity

class WebRTCConnectionTest {
    constructor() {
        this.testResults = [];
        this.isRunning = false;
    }

    log(message, data = null) {
        const timestamp = new Date().toISOString();
        const logEntry = { timestamp, message, data };
        this.testResults.push(logEntry);
        
        console.log('🔍 [WebRTC Test]', message, data || '');
    }

    // Test basic WebRTC support
    testWebRTCSupport() {
        this.log('=== Testing WebRTC Support ===');
        
        const support = {
            RTCPeerConnection: !!window.RTCPeerConnection,
            webkitRTCPeerConnection: !!window.webkitRTCPeerConnection,
            mozRTCPeerConnection: !!window.mozRTCPeerConnection,
            RTCDataChannel: !!window.RTCDataChannel,
            getUserMedia: !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia),
            getDisplayMedia: !!(navigator.mediaDevices && navigator.mediaDevices.getDisplayMedia)
        };

        this.log('WebRTC Support Check', support);
        
        const isSupported = !!(window.RTCPeerConnection || window.webkitRTCPeerConnection || window.mozRTCPeerConnection);
        this.log(`WebRTC Support: ${isSupported ? '✅ Supported' : '❌ Not Supported'}`);
        
        return isSupported;
    }

    // Test current socket connection
    testSocketConnection() {
        this.log('=== Testing Socket Connection ===');
        
        if (!window.liveSocket) {
            this.log('❌ Global socket not found');
            return false;
        }

        const socket = window.liveSocket.getInstance();
        const status = {
            connected: socket.connected,
            id: socket.id,
            nsp: socket.nsp,
            hasListeners: socket.io && socket.io._callbacks
        };

        this.log('Socket Status', status);
        
        if (socket.connected) {
            this.log('✅ Socket connected successfully');
            return true;
        } else {
            this.log('❌ Socket not connected');
            return false;
        }
    }

    // Test live session status
    testLiveSessionStatus() {
        this.log('=== Testing Live Session Status ===');
        
        const status = {
            hasLiveSessionView: !!window.liveSessionView,
            hasHostScreenShareManager: !!(window.liveSessionView && window.liveSessionView.hostScreenShareManager),
            hasWebRTCViewerCore: !!window.webrtcViewerCore,
            role: window.liveSessionView ? window.liveSessionView.role : 'unknown',
            isHost: window.liveSessionView ? window.liveSessionView.isHost : false,
            isSharing: window.liveSessionView ? window.liveSessionView.isSharing : false
        };

        this.log('Live Session Status', status);
        
        // Check shared status object
        if (window.liveSessionStatus) {
            this.log('Shared Status Object', window.liveSessionStatus);
        }

        return status;
    }

    // Test screen sharing capabilities
    testScreenSharing() {
        this.log('=== Testing Screen Sharing ===');
        
        if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) {
            this.log('❌ Screen sharing not supported');
            return false;
        }

        this.log('✅ Screen sharing API available');
        return true;
    }

    // Test host-specific features
    testHostFeatures() {
        this.log('=== Testing Host Features ===');
        
        if (!window.liveSessionView || !window.liveSessionView.isHost) {
            this.log('⚠️ Not running in host mode');
            return false;
        }

        const features = {
            hasHostScreenShareManager: !!(window.liveSessionView && window.liveSessionView.hostScreenShareManager),
            isSharing: !!(window.liveSessionView && window.liveSessionView.hostScreenShareManager && window.liveSessionView.hostScreenShareManager.isSharing),
            localStream: !!(window.liveSessionView && window.liveSessionView.hostScreenShareManager && window.liveSessionView.hostScreenShareManager.localStream),
            peerConnections: !!(window.liveSessionView && window.liveSessionView.hostScreenShareManager && window.liveSessionView.hostScreenShareManager.peerConnections),
            queuedViewers: !!(window.liveSessionView && window.liveSessionView.hostScreenShareManager && window.liveSessionView.hostScreenShareManager.queuedViewers)
        };

        this.log('Host Features', features);
        
        if (features.isSharing && features.localStream) {
            this.log('✅ Host is sharing screen');
            this.log('Stream tracks', features.localStream.getTracks().map(track => ({
                kind: track.kind,
                enabled: track.enabled,
                muted: track.muted,
                label: track.label
            })));
        } else {
            this.log('⚠️ Host is not currently sharing');
        }

        return features;
    }

    // Test viewer-specific features
    testViewerFeatures() {
        this.log('=== Testing Viewer Features ===');
        
        if (!window.liveSessionView || window.liveSessionView.isHost) {
            this.log('⚠️ Not running in viewer mode');
            return false;
        }

        const features = {
            hasWebRTCViewerCore: !!window.webrtcViewerCore,
            remoteStreams: !!(window.webrtcViewerCore && window.webrtcViewerCore.remoteStreams),
            peerConnections: !!(window.webrtcViewerCore && window.webrtcViewerCore.peerConnections)
        };

        this.log('Viewer Features', features);
        
        if (features.remoteStreams && features.remoteStreams.size > 0) {
            this.log('✅ Viewer receiving streams');
            this.log('Remote streams count', features.remoteStreams.size);
            
            // Check each remote stream
            features.remoteStreams.forEach((stream, sid) => {
                this.log(`Stream from ${sid}`, {
                    active: stream.active,
                    tracks: stream.getTracks().length,
                    videoTracks: stream.getVideoTracks().length,
                    audioTracks: stream.getAudioTracks().length
                });
            });
        } else {
            this.log('⚠️ Viewer not receiving any streams');
        }

        return features;
    }

    // Test WebRTC peer connections
    testPeerConnections() {
        this.log('=== Testing WebRTC Peer Connections ===');
        
        let peerConnections = null;
        
        if (window.liveSessionView && window.liveSessionView.isHost && window.liveSessionView.hostScreenShareManager) {
            peerConnections = window.liveSessionView.hostScreenShareManager.peerConnections;
            this.log('Host Peer Connections', peerConnections);
        } else if (window.webrtcViewerCore) {
            peerConnections = window.webrtcViewerCore.peerConnections;
            this.log('Viewer Peer Connections', peerConnections);
        } else {
            this.log('⚠️ No peer connections found');
            return false;
        }

        if (peerConnections && peerConnections.size > 0) {
            this.log(`✅ Found ${peerConnections.size} peer connections`);
            
            peerConnections.forEach((pc, sid) => {
                const connectionState = pc.connectionState || 'unknown';
                const iceConnectionState = pc.iceConnectionState || 'unknown';
                const signalingState = pc.signalingState || 'unknown';
                
                this.log(`Connection to ${sid}`, {
                    connectionState,
                    iceConnectionState,
                    signalingState,
                    localDescription: pc.localDescription ? 'set' : 'not set',
                    remoteDescription: pc.remoteDescription ? 'set' : 'not set'
                });
            });
        } else {
            this.log('⚠️ No active peer connections');
        }

        return peerConnections;
    }

    // Run comprehensive test
    runFullTest() {
        this.log('🚀 Starting Comprehensive WebRTC Connection Test');
        this.isRunning = true;
        
        const results = {
            timestamp: new Date().toISOString(),
            webrtcSupport: this.testWebRTCSupport(),
            socketConnection: this.testSocketConnection(),
            liveSessionStatus: this.testLiveSessionStatus(),
            screenSharing: this.testScreenSharing()
        };

        // Test role-specific features
        if (window.liveSessionView && window.liveSessionView.isHost) {
            results.hostFeatures = this.testHostFeatures();
        } else if (window.liveSessionView && window.liveSessionView.isViewer) {
            results.viewerFeatures = this.testViewerFeatures();
        }

        // Test peer connections
        results.peerConnections = this.testPeerConnections();

        this.log('=== TEST SUMMARY ===');
        this.log('Overall Results', results);
        
        this.isRunning = false;
        return results;
    }

    // Export test results
    exportResults() {
        const results = {
            timestamp: new Date().toISOString(),
            testResults: this.testResults,
            summary: this.runFullTest()
        };

        console.log('=== FULL TEST RESULTS ===');
        console.log(JSON.stringify(results, null, 2));
        
        // Copy to clipboard if possible
        if (navigator.clipboard) {
            navigator.clipboard.writeText(JSON.stringify(results, null, 2));
            this.log('✅ Results copied to clipboard');
        }

        return results;
    }

    // Monitor live connections
    startMonitoring(intervalMs = 5000) {
        if (this.isRunning) {
            this.log('⚠️ Monitoring already running');
            return;
        }

        this.log('🔍 Starting connection monitoring...');
        this.isRunning = true;

        this.monitoringInterval = setInterval(() => {
            if (!this.isRunning) return;

            const status = {
                timestamp: new Date().toISOString(),
                socketConnected: window.liveSocket && window.liveSocket.getInstance().connected,
                role: window.liveSessionView ? window.liveSessionView.role : 'unknown',
                isHost: window.liveSessionView ? window.liveSessionView.isHost : false,
                isSharing: window.liveSessionView && window.liveSessionView.hostScreenShareManager ? 
                    window.liveSessionView.hostScreenShareManager.isSharing : false,
                peerConnections: this.getPeerConnectionCount(),
                remoteStreams: this.getRemoteStreamCount()
            };

            this.log('Status Check', status);
        }, intervalMs);
    }

    stopMonitoring() {
        if (this.monitoringInterval) {
            clearInterval(this.monitoringInterval);
            this.monitoringInterval = null;
            this.isRunning = false;
            this.log('⏹️ Stopped connection monitoring');
        }
    }

    getPeerConnectionCount() {
        if (window.liveSessionView && window.liveSessionView.isHost && window.liveSessionView.hostScreenShareManager) {
            return window.liveSessionView.hostScreenShareManager.peerConnections.size;
        } else if (window.webrtcViewerCore) {
            return window.webrtcViewerCore.peerConnections.size;
        }
        return 0;
    }

    getRemoteStreamCount() {
        if (window.webrtcViewerCore && window.webrtcViewerCore.remoteStreams) {
            return window.webrtcViewerCore.remoteStreams.size;
        }
        return 0;
    }
}

// Create global instance
window.webrtcConnectionTest = new WebRTCConnectionTest();

// Add global functions
window.testWebRTCConnection = () => {
    return window.webrtcConnectionTest.runFullTest();
};

window.startWebRTCMonitoring = () => {
    window.webrtcConnectionTest.startMonitoring();
};

window.stopWebRTCMonitoring = () => {
    window.webrtcConnectionTest.stopMonitoring();
};

window.exportWebRTCTestResults = () => {
    return window.webrtcConnectionTest.exportResults();
};

console.log('🔍 WebRTC Connection Test loaded');
console.log('📋 Available commands:');
console.log('  testWebRTCConnection() - Run full test');
console.log('  startWebRTCMonitoring() - Start monitoring');
console.log('  stopWebRTCMonitoring() - Stop monitoring');
console.log('  exportWebRTCTestResults() - Export results');
