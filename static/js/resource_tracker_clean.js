// Clean resource tracker functions - no syntax errors
const resourceTracker = {
    sessionStartTime: null,
    isPlaying: false,
    playStartTime: null,
    totalPlayTime: 0,
    updateInterval: null,
    isUpdating: false,
    
    init() {
        console.log('🛢️ Initializing resource tracker...');
        
        // Listen for track play/pause events
        document.addEventListener('trackPlaying', (e) => {
            console.log('🛢️ Track started:', e.detail);
            this.startTracking();
        });
        
        document.addEventListener('trackPaused', (e) => {
            console.log('🛢️ Track paused:', e.detail);
            this.stopTracking();
        });
        
        document.addEventListener('trackEnded', (e) => {
            console.log('🛢️ Track ended:', e.detail);
            this.stopTracking();
        });
        
        // Start real-time updates (but only count time when playing)
        this.startRealtimeUpdates();
        
        // Close button
        const closeBtn = document.getElementById('resource-tracker-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.hideResourceSidebar();
            });
            console.log('🛢️ Close button event listener attached');
        }

        // Playtime resources button
        const playtimeBtn = document.getElementById('playtime-resources-btn');
        if (playtimeBtn) {
            playtimeBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.showPlaytimeResources();
            });
            console.log('🛢️ Playtime button event listener attached');
        }

        // Today's scoreboard button
        const scoreboardBtn = document.getElementById('today-scoreboard-btn');
        if (scoreboardBtn) {
            scoreboardBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.showTodayScoreboard();
            });
            console.log('🛢️ Scoreboard button event listener attached');
        }
    },
    
    startTracking() {
        console.log('🛢️ Started tracking - music is playing');
        this.isPlaying = true;
        this.playStartTime = Date.now();
    },
    
    stopTracking() {
        console.log('🛢️ Stopped tracking - music paused');
        if (this.isPlaying && this.playStartTime) {
            const playDuration = (Date.now() - this.playStartTime) / 1000; // Convert to seconds
            this.totalPlayTime += playDuration;
            console.log(`🛢️ Added ${playDuration}s to total play time. Total: ${this.totalPlayTime}s`);
        }
        this.isPlaying = false;
        this.playStartTime = null;
    },
    
    // Real-time update functions
    startRealtimeUpdates() {
        console.log('🛢️ Starting real-time updates...');
        if (this.updateInterval) {
            console.log('🛢️ Clearing existing interval before starting new one');
            clearInterval(this.updateInterval);
        }
        this.updateRealtimeResourceDisplay();
        this.updateInterval = setInterval(() => {
            console.log('🛢️ Interval tick - checking for real-time update');
            this.updateRealtimeResourceDisplay();
        }, 3000); // Update every 3 seconds
        console.log('🛢️ Real-time updates interval started:', this.updateInterval);
    },
    
    stopRealtimeUpdates() {
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
            this.updateInterval = null;
            console.log('🛢️ Stopped real-time updates');
        }
    },
    
    async updateRealtimeResourceDisplay() {
        console.log('🛢️ updateRealtimeResourceDisplay called, isUpdating:', this.isUpdating);
        if (this.isUpdating) {
            console.log('🛢️ Already updating, returning early');
            return;
        }
        
        this.isUpdating = true;
        
        try {
            // Check if any track is actually playing
            let isAnyTrackPlaying = false;
            
            // Check video elements
            const videoElements = document.querySelectorAll('video[data-track-id]');
            for (const video of videoElements) {
                if (!video.paused && !video.ended) {
                    isAnyTrackPlaying = true;
                    break;
                }
            }
            
            // Check audio elements
            if (!isAnyTrackPlaying) {
                const audioElements = document.querySelectorAll('audio[data-track-id]');
                for (const audio of audioElements) {
                    if (!audio.paused && !audio.ended) {
                        isAnyTrackPlaying = true;
                        break;
                    }
                }
            }
            
            console.log('🛢️ Final isAnyTrackPlaying result:', isAnyTrackPlaying);
            
            if (!isAnyTrackPlaying) {
                console.log('🛢️ No track playing, skipping real-time update');
                this.isUpdating = false;
                return;
            }
            
            // Fetch real-time resources only if music is playing
            const response = await fetch('/user_realtime_resources', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                console.log('🛢️ Real-time resource data received:', data);
                this.updateDisplayWithRealtimeData(data);
            } else {
                console.error('🛢️ Failed to fetch real-time resources:', response.statusText);
            }
        } catch (error) {
            console.error('🛢️ Error fetching real-time resources:', error);
        } finally {
            this.isUpdating = false;
        }
    },
    
    updateDisplayWithRealtimeData(data) {
        console.log('🛢️ Updating display with real-time data');
        
        // Update resource balances
        const fuelElement = document.getElementById('tracker-fuel');
        const gasElement = document.getElementById('tracker-gas');
        const mcccElement = document.getElementById('tracker-mccc');
        
        if (fuelElement) fuelElement.textContent = data.fuel.toFixed(6);
        if (gasElement) gasElement.textContent = data.gas.toFixed(6);
        if (mcccElement) mcccElement.textContent = data.mccc.toFixed(6);
        
        // Update session stats
        const sessionDurationEl = document.getElementById('session-duration');
        if (sessionDurationEl) {
            const actualPlayTime = this.totalPlayTime + (this.isPlaying ? (Date.now() - this.playStartTime) / 1000 : 0);
            const minutes = Math.floor(actualPlayTime / 60);
            const seconds = Math.floor(actualPlayTime % 60);
            sessionDurationEl.textContent = `${minutes}:${seconds.toString().padStart(2, '0')} (Played)`;
        }
    },

    toggleResourceSidebar() {
        console.log('🛢️ toggleResourceSidebar called!');
        const sidebar = document.getElementById('resource-tracker-sidebar');
        console.log('🛢️ Sidebar element found:', !!sidebar);
        
        if (sidebar) {
            console.log('🛢️ Toggling sidebar show class...');
            sidebar.classList.toggle('show');
            console.log('🛢️ Sidebar classes after toggle:', sidebar.className);
            
            if (sidebar.classList.contains('show')) {
                console.log('🛢️ Sidebar opened, fetching data...');
                this.fetchTodayScoreboard();
                this.fetchBlockchainCommitments();
            } else {
                console.log('🛢️ Sidebar closed');
            }
        } else {
            console.error('🛢️ Sidebar element NOT FOUND!');
        }
    },

    hideResourceSidebar() {
        console.log('🛢️ hideResourceSidebar called!');
        const sidebar = document.getElementById('resource-tracker-sidebar');
        if (sidebar) {
            sidebar.classList.remove('show');
            console.log('🛢️ Sidebar hidden');
        } else {
            console.error('🛢️ Sidebar element NOT FOUND!');
        }
    },

    async fetchTodayScoreboard() {
        console.log('🛢️ Fetching today\'s scoreboard...');
        try {
            const response = await fetch('/user_today_scoreboard', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                console.log('🛢️ Scoreboard data received:', data);
                this.updateDisplayWithScoreboard(data);
                this.updateBlockchainCommitmentsDisplay(data.total_commitments);
            } else {
                console.error('🛢️ Failed to fetch scoreboard:', response.statusText);
            }
        } catch (error) {
            console.error('🛢️ Error fetching scoreboard:', error);
        }
    },

    async fetchBlockchainCommitments() {
        console.log('🛢️ Fetching blockchain commitments...');
        try {
            const response = await fetch('/user_today_scoreboard', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                console.log('🛢️ Blockchain commitments data received:', data);
                this.updateBlockchainCommitmentsDisplay(data.total_commitments);
            } else {
                console.error('🛢️ Failed to fetch commitments:', response.statusText);
            }
        } catch (error) {
            console.error('🛢️ Error fetching commitments:', error);
        }
    },

    updateDisplayWithScoreboard(data) {
        console.log('🛢️ Updating display with scoreboard data');
        const fuelElement = document.getElementById('tracker-fuel');
        const gasElement = document.getElementById('tracker-gas');
        const mcccElement = document.getElementById('tracker-mccc');
        
        if (fuelElement) {
            fuelElement.textContent = data.resources_earned.fuel.toFixed(6);
        }
        if (gasElement) {
            gasElement.textContent = data.resources_earned.gas.toFixed(6);
        }
        if (mcccElement) {
            mcccElement.textContent = data.resources_earned.mccc.toFixed(6);
        }
    },

    updateBlockchainCommitmentsDisplay(count) {
        console.log('🛢️ Updating blockchain commitments display:', count);
        const commitmentsElement = document.getElementById('blockchain-commitments');
        if (commitmentsElement) {
            commitmentsElement.textContent = count;
        }
    },

    showPlaytimeResources() {
        console.log('🛢️ Showing playtime resources');
        // Add playtime resources popup logic here
    },

    showTodayScoreboard() {
        console.log('🛢️ Showing today\'s scoreboard');
        // Add scoreboard popup logic here
    }
};

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    console.log('🛢️ DOM loaded, initializing resource tracker...');
    
    setTimeout(() => {
        resourceTracker.init();
        console.log('🛢️ Resource tracker initialized');
        
        // Manual test after 2 seconds
        setTimeout(() => {
            console.log('🛢️ Manual test: attempting to open sidebar...');
            const sidebar = document.getElementById('resource-tracker-sidebar');
            if (sidebar) {
                sidebar.classList.add('show');
                console.log('🛢️ Manual test: sidebar opened');
            } else {
                console.error('🛢️ Manual test: sidebar element NOT FOUND!');
            }
        }, 2000);
    }, 100);
});

// Keyboard shortcuts
document.addEventListener('keydown', (event) => {
    if (event.key === 'r' && event.ctrlKey) {
        event.preventDefault();
        resourceTracker.toggleResourceSidebar();
    }
    if (event.key === 'Escape') {
        resourceTracker.hideResourceSidebar();
    }
});

console.log('🛢️ Clean resource tracker loaded');
