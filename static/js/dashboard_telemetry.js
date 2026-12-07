/**
 * Dashboard Creator Live Telemetry Integration
 * Real-time telemetry for dashboard
 */

class DashboardTelemetry {
    constructor() {
        this.isVisible = false;
        this.eventSource = null;
        this.refreshInterval = null;
        this.lastUpdate = null;
        
        this.init();
    }
    
    init() {
        console.log('🎬 Initializing Dashboard Telemetry');
        this.setupEventListeners();
        this.loadTelemetry();
    }
    
    setupEventListeners() {
        // Toggle button
        const toggleBtn = document.getElementById('toggle-live-telemetry');
        if (toggleBtn) {
            toggleBtn.addEventListener('click', () => this.toggleTelemetry());
        }
        
        // Refresh button
        const refreshBtn = document.getElementById('refresh-tracks');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.refreshTelemetry());
        }
        
        // Auto-refresh every 30 seconds
        this.refreshInterval = setInterval(() => {
            if (this.isVisible) {
                this.refreshTelemetry();
            }
        }, 30000);
    }
    
    toggleTelemetry() {
        this.isVisible = !this.isVisible;
        const telemetrySection = document.getElementById('creator-live');
        const toggleBtn = document.getElementById('toggle-live-telemetry');
        
        if (this.isVisible) {
            telemetrySection.style.display = 'block';
            toggleBtn.textContent = '📡 Live';
            toggleBtn.style.background = 'linear-gradient(135deg, #00d4ff, #0099cc)';
            this.startStreaming();
        } else {
            telemetrySection.style.display = 'none';
            toggleBtn.textContent = '📡 Off';
            toggleBtn.style.background = 'linear-gradient(135deg, #666, #444)';
            this.stopStreaming();
        }
        
        console.log(`🎬 Telemetry ${this.isVisible ? 'enabled' : 'disabled'}`);
    }
    
    startStreaming() {
        if (this.eventSource) {
            this.eventSource.close();
        }
        
        // Start SSE stream
        this.eventSource = new EventSource('/api/creator/live/stream');
        
        this.eventSource.onopen = () => {
            console.log('🎬 Dashboard telemetry stream connected');
        };
        
        this.eventSource.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.updateTelemetry(data);
            } catch (error) {
                console.error('🎬 Error parsing stream data:', error);
            }
        };
        
        this.eventSource.onerror = (error) => {
            console.error('🎬 Stream error:', error);
            // Fallback to polling
            setTimeout(() => this.refreshTelemetry(), 5000);
        };
    }
    
    stopStreaming() {
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }
    }
    
    loadTelemetry() {
        // Initial load
        this.refreshTelemetry();
    }
    
    refreshTelemetry() {
        fetch('/api/creator/live/snapshot')
            .then(response => response.json())
            .then(data => {
                this.updateTelemetry(data);
                this.updateLastUpdateTime();
            })
            .catch(error => {
                console.error('🎬 Error refreshing telemetry:', error);
                this.showError('Failed to load telemetry data');
            });
    }
    
    updateTelemetry(data) {
        // Update overview stats
        this.updateOverviewStats(data);
        
        // Update tracks list
        this.updateTracksList(data);
        
        console.log('🎬 Telemetry updated:', data);
    }
    
    updateOverviewStats(data) {
        // Update live listeners count
        const listenersEl = document.getElementById('live-listeners-count');
        if (listenersEl) {
            listenersEl.textContent = data.total_concurrent_listeners || 0;
        }
        
        // Calculate global rates
        const globalMcccRate = this.calculateGlobalRate(data, 'mccc');
        const globalGasRate = this.calculateGlobalRate(data, 'gas');
        const globalFuelRate = this.calculateGlobalRate(data, 'fuel');
        
        // Update MCCC rate
        const mcccRateEl = document.getElementById('live-mccc-rate');
        if (mcccRateEl) {
            mcccRateEl.textContent = `+${globalMcccRate}`;
            mcccRateEl.className = globalMcccRate > 0 ? 'positive' : '';
        }
        
        // Update Gas rate
        const gasRateEl = document.getElementById('live-gas-rate');
        if (gasRateEl) {
            gasRateEl.textContent = globalGasRate;
            gasRateEl.className = parseFloat(globalGasRate) < 0 ? 'negative' : '';
        }
        
        // Update Fuel rate
        const fuelRateEl = document.getElementById('live-fuel-rate');
        if (fuelRateEl) {
            fuelRateEl.textContent = `+${globalFuelRate}`;
            fuelRateEl.className = globalFuelRate > 0 ? 'positive' : '';
        }
    }
    
    updateTracksList(data) {
        const tracksListEl = document.getElementById('live-tracks-list');
        if (!tracksListEl) return;
        
        if (!data.tracks || Object.keys(data.tracks).length === 0) {
            tracksListEl.innerHTML = `
                <div class="no-tracks-message">
                    <p>🎵 No active tracks</p>
                    <p style="font-size: 12px; color: #aaa;">Start playing tracks to see live telemetry</p>
                </div>
            `;
            return;
        }
        
        // Sort tracks by concurrent listeners (descending)
        const sortedTracks = Object.entries(data.tracks)
            .sort(([,a], [,b]) => (b.concurrent_listeners || 0) - (a.concurrent_listeners || 0))
            .slice(0, 10); // Top 10 tracks
        
        let tracksHtml = '';
        
        for (const [trackId, trackData] of sortedTracks) {
            const concurrentListeners = trackData.concurrent_listeners || 0;
            const mcccPerMin = this.calculateTrackRate(trackData, 'mccc');
            const gasPerMin = this.calculateTrackRate(trackData, 'gas');
            const fuelPerMin = this.calculateTrackRate(trackData, 'fuel');
            
            // Create sparkline based on listener count
            const maxListeners = Math.max(...sortedTracks.map(t => t[1]?.concurrent_listeners || 0));
            const sparklineWidth = maxListeners > 0 ? (concurrentListeners / maxListeners) * 100 : 0;
            
            tracksHtml += `
                <div class="track-telemetry-item">
                    <div class="track-header-info">
                        <div class="track-title">
                            <span class="track-id">🎵 Track ${trackId}</span>
                            <span class="listener-count">${concurrentListeners} listeners</span>
                        </div>
                        <div class="track-rates">
                            <div class="rate-item mccc">MCCC: +${mcccPerMin}/min</div>
                            <div class="rate-item gas ${parseFloat(gasPerMin) < 0 ? 'negative' : ''}">Gas: ${gasPerMin}/min</div>
                            <div class="rate-item fuel">Fuel: +${fuelPerMin}/min</div>
                        </div>
                    </div>
                    <div class="track-sparkline" style="width: ${sparklineWidth}%;"></div>
                </div>
            `;
        }
        
        tracksListEl.innerHTML = tracksHtml;
    }
    
    calculateGlobalRate(data, resource) {
        // Calculate global average rate across all tracks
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
    
    updateLastUpdateTime() {
        const lastUpdateEl = document.getElementById('last-update');
        if (lastUpdateEl) {
            const now = new Date();
            lastUpdateEl.textContent = `Updated: ${now.toLocaleTimeString()}`;
            this.lastUpdate = now;
        }
    }
    
    showError(message) {
        const tracksListEl = document.getElementById('live-tracks-list');
        if (tracksListEl) {
            tracksListEl.innerHTML = `
                <div class="error-message">
                    <p>⚠️ ${message}</p>
                    <button onclick="location.reload()" class="retry-btn">Retry</button>
                </div>
            `;
        }
    }
    
    cleanup() {
        this.stopStreaming();
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
    }
}

// Initialize dashboard telemetry when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    // Only initialize for creators
    if (window.userIsCreator || (typeof window.current_user !== 'undefined' && window.current_user?.is_creator)) {
        // Wait a bit for other scripts to load
        setTimeout(() => {
            window.dashboardTelemetry = new DashboardTelemetry();
            console.log('🎬 Dashboard Telemetry initialized');
        }, 1000);
    }
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.dashboardTelemetry) {
        window.dashboardTelemetry.cleanup();
    }
});
