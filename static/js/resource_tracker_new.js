// New Resource Tracker - Backend Integration Only
const resourceTracker = {
    sessionStartTime: null,
    isPlaying: false,
    playStartTime: null,
    totalPlayTime: 0,
    updateInterval: null,
    isUpdating: false,
    
    init() {
        
        // Listen for track play/pause events
        document.addEventListener('trackPlaying', (e) => {
            this.startTracking();
        });
        
        document.addEventListener('trackPaused', (e) => {
            this.stopTracking();
        });
        
        document.addEventListener('trackEnded', (e) => {
            this.stopTracking();
        });

        // Native HTML5 media events (desktop and mobile)
        document.addEventListener('play', (e) => {
            if (e.target && (e.target.tagName === 'AUDIO' || e.target.tagName === 'VIDEO')) {
                this.startTracking();
            }
        }, true);
        document.addEventListener('pause', (e) => {
            if (e.target && (e.target.tagName === 'AUDIO' || e.target.tagName === 'VIDEO')) {
                this.stopTracking();
            }
        }, true);
        document.addEventListener('ended', (e) => {
            if (e.target && (e.target.tagName === 'AUDIO' || e.target.tagName === 'VIDEO')) {
                this.stopTracking();
            }
        }, true);
        
        // Start real-time updates
        this.startRealtimeUpdates();
        
        // Initialize UI elements
        this.initializeUI();
    },
    
    initializeUI() {
        // Resource tracker button (legacy, optional)
        const trackerBtn = document.getElementById('resource-tracker');
        if (trackerBtn) {
            trackerBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.toggleResourceSidebar();
            });
        }

        // Close button for the library sidebar
        const closeBtn = document.getElementById('resource-tracker-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.hideResourceSidebar();
            });
        }

        // Playtime resources button
        const playtimeBtn = document.getElementById('playtime-resources-btn');
        if (playtimeBtn) {
            playtimeBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.showPlaytimeResources();
            });
        } else {
            console.error('🛢️ Playtime button not found!');
        }

        // Today's scoreboard button
        const scoreboardBtn = document.getElementById('today-scoreboard-btn');
        if (scoreboardBtn) {
            scoreboardBtn.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                this.showTodayScoreboard();
            });
        }
    },
    
    startTracking() {
        this.isPlaying = true;
        this.playStartTime = Date.now();
        
        // Update playtime status
        const statusEl = document.getElementById('playtime-status');
        if (statusEl) statusEl.textContent = 'Active';
        
        const indicatorEl = document.getElementById('resource-status-indicator');
        const statusTextEl = document.getElementById('resource-status-text');
        if (indicatorEl) indicatorEl.style.backgroundColor = '#00ff00';
        if (statusTextEl) statusTextEl.textContent = 'TRACKING';
    },
    
    stopTracking() {
        if (this.isPlaying && this.playStartTime) {
            const playDuration = (Date.now() - this.playStartTime) / 1000;
            this.totalPlayTime += playDuration;
        }
        this.isPlaying = false;
        this.playStartTime = null;
        
        // Update playtime status
        const statusEl = document.getElementById('playtime-status');
        if (statusEl) statusEl.textContent = 'Inactive';
        
        const indicatorEl = document.getElementById('resource-status-indicator');
        const statusTextEl = document.getElementById('resource-status-text');
        if (indicatorEl) indicatorEl.style.backgroundColor = '#ff0000';
        if (statusTextEl) statusTextEl.textContent = 'PAUSED';
    },
    
    // Real-time update functions
    startRealtimeUpdates() {
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
        }
        
        // Initial fetch
        this.updateAllResourceData();
        
        // Refresh visible tracker data every 10 seconds.
        this.updateInterval = setInterval(() => {
            this.updateAllResourceData();
        }, 10000);
        
    },
    
    stopRealtimeUpdates() {
        if (this.updateInterval) {
            clearInterval(this.updateInterval);
            this.updateInterval = null;
        }
    },
    
    async updateAllResourceData() {
        const sidebar = document.getElementById('resource-tracker-sidebar');
        if (this.isUpdating || document.hidden || !sidebar?.classList.contains('show')) {
            return;
        }
        
        this.isUpdating = true;
        
        try {
            // Check if any track is actually playing
            let isAnyTrackPlaying = false;
            
            // 1) Check MCGlobalPlayer (mini media player)
            if (window.MCGlobalPlayer && window.MCGlobalPlayer.isPlaying) {
                isAnyTrackPlaying = true;
            }

            // 2) Check persistent mini player global audio
            if (!isAnyTrackPlaying) {
                const globalAudio = document.getElementById('mc-global-audio');
                if (globalAudio && !globalAudio.paused && !globalAudio.ended && globalAudio.currentTime > 0) {
                    isAnyTrackPlaying = true;
                }
            }
            
            // 3) Check data-track-id video and audio elements
            if (!isAnyTrackPlaying) {
                const videoElements = document.querySelectorAll('video[data-track-id]');
                for (const video of videoElements) {
                    if (!video.paused && !video.ended) {
                        isAnyTrackPlaying = true;
                        break;
                    }
                }
            }
            
            if (!isAnyTrackPlaying) {
                const audioElements = document.querySelectorAll('audio[data-track-id]');
                for (const audio of audioElements) {
                    if (!audio.paused && !audio.ended) {
                        isAnyTrackPlaying = true;
                        break;
                    }
                }
            }

            // 4) Check any playing HTML5 audio or video elements
            if (!isAnyTrackPlaying) {
                const allMedia = document.querySelectorAll('audio, video');
                for (const m of allMedia) {
                    if (!m.paused && !m.ended && m.currentTime > 0) {
                        isAnyTrackPlaying = true;
                        break;
                    }
                }
            }

            // Sync tracking state with actual media playback
            if (isAnyTrackPlaying && !this.isPlaying) {
                this.startTracking();
            } else if (!isAnyTrackPlaying && this.isPlaying) {
                this.stopTracking();
            }
            
            const balancesData = await this.fetchCurrentBalances();
            const sessionData = await this.fetchSessionStats();
            const tierData = await this.fetchTierConstants();
            const dailySnapshotData = await this.fetchDailyResourceSnapshot();
            const userStatsData = {
                songs_listened_today: sessionData.songs_listened,
                blockchain_commits_today: sessionData.songs_listened,
                aggregated_resources: sessionData.resources_earned,
                playtime: sessionData.playtime,
            };
            
            // Update all displays
            this.updateBalancesDisplay(balancesData);
            this.updateSessionStatsDisplay(sessionData, isAnyTrackPlaying);
            this.updateUserStatsDisplay(userStatsData);
            this.updateTierDisplay(tierData);
            this.updateDailySnapshotDisplay(dailySnapshotData);
            
            // Update real-time resource rates on every cycle
            this.updateRealtimeResourceRates(tierData);
            
            // If playtime resources section is visible, keep its current session display updated live
            const playtimeSection = document.getElementById('playtime-resources-section');
            if (playtimeSection && playtimeSection.style.display === 'block') {
                this.calculatePlaytimeResources();
            }
            
            
        } catch (error) {
            console.error('🛢️ Error updating resource data:', error);
        } finally {
            this.isUpdating = false;
        }
    },
    
    // NEW: Fetch current balances from backend
    async fetchCurrentBalances() {
        try {
            const response = await fetch('/user_current_balances', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                return data;
            } else {
                console.error('🛢️ Failed to fetch balances:', response.statusText);
                return { fuel: 0, gas: 0, mccc: 0 };
            }
        } catch (error) {
            console.error('🛢️ Error fetching balances:', error);
            return { fuel: 0, gas: 0, mccc: 0 };
        }
    },
    
    // NEW: Fetch session stats from backend
    async fetchSessionStats() {
        try {
            const response = await fetch('/user_session_stats', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                return data;
            } else {
                console.error('🛢️ Failed to fetch session stats:', response.statusText);
                return { songs_listened: 0, session_duration: 0, resources_earned: { fuel: 0, gas: 0, mccc: 0 } };
            }
        } catch (error) {
            console.error('🛢️ Error fetching session stats:', error);
            return { songs_listened: 0, session_duration: 0, resources_earned: { fuel: 0, gas: 0, mccc: 0 } };
        }
    },
    
    // NEW: Fetch user stats from backend
    async fetchUserStats() {
        try {
            const response = await fetch('/user_stats', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                return data;
            } else {
                console.error('🛢️ Failed to fetch user stats:', response.statusText);
                return { songs_listened_today: 0, blockchain_commits_today: 0, aggregated_resources: { fuel: 0, gas: 0, mccc: 0 } };
            }
        } catch (error) {
            console.error('🛢️ Error fetching user stats:', error);
            return { songs_listened_today: 0, blockchain_commits_today: 0, aggregated_resources: { fuel: 0, gas: 0, mccc: 0 } };
        }
    },
    
    getActivePlaybackContext() {
        try {
            for (const video of document.querySelectorAll('video[data-track-id]')) {
                if (!video.paused && !video.ended) {
                    const tid = video.getAttribute('data-track-id');
                    const activeBtn = tid
                        ? document.querySelector(`.playback-switch-btn.active[data-track-id="${tid}"]`)
                        : null;
                    const leg = activeBtn?.getAttribute('data-playback') || 'video';
                    return { trackId: tid, activePlayback: leg };
                }
            }
            for (const audio of document.querySelectorAll('audio[data-track-id]')) {
                if (!audio.paused && !audio.ended) {
                    const tid = audio.getAttribute('data-track-id');
                    const activeBtn = tid
                        ? document.querySelector(`.playback-switch-btn.active[data-track-id="${tid}"]`)
                        : null;
                    const leg = activeBtn?.getAttribute('data-playback') || 'audio';
                    return { trackId: tid, activePlayback: leg };
                }
            }
            const miniState = window.MCGlobalPlayer?.getState?.();
            if (miniState?.currentTrack?.id) {
                return {
                    trackId: miniState.currentTrack.id,
                    activePlayback: miniState.activePlayback || 'audio',
                };
            }
        } catch (err) {
            console.debug('Active playback context fallback:', err);
        }
        return { trackId: null, activePlayback: null };
    },

    // NEW: Fetch tier constants from backend
    async fetchTierConstants() {
        try {
            const ctx = this.getActivePlaybackContext();
            const params = new URLSearchParams();
            if (ctx.trackId) params.set('track_id', String(ctx.trackId));
            if (ctx.activePlayback) params.set('active_playback', String(ctx.activePlayback));
            const qs = params.toString();
            const url = qs ? `/user_tier_constants?${qs}` : '/user_tier_constants';
            const response = await fetch(url, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                return data;
            } else {
                console.error('🛢️ Failed to fetch tier constants:', response.statusText);
                return { current_tier: 0, multiplier: 1.0, rates: { fuel_per_second: -0.0000007, gas_per_second: 0.0000003, mccc_per_second: 0.0000003521316, net_fuel_rate: -0.0000007, fuel_consumption: 0.0000007 } };
            }
        } catch (error) {
            console.error('🛢️ Error fetching tier constants:', error);
            return { current_tier: 0, multiplier: 1.0, rates: { fuel_per_second: -0.0000007, gas_per_second: 0.0000003, mccc_per_second: 0.0000003521316, net_fuel_rate: -0.0000007, fuel_consumption: 0.0000007 } };
        }
    },
    
    // NEW: Fetch daily resource snapshot from blockchain
    async fetchDailyResourceSnapshot() {
        try {
            const response = await fetch('/user_daily_resource_snapshot', {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': document.querySelector('meta[name="csrf-token"]')?.content
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                return data;
            } else {
                console.error('🛢️ Failed to fetch resource snapshot:', response.statusText);
                return {
                    date: new Date().toISOString().split('T')[0],
                    track_playtime_seconds: 0,
                    net_resources: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    activist_resources: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    passivist_resources: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    resource_breakdown: {
                        day_totals: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                        day_activist: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                        day_passivist: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                        day_activist_gain: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                        day_activist_loss: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                        day_passivist_gain: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                        day_passivist_loss: { mccc: 0, fuel: 0, gas: 0, itc: 0 }
                    },
                    log_count: 0
                };
            }
        } catch (error) {
            console.error('🛢️ Error fetching resource snapshot:', error);
            return {
                date: new Date().toISOString().split('T')[0],
                track_playtime_seconds: 0,
                net_resources: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                activist_resources: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                passivist_resources: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                resource_breakdown: {
                    day_totals: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    day_activist: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    day_passivist: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    day_activist_gain: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    day_activist_loss: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    day_passivist_gain: { mccc: 0, fuel: 0, gas: 0, itc: 0 },
                    day_passivist_loss: { mccc: 0, fuel: 0, gas: 0, itc: 0 }
                },
                log_count: 0
            };
        }
    },
    
    // Update functions
    updateBalancesDisplay(data) {
        const fuelEl = document.getElementById('resource-fuel');
        const gasEl = document.getElementById('resource-gas');
        const mcccEl = document.getElementById('resource-mccc');
        
        if (fuelEl) fuelEl.textContent = Number(data?.fuel || 0).toFixed(6);
        if (gasEl) gasEl.textContent = Number(data?.gas || 0).toFixed(6);
        if (mcccEl) mcccEl.textContent = Number(data?.mccc || 0).toFixed(6);
    },
    
    updateSessionStatsDisplay(data, isPlaying) {
        this.latestSessionData = data;
        this.latestSessionDuration = Number(data?.session_duration || 0);

        // Songs listened
        const songsEl = document.getElementById('songs-listened');
        if (songsEl) songsEl.textContent = Number(data?.songs_listened || 0);
        
        // Live playtime tracking
        const liveSeconds = (this.isPlaying && this.playStartTime) 
            ? ((Date.now() - this.playStartTime) / 1000) 
            : 0;
        const actualPlayTime = this.totalPlayTime + liveSeconds;

        // Session duration (only update if playing or available)
        const durationEl = document.getElementById('session-duration');
        if (durationEl) {
            const displayTime = isPlaying ? actualPlayTime : Number(data?.session_duration || actualPlayTime);
            const minutes = Math.floor(displayTime / 60);
            const seconds = Math.floor(displayTime % 60);
            durationEl.textContent = minutes + ':' + seconds.toString().padStart(2, '0');
        }
        
        // Session resources with consumption (today's cumulative sessions changes)
        const sessionFuelEl = document.getElementById('session-fuel-change');
        const sessionGasEl = document.getElementById('session-gas-change');
        const sessionMcccEl = document.getElementById('session-mccc-change');
        
        let fuelChange = data?.resources_earned ? Number(data.resources_earned.fuel || 0) : 0;
        let gasChange = data?.resources_earned ? Number(data.resources_earned.gas || 0) : 0;
        let mcccChange = data?.resources_earned ? Number(data.resources_earned.mccc || 0) : 0;

        // If music is actively playing in this session, factor in uncommitted live flow
        if (isPlaying && liveSeconds > 0) {
            const netFuelRate = this.latestTierRates?.net_fuel_rate !== undefined 
                ? Number(this.latestTierRates.net_fuel_rate) 
                : -0.0000007;
            const gasRate = Number(this.latestTierRates?.gas_per_second || 0.0000003);
            const mcccRate = Number(this.latestTierRates?.mccc_per_second || 0.0000003521316);

            fuelChange -= Math.abs(netFuelRate) * liveSeconds;
            gasChange += gasRate * liveSeconds;
            mcccChange += mcccRate * liveSeconds;
        }

        if (sessionFuelEl) {
            // Fuel for listeners is ALWAYS negative consumption.
            // If zero or NaN, display -0.000000. If negative, display formatted negative value.
            if (!fuelChange || isNaN(fuelChange) || Object.is(fuelChange, -0)) {
                sessionFuelEl.textContent = '-0.000000';
            } else {
                sessionFuelEl.textContent = (-Math.abs(fuelChange)).toFixed(6);
            }
        }
        if (sessionGasEl) {
            const g = (isNaN(gasChange) || !gasChange) ? 0 : gasChange;
            sessionGasEl.textContent = (g >= 0 ? '+' : '') + g.toFixed(6);
        }
        if (sessionMcccEl) {
            const m = (isNaN(mcccChange) || !mcccChange) ? 0 : mcccChange;
            sessionMcccEl.textContent = (m >= 0 ? '+' : '') + m.toFixed(9);
        }
    },
    
    updateUserStatsDisplay(data) {
        const todaySongsEl = document.getElementById('user-songs-listened');
        const todayCommitsEl = document.getElementById('user-blockchain-commits');
        
        const songs = Number(data?.songs_listened_today ?? data?.songs_listened ?? 0);
        const commits = Number(data?.blockchain_commits_today ?? data?.songs_listened_today ?? data?.songs_listened ?? 0);
        if (todaySongsEl) todaySongsEl.textContent = isNaN(songs) ? 0 : songs;
        if (todayCommitsEl) todayCommitsEl.textContent = isNaN(commits) ? 0 : commits;
    },
    
    updateTierDisplay(data) {
        const tierEl = document.getElementById('current-tier');
        if (tierEl) {
            const tierName = data?.current_tier || 'Iron';
            const mult = Number(data?.multiplier || 1.0);
            tierEl.textContent = 'Tier ' + tierName + ' (' + (isNaN(mult) ? '1.0' : mult.toFixed(1)) + 'x)';
        }
    },
    
    updateRealtimeResourceRates(tierData) {
        if (!tierData || !tierData.rates) return;
        this.latestTierRates = tierData.rates;
        const rates = tierData.rates;

        // Listener net fuel rate is strictly negative (-0.0000007/s)
        const netFuelRate = -Math.abs(Number(rates.net_fuel_rate !== undefined ? rates.net_fuel_rate : (rates.fuel_per_second || -0.0000007)));
        const gasRate = Math.abs(Number(rates.gas_per_second || 0.0000003));
        const mcccRate = Math.abs(Number(rates.mccc_per_second || 0.0000003521316));

        const fuelFlowText = netFuelRate.toFixed(7) + '/s ⛽';
        const gasFlowText = '+' + gasRate.toFixed(7) + '/s 🛢️';
        const mcccFlowText = '+' + mcccRate.toFixed(10) + '/s 💎';

        // Update real-time resource change rates
        const fuelRateEl = document.getElementById('session-fuel-change-rate');
        const gasRateEl = document.getElementById('session-gas-change-rate');
        const mcccRateEl = document.getElementById('session-mccc-change-rate');
        
        if (fuelRateEl) fuelRateEl.textContent = fuelFlowText;
        if (gasRateEl) gasRateEl.textContent = gasFlowText;
        if (mcccRateEl) mcccRateEl.textContent = mcccFlowText;

        // Update main balance flow rates
        const balFuelFlowEl = document.getElementById('resource-fuel-flow');
        const balGasFlowEl = document.getElementById('resource-gas-flow');
        const balMcccFlowEl = document.getElementById('resource-mccc-flow');

        if (balFuelFlowEl) balFuelFlowEl.textContent = fuelFlowText;
        if (balGasFlowEl) balGasFlowEl.textContent = gasFlowText;
        if (balMcccFlowEl) balMcccFlowEl.textContent = mcccFlowText;

        // Update playtime flow rates if default / uncalculated
        const playFuelFlowEl = document.getElementById('playtime-fuel-flow');
        const playGasFlowEl = document.getElementById('playtime-gas-flow');
        const playMcccFlowEl = document.getElementById('playtime-mccc-flow');

        if (playFuelFlowEl && (!playFuelFlowEl.textContent || playFuelFlowEl.textContent.trim() === '0.000000 ⛽')) {
            playFuelFlowEl.textContent = fuelFlowText;
        }
        if (playGasFlowEl && (!playGasFlowEl.textContent || playGasFlowEl.textContent.trim() === '0.000000 🛢️')) {
            playGasFlowEl.textContent = gasFlowText;
        }
        if (playMcccFlowEl && (!playMcccFlowEl.textContent || playMcccFlowEl.textContent.trim().startsWith('0.0000000000'))) {
            playMcccFlowEl.textContent = mcccFlowText;
        }
    },
    
    updateDailySnapshotDisplay(data) {
        if (!data || data.error) return;
        // Update blockchain snapshot display
        const dateEl = document.getElementById('snapshot-date');
        const playtimeEl = document.getElementById('snapshot-playtime');
        const logCountEl = document.getElementById('snapshot-log-count');
        
        if (dateEl) dateEl.textContent = data.date || '';
        if (playtimeEl) {
            const playtimeSeconds = Math.floor(Number(data.track_playtime_seconds || 0));
            const hours = Math.floor(playtimeSeconds / 3600);
            const minutes = Math.floor((playtimeSeconds % 3600) / 60);
            const seconds = playtimeSeconds % 60;
            
            if (hours > 0) {
                playtimeEl.textContent = `${hours}h ${minutes}m ${seconds}s`;
            } else if (minutes > 0) {
                playtimeEl.textContent = `${minutes}m ${seconds}s`;
            } else {
                playtimeEl.textContent = `${seconds}s`;
            }
        }
        if (logCountEl) logCountEl.textContent = data.log_count ?? 0;
        
        // Update net resources
        const netFuelEl = document.getElementById('snapshot-net-fuel');
        const netGasEl = document.getElementById('snapshot-net-gas');
        const netMcccEl = document.getElementById('snapshot-net-mccc');
        
        const netRes = data.net_resources || {};
        const nFuel = Number(netRes.fuel || 0);
        const nGas = Number(netRes.gas || 0);
        const nMccc = Number(netRes.mccc || 0);
        if (netFuelEl) netFuelEl.textContent = (nFuel >= 0 ? '+' : '') + nFuel.toFixed(6);
        if (netGasEl) netGasEl.textContent = (nGas >= 0 ? '+' : '') + nGas.toFixed(6);
        if (netMcccEl) netMcccEl.textContent = (nMccc >= 0 ? '+' : '') + nMccc.toFixed(9);
        
        // Update activist/passivist breakdown
        const activistFuelEl = document.getElementById('snapshot-activist-fuel');
        const passivistFuelEl = document.getElementById('snapshot-passivist-fuel');
        
        if (activistFuelEl) {
            const actFuel = data.activist_resources ? Number(data.activist_resources.fuel || 0) : 0;
            activistFuelEl.textContent = (actFuel === 0 ? '-0.000000' : (-Math.abs(actFuel)).toFixed(6));
        }
        if (passivistFuelEl) {
            const pasFuel = data.passivist_resources ? Number(data.passivist_resources.fuel || 0) : 0;
            passivistFuelEl.textContent = (pasFuel >= 0 ? '+' : '') + pasFuel.toFixed(6);
        }
    },
    
    // UI functions
    toggleResourceSidebar() {
        const sidebar = document.getElementById('resource-tracker-sidebar');
        
        if (sidebar) {
            sidebar.classList.toggle('show');
            
            if (sidebar.classList.contains('show')) {
                this.updateAllResourceData();
            }
        }
    },

    hideResourceSidebar() {
        const sidebar = document.getElementById('resource-tracker-sidebar');
        if (sidebar) {
            sidebar.classList.remove('show');
        }
    },

    showPlaytimeResources() {
        // Toggle the playtime resources section
        const section = document.getElementById('playtime-resources-section');
        
        if (!section) {
            console.error('🛢️ playtime-resources-section not found!');
            return;
        }
        
        if (section.style.display === 'none' || section.style.display === '') {
            section.style.display = 'block';
            this.calculatePlaytimeResources();
        } else {
            section.style.display = 'none';
        }
    },
    
    async calculatePlaytimeResources() {
        try {
            // Get current tier data
            const tierData = await this.fetchTierConstants();
            const rates = tierData?.rates || this.latestTierRates || {};
            
            // FUEL is always negative for listeners (consumption)
            const netFuelRate = -Math.abs(Number(rates.net_fuel_rate !== undefined ? rates.net_fuel_rate : (rates.fuel_per_second || -0.0000007)));
            const gasRate = Math.abs(Number(rates.gas_per_second || 0.0000003));
            const mcccRate = Math.abs(Number(rates.mccc_per_second || 0.0000003521316));

            // Strictly measure THIS CURRENT SESSION'S playtime (or fallback to latest today's session duration)
            const liveSeconds = (this.isPlaying && this.playStartTime) ? ((Date.now() - this.playStartTime) / 1000) : 0;
            let thisSessionDuration = Math.max(0, this.totalPlayTime + liveSeconds);
            if (thisSessionDuration <= 0 && this.latestSessionDuration && this.latestSessionDuration > 0) {
                thisSessionDuration = this.latestSessionDuration;
            }

            // Compute playtime fuel (negative for listeners), gas, mccc strictly for this session
            const fuelSpent = thisSessionDuration * netFuelRate;
            const gasEarned = thisSessionDuration * gasRate;
            const mcccEarned = thisSessionDuration * mcccRate;

            // Update playtime resources display with negative fuel for listeners
            const fuelEl = document.getElementById('playtime-fuel');
            const gasEl = document.getElementById('playtime-gas');
            const mcccEl = document.getElementById('playtime-mccc');
            
            if (fuelEl) {
                if (fuelSpent === 0 || Object.is(fuelSpent, -0) || isNaN(fuelSpent)) {
                    fuelEl.textContent = '-0.000000';
                } else {
                    fuelEl.textContent = (-Math.abs(fuelSpent)).toFixed(6);
                }
            }
            if (gasEl) {
                const g = isNaN(gasEarned) ? 0 : gasEarned;
                gasEl.textContent = (g >= 0 ? '+' : '') + g.toFixed(6);
            }
            if (mcccEl) {
                const m = isNaN(mcccEarned) ? 0 : mcccEarned;
                mcccEl.textContent = (m >= 0 ? '+' : '') + m.toFixed(10);
            }
            
            // Update flow rates (show per-second rates)
            const fuelFlowEl = document.getElementById('playtime-fuel-flow');
            const gasFlowEl = document.getElementById('playtime-gas-flow');
            const mcccFlowEl = document.getElementById('playtime-mccc-flow');
            
            if (fuelFlowEl) fuelFlowEl.textContent = netFuelRate.toFixed(7) + '/s ⛽';
            if (gasFlowEl) gasFlowEl.textContent = '+' + gasRate.toFixed(7) + '/s 🛢️';
            if (mcccFlowEl) mcccFlowEl.textContent = '+' + mcccRate.toFixed(10) + '/s 💎';
            
            // Update total time display for THIS SESSION
            const totalTimeEl = document.getElementById('playtime-total-time');
            if (totalTimeEl) {
                const totalSec = Math.floor(thisSessionDuration);
                const hours = Math.floor(totalSec / 3600);
                const minutes = Math.floor((totalSec % 3600) / 60);
                const seconds = totalSec % 60;
                
                if (hours > 0) {
                    totalTimeEl.textContent = `${hours}h ${minutes}m ${seconds}s`;
                } else if (minutes > 0) {
                    totalTimeEl.textContent = `${minutes}m ${seconds}s`;
                } else {
                    totalTimeEl.textContent = `${seconds}s`;
                }
            }
            
            // Update tier display
            const tierEl = document.getElementById('current-tier');
            if (tierEl) {
                const tierName = tierData?.current_tier || 'Iron';
                const mult = Number(tierData?.multiplier || 1.0);
                tierEl.textContent = `Tier ${tierName} (${(isNaN(mult) ? '1.0' : mult.toFixed(1))}x)`;
            }
            
            console.log('🛢️ Playtime resources calculated (this session):', {
                fuelSpent: fuelSpent,
                fuelRate: netFuelRate,
                gasEarned: gasEarned,
                mcccEarned: mcccEarned,
                thisSessionDuration: thisSessionDuration
            });
            
        } catch (error) {
            console.error('🛢️ Error calculating playtime resources:', error);
        }
    },

    showTodayScoreboard() {
        console.log('🛢️ Showing today\'s scoreboard');
        // Add scoreboard popup logic here
    }
};

window.resourceTracker = resourceTracker;

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    // Check if resource tracker or playtime elements exist on this page
    const hasTracker = document.getElementById('resource-tracker-sidebar') || 
                       document.getElementById('playtime-resources-btn') || 
                       document.getElementById('i3-domino-rt') ||
                       document.querySelector('.playtime-btn, .playtime-button');
    if (!hasTracker) {
        console.log('🛢️ Resource tracker elements not found on this page - skipping resource tracker');
        return;
    }
            
    console.log('🛢️ Initializing NEW resource tracker...');
    resourceTracker.sessionStartTime = Date.now();
            
    setTimeout(() => {
        resourceTracker.init();
        console.log('🛢️ NEW Resource tracker initialized');
    }, 500);
});
