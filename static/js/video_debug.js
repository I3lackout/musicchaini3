// Debug function to check video element status
function checkVideoElements() {
    console.log('🔍 === Video Elements Debug ===');
    
    const videoElements = [
        { id: 'hostVideo', name: 'Host Camera' },
        { id: 'screenShareVideo', name: 'Host Screen Share' },
        { id: 'viewerRemoteVideo', name: 'Viewer Remote Camera' },
        { id: 'viewerScreenVideo', name: 'Viewer Remote Screen' },
        { id: 'localScreenShareVideo', name: 'Local Screen Share' }
    ];
    
    videoElements.forEach(({ id, name }) => {
        const element = document.getElementById(id);
        if (!element) {
            console.log(`❌ ${name}: Element not found`);
            return;
        }
        
        const stream = element.srcObject;
        const tracks = stream ? stream.getTracks() : [];
        const videoTracks = tracks.filter(t => t.kind === 'video');
        const audioTracks = tracks.filter(t => t.kind === 'audio');
        
        console.log(`📺 ${name} (${id}):`, {
            element: !!element,
            srcObject: !!stream,
            videoTracks: videoTracks.length,
            audioTracks: audioTracks.length,
            muted: element.muted,
            autoplay: element.autoplay,
            playsinline: element.playsinline,
            readyState: element.readyState,
            videoWidth: element.videoWidth,
            videoHeight: element.videoHeight,
            currentTime: element.currentTime,
            paused: element.paused,
            ended: element.ended,
            display: window.getComputedStyle(element).display,
            visibility: window.getComputedStyle(element).visibility,
            opacity: window.getComputedStyle(element).opacity
        });
        
        // Check if video is actually playing
        if (videoTracks.length > 0) {
            videoTracks.forEach((track, index) => {
                console.log(`  🎥 Video Track ${index}:`, {
                    kind: track.kind,
                    label: track.label,
                    enabled: track.enabled,
                    muted: track.muted,
                    state: track.readyState,
                    settings: track.getSettings()
                });
            });
        }
        
        if (audioTracks.length > 0) {
            audioTracks.forEach((track, index) => {
                console.log(`  🎤 Audio Track ${index}:`, {
                    kind: track.kind,
                    label: track.label,
                    enabled: track.enabled,
                    muted: track.muted,
                    state: track.readyState,
                    settings: track.getSettings()
                });
            });
        }
    });
    
    // Check DualVideoManager status
    if (window.dualVideoManager) {
        console.log('🎥🖥️ DualVideoManager Status:', {
            isCameraActive: window.dualVideoManager.isCameraActive,
            isScreenShareActive: window.dualVideoManager.isScreenShareActive,
            cameraStream: !!window.dualVideoManager.cameraStream,
            screenShareStream: !!window.dualVideoManager.screenShareStream
        });
    }
    
    // Check WebRTC status
    if (window.webrtcViewerCore) {
        console.log('🌐 WebRTC Viewer Core:', {
            pc: !!window.webrtcViewerCore.pc,
            peerConnections: window.webrtcViewerCore.peerConnections?.size || 0,
            remoteStreams: window.webrtcViewerCore.remoteStreams?.size || 0,
            connectionState: window.webrtcViewerCore.pc?.connectionState,
            iceConnectionState: window.webrtcViewerCore.pc?.iceConnectionState,
            signalingState: window.webrtcViewerCore.pc?.signalingState
        });
    }
    
    // Check host manager
    if (window.liveSessionView && window.liveSessionView.hostScreenShareManager) {
        console.log('🏠 Host Screen Share Manager:', {
            peerConnections: window.liveSessionView.hostScreenShareManager.peerConnections?.size || 0,
            cameraStream: !!window.liveSessionView.hostScreenShareManager.cameraStream,
            screenShareStream: !!window.liveSessionView.hostScreenShareManager.screenShareStream,
            localStream: !!window.liveSessionView.hostScreenShareManager.localStream
        });
    }
    
    console.log('🔍 === End Video Elements Debug ===');
}

// Auto-run on page load
window.addEventListener('load', () => {
    setTimeout(checkVideoElements, 2000);
});

// Make it globally available
window.checkVideoElements = checkVideoElements;

console.log('🔍 Video debugging function loaded. Run checkVideoElements() in console to debug.');
