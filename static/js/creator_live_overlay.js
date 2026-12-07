/**
 * Creator Live Telemetry Overlay
 * Real-time listener tracking and reward projections for creators
 */

class CreatorLiveOverlay {
    constructor() {
        this.isVisible = false;
        this.currentTrack = null;
        this.eventSource = null;
        this.pingInterval = null;
        this.overlayElement = null;
        this.panelElement = null;
        
        this.init();
    }
    
    init() {
        console.log('🎬 Initializing Creator Live Overlay');
        this.createOverlay();
        this.setupEventListeners();
    }
    
    createOverlay() {
        // Create overlay container
        this.overlayElement = document.createElement('div');
        this.overlayElement.id = 'creator-live-overlay';
        this.overlayElement.className = 'creator-live-overlay';
        this.overlayElement.innerHTML = `
            <div id="creator-live-panel" class="creator-live-panel">
                <div class="creator-live-header">
                    <h3>🎬 Creator Live Telemetry</h3>
                    <button id="creator-live-close" class="creator-live-close">×</button>
                </div>
                <div class="creator-live-tabs">
                    <button id="live-tab-overview" class="live-tab active">Overview</button>
                    <button id="live-tab-tracks" class="live-tab">Tracks</button>
                </div>
                <div class="creator-live-content">
                    <div id="live-overview-content" class="live-content active">
                        <!-- Overview content will be inserted here -->
                    </div>
                    <div id="live-tracks-content" class="live-content">
                        <!-- Tracks content will be inserted here -->
                    </div>
                </div>
            </div>
        `;
        
        // Add styles
        const style = document.createElement('style');
        style.textContent = `
            .creator-live-overlay {
                position: fixed;
                top: 0;
                right: 0;
                width: 400px;
                height: 600px;
                background: rgba(0, 0, 0, 0.95);
                border: 2px solid #00d4ff;
                border-radius: 8px;
                z-index: 10000;
                font-family: 'Share Tech Mono', monospace;
                color: #ffe0b2;
                backdrop-filter: blur(10px);
                transition: all 0.3s ease;
            }
            
            .creator-live-panel {
                width: 100%;
                height: 100%;
                display: flex;
                flex-direction: column;
            }
            
            .creator-live-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 15px;
                background: rgba(0, 212, 255, 0.1);
                border-bottom: 1px solid #00d4ff;
            }
            
            .creator-live-header h3 {
                margin: 0;
                color: #00d4ff;
                font-size: 16px;
            }
            
            .creator-live-close {
                background: #ff4444;
                border: none;
                color: white;
                width: 30px;
                height: 30px;
                border-radius: 50%;
                cursor: pointer;
                font-size: 18px;
            }
            
            .creator-live-tabs {
                display: flex;
                background: rgba(0, 212, 255, 0.05);
            }
            
            .live-tab {
                flex: 1;
                padding: 12px;
                background: transparent;
                border: none;
                color: #aaa;
                cursor: pointer;
                transition: all 0.2s ease;
            }
            
            .live-tab.active {
                background: rgba(0, 212, 255, 0.2);
                color: #00d4ff;
                border-bottom: 2px solid #00d4ff;
            }
            
            .creator-live-content {
                flex: 1;
                padding: 20px;
                overflow-y: auto;
            }
            
            .live-content {
                display: none;
            }
            
            .live-content.active {
                display: block;
            }
            
            .live-stats-grid {
                display: grid;
                grid-template-columns: 1fr;
                gap: 15px;
            }
            
            .live-stat-item {
                background: rgba(255, 255, 255, 0.1);
                padding: 15px;
                border-radius: 6px;
                border-left: 4px solid #00d4ff;
            }
            
            .live-stat-label {
                font-size: 12px;
                color: #aaa;
                margin-bottom: 5px;
            }
            
            .live-stat-value {
                font-size: 18px;
                font-weight: bold;
                color: #00d4ff;
            }
            
            .live-stat-negative {
                color: #ff4444;
            }
            
            .track-list {
                max-height: 300px;
                overflow-y: auto;
            }
            
            .track-item {
                background: rgba(255, 255, 255, 0.05);
                padding: 10px;
                margin-bottom: 8px;
                border-radius: 4px;
                border-left: 3px solid #ffa500;
            }
            
            .sparkline {
                height: 40px;
                background: linear-gradient(to right, #ffa500, #ffa500, #ffa500);
                margin: 5px 0;
                border-radius: 2px;
            }
        `;
        
        document.head.appendChild(style);
        document.body.appendChild(this.overlayElement);
        
        // Setup tab switching
        this.setupTabSwitching();
        
        // Setup close button
        const closeBtn = document.getElementById('creator-live-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => this.hide());
        }
        
        // Start with overview tab
        this.showOverview();
    }
    
    setupTabSwitching() {
        const overviewTab = document.getElementById('live-tab-overview');
        const tracksTab = document.getElementById('live-tab-tracks');
        const overviewContent = document.getElementById('live-overview-content');
        const tracksContent = document.getElementById('live-tracks-content');
        
        [overviewTab, tracksTab].forEach(tab => {
            tab.addEventListener('click', () => {
                // Remove active class
                document.querySelectorAll('.live-tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.live-content').forEach(c => c.classList.remove('active'));
                
                // Add active class to clicked tab
                tab.classList.add('active');
                
                // Show corresponding content
                if (tab === overviewTab) {
                    overviewContent.classList.add('active');
                    this.showOverview();
                } else if (tab === tracksTab) {
                    tracksContent.classList.add('active');
                    this.showTracks();
                }
            });
        });
    }
    
    setupEventListeners() {
        // Keyboard shortcut to toggle overlay (Ctrl+L)
        document.addEventListener('keydown', (event) => {
            if (event.key === 'l' && event.ctrlKey) {
                event.preventDefault();
                this.toggle();
            }
        });
        
        // Auto-hide on escape
        document.addEventListener('keydown', (event) => {
            if (event.key === 'Escape') {
                this.hide();
            }
        });
    }
    
    show() {
        this.isVisible = true;
        this.overlayElement.style.display = 'block';
        this.startStreaming();
        console.log('🎬 Creator Live Overlay shown');
    }
    
    hide() {
        this.isVisible = false;
        this.overlayElement.style.display = 'none';
        this.stopStreaming();
        console.log('🎬 Creator Live Overlay hidden');
    }
    
    toggle() {
        if (this.isVisible) {
            this.hide();
        } else {
            this.show();
        }
    }
    
    startStreaming() {
        if (this.eventSource) {
            this.eventSource.close();
        }
        
        // Start SSE stream for global data
        this.eventSource = new EventSource('/api/creator/live/stream');
        
        this.eventSource.onopen = () => {
            console.log('🎬 Live stream connected');
        };
        
        this.eventSource.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.updateOverview(data);
                this.updateTracks(data);
            } catch (error) {
                console.error('🎬 Error parsing stream data:', error);
            }
        };
        
        this.eventSource.onerror = (error) => {
            console.error('🎬 Stream error:', error);
            // Fallback to polling
            setTimeout(() => this.pollSnapshot(), 5000);
        };
        
        // Start ping interval for active track
        this.startPingInterval();
    }
    
    stopStreaming() {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }
        
        this.stopPingInterval();
    }
    
    startPingInterval() {
        this.stopPingInterval();
        
        // Send ping every 3 seconds while playing
        this.pingInterval = setInterval(() => {
            if (this.currentTrack && window.currentTrackId) {
                this.sendPing();
            }
        }, 3000);
    }
    
    stopPingInterval() {
        if (this.pingInterval) {
            clearInterval(this.pingInterval);
            this.pingInterval = null;
        }
    }
    
    sendPing() {
        if (!this.currentTrack || !window.currentTrackId) return;
        
        const player = wavesurfers[window.currentTrackId] || videoPlayers[window.currentTrackId];
        if (!player) return;
        
        const position = player.getCurrentTime ? player.getCurrentTime() : 0;
        const isPlaying = player.isPlaying ? player.isPlaying() : false;
        const volume = player.getVolume ? player.getVolume() : 1.0;
        
        fetch('/api/live/ping', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
            },
            body: JSON.stringify({
                track_id: this.currentTrack,
                position_sec: position,
                is_playing: isPlaying,
                volume: volume,
                client_ts: Date.now()
            })
        }).catch(error => {
            console.error('🎬 Ping error:', error);
        });
    }
    
    pollSnapshot() {
        fetch('/api/creator/live/snapshot')
            .then(response => response.json())
            .then(data => {
                this.updateOverview(data);
                this.updateTracks(data);
            })
            .catch(error => {
                console.error('🎬 Poll error:', error);
            });
    }
    
    updateOverview(data) {
        const overviewContent = document.getElementById('live-overview-content');
        if (!overviewContent) return;
        
        overviewContent.innerHTML = `
            <div class="live-stats-grid">
                <div class="live-stat-item">
                    <div class="live-stat-label">Live Listeners</div>
                    <div class="live-stat-value">${data.total_concurrent_listeners || 0}</div>
                </div>
                <div class="live-stat-item">
                    <div class="live-stat-label">Est. MCCC/min</div>
                    <div class="live-stat-value">+${this.calculateGlobalRate(data, 'mccc')}</div>
                </div>
                <div class="live-stat-item">
                    <div class="live-stat-label">Est. Gas/min</div>
                    <div class="live-stat-value ${this.isNegativeRate(data, 'gas') ? 'live-stat-negative' : ''}">${this.calculateGlobalRate(data, 'gas')}</div>
                </div>
                <div class="live-stat-item">
                    <div class="live-stat-label">Est. Fuel/min</div>
                    <div class="live-stat-value">+${this.calculateGlobalRate(data, 'fuel')}</div>
                </div>
            </div>
        `;
    }
    
    updateTracks(data) {
        const tracksContent = document.getElementById('live-tracks-content');
        if (!tracksContent) return;
        
        if (!data.tracks || Object.keys(data.tracks).length === 0) {
            tracksContent.innerHTML = '<div style="text-align: center; color: #aaa; padding: 20px;">No active tracks</div>';
            return;
        }
        
        let tracksHtml = '<div class="track-list">';
        
        // Sort tracks by concurrent listeners (descending)
        const sortedTracks = Object.entries(data.tracks)
            .sort(([,a], [,b]) => (b.concurrent_listeners || 0) - (a.concurrent_listeners || 0))
            .slice(0, 10); // Top 10 tracks
        
        for (const [trackId, trackData] of sortedTracks) {
            const concurrentListeners = trackData.concurrent_listeners || 0;
            const mcccPerMin = this.calculateTrackRate(trackData, 'mccc');
            const gasPerMin = this.calculateTrackRate(trackData, 'gas');
            const fuelPerMin = this.calculateTrackRate(trackData, 'fuel');
            
            tracksHtml += `
                <div class="track-item">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <div>
                            <div style="font-weight: bold; color: #00d4ff;">Track ${trackId}</div>
                            <div style="font-size: 12px; color: #aaa;">${concurrentListeners} listeners</div>
                        </div>
                        <div style="text-align: right;">
                            <div style="color: #aaa; font-size: 11px;">MCCC: ${mcccPerMin}/min</div>
                            <div style="color: #ff4444; font-size: 11px;">Gas: ${gasPerMin}/min</div>
                            <div style="color: #ffa500; font-size: 11px;">Fuel: ${fuelPerMin}/min</div>
                        </div>
                    </div>
                    <div class="sparkline" style="width: ${(concurrentListeners / Math.max(...sortedTracks.map(t => t[1]?.concurrent_listeners || 0))) * 100}%;"></div>
                </div>
            `;
        }
        
        tracksHtml += '</div>';
        tracksContent.innerHTML = tracksHtml;
    }
    
    calculateGlobalRate(data, resource) {
        // Calculate global rate across all tracks
        let total = 0;
        let count = 0;
        
        for (const trackData of Object.values(data.tracks || {})) {
            if (trackData[`${resource}_per_minute`]) {
                total += trackData[`${resource}_per_minute`];
                count++;
            }
        }
        
        return count > 0 ? (total / count).toFixed(6) : '0.000000';
    }
    
    calculateTrackRate(trackData, resource) {
        return trackData[`${resource}_per_minute`]?.toFixed(6) || '0.000000';
    }
    
    isNegativeRate(data, resource) {
        // Check if global average of this resource is negative (gas burn)
        const globalRate = this.calculateGlobalRate(data, resource);
        return parseFloat(globalRate) < 0;
    }
}

// Initialize overlay when page loads
document.addEventListener('DOMContentLoaded', () => {
    // Only initialize on creator pages or if user is creator
    if (window.userIsCreator || window.location.pathname.includes('/creator')) {
        window.creatorLiveOverlay = new CreatorLiveOverlay();
        console.log('🎬 Creator Live Overlay ready');
    }
});
