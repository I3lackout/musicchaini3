// 🤖 Automation Panel JavaScript
// Use window.automationPanel to avoid redeclaration issues
if (typeof window.automationPanel === 'undefined') {
    window.automationPanel = {
    isOpen: false,
    status: {
        obs: false,
        pipeline: false,
        monitoring: false,
        database: true
    },
    sessionId: null,
    _checkingStatus: false,
    _lastFailureTime: null,
    _backoffTime: 30000, // Start with 30 seconds

    init() {
        // Get session ID from page
        this.sessionId = this.getSessionId();
        
        this.bindEvents();
        this.updateStatus();
        this.startStatusPolling();
    },

    getSessionId() {
        // Try to get session ID from various sources
        const metaTag = document.querySelector('meta[name="session-id"]');
        if (metaTag) return metaTag.content;
        
        // Try from URL
        const urlParams = new URLSearchParams(window.location.search);
        if (urlParams.has('session_id')) return urlParams.get('session_id');
        
        // Try from page content
        const sessionTitle = document.querySelector('.session-title');
        if (sessionTitle) {
            // Extract from URL path as fallback
            const pathParts = window.location.pathname.split('/');
            const sessionIndex = pathParts.indexOf('session');
            if (sessionIndex !== -1 && pathParts[sessionIndex + 1]) {
                return pathParts[sessionIndex + 1];
            }
        }
        
        return null;
    },

    bindEvents() {
        // Toggle panel
        const toggleBtn = document.getElementById('toggleAutomation');
        const closeBtn = document.getElementById('closeAutomationPanel');
        
        if (toggleBtn) toggleBtn.addEventListener('click', () => this.toggle());
        if (closeBtn) closeBtn.addEventListener('click', () => this.hide());

        // Quick actions
        this.bindButton('autoStartStream', () => this.autoStartStream());
        this.bindButton('autoSetupOBS', () => this.autoSetupOBS());
        this.bindButton('autoLoadContent', () => this.autoLoadContent());
        this.bindButton('autoStartMonitoring', () => this.autoStartMonitoring());

        // Workflow execution
        this.bindButton('executeWorkflow', () => this.executeWorkflow());

        // OBS controls
        this.bindButton('switchOBSScene', () => this.switchOBSScene());
        this.bindButton('startOBSStream', () => this.startOBSStream());
        this.bindButton('stopOBSStream', () => this.stopOBSStream());
        this.bindButton('startOBSRecording', () => this.startOBSRecording());

        // Content pipeline
        this.bindButton('loadPlaylist', () => this.loadPlaylist());
        this.bindButton('processMedia', () => this.processMedia());
        this.bindButton('generatePreview', () => this.generatePreview());

        // Monitoring
        this.bindButton('toggleRealTimeMonitoring', () => this.toggleMonitoring());
        this.bindButton('generateReport', () => this.generateReport());

        // Scheduling
        this.bindButton('scheduleSession', () => this.scheduleSession());
    },

    bindButton(id, handler) {
        const button = document.getElementById(id);
        if (button) {
            button.addEventListener('click', handler);
        }
    },

    toggle() {
        this.isOpen ? this.hide() : this.show();
    },

    show() {
        const panel = document.getElementById('automationPanel');
        if (panel) {
            panel.classList.add('active');
            this.isOpen = true;
        }
    },

    hide() {
        const panel = document.getElementById('automationPanel');
        if (panel) {
            panel.classList.remove('active');
            this.isOpen = false;
        }
    },

    updateStatus() {
        const obsStatus = document.getElementById('obsStatus');
        const pipelineStatus = document.getElementById('pipelineStatus');
        const monitoringStatus = document.getElementById('monitoringStatus');
        const databaseStatus = document.getElementById('databaseStatus');

        if (obsStatus) obsStatus.textContent = this.status.obs ? '🟢 Connected' : '🔴 Disconnected';
        if (pipelineStatus) pipelineStatus.textContent = this.status.pipeline ? '🟢 Active' : '🔴 Inactive';
        if (monitoringStatus) monitoringStatus.textContent = this.status.monitoring ? '🟢 Active' : '🔴 Inactive';
        if (databaseStatus) databaseStatus.textContent = this.status.database ? '🟢 Connected' : '🔴 Error';

        // Update status indicator
        const statusDot = document.querySelector('#automationStatus .status-dot');
        const statusText = document.querySelector('#automationStatus .status-text');
        
        if (statusDot && statusText) {
            const activeCount = Object.values(this.status).filter(s => s).length;
            if (activeCount >= 3) {
                statusDot.style.backgroundColor = '#28a745';
                statusText.textContent = 'Automation Active';
            } else if (activeCount >= 1) {
                statusDot.style.backgroundColor = '#ffc107';
                statusText.textContent = 'Partial';
            } else {
                statusDot.style.backgroundColor = '#dc3545';
                statusText.textContent = 'Inactive';
            }
        }
    },

    async autoStartStream() {
        if (!this.sessionId) {
            this.showNotification('No session ID found', 'error');
            return;
        }

        try {
            const response = await fetch('/api/automation/start_stream', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId
                })
            });
            
            if (response.ok) {
                this.showNotification('Stream started automatically!', 'success');
            } else {
                this.showNotification('Failed to start stream', 'error');
            }
        } catch (error) {
            this.showNotification('Error starting stream: ' + error.message, 'error');
        }
    },

    async autoSetupOBS() {
        try {
            const response = await fetch('/api/automation/setup_obs', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.status.obs = true;
                this.updateStatus();
                this.showNotification('OBS scenes configured!', 'success');
            } else {
                this.showNotification('Failed to setup OBS', 'error');
            }
        } catch (error) {
            this.showNotification('Error setting up OBS: ' + error.message, 'error');
        }
    },

    async executeWorkflow() {
        const templateSelect = document.getElementById('workflowTemplate');
        if (!templateSelect) {
            this.showNotification('Workflow template selector not found', 'error');
            return;
        }

        const template = templateSelect.value;
        if (!template) {
            this.showNotification('Please select a workflow template', 'warning');
            return;
        }

        if (!this.sessionId) {
            this.showNotification('No session ID found', 'error');
            return;
        }

        try {
            const response = await fetch('/api/automation/execute_workflow', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    template: template,
                    session_id: this.sessionId
                })
            });
            
            if (response.ok) {
                this.showNotification('Workflow "' + template + '" started!', 'success');
            } else {
                this.showNotification('Failed to execute workflow', 'error');
            }
        } catch (error) {
            this.showNotification('Error executing workflow: ' + error.message, 'error');
        }
    },

    async switchOBSScene() {
        const sceneSelect = document.getElementById('obsSceneSelect');
        if (!sceneSelect) return;

        const scene = sceneSelect.value;
        if (!scene) return;

        try {
            const response = await fetch('/api/automation/switch_obs_scene', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({ scene: scene })
            });
            
            if (response.ok) {
                this.showNotification('Switched to scene: ' + scene, 'success');
            } else {
                this.showNotification('Failed to switch scene', 'error');
            }
        } catch (error) {
            this.showNotification('Error switching scene: ' + error.message, 'error');
        }
    },

    async startOBSStream() {
        try {
            const response = await fetch('/api/automation/start_obs_stream', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.showNotification('OBS stream started!', 'success');
            } else {
                this.showNotification('Failed to start OBS stream', 'error');
            }
        } catch (error) {
            this.showNotification('Error starting OBS stream: ' + error.message, 'error');
        }
    },

    async stopOBSStream() {
        try {
            const response = await fetch('/api/automation/stop_obs_stream', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.showNotification('OBS stream stopped!', 'success');
            } else {
                this.showNotification('Failed to stop OBS stream', 'error');
            }
        } catch (error) {
            this.showNotification('Error stopping OBS stream: ' + error.message, 'error');
        }
    },

    async startOBSRecording() {
        try {
            const response = await fetch('/api/automation/start_obs_recording', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.showNotification('OBS recording started!', 'success');
            } else {
                this.showNotification('Failed to start OBS recording', 'error');
            }
        } catch (error) {
            this.showNotification('Error starting OBS recording: ' + error.message, 'error');
        }
    },

    async loadPlaylist() {
        const playlistSelect = document.getElementById('playlistSelect');
        if (!playlistSelect) return;

        const playlist = playlistSelect.value;
        if (!playlist) return;

        try {
            const response = await fetch('/api/automation/load_playlist', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({ playlist: playlist })
            });
            
            if (response.ok) {
                this.showNotification('Playlist loaded: ' + playlist, 'success');
            } else {
                this.showNotification('Failed to load playlist', 'error');
            }
        } catch (error) {
            this.showNotification('Error loading playlist: ' + error.message, 'error');
        }
    },

    async processMedia() {
        try {
            const response = await fetch('/api/automation/process_media', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.showNotification('Media processing started!', 'success');
            } else {
                this.showNotification('Failed to start media processing', 'error');
            }
        } catch (error) {
            this.showNotification('Error processing media: ' + error.message, 'error');
        }
    },

    async generatePreview() {
        if (!this.sessionId) {
            this.showNotification('No session ID found', 'error');
            return;
        }

        try {
            const response = await fetch('/api/automation/generate_preview', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId
                })
            });
            
            if (response.ok) {
                this.showNotification('Preview generated!', 'success');
            } else {
                this.showNotification('Failed to generate preview', 'error');
            }
        } catch (error) {
            this.showNotification('Error generating preview: ' + error.message, 'error');
        }
    },

    async toggleMonitoring() {
        try {
            const response = await fetch('/api/automation/toggle_monitoring', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.status.monitoring = !this.status.monitoring;
                this.updateStatus();
                this.showNotification('Monitoring ' + (this.status.monitoring ? 'started' : 'stopped'), 'success');
            } else {
                this.showNotification('Failed to toggle monitoring', 'error');
            }
        } catch (error) {
            this.showNotification('Error toggling monitoring: ' + error.message, 'error');
        }
    },

    async generateReport() {
        if (!this.sessionId) {
            this.showNotification('No session ID found', 'error');
            return;
        }

        try {
            const response = await fetch('/api/automation/generate_report', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    session_id: this.sessionId
                })
            });
            
            if (response.ok) {
                this.showNotification('Report generated!', 'success');
            } else {
                this.showNotification('Failed to generate report', 'error');
            }
        } catch (error) {
            this.showNotification('Error generating report: ' + error.message, 'error');
        }
    },

    async scheduleSession() {
        const templateSelect = document.getElementById('scheduleTemplate');
        const dateTimeInput = document.getElementById('scheduleDateTime');
        
        if (!templateSelect || !dateTimeInput) {
            this.showNotification('Schedule form not found', 'error');
            return;
        }

        const template = templateSelect.value;
        const dateTime = dateTimeInput.value;
        
        if (!template || !dateTime) {
            this.showNotification('Please select template and date/time', 'warning');
            return;
        }

        try {
            const response = await fetch('/api/automation/schedule_session', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                },
                body: JSON.stringify({
                    template: template,
                    scheduled_time: dateTime
                })
            });
            
            if (response.ok) {
                this.showNotification('Session scheduled!', 'success');
                dateTimeInput.value = ''; // Clear input
            } else {
                this.showNotification('Failed to schedule session', 'error');
            }
        } catch (error) {
            this.showNotification('Error scheduling session: ' + error.message, 'error');
        }
    },

    async autoLoadContent() {
        try {
            const response = await fetch('/api/automation/load_content', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.showNotification('Content queue loaded!', 'success');
            } else {
                this.showNotification('Failed to load content', 'error');
            }
        } catch (error) {
            this.showNotification('Error loading content: ' + error.message, 'error');
        }
    },

    async autoStartMonitoring() {
        try {
            const response = await fetch('/api/automation/start_monitoring', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (response.ok) {
                this.status.monitoring = true;
                this.updateStatus();
                this.showNotification('Real-time monitoring started!', 'success');
            } else {
                this.showNotification('Failed to start monitoring', 'error');
            }
        } catch (error) {
            this.showNotification('Error starting monitoring: ' + error.message, 'error');
        }
    },

    getCSRFToken() {
        const metaTag = document.querySelector('meta[name="csrf-token"]');
        return metaTag ? metaTag.content : '';
    },

    showNotification(message, type = 'info') {
        // Remove existing notifications
        const existingNotifications = document.querySelectorAll('.automation-notification');
        existingNotifications.forEach(n => n.remove());

        // Create notification element
        const notification = document.createElement('div');
        notification.className = 'automation-notification ' + type;
        notification.textContent = message;
        
        // Add to page
        document.body.appendChild(notification);
        
        // Remove after 3 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 3000);
    },

    startStatusPolling() {
        setInterval(() => {
            this.checkSystemStatus();
        }, 30000); // Reduced from 10s to 30s to reduce backend load
    },

    async checkSystemStatus() {
        if (this._checkingStatus) {
            return;
        }
        this._checkingStatus = true;

        // Implement exponential backoff on failures
        const now = Date.now();
        if (this._lastFailureTime && (now - this._lastFailureTime) < this._backoffTime) {
            console.log(`⏳ Automation panel backing off for ${this._backoffTime}ms`);
            this._checkingStatus = false;
            return;
        }

        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 8000); // Increased timeout

        try {
            const response = await fetch('/api/automation/status', {
                signal: controller.signal
            });
            if (response.ok) {
                const status = await response.json();
                this.status = { ...this.status, ...status };
                this.updateStatus();
                
                // Reset backoff on success
                this._backoffTime = 30000; // 30 seconds
                this._lastFailureTime = null;
            } else {
                throw new Error(`HTTP ${response.status}`);
            }
        } catch (error) {
            console.error('Error checking automation status:', error);
            
            // Implement exponential backoff
            this._lastFailureTime = now;
            this._backoffTime = Math.min(this._backoffTime * 2, 300000); // Max 5 minutes
            console.warn(`⚠️ Automation status failed, backing off for ${this._backoffTime}ms`);
        } finally {
            clearTimeout(timeoutId);
            this._checkingStatus = false;
        }
    }
};

// Initialize automation panel when page loads
document.addEventListener('DOMContentLoaded', () => {
    if (window.automationPanel) {
        window.automationPanel.init();
    }
});
} // Close the if statement for window.automationPanel check
