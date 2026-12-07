/**
 * Live Session Stream Diagnostic Tool
 * Helps identify why viewers can't see the host stream
 */

function diagnoseLiveSession() {
    console.log('🔍 === LIVE SESSION STREAM DIAGNOSTIC ===');
    
    // 1. Check basic WebRTC components
    console.log('📋 WebRTC Components Status:');
    console.log('  - window.webrtcViewerCore:', !!window.webrtcViewerCore);
    console.log('  - window.liveWebRTC:', !!window.liveWebRTC);
    console.log('  - window.liveSessionView:', !!window.liveSessionView);
    console.log('  - socket connected:', window.liveSocket?.isConnected);
    
    // 2. Check WebRTCViewerCore readiness
    if (window.webrtcViewerCore) {
        console.log('🔧 WebRTCViewerCore Details:');
        console.log('  - isReady method:', typeof window.webrtcViewerCore.isReady);
        console.log('  - isReady() result:', window.webrtcViewerCore.isReady ? window.webrtcViewerCore.isReady() : 'method not available');
        console.log('  - hasReceivedOffer:', window.liveSessionStatus?.hasReceivedOffer);
    }
    
    // 3. Check video elements
    console.log('📺 Video Elements Status:');
    const viewerRemoteVideo = document.getElementById('viewerRemoteVideo');
    const viewerScreenVideo = document.getElementById('viewerScreenVideo');
    
    console.log('  - viewerRemoteVideo exists:', !!viewerRemoteVideo);
    console.log('  - viewerScreenVideo exists:', !!viewerScreenVideo);
    
    if (viewerRemoteVideo) {
        console.log('  - viewerRemoteVideo srcObject:', !!viewerRemoteVideo.srcObject);
        console.log('  - viewerRemoteVideo readyState:', viewerRemoteVideo.readyState);
        console.log('  - viewerRemoteVideo paused:', viewerRemoteVideo.paused);
    }
    
    if (viewerScreenVideo) {
        console.log('  - viewerScreenVideo srcObject:', !!viewerScreenVideo.srcObject);
        console.log('  - viewerScreenVideo readyState:', viewerScreenVideo.readyState);
        console.log('  - viewerScreenVideo paused:', viewerScreenVideo.paused);
    }
    
    // 4. Check socket events
    if (window.liveSessionView?.socket) {
        console.log('🔌 Socket Events Status:');
        console.log('  - socket id:', window.liveSessionView.socket.id);
        console.log('  - listeners count:', Object.keys(window.liveSessionView.socket._callbacks || {}).length);
    }
    
    // 5. Check for any queued offers
    if (window.liveSessionView?._queuedWebRTCOffer) {
        console.log('⏳ Queued Offers:', window.liveSessionView._queuedWebRTCOffer.length);
        if (window.liveSessionView._queuedWebRTCOffer.length > 0) {
            console.log('  - First queued offer:', window.liveSessionView._queuedWebRTCOffer[0]);
        }
    }
    
    // 6. Check for any queued ICE
    if (window.liveSessionView?._queuedWebRTCICE) {
        console.log('🧊 Queued ICE:', window.liveSessionView._queuedWebRTCICE.length);
    }
    
    // 7. Check session status
    console.log('📊 Session Status:');
    console.log('  - sessionId:', window.liveSessionView?.sessionId);
    console.log('  - isHost:', window.liveSessionView?.isHost);
    console.log('  - hasReceivedOffer:', window.liveSessionStatus?.hasReceivedOffer);
    console.log('  - isReceivingStream:', window.liveSessionStatus?.isReceivingStream);
    
    console.log('🔍 === END DIAGNOSTIC ===');
    console.log('');
    console.log('💡 Quick fixes to try:');
    console.log('  1. If no offers received, check if host is broadcasting');
    console.log('  2. If WebRTCViewerCore not ready, refresh the page');
    console.log('  3. Check browser console for any WebRTC errors');
    console.log('  4. Try manually requesting offer: window.liveSessionView.socket.emit("viewer_request_offer", {session_id: "34"})');
}

// Auto-run diagnostic
if (typeof window !== 'undefined') {
    diagnoseLiveSession();
}

// Export for manual use
window.diagnoseLiveSession = diagnoseLiveSession;
