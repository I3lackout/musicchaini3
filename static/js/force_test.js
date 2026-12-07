// Force initialize camera for testing
window.forceInitializeCamera = async function() {
    console.log('🚀 Force initializing camera...');
    
    try {
        if (!window.liveSessionView) {
            console.error('❌ Live session view not found');
            return;
        }
        
        // Initialize media - use correct method name
        await window.liveSessionView.initializeHostMedia();
        
        // Check if stream was created
        if (window.liveSessionView.localStream) {
            console.log('✅ Stream created successfully');
            
            // Force pass to managers
            if (window.liveSessionView.hostScreenShareManager) {
                console.log('🔗 Passing to hostScreenShareManager');
                window.liveSessionView.hostScreenShareManager.setCameraStream(window.liveSessionView.localStream);
            }
            
            if (window.dualVideoManager) {
                console.log('🎥🖥️ Passing to dualVideoManager');
                window.dualVideoManager.setCameraStream(window.liveSessionView.localStream);
            }
            
            // Update button state
            const cameraBtn = document.getElementById('toggleCamera');
            if (cameraBtn) {
                cameraBtn.textContent = '📹 Stop Camera';
                cameraBtn.className = 'btn btn-danger';
            }
            
            console.log('✅ Camera force initialized');
        } else {
            console.error('❌ Failed to create stream');
        }
        
    } catch (error) {
        console.error('❌ Force initialize failed:', error);
    }
};

// Force start screen share for testing
window.forceInitializeScreenShare = async function() {
    console.log('🚀 Force initializing screen share...');
    
    try {
        if (!window.liveSessionView) {
            console.error('❌ Live session view not found');
            return;
        }
        
        // Get screen share stream
        const screenStream = await navigator.mediaDevices.getDisplayMedia({ 
            video: true, 
            audio: true 
        });
        
        console.log('✅ Screen share stream created');
        
        // Pass to managers
        if (window.liveSessionView.hostScreenShareManager) {
            console.log('🔗 Passing to hostScreenShareManager');
            window.liveSessionView.hostScreenShareManager.setScreenShareStream(screenStream);
        }
        
        if (window.dualVideoManager) {
            console.log('🎥🖥️ Passing to dualVideoManager');
            window.dualVideoManager.setScreenShareStream(screenStream);
        }
        
        // Update button state
        const screenBtn = document.getElementById('toggleScreenShare');
        if (screenBtn) {
            screenBtn.textContent = '🖥️ Stop Sharing';
            screenBtn.className = 'btn btn-danger';
        }
        
        console.log('✅ Screen share force initialized');
        
    } catch (error) {
        console.error('❌ Force screen share failed:', error);
    }
};

console.log('🚀 Force functions loaded:');
console.log('  - forceInitializeCamera()');
console.log('  - forceInitializeScreenShare()');
