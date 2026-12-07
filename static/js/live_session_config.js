/**
 * Live Session Configuration Loader
 * Reads configuration from meta tags and initializes global variables
 * CSP-safe alternative to inline scripts
 */

(function() {
    'use strict';

    // Helper function to get meta tag content
    function getMetaContent(name) {
        const meta = document.querySelector(`meta[name="${name}"]`);
        return meta ? meta.content : null;
    }

    // Helper function to parse JSON from meta tag
    function getMetaJSON(name) {
        const content = getMetaContent(name);
        try {
            return content ? JSON.parse(content) : null;
        } catch (e) {
            console.error(`Failed to parse JSON from meta tag ${name}:`, e);
            return null;
        }
    }

    // Initialize live session configuration from meta tags
    function initializeLiveSessionConfig() {
        // Basic session info
        const sessionId = getMetaContent('session-id');
        const isHost = getMetaContent('is-host') === 'true';
        const userId = getMetaContent('user-id');
        const currentUsername = getMetaContent('current-username') || 'Viewer';
        const currentUserId = getMetaContent('current-user-id') || 'null';
        const displayName = getMetaContent('display-name') || 'Viewer';

        if (!sessionId) {
            console.error('Session ID not found in meta tags');
            return;
        }

        // Role-based configuration for live session
        window.liveSession = window.liveSession || {};
        window.liveSession.id = sessionId;
        window.liveSession.role_hint = isHost ? 'host' : 'viewer';
        window.liveSession.username = currentUsername !== 'null' ? currentUsername : null;
        
        window.LIVE_SESSION_BOOT = {
            sessionId: sessionId,
            role: window.liveSession.role_hint,
            isHost: isHost,
            viewerCanPublish: false,
            socketUrl: window.location.protocol === 'https:' ? 
                `https://${window.location.hostname}` : 
                `http://${window.location.hostname}:${window.location.port || 5000}`
        };
        
        // Authoritative role (will be overridden by server ACK)
        window.liveSessionRole = window.liveSession.role_hint;
        
        // User identity for join messages
        window.currentUsername = currentUsername !== 'null' ? currentUsername : 'Viewer';
        window.currentUserId = currentUserId !== 'null' ? parseInt(currentUserId) : null;
        window.displayName = displayName !== 'null' ? displayName : 'Viewer';
        
        // Legacy compatibility
        window.LIVE_SESSION = {
            sessionId: sessionId,
            role: window.LIVE_SESSION_BOOT.role,
            allowViewerMedia: window.LIVE_SESSION_BOOT.viewerCanPublish
        };

        console.log('✅ Live session configuration loaded from meta tags:', {
            sessionId: window.liveSession.id,
            role: window.liveSession.role_hint,
            isHost: window.LIVE_SESSION_BOOT.isHost
        });
    }

    // Initialize endpoint configuration
    function initializeEndpoints() {
        const endpointsData = getMetaJSON('live-session-endpoints');
        if (endpointsData) {
            window.LIVE_SESSION_ENDPOINTS = endpointsData;
            console.log('✅ Live session endpoints loaded:', endpointsData);
        }
    }

    // Initialize debug information
    function initializeDebugInfo() {
        window.DEBUG_SESSION = {
            sessionId: getMetaContent('debug-session-id'),
            hostId: getMetaContent('debug-session-host-id'),
            currentUserId: getMetaContent('debug-current-user-id'),
            isActive: getMetaContent('debug-session-is-active') === 'true'
        };

        if (window.DEBUG_SESSION.sessionId) {
            console.log('🔍 Debug info loaded:', window.DEBUG_SESSION);
        }
    }

    // Manual trigger for debugging
    window.forceWebRTCInit = function() {
        console.log('🔧 Force WebRTC initialization triggered...');
        if (typeof liveSessionView !== 'undefined') {
            liveSessionView.reinitializeWebRTC();
        } else {
            console.error('❌ liveSessionView not available');
        }
    };

    // Initialize everything when DOM is ready
    function initializeConfig() {
        console.log('🔍 Loading live session configuration from meta tags...');
        
        initializeLiveSessionConfig();
        initializeEndpoints();
        initializeDebugInfo();

        // Wait a moment for scripts to fully load, then check WebRTC
        setTimeout(() => {
            if (typeof WebRTCScreenShare !== 'undefined') {
                console.log('✅ WebRTC class available, but LiveSessionView will handle initialization after socket join ACK...');
                console.log('🎥 [Config] Skipping WebRTC re-init - LiveSessionView will handle after role confirmation');
                console.log('🎥 [Config] ViewerWebRTC initialization disabled - handled by LiveSessionView');
            } else {
                console.error('❌ WebRTC class still not available after DOM load');
            }
        }, 500);
    }

    // Initialize when DOM is loaded
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initializeConfig);
    } else {
        initializeConfig();
    }

})();
