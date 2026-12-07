/**
 * Dual Video Manager - Handles simultaneous camera and screen share streaming
 * Solves the issue where only one video source works at a time
 */

class DualVideoManager {
    constructor() {
        this.isCameraActive = false;
        this.isScreenShareActive = false;
        this.cameraStream = null;
        this.screenShareStream = null;
        
        // Video elements
        this.hostVideoElement = document.getElementById('hostVideo');
        this.screenShareVideoElement = document.getElementById('screenShareVideo');
        this.viewerRemoteVideoElement = document.getElementById('viewerRemoteVideo');
        this.viewerScreenVideoElement = document.getElementById('viewerScreenVideo');
        
        console.log('🎥🖥️ DualVideoManager initialized');
    }
    
    // Set camera stream and update layout
    setCameraStream(stream) {
        console.log('📷 DualVideoManager: Setting camera stream');
        this.cameraStream = stream;
        this.isCameraActive = true;
        
        // Update host video element
        if (this.hostVideoElement) {
            this.hostVideoElement.srcObject = stream;
            this.hostVideoElement.style.display = 'block';
            this.hostVideoElement.style.visibility = 'visible';
            // CRITICAL: Ensure host video is unmuted for proper WebRTC
            this.hostVideoElement.muted = false;
            
            // Force video playback
            this.hostVideoElement.play().then(() => {
                console.log('✅ DualVideoManager: Host video playing successfully');
            }).catch(error => {
                console.warn('⚠️ DualVideoManager: Host video play failed:', error);
                // Try with user interaction
                this.createPlayOverlay(this.hostVideoElement, 'host');
            });
            
            console.log('📷 DualVideoManager: Host video updated, muted:', this.hostVideoElement.muted);
        }
        
        this.updateLayout();
    }
    
    // Set screen share stream and update layout
    setScreenShareStream(stream) {
        console.log('🖥️ DualVideoManager: Setting screen share stream');
        this.screenShareStream = stream;
        this.isScreenShareActive = true;
        
        // Update screen share video element
        if (this.screenShareVideoElement) {
            this.screenShareVideoElement.srcObject = stream;
            this.screenShareVideoElement.style.display = 'block';
            this.screenShareVideoElement.style.visibility = 'visible';
            // CRITICAL: Ensure screen share video is unmuted for proper WebRTC
            this.screenShareVideoElement.muted = false;
            
            // Force video playback
            this.screenShareVideoElement.play().then(() => {
                console.log('✅ DualVideoManager: Screen share video playing successfully');
            }).catch(error => {
                console.warn('⚠️ DualVideoManager: Screen share video play failed:', error);
                // Try with user interaction
                this.createPlayOverlay(this.screenShareVideoElement, 'screen');
            });
            
            console.log('🖥️ DualVideoManager: Screen share video updated, muted:', this.screenShareVideoElement.muted);
        }
        
        this.updateLayout();
    }
    
    // Update CSS layout based on active streams
    updateLayout() {
        const liveSessionView = document.querySelector('.live-session-view');
        if (!liveSessionView) return;
        
        // Remove existing layout classes
        liveSessionView.classList.remove('dual-video-active', 'screen-share-primary', 'camera-primary');
        
        if (this.isCameraActive && this.isScreenShareActive) {
            // Both streams active - dual video layout
            liveSessionView.classList.add('dual-video-active');
            console.log('🎥🖥️ DualVideoManager: Activating dual video layout');
            
            // Show both containers
            this.showVideoContainer('hostVideo');
            this.showVideoContainer('screenShareContainer');
            
        } else if (this.isScreenShareActive) {
            // Only screen share active
            liveSessionView.classList.add('screen-share-primary');
            console.log('🖥️ DualVideoManager: Screen share primary layout');
            
            // Show screen share container
            this.showVideoContainer('screenShareContainer');
            this.hideVideoContainer('hostVideo');
            
        } else if (this.isCameraActive) {
            // Only camera active
            liveSessionView.classList.add('camera-primary');
            console.log('📷 DualVideoManager: Camera primary layout');
            
            // Show camera container
            this.showVideoContainer('hostVideo');
            this.hideVideoContainer('screenShareContainer');
        }
    }
    
    // Show video container and make it visible
    showVideoContainer(elementId) {
        const element = document.getElementById(elementId);
        if (element) {
            const container = element.closest('.video-container') || element;
            container.style.display = 'block';
            container.style.visibility = 'visible';
            container.style.opacity = '1';
            console.log(`✅ DualVideoManager: Showing ${elementId} container`);
        }
    }
    
    // Hide video container
    hideVideoContainer(elementId) {
        const element = document.getElementById(elementId);
        if (element) {
            const container = element.closest('.video-container') || element;
            container.style.display = 'none';
            container.style.visibility = 'hidden';
            container.style.opacity = '0';
            console.log(`🚫 DualVideoManager: Hiding ${elementId} container`);
        }
    }
    
    // Stop camera stream
    stopCamera() {
        console.log('🛑 DualVideoManager: Stopping camera');
        this.isCameraActive = false;
        
        if (this.cameraStream) {
            this.cameraStream.getTracks().forEach(track => track.stop());
            this.cameraStream = null;
        }
        
        if (this.hostVideoElement) {
            this.hostVideoElement.srcObject = null;
            this.hostVideoElement.style.display = 'none';
        }
        
        this.updateLayout();
    }
    
    // Stop screen share stream
    stopScreenShare() {
        console.log('🛑 DualVideoManager: Stopping screen share');
        this.isScreenShareActive = false;
        
        if (this.screenShareStream) {
            this.screenShareStream.getTracks().forEach(track => track.stop());
            this.screenShareStream = null;
        }
        
        if (this.screenShareVideoElement) {
            this.screenShareVideoElement.srcObject = null;
            this.screenShareVideoElement.style.display = 'none';
        }
        
        this.updateLayout();
    }
    
    // Stop all streams
    stopAll() {
        console.log('🛑 DualVideoManager: Stopping all streams');
        this.stopCamera();
        this.stopScreenShare();
    }
    
    // Get current status
    getStatus() {
        return {
            isCameraActive: this.isCameraActive,
            isScreenShareActive: this.isScreenShareActive,
            hasCameraStream: !!this.cameraStream,
            hasScreenShareStream: !!this.screenShareStream,
            cameraTracks: this.cameraStream?.getTracks().length || 0,
            screenTracks: this.screenShareStream?.getTracks().length || 0
        };
    }
    
    // Handle viewer stream assignment
    handleViewerStream(stream, type) {
        console.log(`🎯 DualVideoManager: Handling viewer ${type} stream`);
        
        if (type === 'camera') {
            if (this.viewerRemoteVideoElement) {
                this.viewerRemoteVideoElement.srcObject = stream;
                this.showVideoContainer('viewerRemoteContainer');
                this.viewerRemoteVideoElement.classList.add('camera-active');
                // CRITICAL: Ensure viewer video is NOT muted for audio playback
                this.viewerRemoteVideoElement.muted = false;
                
                // Force video playback
                this.viewerRemoteVideoElement.play().then(() => {
                    console.log('✅ DualVideoManager: Viewer camera video playing successfully');
                }).catch(error => {
                    console.warn('⚠️ DualVideoManager: Viewer camera video play failed:', error);
                    // Try with user interaction
                    this.createPlayOverlay(this.viewerRemoteVideoElement, 'viewer-camera');
                });
                
                console.log('📷 DualVideoManager: Viewer camera stream assigned, muted:', this.viewerRemoteVideoElement.muted);
            }
        } else if (type === 'screen') {
            if (this.viewerScreenVideoElement) {
                this.viewerScreenVideoElement.srcObject = stream;
                this.showVideoContainer('viewerScreenContainer');
                this.viewerScreenVideoElement.classList.add('screen-share-active');
                // CRITICAL: Ensure viewer screen video is NOT muted for audio playback
                this.viewerScreenVideoElement.muted = false;
                
                // Force video playback
                this.viewerScreenVideoElement.play().then(() => {
                    console.log('✅ DualVideoManager: Viewer screen video playing successfully');
                }).catch(error => {
                    console.warn('⚠️ DualVideoManager: Viewer screen video play failed:', error);
                    // Try with user interaction
                    this.createPlayOverlay(this.viewerScreenVideoElement, 'viewer-screen');
                });
                
                console.log('🖥️ DualVideoManager: Viewer screen stream assigned, muted:', this.viewerScreenVideoElement.muted);
            }
        }
    }
    
    // Create play overlay for autoplay restrictions
    createPlayOverlay(videoElement, type) {
        const overlay = document.createElement('div');
        overlay.style.cssText = `
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.8);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 18px;
            cursor: pointer;
            z-index: 1000;
        `;
        
        const icon = type.includes('screen') ? '🖥️' : '📷';
        overlay.innerHTML = `
            <div style="text-align: center;">
                <div style="font-size: 48px; margin-bottom: 10px;">${icon}</div>
                <div>Click to Play ${type.includes('screen') ? 'Screen Share' : 'Camera'}</div>
            </div>
        `;
        
        overlay.onclick = () => {
            videoElement.play().then(() => {
                overlay.remove();
                console.log(`✅ DualVideoManager: ${type} video started after user interaction`);
            }).catch(error => {
                console.error(`❌ DualVideoManager: ${type} video play failed after click:`, error);
            });
        };
        
        const container = videoElement.parentElement;
        if (container) {
            container.style.position = 'relative';
            container.appendChild(overlay);
        }
    }
}

// Global instance
window.dualVideoManager = new DualVideoManager();

// Export for use in other scripts
window.DualVideoManager = DualVideoManager;
