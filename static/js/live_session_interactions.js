/**
 * Live Session Interactions System
 * Handles love, boost, tip interactions and viewer resource tracking
 */

class LiveSessionInteractions {
    constructor(sessionId, isHost = false) {
        this.sessionId = sessionId;
        this.isHost = isHost;
        this.isJoined = false;
        this.isPaused = false;
        this.lastActivity = Date.now();
        
        // Resource tracking
        this.viewerResources = {
            mccc_earned: 0,
            fuel_earned: 0,
            gas_burned: 0,
            total_watch_time: 0
        };
        
        // Session economics
        this.sessionEconomics = null;
        
        // Timers
        this.resourceUpdateInterval = null;
        this.economicsUpdateInterval = null;
        
        this.init();
    }
    
    /**
     * Get CSRF token from meta tag
     */
    getCsrfToken() {
        const metaTag = document.querySelector('meta[name="csrf-token"]');
        return metaTag ? metaTag.getAttribute('content') : '';
    }
    
    async init() {
        console.log('🎯 Initializing Live Session Interactions');
        
        // Join the session
        await this.joinSession();
        
        // Start resource tracking
        this.startResourceTracking();
        
        // Start economics updates
        this.startEconomicsUpdates();
        
        // Setup UI event listeners
        this.setupUIEventListeners();
        
        // Setup page visibility tracking
        this.setupVisibilityTracking();
        
        console.log('✅ Live Session Interactions initialized');
    }
    
    async joinSession() {
        try {
            const response = await fetch(`/api/live_session/${this.sessionId}/viewer/join`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            // Check if response is JSON before parsing
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                // If not JSON, likely a redirect to login
                console.error('❌ Session requires authentication');
                this.showNotification('Please login to join session', 'warning');
                return;
            }
            
            const result = await response.json();
            if (result.success) {
                this.isJoined = true;
                this.lastActivity = Date.now();
                console.log('✅ Joined session successfully');
                this.showNotification('Joined session successfully', 'success');
            } else {
                console.error('❌ Failed to join session:', result.error);
                this.showNotification(result.error || 'Failed to join session', 'error');
            }
        } catch (error) {
            console.error('❌ Error joining session:', error);
            this.showNotification('Error joining session', 'error');
        }
    }
    
    async leaveSession() {
        try {
            // Stop tracking
            this.stopResourceTracking();
            this.stopEconomicsUpdates();
            
            // Final resource update
            await this.updateResources(true);
            
            const response = await fetch(`/api/live_session/${this.sessionId}/viewer/leave`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            // Check if response is JSON before parsing
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                console.error('❌ Leave session requires authentication');
                return;
            }
            
            const result = await response.json();
            if (result.success) {
                this.isJoined = false;
                console.log('✅ Left session successfully');
                this.showNotification('Left session successfully', 'success');
                
                // Show resource summary
                if (result.resource_deltas) {
                    this.showResourceSummary(result.resource_deltas);
                }
            } else {
                console.error('❌ Failed to leave session:', result.error);
            }
        } catch (error) {
            console.error('❌ Error leaving session:', error);
        }
    }
    
    async pauseSession() {
        if (this.isPaused) return;
        
        try {
            const response = await fetch(`/api/live_session/${this.sessionId}/viewer/pause`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            // Check if response is JSON before parsing
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                console.error('❌ Pause session requires authentication');
                return;
            }
            
            const result = await response.json();
            if (result.success) {
                this.isPaused = true;
                console.log('✅ Session paused');
                this.showNotification('Stream paused', 'info');
            }
        } catch (error) {
            console.error('❌ Error pausing session:', error);
        }
    }
    
    async resumeSession() {
        if (!this.isPaused) return;
        
        try {
            const response = await fetch(`/api/live_session/${this.sessionId}/viewer/resume`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            // Check if response is JSON before parsing
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                console.error('❌ Resume session requires authentication');
                return;
            }
            
            const result = await response.json();
            if (result.success) {
                this.isPaused = false;
                this.lastActivity = Date.now();
                console.log('✅ Session resumed');
                this.showNotification('Stream resumed', 'info');
            }
        } catch (error) {
            console.error('❌ Error resuming session:', error);
        }
    }
    
    async sendInteraction(interactionType, multiplier = 1, customAmount = null, message = '') {
        try {
            // Prevent hosts from sending interactions
            if (this.isHost) {
                console.error('🚫 Hosts cannot send interactions to their own session');
                return;
            }
            
            // Build request payload - always use MCCC
            const payload = {
                interaction_type: interactionType,
                resource_type: 'MCCC',  // Always use MCCC now
                message: message
            };
            
            // Handle multiplier vs custom amount
            if (multiplier === 'custom' && customAmount) {
                payload.custom_amount = customAmount;
            } else if (multiplier !== 'custom') {
                payload.multiplier = parseInt(multiplier);
            } else {
                console.error('❌ Invalid interaction parameters');
                return;
            }
            
            const response = await fetch(`/api/live_session/${this.sessionId}/interact`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin',
                body: JSON.stringify(payload)
            });
            
            // Check if response is successful before parsing
            if (!response.ok) {
                // Handle different error types appropriately
                if (response.status === 401) {
                    console.error('❌ Send interaction requires authentication');
                    this.showNotification('Please login to send interactions', 'warning');
                    return;
                } else if (response.status === 500) {
                    console.error('❌ Server error processing interaction');
                    this.showNotification('Server error occurred. Please try again.', 'error');
                    return;
                } else {
                    console.error(`❌ Failed to send ${interactionType}: HTTP ${response.status}`);
                    this.showNotification(`Failed to send interaction: ${response.status}`, 'error');
                    return;
                }
            }
            
            // Check if response is JSON before parsing
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                console.error('❌ Unexpected response format from server');
                this.showNotification('Unexpected server response. Please try again.', 'error');
                return;
            }
            
            const result = await response.json();
            if (result.success) {
                console.log(`✅ ${interactionType} sent successfully`);
                this.showNotification(result.message, 'success');
                this.animateInteraction(interactionType);
                
                // Add SIA message to chat
                this.addSIAMessageToChat(interactionType, multiplier, customAmount, message);
                
                // Update economics
                await this.updateEconomics();
                
                // Emit socket event for real-time updates
                if (window.socket && window.socket.connected) {
                    window.socket.emit('interaction-sent', {
                        sessionId: this.sessionId,
                        interaction: result.interaction,
                        user: window.currentUsername || 'Anonymous'
                    });
                }
                
                return result;
            } else {
                console.error(`❌ Failed to send ${interactionType}:`, result.error);
                this.showNotification(result.error, 'error');
                return null;
            }
        } catch (error) {
            console.error(`❌ Error sending ${interactionType}:`, error);
            this.showNotification(`Error sending ${interactionType}`, 'error');
            return null;
        }
    }
    
    addSIAMessageToChat(interactionType, multiplier, customAmount, message) {
        const chatMessages = document.getElementById('chatMessages');
        if (!chatMessages) return;
        
        const messageDiv = document.createElement('div');
        messageDiv.className = 'chat-message sia';
        
        const username = window.currentUsername || 'You';
        const time = new Date().toLocaleTimeString();
        
        let multiplierText = '';
        if (multiplier === 'custom' && customAmount) {
            multiplierText = `custom ${customAmount}`;
        } else if (multiplier !== 'custom') {
            multiplierText = `x${multiplier}`;
        }
        
        // Get interaction-specific emojis
        const interactionEmojis = {
            'love': '❤️‍🔥',
            'boost': '🚀✨', 
            'tip': '💰✨'
        };
        
        // Get resource-specific emojis
        const resourceEmojis = {
            'MCCC': '💰',
            'FUEL': '🔥',
            'GAS': '⚡'
        };
        
        const headerDiv = document.createElement('div');
        headerDiv.className = 'message-header';
        const userStrong = document.createElement('strong');
        userStrong.textContent = String(username ?? '');
        const timeSpan = document.createElement('span');
        timeSpan.className = 'message-time';
        timeSpan.textContent = String(time ?? '');
        headerDiv.appendChild(userStrong);
        headerDiv.appendChild(document.createTextNode(' '));
        headerDiv.appendChild(timeSpan);

        const siaDiv = document.createElement('div');
        siaDiv.className = 'sia-content';
        const iconSpan = document.createElement('span');
        iconSpan.className = 'sia-icon';
        iconSpan.textContent = interactionEmojis[interactionType] || '✨';
        const textSpan = document.createElement('span');
        textSpan.className = 'sia-text';
        textSpan.textContent = `Sent ${String(interactionType ?? '')} ${String(multiplierText ?? '')}`.trim();
        siaDiv.appendChild(iconSpan);
        siaDiv.appendChild(document.createTextNode(' '));
        siaDiv.appendChild(textSpan);
        if (message) {
            const msgSpan = document.createElement('span');
            msgSpan.className = 'sia-message-text';
            msgSpan.textContent = `: ${String(message)}`;
            siaDiv.appendChild(msgSpan);
        }

        messageDiv.appendChild(headerDiv);
        messageDiv.appendChild(siaDiv);
        chatMessages.appendChild(messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }
    
    getInteractionIcon(interactionType) {
        const icons = {
            'love': '❤️',
            'boost': '🚀',
            'tip': '💰'
        };
        return icons[interactionType] || '✨';
    }
    
    updateSIACostDisplay(interactionType, multiplier, customAmount = null) {
        const costDisplay = document.getElementById('siaCostDisplay');
        if (!costDisplay) return;
        
        // Updated base costs - all three resources are spent
        const baseCosts = {
            'love': { 'MCCC': 0.00034, 'FUEL': 0.006, 'GAS': 0.0021 },
            'boost': { 'MCCC': 0.00105, 'FUEL': 0.0125, 'GAS': 0.0042 },
            'tip': { 'MCCC': 0.0033, 'FUEL': 0.022, 'GAS': 0.0095 }
        };
        
        let mcccCost, fuelCost, gasCost;
        let costText;
        
        if (multiplier === 'custom' && customAmount) {
            // Custom amount case - use the custom amount as MCCC multiplier
            const multiplierValue = parseFloat(customAmount) / baseCosts[interactionType]['MCCC'];
            mcccCost = parseFloat(customAmount);
            fuelCost = baseCosts[interactionType]['FUEL'] * multiplierValue;
            gasCost = baseCosts[interactionType]['GAS'] * multiplierValue;
            costText = `💎 -${mcccCost.toFixed(6)} ⛽ -${fuelCost.toFixed(6)} 🛢️ -${gasCost.toFixed(6)} (custom)`;
        } else if (multiplier !== 'custom') {
            // Standard multiplier case
            const multiplierValue = parseInt(multiplier);
            mcccCost = baseCosts[interactionType]['MCCC'] * multiplierValue;
            fuelCost = baseCosts[interactionType]['FUEL'] * multiplierValue;
            gasCost = baseCosts[interactionType]['GAS'] * multiplierValue;
            costText = `💎 -${mcccCost.toFixed(6)} ⛽ -${fuelCost.toFixed(6)} 🛢️ -${gasCost.toFixed(6)} (x${multiplier})`;
        } else {
            // Default case - use x1
            mcccCost = baseCosts[interactionType]['MCCC'];
            fuelCost = baseCosts[interactionType]['FUEL'];
            gasCost = baseCosts[interactionType]['GAS'];
            costText = `💎 -${mcccCost.toFixed(6)} ⛽ -${fuelCost.toFixed(6)} 🛢️ -${gasCost.toFixed(6)}`;
        }
        
        costDisplay.textContent = costText;
        costDisplay.style.background = 'linear-gradient(135deg, #ff6b35, #f7931e)';
        costDisplay.style.color = 'white';
        costDisplay.style.padding = '8px 16px';
        costDisplay.style.borderRadius = '25px';
        costDisplay.style.fontWeight = '700';
        costDisplay.style.boxShadow = '0 4px 12px rgba(255, 107, 53, 0.3)';
        costDisplay.style.textShadow = '0 1px 2px rgba(0, 0, 0, 0.2)';
    }
    
    getDefaultAmount(interactionType) {
        const defaults = {
            'love': 1,
            'boost': 5,
            'tip': 1
        };
        return defaults[interactionType] || 1;
    }
    
    async updateResources(isDisconnect = false) {
        if (!this.isJoined || this.isPaused) return;
        
        try {
            // This would be called by the backend automatically
            // Frontend just needs to update the display
            await this.updateEconomics();
        } catch (error) {
            console.error('❌ Error updating resources:', error);
        }
    }
    
    async updateEconomics() {
        try {
            const response = await fetch(`/api/live_session/${this.sessionId}/economics`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin' // Include cookies for authentication
            });
            
            // Check if response is JSON before parsing
            const contentType = response.headers.get('content-type');
            if (!contentType || !contentType.includes('application/json')) {
                // If not JSON, likely a redirect to login
                console.error('❌ Economics data requires authentication');
                return;
            }
            
            const result = await response.json();
            
            if (result.success) {
                this.sessionEconomics = result.economics;
                this.viewerResources = result.user_resources;
                
                // Update UI
                this.updateEconomicsDisplay();
                this.updateResourceDisplay();
            }
        } catch (error) {
            console.error('❌ Error updating economics:', error);
        }
    }
    
    async updateEconomics() {
        try {
            // Get current session ID from meta tag
            const sessionId = document.querySelector('meta[name="session-id"]')?.content;
            if (!sessionId) return;
            
            const response = await fetch(`/api/live_session/${sessionId}/economics`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                console.error('❌ Failed to fetch economics data');
                return;
            }
            
            const data = await response.json();
            if (!data.success) {
                console.error('❌ Economics API returned error:', data.error);
                return;
            }
            
            this.sessionEconomics = data.economics;
            
            // Update session info bar
            const viewerCount = document.getElementById('viewerCount');
            if (viewerCount) {
                viewerCount.textContent = this.sessionEconomics.current_viewers || 0;
            }
            
            // Update host resource gains (only for hosts)
            if (data.is_host && data.host_resources) {
                const mcccEarned = document.getElementById('mcccEarned');
                const fuelEarned = document.getElementById('fuelEarned');
                const gasEarned = document.getElementById('gasEarned');
                
                if (mcccEarned) {
                    mcccEarned.textContent = this.formatNumber(data.host_resources.host_mccc_earned || 0);
                }
                if (fuelEarned) {
                    fuelEarned.textContent = this.formatNumber(data.host_resources.host_fuel_earned || 0);
                }
                if (gasEarned) {
                    gasEarned.textContent = this.formatNumber(data.host_resources.host_gas_spent || 0);
                }
            } else {
                // Update viewer tips display
                const tipCount = document.getElementById('tipCount');
                if (tipCount) {
                    tipCount.textContent = `${this.sessionEconomics.total_tips || 0} MCCC`;
                }
            }
            
            // Update block info for hosts
            if (data.is_host) {
                this.updateBlockDisplay();
            }
            
        } catch (error) {
            console.error('❌ Error updating economics:', error);
        }
    }
    
    updateBlockDisplay() {
        if (!this.sessionEconomics || !this.isHost) return;
        
        const blockInfo = document.getElementById('blockInfo');
        if (blockInfo) {
            blockInfo.innerHTML = `
                <div class="block-status">
                    <span>Current Block: ${this.sessionEconomics.current_block}</span>
                    <span>Viewers: ${this.sessionEconomics.current_viewers}</span>
                    <span>Next Block at: ${this.sessionEconomics.next_block_viewers} viewers</span>
                    <span>Next Block Cost: ${this.sessionEconomics.next_block_cost} MCCC</span>
                </div>
            `;
        }
    }
    
    updateResourceDisplay() {
        const resourcesPanel = document.getElementById('userResources');
        const blockPanel = document.getElementById('blockInfo');
        
        // Helper function to format numbers
        this.formatNumber = (num) => {
            return num ? parseFloat(num).toFixed(6) : '0.000000';
        };
        
        if (this.isHost) {
            // Host sees block information and their resource generation
            if (blockPanel) {
                // Host sees their resource generation from economics data
                const hostMcccGenerated = this.sessionEconomics?.host_mccc_generated || 0;
                const hostFuelGenerated = this.sessionEconomics?.host_fuel_generated || 0;
                const hostGasGenerated = this.sessionEconomics?.host_gas_generated || 0;
                
                blockPanel.innerHTML = `
                    <div class="block-info-content">
                        <div class="block-status">
                            <strong>📊 Current Block:</strong> ${this.sessionEconomics?.current_block?.block_index || 'N/A'}<br>
                            <strong>👥 Viewers:</strong> ${this.sessionEconomics?.current_block?.current_viewers || 0}<br>
                            <strong>💰 Block Cost:</strong> ${this.sessionEconomics?.current_block?.mccc_cost || 0} MCCC<br>
                            <strong>🔥 Fuel Generated:</strong> ${hostFuelGenerated}<br>
                            <strong>⚡ Gas Generated:</strong> ${hostGasGenerated}
                        </div>
                        <div class="host-resources">
                            <strong>🎯 Your Resources Generated:</strong><br>
                            MCCC: ${this.formatNumber(hostMcccGenerated)}<br>
                            Fuel: ${this.formatNumber(hostFuelGenerated)}<br>
                            Gas: ${this.formatNumber(hostGasGenerated)}
                        </div>
                        <div class="fee-info">
                            <small>💸 13% fee applies to all transactions</small>
                        </div>
                    </div>
                `;
            }
        } else {
            // Viewer sees their resource tracking
            if (resourcesPanel) {
                resourcesPanel.innerHTML = `
                    <div class="resources-content">
                        <div class="resource-item">
                            <span class="resource-label">💰 MCCC:</span>
                            <span class="resource-value">${this.formatNumber(this.viewerResources?.accumulated_mccc || 0)}</span>
                        </div>
                        <div class="resource-item">
                            <span class="resource-label">🔥 Fuel:</span>
                            <span class="resource-value">${this.formatNumber(this.viewerResources?.accumulated_fuel || 0)}</span>
                        </div>
                        <div class="resource-item">
                            <span class="resource-label">⚡ Gas:</span>
                            <span class="resource-value">${this.formatNumber(this.viewerResources?.accumulated_gas || 0)}</span>
                        </div>
                        <div class="resource-rates">
                            <small>
                                🔥 Spending: ${this.formatRate(this.getRate('fuel'))}/sec<br>
                                💰 Earning: ${this.formatRate(this.getRate('mccc'))}/sec<br>
                                ⚡ Earning: ${this.formatRate(this.getRate('gas'))}/sec
                            </small>
                        </div>
                        <div class="fee-info">
                            <small>💸 13% fee applies to all transactions</small>
                        </div>
                    </div>
                `;
            }
        }
    }
    
    formatWatchTime(seconds) {
        const hours = Math.floor(seconds / 3600);
        const minutes = Math.floor((seconds % 3600) / 60);
        const secs = Math.floor(seconds % 60);
        
        if (hours > 0) {
            return `${hours}h ${minutes}m ${secs}s`;
        } else if (minutes > 0) {
            return `${minutes}m ${secs}s`;
        } else {
            return `${secs}s`;
        }
    }
    
    setupUIEventListeners() {
        console.log('🎯 Setting up UI event listeners, isHost:', this.isHost);
        
        // Prevent hosts from setting up interaction listeners
        if (this.isHost) {
            console.log('🎭 Host detected - disabling interaction buttons');
            // Disable all interaction buttons for hosts
            document.querySelectorAll('[data-action="love"], [data-action="boost"], [data-action="tip"]').forEach(btn => {
                btn.disabled = true;
                btn.style.opacity = '0.5';
                btn.style.cursor = 'not-allowed';
                btn.title = 'Hosts cannot send interactions to their own session';
            });
            return;
        }
        
        console.log('🎯 Setting up interaction buttons for viewer');
        // Setup multiplier buttons for all interaction types
        ['love', 'boost', 'tip'].forEach(interactionType => {
            // Standard multiplier buttons
            document.querySelectorAll(`[data-action="${interactionType}"][data-multiplier]:not([data-multiplier="custom"])`).forEach(btn => {
                btn.addEventListener('click', async (e) => {
                    e.preventDefault();
                    const multiplier = btn.dataset.multiplier;
                    
                    // Update cost display
                    this.updateSIACostDisplay(interactionType, multiplier, null);
                    
                    // Send interaction
                    await this.sendInteraction(interactionType, multiplier, null, this.getSIAMessage());
                });
            });
            
            // Custom multiplier button
            const customBtn = document.querySelector(`[data-action="${interactionType}"][data-multiplier="custom"]`);
            console.log(`🎯 Custom button for ${interactionType}:`, customBtn);
            if (customBtn) {
                customBtn.addEventListener('click', async (e) => {
                    e.preventDefault();
                    console.log(`🎯 Custom button clicked for ${interactionType}`);
                    
                    // Show custom input row
                    const customRow = document.getElementById(`${interactionType}CustomRow`);
                    console.log(`🎯 Custom row for ${interactionType}:`, customRow);
                    if (customRow) {
                        // Check if currently hidden (either by style or class)
                        const isHidden = customRow.style.display === 'none' || customRow.classList.contains('mc-hidden');
                        
                        if (isHidden) {
                            // Show the row
                            customRow.style.display = 'flex';
                            customRow.classList.remove('mc-hidden');
                        } else {
                            // Hide the row
                            customRow.style.display = 'none';
                            customRow.classList.add('mc-hidden');
                        }
                        
                        console.log(`🎯 Toggled custom row for ${interactionType} - hidden: ${isHidden}, display: ${customRow.style.display}, class: ${customRow.className}`);
                    }
                });
            }
            
            // Custom send button
            const sendCustomBtn = document.getElementById(`send${interactionType.charAt(0).toUpperCase() + interactionType.slice(1)}Custom`);
            if (sendCustomBtn) {
                sendCustomBtn.addEventListener('click', async () => {
                    const customAmountInput = document.getElementById(`${interactionType}CustomAmount`);
                    if (!customAmountInput) {
                        this.showNotification('Custom amount input not found', 'error');
                        return;
                    }
                    const customAmount = parseFloat(customAmountInput.value);
                    
                    if (!customAmount || customAmount <= 0) {
                        this.showNotification('Please enter a valid custom amount', 'error');
                        return;
                    }
                    
                    // Update cost display
                    this.updateSIACostDisplay(interactionType, 'custom', customAmount);
                    
                    // Send interaction with custom amount
                    await this.sendInteraction(interactionType, 'custom', customAmount, this.getSIAMessage());
                });
            }
        });
        
        // Initialize cost display
        this.updateCurrentCostDisplay();
    }
    
    getSIAMessage() {
        const messageTextarea = document.getElementById('siaMessage');
        return messageTextarea ? messageTextarea.value.trim() : '';
    }
    
    updateCurrentCostDisplay() {
        // Try to get current selected values from the first interaction type
        const loveMultiplier = document.querySelector('[data-action="love"][data-multiplier]:not([data-multiplier="custom"]).active')?.dataset.multiplier || '1';
        
        this.updateSIACostDisplay('love', loveMultiplier, null);
    }
    
    setupVisibilityTracking() {
        // Track page visibility for pause/resume
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) {
                // Page is hidden, pause resource tracking
                this.pauseSession();
            } else {
                // Page is visible, resume resource tracking
                this.resumeSession();
            }
        });
        
        // Track beforeunload for proper leave
        window.addEventListener('beforeunload', () => {
            this.leaveSession();
        });
    }
    
    startResourceTracking() {
        // Update resources every 30 seconds
        this.resourceUpdateInterval = setInterval(() => {
            if (this.isJoined && !this.isPaused) {
                this.updateResources();
            }
        }, 30000);
    }
    
    stopResourceTracking() {
        if (this.resourceUpdateInterval) {
            clearInterval(this.resourceUpdateInterval);
            this.resourceUpdateInterval = null;
        }
    }
    
    startEconomicsUpdates() {
        // Update economics every 10 seconds
        this.economicsUpdateInterval = setInterval(() => {
            if (this.isJoined) {
                this.updateEconomics();
            }
        }, 10000);
        
        // Initial update
        this.updateEconomics();
    }
    
    stopEconomicsUpdates() {
        if (this.economicsUpdateInterval) {
            clearInterval(this.economicsUpdateInterval);
            this.economicsUpdateInterval = null;
        }
    }
    
    animateInteraction(interactionType) {
        const animationEl = document.createElement('div');
        animationEl.className = `interaction-animation interaction-${interactionType}`;
        
        const icons = {
            'love': '❤️',
            'boost': '⚡',
            'tip': '💰'
        };
        
        animationEl.textContent = icons[interactionType] || '✨';
        animationEl.style.cssText = `
            position: fixed;
            bottom: 20%;
            right: 10%;
            font-size: 2rem;
            z-index: 9999;
            animation: floatUp 2s ease-out forwards;
            pointer-events: none;
        `;
        
        document.body.appendChild(animationEl);
        
        // Remove after animation
        setTimeout(() => {
            if (animationEl.parentNode) {
                animationEl.parentNode.removeChild(animationEl);
            }
        }, 2000);
    }
    
    showResourceSummary(deltas) {
        const summary = `
            Resource Summary:
            MCCC: ${deltas.mccc.toFixed(6)}
            Fuel: ${deltas.fuel.toFixed(6)}
            Gas: ${deltas.gas.toFixed(6)}
        `;
        this.showNotification(summary, 'info', 5000);
    }
    
    showNotification(message, type = 'info', duration = 3000) {
        // Use existing notification system if available
        if (window.showNotification) {
            window.showNotification(message, type, duration);
        } else {
            // Fallback notification
            const notification = document.createElement('div');
            notification.className = `notification notification-${type}`;
            notification.textContent = message;
            notification.style.cssText = `
                position: fixed;
                top: 20px;
                right: 20px;
                padding: 10px 20px;
                border-radius: 5px;
                color: white;
                z-index: 10000;
                animation: slideIn 0.3s ease-out;
            `;
            
            document.body.appendChild(notification);
            
            setTimeout(() => {
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, duration);
        }
    }
    
    getCSRFToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }
    
    /**
     * Get the rate for a specific resource based on user role
     */
    getRate(resourceType) {
        // Rates from the existing playtime system
        const rates = this.isHost ? {
            mccc: 0.00000000361,     // Host gains small MCCC
            fuel: 0.0000000045313,   // Host gains fuel
            gas: -0.0000000131       // Host spends gas
        } : {
            mccc: 0.0000003521316,   // Viewer gains MCCC
            fuel: -0.0000007,        // Viewer spends fuel
            gas: 0.0000003           // Viewer gains gas
        };
        
        return rates[resourceType] || 0;
    }
    
    /**
     * Format a rate for display
     */
    formatRate(rate) {
        if (rate === 0) return '0';
        const absRate = Math.abs(rate);
        if (absRate < 0.000001) {
            return (rate * 1000000).toFixed(2) + 'μ';
        } else if (absRate < 0.001) {
            return (rate * 1000).toFixed(2) + 'm';
        } else {
            return rate.toFixed(4);
        }
    }
}

// Add CSS animations
const interactionsStyle = document.createElement('style');
interactionsStyle.textContent = `
    @keyframes floatUp {
        0% {
            transform: translateY(0) scale(1);
            opacity: 1;
        }
        100% {
            transform: translateY(-100px) scale(1.5);
            opacity: 0;
        }
    }
    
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
    
    .interaction-animation {
        animation: floatUp 2s ease-out forwards;
    }
    
    .resource-item {
        display: flex;
        justify-content: space-between;
        padding: 2px 0;
        font-size: 0.9em;
    }
    
    .block-status {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 10px;
        padding: 10px;
        background: rgba(0,0,0,0.1);
        border-radius: 5px;
        margin: 10px 0;
    }
    
    .block-status span {
        font-size: 0.9em;
    }
`;
document.head.appendChild(interactionsStyle);

// Export for use in other scripts
window.LiveSessionInteractions = LiveSessionInteractions;
