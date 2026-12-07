// Live Session View - WebRTC, Chat, and Real-time Features

class LiveSessionView {
    constructor() {
        this.sessionId = window.location.pathname.split('/').pop();
        this.socket = null;
        this.localStream = null;
        this.peers = {};
        this.isHost = false;
        this.isBroadcasting = false;
        this.viewerCount = 0;
        this.startTime = Date.now();
        
        this.initializeElements();
        this.initializeSocket();
        this.initializeWebRTC();
        this.initializeChat();
        this.initializeBroadcastControls();
        this.startSessionTimer();
    }
    
    initializeElements() {
        // Video elements
        this.hostVideo = document.getElementById('hostVideo');
        this.screenShareVideo = document.getElementById('screenShareVideo');
        this.screenShareContainer = document.getElementById('screenShareContainer');
        
        // Control elements
        this.toggleMuteBtn = document.getElementById('toggleMute');
        this.toggleVideoBtn = document.getElementById('toggleVideo');
        this.toggleCameraBtn = document.getElementById('toggleCamera');
        this.toggleMicrophoneBtn = document.getElementById('toggleMicrophone');
        this.toggleScreenShareBtn = document.getElementById('toggleScreenShare');
        this.toggleBroadcastBtn = document.getElementById('toggleBroadcast');
        this.recordSessionBtn = document.getElementById('recordSession');
        
        // Chat elements
        this.chatMessages = document.getElementById('chatMessages');
        this.chatInput = document.getElementById('chatInput');
        this.sendMessageBtn = document.getElementById('sendMessage');
        this.participantsList = document.getElementById('participantsList');
        
        // Info elements
        this.viewerCountEl = document.getElementById('viewerCount');
        this.sessionDurationEl = document.getElementById('sessionDuration');
        this.qualityIndicatorEl = document.getElementById('qualityIndicator');
        this.currentTrackEl = document.getElementById('currentTrack');
        this.tipCountEl = document.getElementById('tipCount');
        
        // Device selects
        this.cameraSelect = document.getElementById('cameraSelect');
        this.micSelect = document.getElementById('micSelect');
    }
    
    initializeSocket() {
        this.socket = io({
            auth: {
                token: document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
            }
        });
        
        this.socket.on('connect', () => {
            console.log('Connected to live session server');
            this.joinSession();
        });
        
        this.socket.on('viewer-joined', (data) => {
            this.handleViewerJoined(data);
        });
        
        this.socket.on('viewer-left', (data) => {
            this.handleViewerLeft(data);
        });
        
        this.socket.on('chat-message', (data) => {
            this.displayChatMessage(data);
        });
        
        this.socket.on('session-ended', () => {
            this.handleSessionEnded();
        });
        
        this.socket.on('gift-sent', (data) => {
            this.handleGiftReceived(data);
        });
        
        this.socket.on('viewer-count', (count) => {
            this.updateViewerCount(count);
        });
    }
    
    async initializeWebRTC() {
        try {
            // Get user media
            this.localStream = await navigator.mediaDevices.getUserMedia({
                video: true,
                audio: true
            });
            
            // Display local video
            if (this.hostVideo) {
                this.hostVideo.srcObject = this.localStream;
            }
            
            // Populate device lists
            await this.populateDeviceLists();
            
        } catch (error) {
            console.error('Error accessing media devices:', error);
            this.showNotification('Unable to access camera/microphone', 'error');
        }
    }
    
    async populateDeviceLists() {
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            
            const videoDevices = devices.filter(device => device.kind === 'videoinput');
            const audioDevices = devices.filter(device => device.kind === 'audioinput');
            
            // Populate camera select
            videoDevices.forEach(device => {
                const option = document.createElement('option');
                option.value = device.deviceId;
                option.text = device.label || `Camera ${this.cameraSelect.length + 1}`;
                this.cameraSelect.appendChild(option);
            });
            
            // Populate microphone select
            audioDevices.forEach(device => {
                const option = document.createElement('option');
                option.value = device.deviceId;
                option.text = device.label || `Microphone ${this.micSelect.length + 1}`;
                this.micSelect.appendChild(option);
            });
            
        } catch (error) {
            console.error('Error enumerating devices:', error);
        }
    }
    
    initializeChat() {
        // Send message
        this.sendMessageBtn?.addEventListener('click', () => this.sendMessage());
        this.chatInput?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.sendMessage();
            }
        });
        
        // Emoji picker
        document.getElementById('toggleEmoji')?.addEventListener('click', () => {
            this.toggleEmojiPicker();
        });
        
        // Gift modal
        document.getElementById('toggleGift')?.addEventListener('click', () => {
            this.toggleGiftModal();
        });
        
        // Clear chat
        document.getElementById('clearChat')?.addEventListener('click', () => {
            this.clearChat();
        });
        
        this.initializeEmojiPicker();
        this.initializeGiftModal();
    }
    
    initializeBroadcastControls() {
        // Camera toggle
        this.toggleCameraBtn?.addEventListener('click', () => {
            this.toggleCamera();
        });
        
        // Microphone toggle
        this.toggleMicrophoneBtn?.addEventListener('click', () => {
            this.toggleMicrophone();
        });
        
        // Screen share
        this.toggleScreenShareBtn?.addEventListener('click', () => {
            this.toggleScreenShare();
        });
        
        // End broadcast
        this.toggleBroadcastBtn?.addEventListener('click', () => {
            this.endBroadcast();
        });
        
        // Record session
        this.recordSessionBtn?.addEventListener('click', () => {
            this.toggleRecording();
        });
        
        // Video controls
        this.toggleMuteBtn?.addEventListener('click', () => {
            this.toggleMute();
        });
        
        this.toggleVideoBtn?.addEventListener('click', () => {
            this.toggleVideo();
        });
        
        // Fullscreen
        document.getElementById('toggleFullscreen')?.addEventListener('click', () => {
            this.toggleFullscreen();
        });
        
        // Share session
        document.getElementById('shareSession')?.addEventListener('click', () => {
            this.shareSession();
        });
        
        // Device changes
        this.cameraSelect?.addEventListener('change', () => {
            this.switchCamera();
        });
        
        this.micSelect?.addEventListener('change', () => {
            this.switchMicrophone();
        });
    }
    
    joinSession() {
        this.socket.emit('join-session', {
            sessionId: this.sessionId,
            userId: this.getCurrentUserId()
        });
    }
    
    async toggleCamera() {
        if (this.localStream) {
            const videoTrack = this.localStream.getVideoTracks()[0];
            if (videoTrack) {
                videoTrack.enabled = !videoTrack.enabled;
                this.toggleCameraBtn.textContent = videoTrack.enabled ? '📹 Stop Camera' : '📹 Start Camera';
                this.toggleCameraBtn.className = videoTrack.enabled ? 'btn btn-danger' : 'btn btn-success';
                
                this.socket.emit('camera-toggled', {
                    sessionId: this.sessionId,
                    enabled: videoTrack.enabled
                });
            }
        }
    }
    
    async toggleMicrophone() {
        if (this.localStream) {
            const audioTrack = this.localStream.getAudioTracks()[0];
            if (audioTrack) {
                audioTrack.enabled = !audioTrack.enabled;
                this.toggleMicrophoneBtn.textContent = audioTrack.enabled ? '🎤 Mute Mic' : '🎤 Unmute Mic';
                this.toggleMicrophoneBtn.className = audioTrack.enabled ? 'btn btn-warning' : 'btn btn-success';
                
                this.socket.emit('microphone-toggled', {
                    sessionId: this.sessionId,
                    enabled: audioTrack.enabled
                });
            }
        }
    }
    
    async toggleScreenShare() {
        try {
            if (this.screenShareVideo.srcObject) {
                // Stop screen share
                this.screenShareVideo.srcObject.getTracks().forEach(track => track.stop());
                this.screenShareVideo.srcObject = null;
                this.screenShareContainer.style.display = 'none';
                this.toggleScreenShareBtn.textContent = '🖥️ Share Screen';
                this.toggleScreenShareBtn.className = 'btn btn-info';
            } else {
                // Start screen share
                const screenStream = await navigator.mediaDevices.getDisplayMedia({
                    video: true,
                    audio: true
                });
                
                this.screenShareVideo.srcObject = screenStream;
                this.screenShareContainer.style.display = 'block';
                this.toggleScreenShareBtn.textContent = '🖥️ Stop Sharing';
                this.toggleScreenShareBtn.className = 'btn btn-danger';
                
                // Handle screen share end
                screenStream.getVideoTracks()[0].addEventListener('ended', () => {
                    this.toggleScreenShare();
                });
            }
        } catch (error) {
            console.error('Error toggling screen share:', error);
            this.showNotification('Unable to share screen', 'error');
        }
    }
    
    toggleMute() {
        if (this.hostVideo) {
            this.hostVideo.muted = !this.hostVideo.muted;
            this.toggleMuteBtn.textContent = this.hostVideo.muted ? '🔇' : '🔊';
            this.toggleMuteBtn.classList.toggle('muted');
        }
    }
    
    toggleVideo() {
        if (this.hostVideo) {
            this.hostVideo.style.display = this.hostVideo.style.display === 'none' ? 'block' : 'none';
            this.toggleVideoBtn.textContent = this.hostVideo.style.display === 'none' ? '📹' : '🖼️';
        }
    }
    
    toggleFullscreen() {
        const videoContainer = document.querySelector('.video-container');
        if (!document.fullscreenElement) {
            videoContainer.requestFullscreen();
        } else {
            document.exitFullscreen();
        }
    }
    
    shareSession() {
        const shareUrl = window.location.href;
        if (navigator.share) {
            navigator.share({
                title: 'Join my live session!',
                text: 'Come watch me live on MusicChain',
                url: shareUrl
            });
        } else {
            navigator.clipboard.writeText(shareUrl);
            this.showNotification('Session link copied to clipboard!', 'success');
        }
    }
    
    async switchCamera() {
        const deviceId = this.cameraSelect.value;
        if (deviceId && this.localStream) {
            try {
                const newStream = await navigator.mediaDevices.getUserMedia({
                    video: { deviceId: { exact: deviceId } },
                    audio: this.localStream.getAudioTracks()[0]?.getSettings()
                });
                
                // Replace video track
                const videoTrack = newStream.getVideoTracks()[0];
                const sender = this.localStream.getVideoTracks()[0];
                
                if (this.localStream) {
                    this.localStream.removeTrack(sender);
                    this.localStream.addTrack(videoTrack);
                }
                
                this.hostVideo.srcObject = newStream;
                this.localStream = newStream;
                
            } catch (error) {
                console.error('Error switching camera:', error);
            }
        }
    }
    
    async switchMicrophone() {
        const deviceId = this.micSelect.value;
        if (deviceId && this.localStream) {
            try {
                const newStream = await navigator.mediaDevices.getUserMedia({
                    video: this.localStream.getVideoTracks()[0]?.getSettings(),
                    audio: { deviceId: { exact: deviceId } }
                });
                
                // Replace audio track
                const audioTrack = newStream.getAudioTracks()[0];
                const sender = this.localStream.getAudioTracks()[0];
                
                if (this.localStream) {
                    this.localStream.removeTrack(sender);
                    this.localStream.addTrack(audioTrack);
                }
                
                this.localStream = newStream;
                
            } catch (error) {
                console.error('Error switching microphone:', error);
            }
        }
    }
    
    sendMessage() {
        const message = this.chatInput.value.trim();
        if (message) {
            this.socket.emit('chat-message', {
                sessionId: this.sessionId,
                message: message,
                timestamp: new Date().toISOString()
            });
            
            this.chatInput.value = '';
        }
    }
    
    displayChatMessage(data) {
        const messageEl = document.createElement('div');
        messageEl.className = `chat-message ${data.isHost ? 'host' : ''} ${data.isSystem ? 'system' : ''}`;
        
        const timestamp = new Date(data.timestamp).toLocaleTimeString();
        
        if (data.isSystem) {
            messageEl.innerHTML = `
                <span class="message-content">${data.message}</span>
                <span class="timestamp">${timestamp}</span>
            `;
        } else {
            messageEl.innerHTML = `
                <span class="username">${data.username}:</span>
                <span class="message-content">${data.message}</span>
                <span class="timestamp">${timestamp}</span>
            `;
        }
        
        this.chatMessages.appendChild(messageEl);
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    handleViewerJoined(data) {
        this.displayChatMessage({
            username: data.username,
            message: `joined the session`,
            isSystem: true,
            timestamp: new Date().toISOString()
        });
        
        this.addParticipant(data);
        this.updateViewerCount(data.viewerCount);
    }
    
    handleViewerLeft(data) {
        this.displayChatMessage({
            username: data.username,
            message: `left the session`,
            isSystem: true,
            timestamp: new Date().toISOString()
        });
        
        this.removeParticipant(data.userId);
        this.updateViewerCount(data.viewerCount);
    }
    
    addParticipant(data) {
        const participantEl = document.createElement('div');
        participantEl.className = 'participant';
        participantEl.id = `participant-${data.userId}`;
        participantEl.innerHTML = `
            <div class="participant-avatar">${data.username.charAt(0).toUpperCase()}</div>
            <div class="participant-name">${data.username}</div>
            <div class="participant-status"></div>
        `;
        
        this.participantsList.appendChild(participantEl);
        document.getElementById('participantCount').textContent = this.participantsList.children.length;
    }
    
    removeParticipant(userId) {
        const participantEl = document.getElementById(`participant-${userId}`);
        if (participantEl) {
            participantEl.remove();
            document.getElementById('participantCount').textContent = this.participantsList.children.length;
        }
    }
    
    updateViewerCount(count) {
        this.viewerCount = count;
        this.viewerCountEl.textContent = count;
    }
    
    startSessionTimer() {
        setInterval(() => {
            const duration = Date.now() - this.startTime;
            const hours = Math.floor(duration / 3600000);
            const minutes = Math.floor((duration % 3600000) / 60000);
            const seconds = Math.floor((duration % 60000) / 1000);
            
            this.sessionDurationEl.textContent = 
                `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
        }, 1000);
    }
    
    initializeEmojiPicker() {
        const emojis = ['😀', '😃', '😄', '😁', '😆', '😅', '😂', '🤣', '😊', '😇', '🙂', '🙃', '😉', '😌', '😍', '🥰', '😘', '😗', '😙', '😚', '😋', '😛', '😝', '😜', '🤪', '🤨', '🧐', '🤓', '😎', '🤩', '🥳', '😏', '😒', '😞', '😔', '😟', '😕', '🙁', '☹️', '😣', '😖', '😫', '😩', '🥺', '😢', '😭', '😤', '😠', '😡', '🤬', '🤯', '😳', '🥵', '🥶', '😱', '😨', '😰', '😥', '😓', '🤗', '🤔', '🤭', '🤫', '🤥', '😶', '😐', '😑', '😬', '🙄', '😯', '😦', '😧', '😮', '😲', '🥱', '😴', '🤤', '😪', '😵', '🤐', '🥴', '🤢', '🤮', '🤧', '😷', '🤒', '🤕', '🤑', '🤠', '😈', '👿', '👹', '👺', '🤡', '💩', '👻', '💀', '☠️', '👽', '👾', '🤖', '🎃', '😺', '😸', '😹', '😻', '😼', '😽', '🙀', '😿', '😾', '👋', '🤚', '🖐️', '✋', '🖖', '👌', '🤌', '🤏', '✌️', '🤞', '🤟', '🤘', '🤙', '👈', '👉', '👆', '🖕', '👇', '☝️', '👍', '👎', '✊', '👊', '🤛', '🤜', '👏', '🙌', '👐', '🤲', '🙏', '✍️', '💅', '🤳', '💪', '🦾', '🦿', '🦵', '🦶', '👂', '🦻', '👃', '👶', '👦', '👧', '👱', '👨', '🧔', '👩', '👱‍♀️', '👨‍🦰', '👨‍🦱', '👨‍🦳', '👨‍🦲', '👩‍🦰', '👩‍🦱', '👩‍🦳', '👩‍🦲', '👱‍♂️', '👱‍♀️', '🧓', '👴', '👵', '🙍‍♂️', '🙍‍♀️', '🙎‍♂️', '🙎‍♀️', '🙅‍♂️', '🙅‍♀️', '🙆‍♂️', '🙆‍♀️', '💁‍♂️', '💁‍♀️', '🙋‍♂️', '🙋‍♀️', '🧏‍♂️', '🧏‍♀️', '🙇‍♂️', '🙇‍♀️', '🤦‍♂️', '🤦‍♀️', '🤷‍♂️', '🤷‍♀️', '🙅', '🙆', '💁', '🙋', '🧏', '🙇', '🤦', '🤷', '👨‍⚕️', '👩‍⚕️', '👨‍🎓', '👩‍🎓', '👨‍🏫', '👩‍🏫', '👨‍⚖️', '👩‍⚖️', '👨‍🌾', '👩‍🌾', '👨‍🍳', '👩‍🍳', '👨‍🔧', '👩‍🔧', '👨‍🏭', '👩‍🏭', '👨‍💼', '👩‍💼', '👨‍🔬', '👩‍🔬', '👨‍💻', '👩‍💻', '👨‍🎤', '👩‍🎤', '👨‍🎨', '👩‍🎨', '👨‍✈️', '👩‍✈️', '👨‍🚀', '👩‍🚀', '👨‍🚒', '👩‍🚒', '👮‍♂️', '👮‍♀️', '👯‍♂️', '👯‍♀️', '👰‍♂️', '👰‍♀️', '🤰', '🤱', '👨‍🍼', '👩‍🍼', '👨‍👩‍👧‍👦', '👨‍👩‍👦‍👦', '👨‍👩‍👧‍👧', '👩‍👩‍👦‍👦', '👩‍👩‍👧‍👧', '👨‍👨‍👦‍👦', '👨‍👨‍👧‍👧', '👩‍👦', '👩‍👧', '👨‍👦', '👨‍👧', '🧑‍🤝‍🧑', '👭', '👬', '👫', '🙆', '🙅', '🙋', '🙎', '🙍', '💏', '💑', '👪', '👫', '👬', '👭'];
        
        const emojiGrid = document.querySelector('.emoji-grid');
        emojis.forEach(emoji => {
            const emojiEl = document.createElement('div');
            emojiEl.className = 'emoji-item';
            emojiEl.textContent = emoji;
            emojiEl.addEventListener('click', () => {
                this.insertEmoji(emoji);
                this.toggleEmojiPicker();
            });
            emojiGrid.appendChild(emojiEl);
        });
    }
    
    initializeGiftModal() {
        const giftOptions = document.querySelectorAll('.gift-option');
        giftOptions.forEach(option => {
            option.addEventListener('click', () => {
                giftOptions.forEach(opt => opt.classList.remove('selected'));
                option.classList.add('selected');
            });
        });
        
        document.getElementById('sendGift')?.addEventListener('click', () => {
            this.sendGift();
        });
    }
    
    insertEmoji(emoji) {
        this.chatInput.value += emoji;
        this.chatInput.focus();
    }
    
    sendGift() {
        const selectedOption = document.querySelector('.gift-option.selected');
        if (selectedOption) {
            const amount = selectedOption.dataset.amount;
            const currency = selectedOption.dataset.currency;
            
            fetch(`/live-session/${this.sessionId}/send-gift`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
                },
                body: JSON.stringify({
                    amount: amount,
                    currency: currency
                })
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    this.showNotification(`Gift sent! ${amount} ${currency.toUpperCase()}`, 'success');
                    this.toggleGiftModal();
                } else {
                    this.showNotification('Failed to send gift: ' + data.error, 'error');
                }
            })
            .catch(error => {
                console.error('Error sending gift:', error);
                this.showNotification('Failed to send gift', 'error');
            });
        }
    }
    
    handleGiftReceived(data) {
        this.displayChatMessage({
            username: data.sender,
            message: `sent a gift of ${data.amount} ${data.currency.toUpperCase()}! 🎁`,
            isSystem: true,
            timestamp: new Date().toISOString()
        });
        
        // Update tip count
        const currentTips = parseFloat(this.tipCountEl.textContent) || 0;
        this.tipCountEl.textContent = `${(currentTips + parseFloat(data.amount)).toFixed(3)} MCCC`;
        
        // Show gift animation
        this.showGiftAnimation(data);
    }
    
    showGiftAnimation(data) {
        // Create floating gift animation
        const giftEl = document.createElement('div');
        giftEl.className = 'gift-animation';
        giftEl.innerHTML = '🎁';
        giftEl.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            font-size: 4rem;
            animation: giftFloat 3s ease-out forwards;
            z-index: 1000;
        `;
        
        document.body.appendChild(giftEl);
        
        setTimeout(() => {
            giftEl.remove();
        }, 3000);
    }
    
    toggleEmojiPicker() {
        const modal = document.getElementById('emojiPicker');
        modal.style.display = modal.style.display === 'none' ? 'flex' : 'none';
    }
    
    toggleGiftModal() {
        const modal = document.getElementById('giftModal');
        modal.style.display = modal.style.display === 'none' ? 'flex' : 'none';
    }
    
    clearChat() {
        if (confirm('Clear all chat messages?')) {
            this.chatMessages.innerHTML = '';
            this.showNotification('Chat cleared', 'success');
        }
    }
    
    async endBroadcast() {
        if (confirm('Are you sure you want to end this live session?')) {
            try {
                const response = await fetch(`/live-session/${this.sessionId}/end`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.getAttribute('content')
                    }
                });
                
                if (response.ok) {
                    this.showNotification('Live session ended', 'success');
                    setTimeout(() => {
                        window.location.href = '/live_session_manage';
                    }, 2000);
                } else {
                    this.showNotification('Failed to end session', 'error');
                }
            } catch (error) {
                console.error('Error ending session:', error);
                this.showNotification('Failed to end session', 'error');
            }
        }
    }
    
    handleSessionEnded() {
        this.showNotification('This live session has ended', 'info');
        setTimeout(() => {
            window.location.href = '/live_session_discovery';
        }, 3000);
    }
    
    getCurrentUserId() {
        // This should be available from the template context
        return window.currentUserId || 'anonymous';
    }
    
    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            padding: 15px 20px;
            border-radius: 8px;
            color: white;
            font-weight: bold;
            z-index: 1000;
            animation: slideIn 0.3s ease;
        `;
        
        switch (type) {
            case 'success':
                notification.style.background = '#28a745';
                break;
            case 'error':
                notification.style.background = '#dc3545';
                break;
            case 'warning':
                notification.style.background = '#ffc107';
                notification.style.color = '#212529';
                break;
            default:
                notification.style.background = '#17a2b8';
        }
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => {
                notification.remove();
            }, 300);
        }, 3000);
    }
    
    async toggleRecording() {
        if (!this.mediaRecorder) {
            try {
                const stream = this.hostVideo.srcObject || this.localStream;
                this.mediaRecorder = new MediaRecorder(stream);
                this.recordedChunks = [];
                
                this.mediaRecorder.ondataavailable = (event) => {
                    if (event.data.size > 0) {
                        this.recordedChunks.push(event.data);
                    }
                };
                
                this.mediaRecorder.onstop = () => {
                    const blob = new Blob(this.recordedChunks, { type: 'video/webm' });
                    this.saveRecording(blob);
                };
                
                this.mediaRecorder.start();
                this.recordSessionBtn.textContent = '⏹️ Stop Recording';
                this.recordSessionBtn.className = 'btn btn-danger';
                this.showNotification('Recording started', 'success');
                
            } catch (error) {
                console.error('Error starting recording:', error);
                this.showNotification('Failed to start recording', 'error');
            }
        } else {
            this.mediaRecorder.stop();
            this.mediaRecorder = null;
            this.recordSessionBtn.textContent = '⏺️ Record';
            this.recordSessionBtn.className = 'btn btn-warning';
            this.showNotification('Recording stopped', 'info');
        }
    }
    
    saveRecording(blob) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `live-session-${this.sessionId}-${Date.now()}.webm`;
        a.click();
        URL.revokeObjectURL(url);
    }
}

// Add CSS animations
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
    
    @keyframes giftFloat {
        0% {
            transform: translate(-50%, -50%) scale(0.5);
            opacity: 0;
        }
        50% {
            transform: translate(-50%, -50%) scale(1.2);
            opacity: 1;
        }
        100% {
            transform: translate(-50%, -150%) scale(1);
            opacity: 0;
        }
    }
`;
document.head.appendChild(style);

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.liveSessionView = new LiveSessionView();
});
