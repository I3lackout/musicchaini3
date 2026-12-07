// Pipeline Test Script
// Use this to manually test pipeline activation/deactivation

function testPipelineActivation(sessionId = 36) {
    console.log(`🧪 Testing pipeline activation for session ${sessionId}`);
    
    if (!window.liveSocket) {
        console.error('❌ Socket not available');
        return;
    }
    
    const socket = window.liveSocket.getInstance();
    
    // Simulate screen share start
    console.log('📺 Simulating screen share start...');
    socket.emit('webrtc-screen-share-started', {
        userId: window.currentUserId || 1,
        roomId: sessionId.toString()
    });
    
    // Check status after 2 seconds
    setTimeout(() => {
        console.log('🔍 Checking pipeline status...');
        checkPipelineStatus(sessionId);
    }, 2000);
}

function testPipelineDeactivation(sessionId = 36) {
    console.log(`🧪 Testing pipeline deactivation for session ${sessionId}`);
    
    if (!window.liveSocket) {
        console.error('❌ Socket not available');
        return;
    }
    
    const socket = window.liveSocket.getInstance();
    
    // Simulate screen share stop
    console.log('📺 Simulating screen share stop...');
    socket.emit('webrtc-screen-share-stopped', {
        userId: window.currentUserId || 1,
        roomId: sessionId.toString()
    });
    
    // Check status after 2 seconds
    setTimeout(() => {
        console.log('🔍 Checking pipeline status...');
        checkPipelineStatus(sessionId);
    }, 2000);
}

function checkPipelineStatus(sessionId = 36) {
    fetch(`/api/live-session/session-info/${sessionId}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                console.log('📊 Session info:', data.session);
                console.log(`🔧 Pipeline Status: ${data.session?.pipeline_status || 'unknown'}`);
                console.log(`🔴 Is Live: ${data.session?.is_live || 'unknown'}`);
            } else {
                console.error('❌ Failed to get session info:', data.error);
            }
        })
        .catch(error => {
            console.error('❌ Error checking pipeline status:', error);
        });
}

function runFullPipelineTest(sessionId = 36) {
    console.log('🚀 Starting full pipeline test...');
    
    // Check initial status
    checkPipelineStatus(sessionId);
    
    // Test activation
    setTimeout(() => {
        testPipelineActivation(sessionId);
    }, 1000);
    
    // Test deactivation
    setTimeout(() => {
        testPipelineDeactivation(sessionId);
    }, 5000);
    
    // Final status check
    setTimeout(() => {
        checkPipelineStatus(sessionId);
    }, 8000);
}

console.log('🔧 Pipeline Test Script loaded');
console.log('📋 Available commands:');
console.log('  testPipelineActivation(36) - Test pipeline activation');
console.log('  testPipelineDeactivation(36) - Test pipeline deactivation');
console.log('  checkPipelineStatus(36) - Check current pipeline status');
console.log('  runFullPipelineTest(36) - Run full activation/deactivation test');
