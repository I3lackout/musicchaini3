// Live Metricz JavaScript
document.addEventListener('DOMContentLoaded', function() {
    // Handle sub-navigation tabs
    const subNavTabs = document.querySelectorAll('.sub-nav-tab');
    const subsectionContents = document.querySelectorAll('.subsection-content');
    
    subNavTabs.forEach(tab => {
        tab.addEventListener('click', function() {
            // Remove active class from all tabs and contents
            subNavTabs.forEach(t => t.classList.remove('active'));
            subsectionContents.forEach(content => content.classList.remove('active'));
            
            // Add active class to clicked tab
            this.classList.add('active');
            
            // Show corresponding subsection
            const subsectionId = this.getAttribute('data-subsection');
            const targetContent = document.getElementById(subsectionId);
            if (targetContent) {
                targetContent.classList.add('active');
            }
        });
    });
    
    // Enhanced Camera Blink Effect
    const liveDot = document.querySelector('.live-dot');
    const liveText = document.querySelector('.live-text');
    
    if (liveDot) {
        // Add random variations to make it more realistic
        setInterval(() => {
            // Random blink intensity
            const blinkIntensity = 0.3 + Math.random() * 0.4;
            const blinkDuration = 0.1 + Math.random() * 0.2;
            
            // Apply random variations
            liveDot.style.animationDuration = (1.2 + Math.random() * 0.6) + 's';
            liveDot.style.filter = `brightness(${0.8 + Math.random() * 0.4})`;
            
            // Random occasional faster blink
            if (Math.random() > 0.8) {
                liveDot.style.animationDuration = '0.3s';
                setTimeout(() => {
                    liveDot.style.animationDuration = (1.2 + Math.random() * 0.6) + 's';
                }, 300);
            }
        }, 2000);
        
        // Add occasional red flash effect
        setInterval(() => {
            if (Math.random() > 0.7) {
                liveDot.style.background = '#ff3333';
                liveDot.style.boxShadow = '0 0 20px rgba(255, 0, 0, 0.8)';
                setTimeout(() => {
                    liveDot.style.background = '#ff0000';
                    liveDot.style.boxShadow = '0 0 0 0 rgba(255, 0, 0, 0.7)';
                }, 100);
            }
        }, 3000 + Math.random() * 4000);
    }
    
    if (liveText) {
        // Add text flickering variations
        setInterval(() => {
            if (Math.random() > 0.85) {
                liveText.style.opacity = '0.6';
                liveText.style.color = '#ff3333';
                setTimeout(() => {
                    liveText.style.opacity = '1';
                    liveText.style.color = '#ff0000';
                }, 50 + Math.random() * 100);
            }
        }, 1000 + Math.random() * 2000);
    }
    
    // Helper function to safely update element text
    function safeUpdateElement(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = value;
        }
    }
    
    // Helper function to set default values when API fails
    function updateGlobalMetricsWithDefaults() {
        const defaults = {
            'global-active-listeners-per-min': 0,
            'global-current-sessions-per-min': 0,
            'global-active-tracks-per-min': 0,
            'global-mccc-per-min': '0.0000',
            'global-active-listeners-last-min': 0,
            'global-current-sessions-last-min': 0,
            'global-active-tracks-last-min': 0,
            'global-mccc-last-min': '0.0000',
            'global-active-listeners-per-hour': 0,
            'global-current-sessions-per-hour': 0,
            'global-active-tracks-per-hour': 0,
            'global-mccc-per-hour': '0.0000',
            'global-active-listeners-last-hour': 0,
            'global-current-sessions-last-hour': 0,
            'global-active-tracks-last-hour': 0,
            'global-mccc-last-hour': '0.0000',
            'global-active-listeners-per-day': 0,
            'global-current-sessions-per-day': 0,
            'global-active-tracks-per-day': 0,
            'global-mccc-per-day': '0.0000',
            'global-active-listeners-last-day': 0,
            'global-current-sessions-last-day': 0,
            'global-active-tracks-last-day': 0,
            'global-mccc-last-day': '0.0000',
            'user-mccc-flow-per-min': '0.0000',
            'user-fuel-flow-per-min': '0.0000',
            'user-gas-flow-per-min': '0.0000',
            'user-net-resources-per-min': '0.0000',
            'user-mccc-flow-last-min': '0.0000',
            'user-fuel-flow-last-min': '0.0000',
            'user-gas-flow-last-min': '0.0000',
            'user-net-resources-last-min': '0.0000',
            'user-mccc-flow-per-hour': '0.0000',
            'user-fuel-flow-per-hour': '0.0000',
            'user-gas-flow-per-hour': '0.0000',
            'user-net-resources-per-hour': '0.0000',
            'user-mccc-flow-last-hour': '0.0000',
            'user-fuel-flow-last-hour': '0.0000',
            'user-gas-flow-last-hour': '0.0000',
            'user-net-resources-last-hour': '0.0000',
            'user-mccc-flow-per-day': '0.0000',
            'user-fuel-flow-per-day': '0.0000',
            'user-gas-flow-per-day': '0.0000',
            'user-net-resources-per-day': '0.0000',
            'user-mccc-flow-last-day': '0.0000',
            'user-fuel-flow-last-day': '0.0000',
            'user-gas-flow-last-day': '0.0000',
            'user-net-resources-last-day': '0.0000',
            // PIA/TIA Metrics
            'system-interactions-per-min': 0,
            'live-likes-per-min': 0,
            'live-boosts-per-min': 0,
            'live-downloads-per-min': 0,
            'live-comments-per-min': 0,
            'live-follow-per-min': 0,
            // System Calls Metrics
            'api-calls-per-min': 0,
            'db-queries-per-min': 0,
            'blockchain-writes-per-min': 0,
            'resource-updates-per-min': 0,
            'ad-impressions-per-min': 0,
            'ad-clicks-per-min': 0,
            'ad-revenue-per-min': '0.0000',
            'api-calls-last-min': 0,
            'db-queries-last-min': 0,
            'blockchain-writes-last-min': 0,
            'resource-updates-last-min': 0,
            'ad-impressions-last-min': 0,
            'ad-clicks-last-min': 0,
            'api-calls-per-hour': 0,
            'db-queries-per-hour': 0,
            'blockchain-writes-per-hour': 0,
            'resource-updates-per-hour': 0,
            'ad-impressions-per-hour': 0,
            'ad-clicks-per-hour': 0,
            'api-calls-last-hour': 0,
            'db-queries-last-hour': 0,
            'blockchain-writes-last-hour': 0,
            'resource-updates-last-hour': 0,
            'ad-impressions-last-hour': 0,
            'ad-clicks-last-hour': 0
        };
        
        Object.keys(defaults).forEach(id => {
            const element = document.getElementById(id);
            if (element) {
                element.textContent = defaults[id];
            }
        });
    }
    
    // Live metrics update function (connect to new Live Metricz API)
    function updateLiveMetrics() {
        // Fetch global metrics (no login required)
        fetch('/live_metrics_global')
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.json();
            })
            .then(data => {
                // Check if API returned an error
                if (data.error) {
                    console.error('API Error:', data.error);
                    // Set default values to prevent undefined errors
                    updateGlobalMetricsWithDefaults();
                    return;
                }
                
                // Check if expected structure exists
                if (!data.per_minute || !data.per_minute.current || !data.per_minute.last) {
                    console.error('Invalid API response structure:', data);
                    updateGlobalMetricsWithDefaults();
                    return;
                }
                
                // Update Global Listeners - Current Minute
                safeUpdateElement('global-active-listeners-per-min', data.per_minute.current.active_listeners || 0);
                safeUpdateElement('global-current-sessions-per-min', data.per_minute.current.current_sessions || 0);
                safeUpdateElement('global-active-tracks-per-min', data.per_minute.current.active_tracks || 0);
                safeUpdateElement('global-mccc-per-min', (data.per_minute.current.global_mccc_per_min || 0).toFixed(4));
                
                // Update Global Listeners - Last Minute
                safeUpdateElement('global-active-listeners-last-min', data.per_minute.last.active_listeners || 0);
                safeUpdateElement('global-current-sessions-last-min', data.per_minute.last.current_sessions || 0);
                safeUpdateElement('global-active-tracks-last-min', data.per_minute.last.active_tracks || 0);
                safeUpdateElement('global-mccc-last-min', (data.per_minute.last.global_mccc_per_min || 0).toFixed(4));
                
                // Update Global Listeners - Current Hour
                safeUpdateElement('global-active-listeners-per-hour', data.per_hour.current.active_listeners || 0);
                safeUpdateElement('global-current-sessions-per-hour', data.per_hour.current.current_sessions || 0);
                safeUpdateElement('global-active-tracks-per-hour', data.per_hour.current.active_tracks || 0);
                safeUpdateElement('global-mccc-per-hour', (data.per_hour.current.global_mccc_per_hour || 0).toFixed(4));
                
                // Update Global Listeners - Last Hour
                safeUpdateElement('global-active-listeners-last-hour', data.per_hour.last.active_listeners || 0);
                safeUpdateElement('global-current-sessions-last-hour', data.per_hour.last.current_sessions || 0);
                safeUpdateElement('global-active-tracks-last-hour', data.per_hour.last.active_tracks || 0);
                safeUpdateElement('global-mccc-last-hour', (data.per_hour.last.global_mccc_per_hour || 0).toFixed(4));
                
                // Update Global Listeners - Current Day
                safeUpdateElement('global-active-listeners-per-day', data.per_day.current.active_listeners || 0);
                safeUpdateElement('global-current-sessions-per-day', data.per_day.current.current_sessions || 0);
                safeUpdateElement('global-active-tracks-per-day', data.per_day.current.active_tracks || 0);
                safeUpdateElement('global-mccc-per-day', (data.per_day.current.global_mccc_per_day || 0).toFixed(4));
                
                // Update Global Listeners - Last Day
                safeUpdateElement('global-active-listeners-last-day', data.per_day.last.active_listeners || 0);
                safeUpdateElement('global-current-sessions-last-day', data.per_day.last.current_sessions || 0);
                safeUpdateElement('global-active-tracks-last-day', data.per_day.last.active_tracks || 0);
                safeUpdateElement('global-mccc-last-day', (data.per_day.last.global_mccc_per_day || 0).toFixed(4));
                
                // Update User Resources - Current Minute
                safeUpdateElement('user-mccc-flow-per-min', (data.per_minute.current.user_mccc_flow || 0).toFixed(4));
                safeUpdateElement('user-fuel-flow-per-min', (data.per_minute.current.user_fuel_flow || 0).toFixed(4));
                safeUpdateElement('user-gas-flow-per-min', (data.per_minute.current.user_gas_flow || 0).toFixed(4));
                safeUpdateElement('user-net-resources-per-min', ((data.per_minute.current.user_mccc_flow || 0) + (data.per_minute.current.user_fuel_flow || 0) + (data.per_minute.current.user_gas_flow || 0)).toFixed(4));
                
                // Update User Resources - Last Minute
                safeUpdateElement('user-mccc-flow-last-min', (data.per_minute.last.user_mccc_flow || 0).toFixed(4));
                safeUpdateElement('user-fuel-flow-last-min', (data.per_minute.last.user_fuel_flow || 0).toFixed(4));
                safeUpdateElement('user-gas-flow-last-min', (data.per_minute.last.user_gas_flow || 0).toFixed(4));
                safeUpdateElement('user-net-resources-last-min', ((data.per_minute.last.user_mccc_flow || 0) + (data.per_minute.last.user_fuel_flow || 0) + (data.per_minute.last.user_gas_flow || 0)).toFixed(4));
                
                // Update User Resources - Current Hour
                safeUpdateElement('user-mccc-flow-per-hour', (data.per_hour.current.user_mccc_flow || 0).toFixed(4));
                safeUpdateElement('user-fuel-flow-per-hour', (data.per_hour.current.user_fuel_flow || 0).toFixed(4));
                safeUpdateElement('user-gas-flow-per-hour', (data.per_hour.current.user_gas_flow || 0).toFixed(4));
                safeUpdateElement('user-net-resources-per-hour', ((data.per_hour.current.user_mccc_flow || 0) + (data.per_hour.current.user_fuel_flow || 0) + (data.per_hour.current.user_gas_flow || 0)).toFixed(4));
                
                // Update User Resources - Last Hour
                safeUpdateElement('user-mccc-flow-last-hour', (data.per_hour.last.user_mccc_flow || 0).toFixed(4));
                safeUpdateElement('user-fuel-flow-last-hour', (data.per_hour.last.user_fuel_flow || 0).toFixed(4));
                safeUpdateElement('user-gas-flow-last-hour', (data.per_hour.last.user_gas_flow || 0).toFixed(4));
                safeUpdateElement('user-net-resources-last-hour', ((data.per_hour.last.user_mccc_flow || 0) + (data.per_hour.last.user_fuel_flow || 0) + (data.per_hour.last.user_gas_flow || 0)).toFixed(4));
                
                // Update User Resources - Current Day
                safeUpdateElement('user-mccc-flow-per-day', (data.per_day.current.user_mccc_flow || 0).toFixed(4));
                safeUpdateElement('user-fuel-flow-per-day', (data.per_day.current.user_fuel_flow || 0).toFixed(4));
                safeUpdateElement('user-gas-flow-per-day', (data.per_day.current.user_gas_flow || 0).toFixed(4));
                safeUpdateElement('user-net-resources-per-day', ((data.per_day.current.user_mccc_flow || 0) + (data.per_day.current.user_fuel_flow || 0) + (data.per_day.current.user_gas_flow || 0)).toFixed(4));
                
                // Update User Resources - Last Day
                safeUpdateElement('user-mccc-flow-last-day', (data.per_day.last.user_mccc_flow || 0).toFixed(4));
                safeUpdateElement('user-fuel-flow-last-day', (data.per_day.last.user_fuel_flow || 0).toFixed(4));
                safeUpdateElement('user-gas-flow-last-day', (data.per_day.last.user_gas_flow || 0).toFixed(4));
                safeUpdateElement('user-net-resources-last-day', ((data.per_day.last.user_mccc_flow || 0) + (data.per_day.last.user_fuel_flow || 0) + (data.per_day.last.user_gas_flow || 0)).toFixed(4));
                
                // Update interaction metrics (SIAS)
                safeUpdateElement('system-interactions-per-min', data.per_minute.current.live_interactions_per_min || 0);
                safeUpdateElement('live-likes-per-min', data.per_minute.current.live_likes_per_min || 0);
                safeUpdateElement('live-boosts-per-min', data.per_minute.current.live_boosts_per_min || 0);
                safeUpdateElement('live-downloads-per-min', data.per_minute.current.live_downloads_per_min || 0);
                safeUpdateElement('live-follow-per-min', data.per_minute.current.live_follows_per_min || 0);
                
                // Update interaction metrics - last minute
                safeUpdateElement('system-interactions-last-min', data.per_minute.last.live_interactions_per_min || 0);
                safeUpdateElement('live-likes-last-min', data.per_minute.last.live_likes_per_min || 0);
                safeUpdateElement('live-boosts-last-min', data.per_minute.last.live_boosts_per_min || 0);
                safeUpdateElement('live-downloads-last-min', data.per_minute.last.live_downloads_per_min || 0);
                safeUpdateElement('live-follow-last-min', data.per_minute.last.live_follows_per_min || 0);
                
                // Update interaction metrics - current hour (using per_minute data as proxy)
                safeUpdateElement('system-interactions-per-hour', (data.per_minute.current.live_interactions_per_min || 0) * 60);
                safeUpdateElement('live-likes-per-hour', (data.per_minute.current.live_likes_per_min || 0) * 60);
                safeUpdateElement('live-boosts-per-hour', (data.per_minute.current.live_boosts_per_min || 0) * 60);
                safeUpdateElement('live-downloads-per-hour', (data.per_minute.current.live_downloads_per_min || 0) * 60);
                safeUpdateElement('live-follow-per-hour', (data.per_minute.current.live_follows_per_min || 0) * 60);
                
                // Update interaction metrics - last hour (using per_minute data as proxy)
                safeUpdateElement('system-interactions-last-hour', (data.per_minute.last.live_interactions_per_min || 0) * 60);
                safeUpdateElement('live-likes-last-hour', (data.per_minute.last.live_likes_per_min || 0) * 60);
                safeUpdateElement('live-boosts-last-hour', (data.per_minute.last.live_boosts_per_min || 0) * 60);
                safeUpdateElement('live-downloads-last-hour', (data.per_minute.last.live_downloads_per_min || 0) * 60);
                safeUpdateElement('live-follow-last-hour', (data.per_minute.last.live_follows_per_min || 0) * 60);
                
                // Update interaction metrics - current day (using per_hour data as proxy)
                safeUpdateElement('system-interactions-per-day', (data.per_hour.current.live_interactions_per_min || 0) * 60 * 24);
                safeUpdateElement('live-likes-per-day', (data.per_hour.current.live_likes_per_min || 0) * 60 * 24);
                safeUpdateElement('live-boosts-per-day', (data.per_hour.current.live_boosts_per_min || 0) * 60 * 24);
                safeUpdateElement('live-downloads-per-day', (data.per_hour.current.live_downloads_per_min || 0) * 60 * 24);
                safeUpdateElement('live-follow-per-day', (data.per_hour.current.live_follows_per_min || 0) * 60 * 24);
                
                // Update interaction metrics - last day (using per_hour data as proxy)
                safeUpdateElement('system-interactions-last-day', (data.per_hour.last.live_interactions_per_min || 0) * 60 * 24);
                safeUpdateElement('live-likes-last-day', (data.per_hour.last.live_likes_per_min || 0) * 60 * 24);
                safeUpdateElement('live-boosts-last-day', (data.per_hour.last.live_boosts_per_min || 0) * 60 * 24);
                safeUpdateElement('live-downloads-last-day', (data.per_hour.last.live_downloads_per_min || 0) * 60 * 24);
                safeUpdateElement('live-follow-last-day', (data.per_hour.last.live_follows_per_min || 0) * 60 * 24);
                
                // Update system calls metrics
                safeUpdateElement('blockchain-writes-last-min', data.per_minute.last.blockchain_writes_per_min || 0);
                safeUpdateElement('resource-updates-last-min', data.per_minute.last.resource_updates_per_min || 0);
                safeUpdateElement('ad-impressions-last-min', data.per_minute.last.ad_impressions_per_min || 0);
                safeUpdateElement('ad-clicks-last-min', data.per_minute.last.ad_clicks_per_min || 0);
                
                // Update system calls metrics - current hour (using per_minute data as proxy)
                safeUpdateElement('api-calls-per-hour', (data.per_minute.current.api_calls_per_min || 0) * 60);
                safeUpdateElement('db-queries-per-hour', (data.per_minute.current.db_queries_per_min || 0) * 60);
                safeUpdateElement('blockchain-writes-per-hour', (data.per_minute.current.blockchain_writes_per_min || 0) * 60);
                safeUpdateElement('resource-updates-per-hour', (data.per_minute.current.resource_updates_per_min || 0) * 60);
                safeUpdateElement('ad-impressions-per-hour', (data.per_minute.current.ad_impressions_per_min || 0) * 60);
                safeUpdateElement('ad-clicks-per-hour', (data.per_minute.current.ad_clicks_per_min || 0) * 60);
                
                // Update system calls metrics - last hour (using per_minute data as proxy)
                safeUpdateElement('api-calls-last-hour', (data.per_minute.last.api_calls_per_min || 0) * 60);
                safeUpdateElement('db-queries-last-hour', (data.per_minute.last.db_queries_per_min || 0) * 60);
                safeUpdateElement('blockchain-writes-last-hour', (data.per_minute.last.blockchain_writes_per_min || 0) * 60);
                safeUpdateElement('resource-updates-last-hour', (data.per_minute.last.resource_updates_per_min || 0) * 60);
                safeUpdateElement('ad-impressions-last-hour', (data.per_minute.last.ad_impressions_per_min || 0) * 60);
                safeUpdateElement('ad-clicks-last-hour', (data.per_minute.last.ad_clicks_per_min || 0) * 60);
                
                // Update metric change indicators
                updateMetricChanges(data);
                
                // Trigger camera effect when metrics update
                if (liveDot && data.per_minute.current.active_listeners > 0) {
                    liveDot.style.background = '#ff3333';
                    liveDot.style.boxShadow = '0 0 25px rgba(255, 0, 0, 1)';
                    setTimeout(() => {
                        liveDot.style.background = '#ff0000';
                        liveDot.style.boxShadow = '0 0 0 0 rgba(255, 0, 0, 0.7)';
                    }, 200);
                }
            })
            .catch(error => {
                console.error('Error fetching global live metrics:', error);
                // Fallback to mock data
                updateMockMetrics();
            });
        
        // No need for second fetch since we're using global endpoint
    }
    
    // Update metric change indicators (percentage changes)
    function updateMetricChanges(data) {
        // Calculate and update percentage changes for current vs last period
        const metrics = [
            'active_listeners', 'current_sessions', 'active_tracks', 'global_mccc_per_min'
        ];
        
        const periods = [
            { current: 'per_minute.current', last: 'per_minute.last', suffix: 'per-min' },
            { current: 'per_hour.current', last: 'per_hour.last', suffix: 'per-hour' },
            { current: 'per_day.current', last: 'per_day.last', suffix: 'per-day' }
        ];
        
        periods.forEach(period => {
            metrics.forEach(metric => {
                const currentValue = getNestedValue(data, period.current + '.' + metric) || 0;
                const lastValue = getNestedValue(data, period.last + '.' + metric) || 0;
                const changePercent = lastValue > 0 ? ((currentValue - lastValue) / lastValue * 100) : 0;
                
                const elementId = metric.replace(/_/g, '-') + '-' + period.suffix;
                const changeElement = document.getElementById(elementId)?.nextElementSibling;
                
                if (changeElement && changeElement.classList.contains('metric-change')) {
                    if (changePercent > 0) {
                        changeElement.textContent = `+${changePercent.toFixed(1)}%`;
                        changeElement.className = 'metric-change positive';
                    } else if (changePercent < 0) {
                        changeElement.textContent = `${changePercent.toFixed(1)}%`;
                        changeElement.className = 'metric-change negative';
                    } else {
                        changeElement.textContent = `→${changePercent.toFixed(1)}%`;
                        changeElement.className = 'metric-change neutral';
                    }
                }
            });
        });
    }
    
    // Helper function to get nested values
    function getNestedValue(obj, path) {
        return path.split('.').reduce((current, key) => current && current[key], obj);
    }
    
    // Fallback mock metrics
    function updateMockMetrics() {
        const mockData = {
            current_minute: { active_listeners: 12, current_sessions: 8, active_tracks: 5, global_mccc_per_min: 0.0037, user_mccc_flow: 0.00031, user_fuel_flow: 0.00013, user_gas_flow: 0.000076, user_net_resources: 0.000104 },
            last_minute: { active_listeners: 10, current_sessions: 7, active_tracks: 4, global_mccc_per_min: 0.0031, user_mccc_flow: 0.00028, user_fuel_flow: 0.00011, user_gas_flow: 0.000065, user_net_resources: 0.000095 },
            current_hour: { active_listeners: 45, current_sessions: 32, active_tracks: 18, global_mccc_per_hour: 0.185, user_mccc_flow: 0.0186, user_fuel_flow: 0.0078, user_gas_flow: 0.0045, user_net_resources: 0.0062 },
            last_hour: { active_listeners: 38, current_sessions: 28, active_tracks: 15, global_mccc_per_hour: 0.156, user_mccc_flow: 0.0168, user_fuel_flow: 0.0071, user_gas_flow: 0.0041, user_net_resources: 0.0056 },
            current_day: { active_listeners: 520, current_sessions: 380, active_tracks: 210, global_mccc_per_day: 2.14, user_mccc_flow: 0.215, user_fuel_flow: 0.091, user_gas_flow: 0.053, user_net_resources: 0.072 },
            last_day: { active_listeners: 485, current_sessions: 355, active_tracks: 195, global_mccc_per_day: 1.98, user_mccc_flow: 0.198, user_fuel_flow: 0.084, user_gas_flow: 0.049, user_net_resources: 0.067 }
        };
        
        // Apply mock data to all elements
        Object.keys(mockData).forEach(period => {
            Object.keys(mockData[period]).forEach(metric => {
                const value = mockData[period][metric];
                const elementId = metric.replace(/_/g, '-') + '-' + period.replace('_', '-');
                const element = document.getElementById(elementId);
                if (element) {
                    element.textContent = typeof value === 'number' ? value.toFixed(4) : value;
                }
            });
        });
        
        updateMetricChanges(mockData);
    }
    
    // Initial update
    updateLiveMetrics();
    
    // Update every 5 seconds for real-time metrics (reduced from 1 second to prevent database overload)
    setInterval(updateLiveMetrics, 5000);
    
    // Connect to SSE stream for real-time updates (only if user is logged in)
    try {
        const eventSource = new EventSource('/api/creator/live/stream');
        
        eventSource.onmessage = function(event) {
            const data = JSON.parse(event.data);
            updateLiveMetrics(); // Refresh all metrics
        };
        
        eventSource.onerror = function(event) {
            console.warn('SSE connection interrupted, falling back to polling');
            eventSource.close();
            // Continue with regular polling - SSE is enhancement, not requirement
        };
    } catch (error) {
        console.warn('SSE not available, using polling only');
        // Continue with regular polling
    }
});
