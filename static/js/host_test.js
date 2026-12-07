// Check if we're host or viewer
function checkUserRole() {
    console.log('🔍 === User Role Check ===');
    
    // Check live session view
    if (window.liveSessionView) {
        console.log('🎬 Live Session View:', {
            isHost: window.liveSessionView.isHost,
            sessionId: window.liveSessionView.sessionId,
            hasLocalStream: !!window.liveSessionView.localStream,
            hasHostScreenShareManager: !!window.liveSessionView.hostScreenShareManager,
            hasWebRTCViewerCore: !!window.liveSessionView.webrtcViewerCore
        });
    }
    
    // Check socket
    if (window.socket) {
        console.log('🔌 Socket:', {
            connected: window.socket.connected,
            id: window.socket.id
        });
    }
    
    // Check page elements
    const cameraBtn = document.getElementById('toggleCamera');
    const screenBtn = document.getElementById('toggleScreenShare');
    
    console.log('🎛️ Control Buttons:', {
        cameraButton: {
            exists: !!cameraBtn,
            text: cameraBtn?.textContent,
            display: cameraBtn ? window.getComputedStyle(cameraBtn).display : 'not found'
        },
        screenButton: {
            exists: !!screenBtn,
            text: screenBtn?.textContent,
            display: screenBtn ? window.getComputedStyle(screenBtn).display : 'not found'
        }
    });
    
    console.log('🔍 === End Role Check ===');
}

// Host-only force test
window.forceHostTest = async function() {
    console.log('🏠 Running HOST-ONLY test...');
    
    if (!window.liveSessionView || !window.liveSessionView.isHost) {
        console.error('❌ You are not the host! This test only works for hosts.');
        return;
    }
    
    try {
        console.log('📹 Initializing host media...');
        await window.liveSessionView.initializeHostMedia();
        
        if (window.liveSessionView.localStream) {
            console.log('✅ Host media initialized successfully!');
            
            // Show debug info
            checkUserRole();
            checkVideoElements();
            
        } else {
            console.error('❌ Failed to create host media stream');
        }
        
    } catch (error) {
        console.error('❌ Host test failed:', error);
    }
};

console.log('🏠 Host test loaded. Run forceHostTest() if you are the host.');
console.log('🔍 Run checkUserRole() to verify your role.');

// Auto-check role on load
setTimeout(checkUserRole, 1000);
