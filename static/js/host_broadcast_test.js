/**
 * Quick Host Broadcast Test
 * Tests if host controls are working and can start broadcast
 */

function testHostBroadcast() {
    console.log('🎥 === HOST BROADCAST TEST ===');
    
    // Check if we're in host mode
    const isHost = document.querySelector('#endBroadcastBtn') !== null;
    console.log('📋 Host mode detected:', isHost);
    
    if (!isHost) {
        console.log('❌ Not in host mode - this test is for hosts only');
        return;
    }
    
    // Check for host controls
    const toggleCameraBtn = document.getElementById('toggleCamera');
    const toggleMicBtn = document.getElementById('toggleMicrophone');
    const toggleBroadcastBtn = document.getElementById('toggleBroadcast');
    
    console.log('🎛 Control Buttons Found:');
    console.log('  - toggleCameraBtn:', !!toggleCameraBtn);
    console.log('  - toggleMicBtn:', !!toggleMicBtn);
    console.log('  - toggleBroadcastBtn:', !!toggleBroadcastBtn);
    
    // Check current states
    if (window.liveSessionView) {
        console.log('📊 Current States:');
        console.log('  - isBroadcasting:', window.liveSessionView.isBroadcasting);
        console.log('  - isCameraOn:', window.liveSessionView.isCameraOn);
        console.log('  - isMicOn:', window.liveSessionView.isMicOn);
        console.log('  - localStream:', !!window.liveSessionView.localStream);
    }
    
    // Test 1: Try to start camera
    if (toggleCameraBtn) {
        console.log('📹 Testing camera start...');
        toggleCameraBtn.click();
        
        setTimeout(() => {
            console.log('📹 Camera button state after click:', toggleCameraBtn.textContent);
            console.log('📹 Broadcasting state:', window.liveSessionView?.isBroadcasting);
        }, 1000);
    }
    
    // Test 2: Try to start microphone  
    if (toggleMicBtn) {
        setTimeout(() => {
            console.log('🎤 Testing microphone start...');
            toggleMicBtn.click();
            
            setTimeout(() => {
                console.log('🎤 Mic button state after click:', toggleMicBtn.textContent);
                console.log('🎤 Broadcasting state:', window.liveSessionView?.isBroadcasting);
            }, 1000);
        }, 2000);
    }
    
    console.log('💡 Expected results:');
    console.log('  1. Camera should start and show "Stop Camera"');
    console.log('  2. Mic should start and show "Stop Mic"');  
    console.log('  3. isBroadcasting should become true');
    console.log('  4. Viewers should receive the stream');
    console.log('');
    console.log('🔍 === END HOST TEST ===');
}

// Auto-run if in host mode
if (document.querySelector('#endBroadcastBtn')) {
    // Wait a moment for everything to load
    setTimeout(testHostBroadcast, 2000);
}

// Export for manual use
window.testHostBroadcast = testHostBroadcast;
