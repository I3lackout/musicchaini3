class LibraryTracksManager {
    constructor() {
        this.currentTrackId = null;
        this.currentAudio = null;
        this.isPlaying = false;
        this.commentPopup = null;
        
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupCommentPopup();
        this.initializeAudioElements();
    }

    setupEventListeners() {
        // Use event delegation for all track interactions
        document.addEventListener('click', (e) => {
            const element = e.target.closest('[data-action]');
            if (!element) return;

            const action = element.dataset.action;
            const trackId = element.dataset.trackId;

            switch (action) {
                case 'play-track':
                    this.playTrack(trackId, element);
                    break;
                case 'pause-track':
                    this.pauseTrack(trackId);
                    break;
                case 'liked':
                    this.toggleLike(trackId, element);
                    break;
                case 'boosted':
                    this.toggleBoost(trackId, element);
                    break;
                case 'commented':
                    this.openCommentPopup(trackId);
                    break;
                case 'downloaded':
                    this.downloadTrack(trackId, element);
                    break;
                case 'followed':
                    this.toggleFollow(trackId, element);
                    break;
                case 'listens':
                    this.incrementListen(trackId, element);
                    break;
                case 'playtime':
                    this.showPlaytime(trackId);
                    break;
                case 'favourite':
                    this.toggleFavourite(trackId, element);
                    break;
            }
        });

        // Volume control listeners
        document.addEventListener('input', (e) => {
            if (e.target.classList.contains('volume-slider')) {
                this.updateVolume(e.target.dataset.trackId, e.target.value);
            }
        });

        // Audio event listeners
        document.addEventListener('timeupdate', (e) => {
            if (e.target.tagName === 'AUDIO' && e.target.dataset.trackId) {
                this.updatePlaytime(e.target.dataset.trackId, e.target);
            }
        });

        document.addEventListener('ended', (e) => {
            if (e.target.tagName === 'AUDIO' && e.target.dataset.trackId) {
                this.onTrackEnded(e.target.dataset.trackId);
            }
        });
    }

    setupCommentPopup() {
        this.commentPopup = document.getElementById('commentPopup');
        if (!this.commentPopup) return;

        const form = document.getElementById('commentForm');
        const cancelBtn = document.getElementById('cancelButton');

        form.addEventListener('submit', (e) => {
            e.preventDefault();
            this.submitComment();
        });

        cancelBtn.addEventListener('click', () => {
            this.closeCommentPopup();
        });
    }

    initializeAudioElements() {
        // Initialize all audio elements
        document.querySelectorAll('audio[data-track-id]').forEach(audio => {
            audio.addEventListener('loadedmetadata', () => {
                this.updateDuration(audio.dataset.trackId, audio);
            });
        });
    }

    async playTrack(trackId, buttonElement) {
        try {
            // Stop current track if playing
            if (this.currentAudio && this.isPlaying) {
                this.pauseCurrentTrack();
            }

            // Get audio element
            const audio = document.querySelector(`audio[data-track-id="${trackId}"]`);
            if (!audio) {
                console.error('Audio element not found for track:', trackId);
                return;
            }

            // Load audio if not loaded
            if (audio.readyState < 2) {
                audio.load();
            }

            // Play audio
            await audio.play();
            
            this.currentTrackId = trackId;
            this.currentAudio = audio;
            this.isPlaying = true;

            // Update UI
            this.updatePlayButton(trackId, true);
            this.showNotification(`Playing track ${trackId}`, 'success');

            // Increment listen count
            this.incrementListen(trackId);

        } catch (error) {
            console.error('Error playing track:', error);
            this.showNotification('Failed to play track', 'error');
        }
    }

    pauseTrack(trackId) {
        const audio = document.querySelector(`audio[data-track-id="${trackId}"]`);
        if (audio && !audio.paused) {
            audio.pause();
            this.updatePlayButton(trackId, false);
            
            if (this.currentTrackId === trackId) {
                this.isPlaying = false;
            }
        }
    }

    pauseCurrentTrack() {
        if (this.currentAudio && !this.currentAudio.paused) {
            this.currentAudio.pause();
            this.updatePlayButton(this.currentTrackId, false);
            this.isPlaying = false;
        }
    }

    updatePlayButton(trackId, isPlaying) {
        const playBtn = document.querySelector(`[data-action="play-track"][data-track-id="${trackId}"]`);
        const pauseBtn = document.querySelector(`[data-action="pause-track"][data-track-id="${trackId}"]`);
        
        if (playBtn) {
            playBtn.style.display = isPlaying ? 'none' : 'inline-block';
        }
        if (pauseBtn) {
            pauseBtn.style.display = isPlaying ? 'inline-block' : 'none';
        }
    }

    updateVolume(trackId, volume) {
        const vol = parseFloat(volume);
        if (!Number.isFinite(vol)) return;
        if (window.MCAudioNormalizer) {
            window.MCAudioNormalizer.setMasterVolume(vol, { source: 'library-tracks' });
            return;
        }
        const audio = document.querySelector(`audio[data-track-id="${trackId}"]`);
        if (audio) {
            audio.volume = Math.max(0, Math.min(1, vol));
        }
    }

    updatePlaytime(trackId, audio) {
        const currentTimeEl = document.getElementById(`current-time-${trackId}`);
        if (currentTimeEl) {
            currentTimeEl.textContent = this.formatTime(audio.currentTime);
        }
    }

    updateDuration(trackId, audio) {
        const durationEl = document.getElementById(`duration-${trackId}`);
        if (durationEl) {
            durationEl.textContent = this.formatTime(audio.duration);
        }
    }

    onTrackEnded(trackId) {
        this.updatePlayButton(trackId, false);
        if (this.currentTrackId === trackId) {
            this.isPlaying = false;
            this.currentTrackId = null;
            this.currentAudio = null;
        }
    }

    formatTime(seconds) {
        if (isNaN(seconds)) return '00:00';
        
        const minutes = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }

    async toggleLike(trackId, button) {
        try {
            const response = await fetch(`/tracks/${trackId}/like`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const data = await response.json();
            
            if (data.success) {
                button.classList.toggle('active');
                this.updateCounter(`likeCount_${trackId}`, data.like_count);
                this.updateCounter(`likeCountSolo_${trackId}`, data.user_like_count);
                this.showNotification(data.liked ? 'Track liked!' : 'Like removed', 'success');
            }
        } catch (error) {
            console.error('Error toggling like:', error);
            this.showNotification('Failed to update like', 'error');
        }
    }

    async toggleBoost(trackId, button) {
        try {
            const response = await fetch(`/tracks/${trackId}/boost`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const data = await response.json();
            
            if (data.success) {
                button.classList.toggle('active');
                this.updateCounter(`boost-count-${trackId}`, data.boost_count);
                this.updateCounter(`boostCountSolo_${trackId}`, data.user_boost_count);
                this.showNotification(data.boosted ? 'Track boosted!' : 'Boost removed', 'success');
                if (typeof window.mcRefreshScoreboard === 'function') {
                    window.mcRefreshScoreboard();
                }
            }
        } catch (error) {
            console.error('Error toggling boost:', error);
            this.showNotification('Failed to update boost', 'error');
        }
    }

    openCommentPopup(trackId) {
        if (this.commentPopup) {
            this.commentPopup.dataset.trackId = trackId;
            this.commentPopup.showModal();
        }
    }

    closeCommentPopup() {
        if (this.commentPopup) {
            this.commentPopup.close();
            document.getElementById('commentText').value = '';
        }
    }

    async submitComment() {
        const trackId = this.commentPopup.dataset.trackId;
        const commentText = document.getElementById('commentText').value.trim();
        
        if (!commentText) {
            this.showNotification('Please enter a comment', 'warning');
            return;
        }

        try {
            const response = await fetch(`/tracks/${trackId}/comment`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({ comment: commentText })
            });

            const data = await response.json();
            
            if (data.success) {
                this.updateCounter(`commentCount_${trackId}`, data.comment_count);
                this.updateCounter(`commentCountSolo_${trackId}`, data.user_comment_count);
                this.showNotification('Comment added!', 'success');
                this.closeCommentPopup();
            }
        } catch (error) {
            console.error('Error submitting comment:', error);
            this.showNotification('Failed to add comment', 'error');
        }
    }

    async downloadTrack(trackId, button) {
        const filename = button.dataset.filename;
        if (!filename) {
            this.showNotification('No file available for download', 'warning');
            return;
        }

        try {
            const response = await fetch(`/tracks/${trackId}/download`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const data = await response.json();
            
            if (data.success) {
                // Trigger download
                const link = document.createElement('a');
                link.href = `/static/uploads/${filename}`;
                link.download = filename;
                link.click();
                
                button.classList.add('active');
                this.updateCounter(`downloadCount_${trackId}`, data.download_count);
                this.updateCounter(`downloadsCountSolo_${trackId}`, data.user_download_count);
                this.showNotification('Download started!', 'success');
            }
        } catch (error) {
            console.error('Error downloading track:', error);
            this.showNotification('Failed to download track', 'error');
        }
    }

    async toggleFollow(trackId, button) {
        try {
            const response = await fetch(`/tracks/${trackId}/follow`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const data = await response.json();
            
            if (data.success) {
                button.classList.toggle('active');
                this.updateCounter(`followCount_${trackId}`, data.follow_count);
                this.updateCounter(`followCountSolo_${trackId}`, data.user_follow_count);
                this.showNotification(data.followed ? 'Track followed!' : 'Unfollowed track', 'success');
            }
        } catch (error) {
            console.error('Error toggling follow:', error);
            this.showNotification('Failed to update follow', 'error');
        }
    }

    async incrementListen(trackId, button) {
        try {
            const response = await fetch(`/tracks/${trackId}/listen`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const data = await response.json();
            
            if (data.success) {
                this.updateCounter(`listensCount_${trackId}`, data.listen_count);
                this.updateCounter(`listensCountSolo_${trackId}`, data.user_listen_count);
            }
        } catch (error) {
            console.error('Error incrementing listen:', error);
        }
    }

    showPlaytime(trackId) {
        // This could open a modal showing detailed playtime statistics
        const playtimeEl = document.getElementById(`playtimeCount_${trackId}`);
        if (playtimeEl) {
            this.showNotification(`Total playtime: ${playtimeEl.textContent}`, 'info');
        }
    }

    async toggleFavourite(trackId, button) {
        try {
            const response = await fetch(`/tracks/${trackId}/favourite`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });

            const data = await response.json();
            
            if (data.success) {
                button.classList.toggle('active');
                button.textContent = data.favourited ? '★' : '☆';
                this.showNotification(data.favourited ? 'Added to favourites!' : 'Removed from favourites', 'success');
            }
        } catch (error) {
            console.error('Error toggling favourite:', error);
            this.showNotification('Failed to update favourite', 'error');
        }
    }

    updateCounter(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = value;
        }
    }

    getCSRFToken() {
        const csrfElement = document.getElementById('csrf_token');
        return csrfElement ? csrfElement.value : '';
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `notification notification-${type}`;
        notification.textContent = message;
        
        // Style the notification
        Object.assign(notification.style, {
            position: 'fixed',
            top: '20px',
            right: '20px',
            padding: '15px 20px',
            borderRadius: '5px',
            color: 'white',
            fontWeight: 'bold',
            zIndex: '10000',
            opacity: '0',
            transform: 'translateX(100%)',
            transition: 'all 0.3s ease'
        });

        // Set background color based on type
        const colors = {
            success: '#00ff88',
            error: '#ff6b35',
            warning: '#ffaa00',
            info: '#00ffff'
        };
        notification.style.background = colors[type] || colors.info;

        // Add to page
        document.body.appendChild(notification);

        // Animate in
        setTimeout(() => {
            notification.style.opacity = '1';
            notification.style.transform = 'translateX(0)';
        }, 100);

        // Remove after delay
        setTimeout(() => {
            notification.style.opacity = '0';
            notification.style.transform = 'translateX(100%)';
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 300);
        }, 3000);
    }
}

// Initialize the library tracks manager when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.libraryTracksManager = new LibraryTracksManager();
});
