/**
 * Audio Mixer Manager
 * Handles audio source selection between camera, screen share, and other audio
 * Ensures only one audio source is active at a time
 */

class AudioMixerManager {
    constructor() {
        this.audioSources = new Map(); // sourceId -> MediaStream
        this.activeAudioSource = null; // Currently selected audio source
        this.audioElements = new Map(); // sourceId -> HTMLAudioElement
        this.gainNodes = new Map(); // sourceId -> GainNode
        this.audioContext = null;
        
        // Audio source types
        this.AUDIO_TYPES = {
            CAMERA: 'camera',
            SCREEN_SHARE: 'screen_share',
            OTHER: 'other'
        };
        
        // DOM elements
        this.audioSelector = null;
        this.volumeSlider = null;
        this.muteButton = null;
        
        console.log('🎵 AudioMixerManager initialized');
    }

    // Initialize audio context and UI
    initialize() {
        try {
            // Create audio context
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)();
            
            // Setup UI controls
            this.setupAudioControls();
            
            console.log('🎵 Audio mixer initialized successfully');
        } catch (error) {
            console.error('❌ Failed to initialize audio mixer:', error);
        }
    }

    // Setup audio control UI
    setupAudioControls() {
        // Create audio selector if it doesn't exist
        let audioControls = document.getElementById('audioMixerControls');
        if (!audioControls) {
            audioControls = this.createAudioControlsUI();
        }
        
        this.audioSelector = audioControls.querySelector('#audioSourceSelector');
        this.volumeSlider = audioControls.querySelector('#audioVolumeSlider');
        this.muteButton = audioControls.querySelector('#audioMuteButton');
        
        // Setup event listeners
        if (this.audioSelector) {
            this.audioSelector.addEventListener('change', (e) => {
                this.switchAudioSource(e.target.value);
            });
        }
        
        if (this.volumeSlider) {
            this.volumeSlider.addEventListener('input', (e) => {
                this.setVolume(e.target.value / 100);
            });
        }
        
        if (this.muteButton) {
            this.muteButton.addEventListener('click', () => {
                this.toggleMute();
            });
        }
    }

    // Create audio controls UI
    createAudioControlsUI() {
        const container = document.createElement('div');
        container.id = 'audioMixerControls';
        container.className = 'audio-mixer-controls';
        container.innerHTML = `
            <div class="audio-mixer-header">
                <h4>🎵 Audio Mixer</h4>
                <div class="audio-status" id="audioStatus">No audio source</div>
            </div>
            
            <div class="audio-source-selector">
                <label for="audioSourceSelector">Audio Source:</label>
                <select id="audioSourceSelector" class="audio-selector">
                    <option value="">None</option>
                    <option value="camera">📹 Camera Microphone</option>
                    <option value="screen_share">🖥️ Screen Share Audio</option>
                    <option value="other">🎵 Other Audio</option>
                </select>
            </div>
            
            <div class="audio-controls">
                <div class="volume-control">
                    <label for="audioVolumeSlider">Volume:</label>
                    <input type="range" id="audioVolumeSlider" min="0" max="100" value="100">
                    <span id="volumeValue">100%</span>
                </div>
                
                <button id="audioMuteButton" class="btn btn-secondary">
                    🔊 Unmute
                </button>
            </div>
            
            <div class="audio-level-indicator">
                <div class="audio-level-bar">
                    <div id="audioLevelBar" class="audio-level-fill"></div>
                </div>
            </div>
        `;
        
        // Add to broadcast controls section
        const broadcastControls = document.querySelector('.broadcast-controls');
        if (broadcastControls) {
            broadcastControls.appendChild(container);
        }
        
        return container;
    }

    // Add audio source
    addAudioSource(sourceType, stream) {
        if (!stream || !stream.getAudioTracks().length) {
            console.warn(`⚠️ No audio tracks in ${sourceType} stream`);
            return false;
        }
        
        try {
            // Create gain node for volume control
            const source = this.audioContext.createMediaStreamSource(stream);
            const gainNode = this.audioContext.createGain();
            const destination = this.audioContext.createMediaStreamDestination();
            
            source.connect(gainNode);
            gainNode.connect(destination);
            
            // Store audio source
            this.audioSources.set(sourceType, {
                stream: stream,
                source: source,
                gainNode: gainNode,
                destination: destination,
                active: false
            });
            
            // Create audio element for playback
            const audioElement = document.createElement('audio');
            audioElement.autoplay = true;
            audioElement.muted = false; // We control mute via gain node
            audioElement.srcObject = destination.stream;
            audioElement.style.display = 'none';
            document.body.appendChild(audioElement);
            
            this.audioElements.set(sourceType, audioElement);
            this.gainNodes.set(sourceType, gainNode);
            
            // Update UI
            this.updateAudioSourceOptions();
            
            console.log(`🎵 Added audio source: ${sourceType}`);
            
            // If this is the first audio source, auto-select it
            if (this.audioSources.size === 1) {
                this.switchAudioSource(sourceType);
            }
            
            return true;
        } catch (error) {
            console.error(`❌ Failed to add audio source ${sourceType}:`, error);
            return false;
        }
    }

    // Remove audio source
    removeAudioSource(sourceType) {
        const audioSource = this.audioSources.get(sourceType);
        if (!audioSource) return;
        
        // Stop the stream
        if (audioSource.stream) {
            audioSource.stream.getTracks().forEach(track => track.stop());
        }
        
        // Disconnect audio nodes
        if (audioSource.source) {
            audioSource.source.disconnect();
        }
        if (audioSource.gainNode) {
            audioSource.gainNode.disconnect();
        }
        
        // Remove audio element
        const audioElement = this.audioElements.get(sourceType);
        if (audioElement) {
            audioElement.remove();
        }
        
        // Clean up maps
        this.audioSources.delete(sourceType);
        this.audioElements.delete(sourceType);
        this.gainNodes.delete(sourceType);
        
        // If this was the active source, switch to next available or none
        if (this.activeAudioSource === sourceType) {
            const availableSources = Array.from(this.audioSources.keys());
            if (availableSources.length > 0) {
                this.switchAudioSource(availableSources[0]);
            } else {
                this.switchAudioSource(null);
            }
        }
        
        // Update UI
        this.updateAudioSourceOptions();
        
        console.log(`🎵 Removed audio source: ${sourceType}`);
    }

    // Switch to different audio source
    switchAudioSource(sourceType) {
        // Mute all sources first
        this.muteAllSources();
        
        // Unmute the selected source
        if (sourceType && this.audioSources.has(sourceType)) {
            const audioSource = this.audioSources.get(sourceType);
            audioSource.gainNode.gain.value = this.volumeSlider ? this.volumeSlider.value / 100 : 1;
            audioSource.active = true;
            this.activeAudioSource = sourceType;
            
            // Update UI
            if (this.audioSelector) {
                this.audioSelector.value = sourceType;
            }
            
            this.updateAudioStatus(`🎵 ${this.getSourceDisplayName(sourceType)}`);
            console.log(`🎵 Switched to audio source: ${sourceType}`);
            
            // CRITICAL: Notify WebRTC systems of audio source change
            this.notifyAudioSourceChange(sourceType);
        } else {
            this.activeAudioSource = null;
            
            // Update UI
            if (this.audioSelector) {
                this.audioSelector.value = '';
            }
            
            this.updateAudioStatus('No audio source');
            console.log('🎵 Audio muted - no source selected');
            
            // CRITICAL: Notify WebRTC systems of audio source change
            this.notifyAudioSourceChange(null);
        }
        
        // Start audio level monitoring for active source
        this.startAudioLevelMonitoring();
    }

    // Mute all audio sources
    muteAllSources() {
        for (const [sourceType, audioSource] of this.audioSources) {
            audioSource.gainNode.gain.value = 0;
            audioSource.active = false;
        }
    }

    // Set volume for active audio source
    setVolume(volume) {
        if (this.activeAudioSource && this.gainNodes.has(this.activeAudioSource)) {
            const gainNode = this.gainNodes.get(this.activeAudioSource);
            gainNode.gain.value = volume;
        }
        
        // Update volume display
        const volumeValue = document.getElementById('volumeValue');
        if (volumeValue) {
            volumeValue.textContent = `${Math.round(volume * 100)}%`;
        }
    }

    // Toggle mute
    toggleMute() {
        if (!this.activeAudioSource) return;
        
        const gainNode = this.gainNodes.get(this.activeAudioSource);
        if (!gainNode) return;
        
        const isMuted = gainNode.gain.value === 0;
        
        if (isMuted) {
            // Unmute
            gainNode.gain.value = this.volumeSlider ? this.volumeSlider.value / 100 : 1;
            if (this.muteButton) {
                this.muteButton.textContent = '🔊 Unmute';
                this.muteButton.classList.remove('btn-danger');
                this.muteButton.classList.add('btn-secondary');
            }
        } else {
            // Mute
            gainNode.gain.value = 0;
            if (this.muteButton) {
                this.muteButton.textContent = '🔇 Muted';
                this.muteButton.classList.remove('btn-secondary');
                this.muteButton.classList.add('btn-danger');
            }
        }
    }

    // Update audio source options in selector
    updateAudioSourceOptions() {
        if (!this.audioSelector) return;
        
        const currentValue = this.audioSelector.value;
        
        // Clear existing options (except the first "None" option)
        while (this.audioSelector.children.length > 1) {
            this.audioSelector.removeChild(this.audioSelector.lastChild);
        }
        
        // Add available sources
        for (const sourceType of this.audioSources.keys()) {
            const option = document.createElement('option');
            option.value = sourceType;
            option.textContent = this.getSourceDisplayName(sourceType);
            this.audioSelector.appendChild(option);
        }
        
        // Restore selection if still available
        if (currentValue && this.audioSources.has(currentValue)) {
            this.audioSelector.value = currentValue;
        } else if (this.activeAudioSource) {
            this.audioSelector.value = this.activeAudioSource;
        }
    }

    // Get display name for audio source
    getSourceDisplayName(sourceType) {
        switch (sourceType) {
            case this.AUDIO_TYPES.CAMERA:
                return '📹 Camera Microphone';
            case this.AUDIO_TYPES.SCREEN_SHARE:
                return '🖥️ Screen Share Audio';
            case this.AUDIO_TYPES.OTHER:
                return '🎵 Other Audio';
            default:
                return sourceType;
        }
    }

    // Update audio status display
    updateAudioStatus(status) {
        const statusElement = document.getElementById('audioStatus');
        if (statusElement) {
            statusElement.textContent = status;
        }
    }

    // Start audio level monitoring for active source
    startAudioLevelMonitoring() {
        // Stop existing monitoring
        if (this.audioLevelInterval) {
            clearInterval(this.audioLevelInterval);
        }
        
        if (!this.activeAudioSource || !this.audioSources.has(this.activeAudioSource)) {
            // Reset level bar
            const levelBar = document.getElementById('audioLevelBar');
            if (levelBar) {
                levelBar.style.width = '0%';
            }
            return;
        }
        
        const audioSource = this.audioSources.get(this.activeAudioSource);
        const analyser = this.audioContext.createAnalyser();
        analyser.fftSize = 256;
        
        audioSource.source.connect(analyser);
        analyser.connect(audioSource.gainNode);
        
        const bufferLength = analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);
        
        this.audioLevelInterval = setInterval(() => {
            if (!this.activeAudioSource || !audioSource.active) {
                clearInterval(this.audioLevelInterval);
                return;
            }
            
            analyser.getByteFrequencyData(dataArray);
            const average = dataArray.reduce((a, b) => a + b) / bufferLength;
            const percentage = (average / 255) * 100;
            
            const levelBar = document.getElementById('audioLevelBar');
            if (levelBar) {
                levelBar.style.width = `${percentage}%`;
                
                // Change color based on level
                if (percentage > 70) {
                    levelBar.style.background = '#dc3545'; // Red
                } else if (percentage > 40) {
                    levelBar.style.background = '#ffc107'; // Yellow
                } else {
                    levelBar.style.background = '#28a745'; // Green
                }
            }
        }, 100);
    }

    // Get current audio stream for WebRTC
    getActiveAudioStream() {
        if (!this.activeAudioSource || !this.audioSources.has(this.activeAudioSource)) {
            return null;
        }
        
        const audioSource = this.audioSources.get(this.activeAudioSource);
        return audioSource.destination.stream; // Return the processed stream
    }

    // Check if audio source exists
    hasAudioSource(sourceType) {
        return this.audioSources.has(sourceType);
    }

    // Get list of available audio sources
    getAvailableAudioSources() {
        return Array.from(this.audioSources.keys());
    }

    // Notify WebRTC systems of audio source change
    notifyAudioSourceChange(sourceType) {
        console.log(`🎡 Notifying WebRTC systems of audio source change: ${sourceType || 'none'}`);
        
        // Notify camera microphone manager
        if (window.cameraMicrophoneManager && window.cameraMicrophoneManager.onAudioSourceChanged) {
            window.cameraMicrophoneManager.onAudioSourceChanged(sourceType);
        }
        
        // Notify screen share manager
        if (window.webrtcScreenShare && window.webrtcScreenShare.onAudioSourceChanged) {
            window.webrtcScreenShare.onAudioSourceChanged(sourceType);
        }
        
        // Notify live session view
        if (window.liveSessionView && window.liveSessionView.onAudioSourceChanged) {
            window.liveSessionView.onAudioSourceChanged(sourceType);
        }
        
        // Custom event for other listeners
        window.dispatchEvent(new CustomEvent('audioSourceChanged', {
            detail: { sourceType: sourceType }
        }));
    }

    // Cleanup
    cleanup() {
        // Stop audio level monitoring
        if (this.audioLevelInterval) {
            clearInterval(this.audioLevelInterval);
        }
        
        // Remove all audio sources
        for (const sourceType of this.audioSources.keys()) {
            this.removeAudioSource(sourceType);
        }
        
        // Close audio context
        if (this.audioContext) {
            this.audioContext.close();
        }
        
        console.log('🎵 AudioMixerManager cleaned up');
    }
}

// Create global instance
window.audioMixerManager = new AudioMixerManager();

console.log('🎵 AudioMixerManager loaded');
