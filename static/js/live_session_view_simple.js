// Simplified Live Session View - CSP Compliant
class LiveSessionView {
    constructor() {
        this.sessionId = this.getSessionId();
        this.isHost = this.getIsHost();
        this.initializeElements();
        this.initializeEventListeners();
        this.loadSessionData();
    }

    getSessionId() {
        // Extract session ID from URL or page data
        const pathParts = window.location.pathname.split('/');
        return parseInt(pathParts[pathParts.length - 2]) || 1;
    }

    getIsHost() {
        // Check if user is host based on page data
        return document.querySelector('#endBroadcastBtn') !== null;
    }

    initializeElements() {
        // Chat elements
        this.chatMessages = document.querySelector('.chat-messages');
        this.chatInput = document.querySelector('.chat-input');
        this.sendMsgBtn = document.getElementById('sendMessage');
        
        // Video elements
        this.hostVideo = document.getElementById('hostVideo');
        this.toggleMuteBtn = document.getElementById('toggleMute');
        this.toggleVideoBtn = document.getElementById('toggleVideo');
        
        // SIA elements
        this.sendLikeBtn = document.querySelector('.like-btn');
        this.sendBoostBtn = document.querySelector('.boost-btn');
        this.sendTipBtn = document.querySelector('.tip-btn');
        
        // Host controls
        this.endBroadcastBtn = document.getElementById('endBroadcastBtn');
        this.toggleCameraBtn = document.getElementById('toggleCamera');
        this.toggleMicrophoneBtn = document.getElementById('toggleMicrophone');
        this.toggleScreenShareBtn = document.getElementById('toggleScreenShare');
        this.recordSessionBtn = document.getElementById('recordSession');
        
        // Device select elements
        this.cameraSelect = document.getElementById('cameraSelect');
        this.micSelect = document.getElementById('micSelect');
        
        // Device status elements
        this.cameraIndicator = document.getElementById('cameraIndicator');
        this.cameraStatus = document.getElementById('cameraStatus');
        this.micIndicator = document.getElementById('micIndicator');
        this.micStatus = document.getElementById('micStatus');
        
        // Initialize device enumeration
        this.initializeDeviceEnumeration();
    }

    async initializeDeviceEnumeration() {
        try {
            // Get available media devices
            const devices = await navigator.mediaDevices.enumerateDevices();
            
            // Populate camera select
            if (this.cameraSelect) {
                this.cameraSelect.innerHTML = '<option value="">Select Camera</option>';
                const videoDevices = devices.filter(device => device.kind === 'videoinput');
                videoDevices.forEach((device, index) => {
                    const option = document.createElement('option');
                    option.value = device.deviceId;
                    option.text = device.label || `Camera ${index + 1}`;
                    this.cameraSelect.appendChild(option);
                });
                
                // Update camera status
                if (videoDevices.length > 0) {
                    this.updateDeviceStatus('camera', `${videoDevices.length} cameras available`, false);
                } else {
                    this.updateDeviceStatus('camera', 'No cameras found', false);
                }
            }
            
            // Populate microphone select
            if (this.micSelect) {
                this.micSelect.innerHTML = '<option value="">Select Microphone</option>';
                const audioDevices = devices.filter(device => device.kind === 'audioinput');
                audioDevices.forEach((device, index) => {
                    const option = document.createElement('option');
                    option.value = device.deviceId;
                    option.text = device.label || `Microphone ${index + 1}`;
                    this.micSelect.appendChild(option);
                });
                
                // Update microphone status
                if (audioDevices.length > 0) {
                    this.updateDeviceStatus('mic', `${audioDevices.length} microphones available`, false);
                } else {
                    this.updateDeviceStatus('mic', 'No microphones found', false);
                }
            }
            
            // Add change event listeners for device selection
            this.cameraSelect?.addEventListener('change', () => this.handleCameraChange());
            this.micSelect?.addEventListener('change', () => this.handleMicrophoneChange());
            
        } catch (error) {
            console.error('Error enumerating devices:', error);
            this.updateDeviceStatus('camera', 'Error accessing cameras', false);
            this.updateDeviceStatus('mic', 'Error accessing microphones', false);
        }
    }

    updateDeviceStatus(deviceType, status, isActive) {
        if (deviceType === 'camera') {
            if (this.cameraStatus) this.cameraStatus.textContent = status;
            if (this.cameraIndicator) {
                this.cameraIndicator.style.display = isActive ? 'inline-block' : 'none';
                this.cameraIndicator.style.background = isActive ? 'var(--live-success)' : 'var(--live-warning)';
            }
        } else if (deviceType === 'mic') {
            if (this.micStatus) this.micStatus.textContent = status;
            if (this.micIndicator) {
                this.micIndicator.style.display = isActive ? 'inline-block' : 'none';
                this.micIndicator.style.background = isActive ? 'var(--live-success)' : 'var(--live-warning)';
            }
        }
    }

    async handleCameraChange() {
        const selectedCameraId = this.cameraSelect.value;
        if (selectedCameraId) {
            try {
                // Stop current camera stream if active
                if (this.localStream) {
                    this.localStream.getVideoTracks().forEach(track => track.stop());
                }
                
                // Get new camera stream
                const constraints = {
                    video: { deviceId: { exact: selectedCameraId } },
                    audio: false
                };
                
                this.localStream = await navigator.mediaDevices.getUserMedia(constraints);
                
                // Update video element if exists
                if (this.hostVideo) {
                    this.hostVideo.srcObject = this.localStream;
                }
                
                // Update status to active
                const selectedOption = this.cameraSelect.options[this.cameraSelect.selectedIndex];
                this.updateDeviceStatus('camera', `Using: ${selectedOption.text}`, true);
                
                console.log('Camera switched to:', selectedCameraId);
            } catch (error) {
                console.error('Error switching camera:', error);
                this.updateDeviceStatus('camera', 'Error switching camera', false);
            }
        } else {
            this.updateDeviceStatus('camera', 'No camera selected', false);
        }
    }

    async handleMicrophoneChange() {
        const selectedMicId = this.micSelect.value;
        if (selectedMicId) {
            try {
                // Stop current microphone stream if active
                if (this.localStream) {
                    this.localStream.getAudioTracks().forEach(track => track.stop());
                }
                
                // Get new microphone stream
                const constraints = {
                    video: false,
                    audio: { deviceId: { exact: selectedMicId } }
                };
                
                this.localStream = await navigator.mediaDevices.getUserMedia(constraints);
                
                // Update status to active
                const selectedOption = this.micSelect.options[this.micSelect.selectedIndex];
                this.updateDeviceStatus('mic', `Using: ${selectedOption.text}`, true);
                
                console.log('Microphone switched to:', selectedMicId);
            } catch (error) {
                console.error('Error switching microphone:', error);
                this.updateDeviceStatus('mic', 'Error switching microphone', false);
            }
        } else {
            this.updateDeviceStatus('mic', 'No microphone selected', false);
        }
    }

    initializeEventListeners() {
        // Chat functionality
        this.sendMsgBtn?.addEventListener('click', () => this.sendMessage());
        this.chatInput?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.sendMessage();
        });
        
        // Video controls
        this.toggleMuteBtn?.addEventListener('click', () => this.toggleMute());
        this.toggleVideoBtn?.addEventListener('click', () => this.toggleVideo());
        
        // SIA buttons
        this.sendLikeBtn?.addEventListener('click', () => this.sendSIA('like'));
        this.sendBoostBtn?.addEventListener('click', () => this.sendSIA('boost'));
        this.sendTipBtn?.addEventListener('click', () => this.sendSIA('tip'));
        
        // Host controls
        this.endBroadcastBtn?.addEventListener('click', () => this.endBroadcast());
        this.toggleCameraBtn?.addEventListener('click', () => this.toggleCamera());
        this.toggleMicrophoneBtn?.addEventListener('click', () => this.toggleMicrophone());
        this.toggleScreenShareBtn?.addEventListener('click', () => this.toggleScreenShare());
        this.recordSessionBtn?.addEventListener('click', () => this.toggleRecording());
        
        // Emoji picker
        document.getElementById('toggleEmoji')?.addEventListener('click', () => {
            this.toggleEmojiPicker();
        });
        
        // Close emoji modal
        document.getElementById('closeEmojiPicker')?.addEventListener('click', () => {
            this.toggleEmojiPicker();
        });
        
        // Clear chat
        document.getElementById('clearChat')?.addEventListener('click', () => {
            this.clearChat();
        });
    }

    async loadSessionData() {
        try {
            const response = await fetch(`/live-session/${this.sessionId}/stats`);
            if (response.ok) {
                const data = await response.json();
                this.updateSessionStats(data);
            }
        } catch (error) {
            console.error('Error loading session data:', error);
        }
    }

    updateSessionStats(data) {
        // Update viewer count
        const viewerCountEl = document.getElementById('viewerCount');
        if (viewerCountEl && data.viewer_count !== undefined) {
            viewerCountEl.textContent = data.viewer_count;
        }
        
        // Update tip count
        const tipCountEl = document.getElementById('tipCount');
        if (tipCountEl && data.total_tips !== undefined) {
            tipCountEl.textContent = `${data.total_tips} MCCC`;
        }
        
        // Update session duration
        if (data.session_duration) {
            const durationEl = document.getElementById('sessionDuration');
            if (durationEl) {
                durationEl.textContent = data.session_duration;
            }
        }
    }

    sendMessage() {
        const message = this.chatInput?.value.trim();
        if (!message) return;
        
        // Add message to chat
        this.addChatMessage({
            username: window.currentUsername || 'Anonymous',
            message: message,
            timestamp: new Date().toLocaleTimeString(),
            type: 'user'
        });
        
        // Clear input
        if (this.chatInput) {
            this.chatInput.value = '';
        }
        
        // Send to server (simplified)
        this.sendChatToServer(message);
    }

    addChatMessage(data) {
        if (!this.chatMessages) return;
        
        const messageEl = document.createElement('div');
        const safeType = String(data.type || '').replace(/[^a-zA-Z0-9_-]/g, '');
        messageEl.className = safeType ? `chat-message ${safeType}` : 'chat-message';

        const userSpan = document.createElement('span');
        userSpan.className = 'username';
        userSpan.textContent = String(data.username ?? '');

        const timeSpan = document.createElement('span');
        timeSpan.className = 'timestamp';
        timeSpan.textContent = String(data.timestamp ?? '');

        const bodyDiv = document.createElement('div');
        bodyDiv.textContent = String(data.message ?? '');

        messageEl.appendChild(userSpan);
        messageEl.appendChild(document.createTextNode(' '));
        messageEl.appendChild(timeSpan);
        messageEl.appendChild(bodyDiv);
        
        this.chatMessages.appendChild(messageEl);
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }

    async sendChatToServer(message) {
        try {
            const response = await fetch(`/live-session/${this.sessionId}/chat`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({ message })
            });
            
            if (!response.ok) {
                console.error('Failed to send message');
            }
        } catch (error) {
            console.error('Error sending message:', error);
        }
    }

    async sendSIA(action) {
        const button = event.target;
        
        try {
            // Show animation
            this.showSIAAnimation(action);
            
            const response = await fetch(`/live-session/${this.sessionId}/sia`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({ action })
            });
            
            if (response.ok) {
                this.showNotification(`${action} sent successfully!`, 'success');
            } else {
                this.showNotification(`Failed to send ${action}`, 'error');
            }
        } catch (error) {
            console.error(`Error sending ${action}:`, error);
            this.showNotification(`Failed to send ${action}`, 'error');
        }
    }

    showSIAAnimation(action) {
        const animationEl = document.createElement('div');
        animationEl.className = `sia-animation ${action}`;
        
        if (action === 'like') {
            animationEl.innerHTML = '❤️';
        } else if (action === 'boost') {
            animationEl.innerHTML = '🔥';
        } else if (action === 'tip') {
            animationEl.innerHTML = '🎁';
        }
        
        document.body.appendChild(animationEl);
        setTimeout(() => animationEl.remove(), 2000);
    }

    toggleMute() {
        if (this.hostVideo) {
            this.hostVideo.muted = !this.hostVideo.muted;
            this.toggleMuteBtn.textContent = this.hostVideo.muted ? '🔇' : '🔊';
            this.toggleMuteBtn.classList.toggle('muted', this.hostVideo.muted);
        }
    }

    toggleVideo() {
        if (this.hostVideo) {
            if (this.hostVideo.paused) {
                this.hostVideo.play();
                this.toggleVideoBtn.textContent = '📹';
            } else {
                this.hostVideo.pause();
                this.toggleVideoBtn.textContent = '⏹️';
            }
        }
    }

    async endBroadcast() {
        if (!confirm('Are you sure you want to end this broadcast?')) return;
        
        try {
            const response = await fetch(`/live_session/${this.sessionId}/end-broadcast`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                }
            });
            
            if (response.ok) {
                this.showNotification('Broadcast ended successfully', 'success');
                setTimeout(() => {
                    window.location.href = '/live-session/discovery';
                }, 2000);
            } else {
                this.showNotification('Failed to end broadcast', 'error');
            }
        } catch (error) {
            console.error('Error ending broadcast:', error);
            this.showNotification('Error ending broadcast', 'error');
        }
    }

    toggleCamera() {
        // Enhanced CSP-compliant camera message
        this.showCSPRestrictionMessage('Camera', [
            'Camera access requires browser permissions that are restricted by Content Security Policy',
            'Alternative options:',
            '• Use external webcam software',
            '• Request admin to enable camera permissions',
            '• Enable camera access in browser settings for this site'
        ], 'info');
    }

    toggleMicrophone() {
        // Enhanced CSP-compliant microphone message
        this.showCSPRestrictionMessage('Microphone', [
            'Microphone access requires browser permissions that are restricted by Content Security Policy',
            'Alternative options:',
            '• Use external audio recording software',
            '• Request admin to enable microphone permissions',
            '• Enable microphone access in browser settings for this site'
        ], 'info');
    }

    toggleScreenShare() {
        // Enhanced CSP-compliant screen share message
        this.showCSPRestrictionMessage('Screen Sharing', [
            'Screen sharing requires browser permissions that are restricted by Content Security Policy',
            'Alternative options:',
            '• Use OBS Studio to stream your screen',
            '• Share links in chat for viewers to open',
            '• Enable screen sharing in browser settings for this site'
        ], 'info');
    }

    toggleRecording() {
        // Enhanced CSP-compliant recording message
        this.showCSPRestrictionMessage('Recording', [
            'Recording requires browser permissions that are restricted by Content Security Policy',
            'Alternative options:',
            '• Use external recording software (OBS, Bandicam)',
            '• Request admin to enable recording permissions',
            '• Take screenshots using your device shortcuts'
        ], 'info');
    }

    toggleEmojiPicker() {
        const modal = document.getElementById('emojiPicker');
        if (modal) {
            modal.style.display = modal.style.display === 'block' ? 'none' : 'block';
        }
    }

    clearChat() {
        if (confirm('Clear all chat messages?')) {
            if (this.chatMessages) {
                this.chatMessages.innerHTML = '';
            }
            this.showNotification('Chat cleared', 'success');
        }
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'notificationSlideOut 0.3s ease';
            setTimeout(() => {
                notification.remove();
            }, 300);
        }, 3000);
    }

    showCSPRestrictionMessage(feature, alternatives, type = 'info') {
        const modal = document.createElement('div');
        modal.className = 'csp-restriction-modal';
        modal.innerHTML = `
            <div class="csp-modal-content">
                <div class="csp-modal-header">
                    <h3>🔒 ${feature} Restricted</h3>
                    <button class="csp-modal-close">&times;</button>
                </div>
                <div class="csp-modal-body">
                    <div class="csp-message">
                        <p><strong>Content Security Policy Restriction</strong></p>
                        <p>${alternatives[0]}</p>
                    </div>
                    <div class="csp-alternatives">
                        <h4>${alternatives[1]}</h4>
                        <ul>
                            ${alternatives.slice(2).map(alt => `<li>${alt}</li>`).join('')}
                        </ul>
                    </div>
                    <div class="csp-actions">
                        <button class="csp-btn csp-btn-primary">Got it</button>
                        <button class="csp-btn csp-btn-secondary">Learn More</button>
                    </div>
                </div>
            </div>
        `;
        
        // Add modal styles
        const style = document.createElement('style');
        style.textContent = `
            .csp-restriction-modal {
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0, 0, 0, 0.8);
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 10000;
                animation: modalFadeIn 0.3s ease;
            }
            .csp-modal-content {
                background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
                border: 1px solid rgba(255, 107, 53, 0.3);
                border-radius: 15px;
                max-width: 500px;
                width: 90%;
                max-height: 80vh;
                overflow-y: auto;
                box-shadow: 0 20px 40px rgba(0, 0, 0, 0.3);
            }
            .csp-modal-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 1.5rem;
                border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            }
            .csp-modal-header h3 {
                color: #FF6B35;
                margin: 0;
                font-size: 1.3rem;
            }
            .csp-modal-close {
                background: none;
                border: none;
                color: #fff;
                font-size: 1.5rem;
                cursor: pointer;
                padding: 0.5rem;
                border-radius: 5px;
                transition: background 0.3s ease;
            }
            .csp-modal-close:hover {
                background: rgba(255, 107, 53, 0.2);
            }
            .csp-modal-body {
                padding: 1.5rem;
            }
            .csp-message {
                margin-bottom: 1.5rem;
                color: #f8f9fa;
                line-height: 1.6;
            }
            .csp-alternatives h4 {
                color: #FF6B35;
                margin-bottom: 1rem;
                font-size: 1.1rem;
            }
            .csp-alternatives ul {
                list-style: none;
                padding: 0;
                margin: 0;
            }
            .csp-alternatives li {
                color: #f8f9fa;
                padding: 0.5rem 0;
                padding-left: 1.5rem;
                position: relative;
            }
            .csp-alternatives li:before {
                content: "•";
                color: #FF6B35;
                position: absolute;
                left: 0;
                font-weight: bold;
            }
            .csp-actions {
                display: flex;
                gap: 1rem;
                margin-top: 2rem;
            }
            .csp-btn {
                padding: 0.75rem 1.5rem;
                border: none;
                border-radius: 8px;
                cursor: pointer;
                font-weight: 600;
                transition: all 0.3s ease;
                flex: 1;
            }
            .csp-btn-primary {
                background: linear-gradient(135deg, #FF6B35, #F7931E);
                color: white;
            }
            .csp-btn-primary:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 15px rgba(255, 107, 53, 0.3);
            }
            .csp-btn-secondary {
                background: rgba(255, 255, 255, 0.1);
                color: #f8f9fa;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
            .csp-btn-secondary:hover {
                background: rgba(255, 255, 255, 0.2);
            }
            @keyframes modalFadeIn {
                from { opacity: 0; }
                to { opacity: 1; }
            }
            @keyframes modalFadeOut {
                from { opacity: 1; }
                to { opacity: 0; }
            }
        `;
        document.head.appendChild(style);
        
        document.body.appendChild(modal);
        
        // Event listeners
        const closeBtn = modal.querySelector('.csp-modal-close');
        const gotItBtn = modal.querySelector('.csp-btn-primary');
        const learnMoreBtn = modal.querySelector('.csp-btn-secondary');
        
        const closeModal = () => {
            modal.style.animation = 'modalFadeOut 0.3s ease';
            setTimeout(() => {
                modal.remove();
                style.remove();
            }, 300);
        };
        
        closeBtn.addEventListener('click', closeModal);
        gotItBtn.addEventListener('click', closeModal);
        learnMoreBtn.addEventListener('click', () => {
            window.open('https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP', '_blank');
        });
        
        // Close on background click
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                closeModal();
            }
        });
    }

    getCsrfToken() {
        const token = document.querySelector('meta[name="csrf-token"]');
        return token ? token.getAttribute('content') : '';
    }
}
