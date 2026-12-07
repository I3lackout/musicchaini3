/**
 * Dashboard Live Metrics Module with Blockchain Integration
 * Real-time updates for dashboard live metrics section
 */

class DashboardLiveMetrics {
    constructor() {
        this.isActive = false;
        this.eventSource = null;
        this.refreshInterval = null;
        this.lastData = null;
        this.updateCounter = 0;
        
        this.init();
    }
    
    init() {
        console.log('🔴 Initializing Dashboard Live Metrics with Blockchain Integration');
        this.setupEventListeners();
        this.loadInitialData();
    }
    
    setupEventListeners() {
        // Toggle live updates
        const toggleBtn = document.getElementById('toggle-live-updates');
        if (toggleBtn) {
            toggleBtn.addEventListener('click', () => this.toggleLiveUpdates());
        }
        
        // Auto-start live updates when live section is shown
        const liveTab = document.querySelector('[data-section="live"]');
        if (liveTab) {
            liveTab.addEventListener('click', () => {
                if (!this.isActive) {
                    setTimeout(() => this.startLiveUpdates(), 500);
                }
            });
        }
    }
    
    toggleLiveUpdates() {
        const toggleBtn = document.getElementById('toggle-live-updates');
        
        if (this.isActive) {
            this.stopLiveUpdates();
            toggleBtn.classList.remove('active');
            toggleBtn.innerHTML = '<span class="live-indicator"></span>Live Updates';
        } else {
            this.startLiveUpdates();
            toggleBtn.classList.add('active');
            toggleBtn.innerHTML = '<span class="live-indicator"></span>Live Updates';
        }
    }
    
    startLiveUpdates() {
        if (this.isActive) return;
        
        this.isActive = true;
        console.log('🔴 Starting live metrics updates');
        
        // Start SSE stream
        this.startEventStream();
        
        // Also do periodic refresh as fallback
        this.refreshInterval = setInterval(() => {
            this.refreshLiveMetrics();
        }, 15000); // Refresh every 15 seconds as fallback
    }
    
    stopLiveUpdates() {
        this.isActive = false;
        console.log('🔴 Stopping live metrics updates');
        
        if (this.eventSource) {
            this.eventSource.close();
            this.eventSource = null;
        }
        
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
    }
    
    startEventStream() {
        if (this.eventSource) {
            this.eventSource.close();
        }
        
        try {
            this.eventSource = new EventSource('/api/dashboard/live-metrics/stream');
            
            this.eventSource.onopen = () => {
                console.log('🔴 Live metrics stream connected');
                this.updateConnectionStatus(true);
            };
            
            this.eventSource.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.updateLiveMetrics(data);
                } catch (error) {
                    console.error('🔴 Error parsing stream data:', error);
                }
            };
            
            this.eventSource.onerror = (error) => {
                console.error('🔴 Stream error:', error);
                this.updateConnectionStatus(false);
                // Fallback to polling
                setTimeout(() => this.refreshLiveMetrics(), 5000);
            };
        } catch (error) {
            console.error('🔴 Error starting event stream:', error);
            this.updateConnectionStatus(false);
            // Fallback to polling only
            this.refreshInterval = setInterval(() => {
                this.refreshLiveMetrics();
            }, 10000);
        }
    }
    
    loadInitialData() {
        this.refreshLiveMetrics();
    }
    
    refreshLiveMetrics() {
        fetch('/api/dashboard/live-metrics')
            .then(response => response.json())
            .then(data => {
                this.updateLiveMetrics(data);
                this.updateConnectionStatus(true);
            })
            .catch(error => {
                console.error('🔴 Error refreshing live metrics:', error);
                this.updateConnectionStatus(false);
            });
    }
    
    updateLiveMetrics(data) {
        this.lastData = data;
        this.updateCounter++;
        
        // Update timestamp
        this.updateLastUpdateTime(data.timestamp);
        
        // Update all time period metrics
        this.updateTimePeriodMetrics('current-minute', data.current_minute);
        this.updateTimePeriodMetrics('last-minute', data.last_minute);
        this.updateTimePeriodMetrics('current-hour', data.current_hour);
        this.updateTimePeriodMetrics('last-hour', data.last_hour);
        this.updateTimePeriodMetrics('current-day', data.current_day);
        this.updateTimePeriodMetrics('last-day', data.last_day);
        this.updateTimePeriodMetrics('24h', data.twenty_four_hours);
        
        // Update blockchain metrics
        this.updateBlockchainMetrics(data.blockchain_live_metrics);
        
        // Add pulse animation to updated values
        this.addUpdateAnimations();
    }
    
    updateTimePeriodMetrics(period, data) {
        if (!data) return;
        
        // Determine rate type based on period
        let mcccRate = 'mccc_per_min';
        let fuelRate = 'user_fuel_flow';
        let gasRate = 'user_gas_flow';
        
        if (period.includes('hour')) {
            mcccRate = period === '24h' ? 'global_mccc_per_day' : 'global_mccc_per_hour';
        } else if (period.includes('day')) {
            mcccRate = 'global_mccc_per_day';
        }
        
        // Update listeners
        this.updateValue(`${period}-listeners`, data.active_listeners || 0);
        
        // Update sessions
        this.updateValue(`${period}-sessions`, data.current_sessions || 0);
        
        // Update tracks
        this.updateValue(`${period}-tracks`, data.active_tracks || 0);
        
        // Update McCC rate
        const mcccValue = data[mcccRate] || 0;
        this.updateValue(`${period}-mccc`, this.formatRate(mcccValue, period));
        
        // Update Fuel rate
        const fuelValue = data[fuelRate] || 0;
        this.updateValue(`${period}-fuel`, this.formatRate(fuelValue, period));
        
        // Update Gas rate
        const gasValue = data[gasRate] || 0;
        this.updateValue(`${period}-gas`, this.formatRate(gasValue, period));
    }
    
    formatRate(value, period) {
        if (period.includes('day') || period === '24h') {
            return value.toFixed(6);
        } else if (period.includes('hour')) {
            return value.toFixed(6);
        } else {
            return value.toFixed(6);
        }
    }
    
    updateBlockchainMetrics(blockchainData) {
        if (!blockchainData) return;
        
        // Update chain status
        this.updateValue('total-blocks', blockchainData.total_blocks || 0);
        this.updateValue('pending-txs', blockchainData.pending_transactions || 0);
        this.updateValue('last-block-hash', blockchainData.last_block_hash ? 
            blockchainData.last_block_hash.substring(0, 16) + '...' : 'None');
        
        // Update last block time
        const lastBlockTimeEl = document.getElementById('last-block-time');
        if (lastBlockTimeEl && blockchainData.last_block_timestamp) {
            const date = new Date(blockchainData.last_block_timestamp);
            lastBlockTimeEl.textContent = date.toLocaleTimeString();
        }
        
        // Update chain health indicator
        const chainHealthEl = document.getElementById('chain-health-indicator');
        const chainStatusEl = document.getElementById('blockchain-chain-status');
        if (chainHealthEl && chainStatusEl) {
            const health = blockchainData.chain_health || 'unknown';
            chainHealthEl.className = `status-indicator ${health}`;
            chainStatusEl.textContent = health.charAt(0).toUpperCase() + health.slice(1);
            chainStatusEl.className = `blockchain-status ${health}`;
        }
        
        // Update mining readiness
        this.updateMiningReadiness(blockchainData.mining_readiness);
        
        // Update recent blocks
        this.updateRecentBlocks(blockchainData.recent_blocks);
    }
    
    updateMiningReadiness(miningReadiness) {
        if (!miningReadiness) return;
        
        const categories = ['listenings', 'interactions', 'generations', 'trades', 'shop'];
        let totalProgress = 0;
        let categoryCount = 0;
        
        categories.forEach(category => {
            const data = miningReadiness[category];
            if (data) {
                const progress = Math.round(data.progress * 100);
                const current = data.current || 0;
                const threshold = data.threshold || 0;
                
                // Update progress bar
                const barEl = document.getElementById(`${category}-bar`);
                if (barEl) {
                    barEl.style.width = `${progress}%`;
                    barEl.className = `progress-fill ${progress >= 100 ? 'ready' : 'pending'}`;
                }
                
                // Update progress text
                const progressEl = document.getElementById(`${category}-progress`);
                if (progressEl) {
                    progressEl.textContent = `${current}/${threshold}`;
                }
                
                totalProgress += progress;
                categoryCount++;
            }
        });
        
        // Update overall readiness
        const overallProgress = categoryCount > 0 ? Math.round(totalProgress / categoryCount) : 0;
        const overallEl = document.getElementById('overall-readiness');
        if (overallEl) {
            overallEl.textContent = `${overallProgress}%`;
            overallEl.className = `readiness-overview ${overallProgress >= 100 ? 'ready' : 'pending'}`;
        }
    }
    
    updateRecentBlocks(recentBlocks) {
        const blocksListEl = document.getElementById('recent-blocks-list');
        const blocksCountEl = document.getElementById('recent-blocks-count');
        
        if (!blocksListEl) return;
        
        if (blocksCountEl) {
            blocksCountEl.textContent = recentBlocks ? recentBlocks.length : 0;
        }
        
        if (!recentBlocks || recentBlocks.length === 0) {
            blocksListEl.innerHTML = `
                <div class="no-blocks">
                    <p>📦 No recent blocks</p>
                    <p style="font-size: 12px; opacity: 0.7;">Blocks will appear as transactions are mined</p>
                </div>
            `;
            return;
        }
        
        let blocksHtml = '';
        recentBlocks.forEach(block => {
            const blockTime = new Date(block.timestamp);
            blocksHtml += `
                <div class="block-item">
                    <div class="block-hash">${block.hash}</div>
                    <div class="block-details">
                        <div class="block-time">${blockTime.toLocaleTimeString()}</div>
                        <div class="block-tx-count">${block.transaction_count} TXs</div>
                    </div>
                </div>
            `;
        });
        
        blocksListEl.innerHTML = blocksHtml;
    }
    
    updateUserActivity(userActivity) {
        if (!userActivity) return;
        
        // Update active users
        this.updateValue('active-users-1min', userActivity.active_users_1min || 0);
        this.updateValue('active-users-5min', userActivity.active_users_5min || 0);
        
        // Update trend
        const trendEl = document.getElementById('user-trend');
        if (trendEl && userActivity.online_trend) {
            const trendIcon = trendEl.querySelector('.trend-icon');
            const trendText = trendEl.querySelector('.trend-text');
            
            if (userActivity.online_trend === 'up') {
                trendIcon.textContent = '↑';
                trendText.textContent = 'Rising';
                trendEl.className = 'metric-trend up';
            } else if (userActivity.online_trend === 'down') {
                trendIcon.textContent = '↓';
                trendText.textContent = 'Falling';
                trendEl.className = 'metric-trend down';
            } else {
                trendIcon.textContent = '→';
                trendText.textContent = 'Stable';
                trendEl.className = 'metric-trend stable';
            }
        }
    }
    
    updateInteractions(interactions) {
        if (!interactions) return;
        
        this.updateValue('interaction-rate', (interactions.interaction_rate_per_min || 0).toFixed(1));
        this.updateValue('interactions-hour', interactions.recent_interactions_hour || 0);
        this.updateValue('pia-hour', interactions.pinteractions_hour || 0);
        this.updateValue('tia-hour', interactions.tinteractions_hour || 0);
    }
    
    updateResourceGeneration(resources) {
        if (!resources) return;
        
        this.updateValue('mccc-rate', `+${(resources.mccc_rate_per_min || 0).toFixed(6)}`);
        this.updateValue('gas-rate', (resources.gas_rate_per_min || 0).toFixed(6));
        this.updateValue('fuel-rate', `${(resources.fuel_rate_per_min || 0).toFixed(6)}`);
        this.updateValue('playtime-hours', (resources.recent_playtime_hours || 0).toFixed(1));
    }
    
    updateTrendingTracks(contentActivity) {
        if (!contentActivity || !contentActivity.trending_tracks) return;
        
        const trendingEl = document.getElementById('trending-tracks');
        if (!trendingEl) return;
        
        const tracks = contentActivity.trending_tracks;
        
        if (tracks.length === 0) {
            trendingEl.innerHTML = `
                <div class="no-trending">
                    <p>🎵 No trending tracks in the last hour</p>
                    <p style="font-size: 12px; opacity: 0.7;">Tracks will appear here as they get played</p>
                </div>
            `;
            return;
        }
        
        let tracksHtml = '';
        tracks.forEach((track, index) => {
            const mcccRate = (track.mccc_rate || 0).toFixed(6);
            const gasRate = (track.gas_rate || 0).toFixed(6);
            
            tracksHtml += `
                <div class="trending-track">
                    <div class="track-rank">#${index + 1}</div>
                    <div class="track-info">
                        <div class="track-title">${track.title}</div>
                        <div class="track-artist">${track.artist}</div>
                    </div>
                    <div class="track-stats">
                        <div class="track-stat">
                            <span class="stat-label">👥</span>
                            <span class="stat-value">${track.listeners}</span>
                        </div>
                        <div class="track-stat">
                            <span class="stat-label">🪙</span>
                            <span class="stat-value">${mcccRate}</span>
                        </div>
                        <div class="track-stat">
                            <span class="stat-label">⛽</span>
                            <span class="stat-value">${gasRate}</span>
                        </div>
                    </div>
                </div>
            `;
        });
        
        trendingEl.innerHTML = tracksHtml;
    }
    
    updateSystemHealth(systemHealth) {
        if (!systemHealth) return;
        
        // Update system status
        const systemStatusEl = document.getElementById('system-status');
        const systemStatusTextEl = document.getElementById('system-status-text');
        if (systemStatusEl && systemStatusTextEl) {
            const status = systemHealth.status || 'unknown';
            systemStatusTextEl.textContent = status.charAt(0).toUpperCase() + status.slice(1);
            systemStatusEl.className = `health-indicator ${status}`;
        }
        
        // Update database status
        const dbStatusEl = document.getElementById('db-status');
        if (dbStatusEl) {
            dbStatusEl.textContent = systemHealth.db_queries > 0 ? 'Active' : 'Idle';
        }
        
        // Update memory usage
        const memoryUsageEl = document.getElementById('memory-usage');
        if (memoryUsageEl) {
            const memoryMb = systemHealth.memory_usage_mb || 0;
            memoryUsageEl.textContent = memoryMb > 0 ? `${memoryMb}MB` : 'Normal';
        }
    }
    
    updateValue(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            const oldValue = element.textContent;
            element.textContent = value;
            
            // Add changed class if value changed
            if (oldValue !== value.toString()) {
                element.classList.add('value-changed');
                setTimeout(() => {
                    element.classList.remove('value-changed');
                }, 1000);
            }
        }
    }
    
    updateLastUpdateTime(timestamp) {
        const lastUpdateEl = document.getElementById('last-update');
        if (lastUpdateEl && timestamp) {
            const date = new Date(timestamp);
            lastUpdateEl.textContent = `Updated: ${date.toLocaleTimeString()}`;
        }
    }
    
    updateConnectionStatus(connected) {
        const toggleBtn = document.getElementById('toggle-live-updates');
        if (toggleBtn) {
            const indicator = toggleBtn.querySelector('.live-indicator');
            if (connected) {
                indicator.style.background = '#00ff00';
                indicator.style.boxShadow = '0 0 10px #00ff00';
            } else {
                indicator.style.background = '#ff4444';
                indicator.style.boxShadow = '0 0 10px #ff4444';
            }
        }
    }
    
    addUpdateAnimations() {
        // Add subtle pulse to live cards
        document.querySelectorAll('.live-card, .blockchain-card').forEach(card => {
            card.style.animation = 'pulse 0.5s ease-in-out';
            setTimeout(() => {
                card.style.animation = '';
            }, 500);
        });
    }
    
    cleanup() {
        this.stopLiveUpdates();
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    // Only initialize on dashboard pages
    if (document.querySelector('.dashboard-container')) {
        window.dashboardLiveMetrics = new DashboardLiveMetrics();
        console.log('🔴 Dashboard Live Metrics with Blockchain Integration initialized');
    }
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.dashboardLiveMetrics) {
        window.dashboardLiveMetrics.cleanup();
    }
});
